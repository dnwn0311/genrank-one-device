"""Find candidates within a measured question, then verify both IDs against weekly rows."""
from collections import OrderedDict
from contextlib import contextmanager
from datetime import datetime, timezone
from hashlib import sha256
from http.client import HTTPException
from itertools import combinations
import json
from pathlib import Path
import re
from tempfile import NamedTemporaryFile
import threading
import time
import unicodedata

from data_service import _require_week, _string
from genrank_api import DataError, _get, _unique_fields
from matching import match_pair
from pair_evidence import build_case, _week_rows

CATEGORIES = {
    "products-health-monitors": "가정용 건강 측정기기",
    "products-health-hearing": "보청기",
    "products-health-contacts": "콘택트렌즈",
}
IDENTIFIER = re.compile(r"[a-zA-Z0-9_-]{1,180}")
MAX_BATCH = 50
MAX_CACHE_BYTES = 16 * 1024 * 1024


def _stamp():
    return datetime.now(timezone.utc).isoformat()


def _id(value):
    if not IDENTIFIER.fullmatch(value):
        raise ValueError
    return value


def _normalized(value):
    return re.sub(r"[^가-힣a-z0-9]", "", unicodedata.normalize("NFKC", value).casefold())


def _pair_key(weeks, slug, ids):
    # A reproducible handle for a measured comparison, not an access token.
    return sha256("|".join([*weeks, slug, *ids]).encode()).hexdigest()[:24]


def _entity(row):
    return dict(id=_id(row["id"]), name=_string(row["name"]),
                slug=_string(row["slug"]), aliases=[])


def _weekly(row):
    """Store only linkage, without answer text, citations, or unrelated API fields."""
    _require_week(row["responses"])
    _week_rows(row, row["week_start"], _id(row["question"]["slug"]), [])
    return dict(question={k: row["question"][k] for k in ("slug", "text")},
                week_start=row["week_start"], methodology_version=row["methodology_version"],
                responses=[dict(week_start=r["week_start"], model_id=r["model_id"],
                                status=r["status"], entities=[{"id": _id(e["id"])}
                                for e in r.get("entities") or []]) for r in row["responses"]])


def _catalog(data, week):
    """Reconstruct the same public projection as a download, never publish raw disk fields."""
    if (not data["questions"] or set(data["latest"]) != set(data["questions"])
            or type(data["partial"]) is not int or data["partial"] < 0
            or datetime.fromisoformat(data["fetchedAt"]).tzinfo is None):
        raise ValueError
    entities = {eid: _entity(row) for eid, row in data["entities"].items()}
    questions, latest, referenced = {}, {}, set()
    for slug, q in data["questions"].items():
        row = _weekly(data["latest"][slug])
        ids = q["ids"]
        if (_id(slug) != row["question"]["slug"] or row["week_start"] != week
                or q["text"] != row["question"]["text"] or q["category"] not in CATEGORIES
                or not isinstance(ids, list) or not ids or len(set(ids)) != len(ids)
                or any(entities[eid]["id"] != eid for eid in ids)):
            raise ValueError
        referenced.update(ids)
        questions[slug] = dict(text=q["text"], category=q["category"], ids=ids)
        latest[slug] = row
    if referenced != set(entities):
        raise ValueError
    return dict(entities=entities, questions=questions, latest=latest,
                partial=data["partial"], fetchedAt=data["fetchedAt"])


class Discovery:
    def __init__(self, key, cache_dir):
        self.key = key
        self.folder = Path(cache_dir)
        self.lock = threading.Lock()
        self.window = None
        self.catalog = None
        self.known = {}
        self.queries = OrderedDict()
        self.retry = 0
        self.rows = {}
        self.matches = {}
        self.verified_aliases = {}
        self.reference_ids = {}

    @contextmanager
    def _request(self, weeks):
        if not self.lock.acquire(False):
            raise DataError("다른 검색을 처리 중입니다. 완료 후 한 번 더 눌러 주세요.")
        try:
            if self.window != tuple(weeks):
                self.window = tuple(weeks)
                self.catalog = None
                self.rows.clear()
                self.known.clear()
                self.queries.clear()
                self.matches.clear()
                self.verified_aliases.clear()
            yield
        except (OSError, HTTPException):
            raise DataError("데이터에 연결할 수 없습니다. 잠시 후 다시 시도해 주세요.") from None
        except (KeyError, TypeError, ValueError, IndexError, AttributeError, RecursionError):
            raise DataError("측정 자료의 형식이 달라 분석을 멈췄습니다. 새 데이터를 확인해 주세요.") from None
        finally:
            self.lock.release()

    def _fetch(self, path, **params):
        if not self.key:
            raise DataError("새 자료를 조회하려면 로컬 서버에 API 키를 설정해 주세요.")
        if time.monotonic() < self.retry:
            raise DataError("API 요청이 잠시 제한되었습니다. 잠시 후 다시 시도해 주세요.",
                            retry_after=int(self.retry-time.monotonic())+1)
        try:
            result = _get(self.key, path, **params)
        except DataError as exc:
            if exc.retry_after:
                self.retry = time.monotonic() + exc.retry_after
            raise
        if self.key in json.dumps(result, ensure_ascii=False):
            raise ValueError
        return result

    def _read(self, name):
        try:
            with (self.folder / name).open("rb") as file:
                raw = file.read(MAX_CACHE_BYTES + 1)
            if len(raw) > MAX_CACHE_BYTES:
                return None
            obj = json.loads(raw, object_pairs_hook=_unique_fields)
            if (obj["weeks"] == list(self.window) and type(obj["schema"]) is int
                    and obj["schema"] == 1
                    and not (self.key and self.key in json.dumps(obj["data"], ensure_ascii=False))):
                return obj["data"]
        except (OSError, ValueError, KeyError, TypeError, RecursionError):
            pass
        return None

    def _write(self, name, data):
        tmp = None
        try:
            self.folder.mkdir(parents=True, exist_ok=True)
            path = self.folder / name
            # Separate local servers may share this directory. Never share a
            # staging file, and close its handle before replacing on Windows.
            with NamedTemporaryFile(mode="w", dir=self.folder, suffix=".tmp",
                                    encoding="utf-8", delete=False) as file:
                tmp = Path(file.name)
                json.dump(dict(schema=1, weeks=self.window, data=data),
                          file, ensure_ascii=False, separators=(",", ":"))
            tmp.replace(path)
            tmp = None
        except OSError:
            # In-memory results are still usable on a read-only installation.
            pass
        finally:
            if tmp is not None:
                try:
                    tmp.unlink(missing_ok=True)
                except OSError:
                    pass

    def _download(self):
        requested = {}
        for category in CATEGORIES:
            doc = self._fetch(f"categories/{category}/questions", limit=200)
            if doc["category"]["key"] != category:
                raise ValueError
            for q in doc["questions"]:
                if q.get("status") == "active" and not q.get("region_id"):
                    requested.setdefault(_id(q["slug"]), category)
        entities, questions, latest = {}, {}, {}
        slugs = list(requested)
        for i in range(0, len(slugs), MAX_BATCH):
            batch = slugs[i:i+MAX_BATCH]
            doc = self._fetch("questions/results", slugs=",".join(batch))
            for row in doc["results"]:
                slug = _id(row["question"]["slug"])
                if slug not in batch or row["question"].get("region_id") or slug in questions:
                    raise ValueError
                cells = row["cells_4w"]
                if (row["week_start"] != self.window[-1] or cells["to_week"] != self.window[-1]
                        or cells["from_week"] != self.window[0]):
                    continue
                # A single unusable question must not hide valid siblings or
                # contribute IDs to them. Keep it in the excluded count.
                try:
                    projected = _weekly(row)
                except (DataError, KeyError, TypeError, ValueError, AttributeError):
                    continue
                # Use the window only for screening, never to count distinct answers.
                active = {cell["entity_id"] for cell in cells["cells"] if cell["mentions"] > 0}
                ids = []
                for raw in row["entities"]:
                    if raw["id"] in active and raw["id"] not in ids:
                        e = _entity(raw)
                        entities[e["id"]] = e
                        ids.append(e["id"])
                if not ids:
                    continue
                questions[slug] = dict(text=_string(row["question"]["text"], 500),
                                       category=requested[slug], ids=ids)
                latest[slug] = projected
        if not questions:
            raise DataError("완료 주와 일치하는 질문이 없습니다. 상단에서 새 데이터를 확인한 뒤 다시 검색하세요.")
        return dict(entities=entities, questions=questions, latest=latest,
                    partial=len(slugs)-len(questions), fetchedAt=_stamp())

    def _ensure(self):
        if self.catalog is not None:
            return self.catalog
        data = self._read("catalog.json")
        if data:
            try:
                data = _catalog(data, self.window[-1])
            except (ValueError, TypeError, AttributeError, KeyError, DataError, OverflowError):
                data = None
        if not data:
            data = self._download()
            self._write("catalog.json", data)
        self.catalog = data
        for slug, row in data["latest"].items():
            self.rows[(slug, self.window[-1])] = row
        return data

    def _find(self, q, entities):
        needle = _normalized(q)
        if not needle:
            return set(entities), ""
        warning = ""
        lookup = q.casefold()
        if lookup not in self.queries:
            try:
                hits = {}
                results = self._fetch("entities/search", q=q, limit=20)["entities"]
                if not isinstance(results, list):
                    raise ValueError
                for row in results:
                    eid = row["id"]
                    if eid not in entities:
                        continue
                    values = row.get("aliases")
                    if values is not None and not isinstance(values, list):
                        raise ValueError
                    aliases = [_string(s) for s in values or [] if s and len(s) <= 180]
                    hits[eid] = dict(aliases=aliases, kind=(row.get("match") or {}).get("kind"))
                self.queries[lookup] = hits
                if len(self.queries) > 64:
                    self.queries.popitem(last=False)
            except (OSError, HTTPException, DataError) as exc:
                warning = (str(exc) if isinstance(exc, DataError) else "검색 서버에 연결하지 못했습니다.")
                warning += " 저장된 질문의 등록명으로만 검색했습니다."
            except (KeyError, TypeError, ValueError, AttributeError, RecursionError):
                warning = "별칭 조회 자료의 형식이 달라 저장된 질문의 등록명으로만 검색했습니다."
        direct = set()
        for eid, hit in self.queries.get(lookup, {}).items():
            entities[eid]["aliases"] = hit["aliases"]
            self.verified_aliases[eid] = hit["aliases"]
            if hit["kind"] in ("exact", "name", "alias", "sound"):
                direct.add(eid)
        for eid, e in entities.items():
            if any(needle in _normalized(s) for s in [e["name"], *e["aliases"]]):
                direct.add(eid)
        return direct, warning

    def _match(self, a, b):
        cache = (a["id"], b["id"], tuple(a["aliases"]), tuple(b["aliases"]))
        if cache not in self.matches:
            self.matches[cache] = match_pair(a, b)
        return self.matches[cache]

    def search(self, q, weeks):
        if not isinstance(q, str) or (q and (not q.isprintable() or not 2 <= len(q.strip()) <= 100)):
            raise DataError("기기명이나 모델명을 2~100자로 입력해 주세요.")
        if q and not _normalized(q):
            raise DataError("한글, 영문 또는 숫자가 들어간 제품명으로 검색해 주세요.")
        with self._request(weeks):
            data = self._ensure()
            # Keep a term's extra aliases local to its result. A previous query must
            # never change the unfiltered candidate list in another browser tab.
            entities = {eid: dict(e) for eid, e in data["entities"].items()}
            questions = data["questions"]
            direct, warning = self._find(q.strip(), entities)
            term = _normalized(q)
            type_terms = {"체온계", "체중계", "혈압계", "혈당측정기", "혈당계",
                          "연속혈당측정기", "체지방", "렌즈", "콘택트렌즈", "보청기"}
            if term in type_terms:
                word = "혈당측정기" if term == "혈당계" else term
                for question in questions.values():
                    if (word in _normalized(question["text"]) or
                            word in _normalized(CATEGORIES[question["category"]])):
                        direct.update(question["ids"])
            if data["partial"]:
                warning += f" 측정 기간이 다르거나 결과가 불완전한 질문 {data['partial']}개는 제외했습니다."
            pairs = []
            related = set(direct)
            for slug, question in questions.items():
                for a, b in combinations(question["ids"], 2):
                    if a not in direct and b not in direct:
                        continue
                    match = self._match(entities[a], entities[b])
                    if not match:
                        continue
                    ids = sorted((a, b), key=lambda i: (i != self.reference_ids.get(slug),
                                                        not bool(re.search("[가-힣]", entities[i]["name"])),
                                                        len(entities[i]["name"]), i))
                    token = _pair_key(weeks, slug, ids)
                    info = dict(pair=token, slug=slug, ids=ids, **match)
                    pairs.append(info)
                    self.known[token] = dict(info, aliases={i: entities[i]["aliases"] for i in ids})
                    related.update(ids)
            pairs.sort(key=lambda p: (p["level"] != "strong", not set(p["ids"]) <= direct,
                                      entities[p["ids"][0]]["name"]))
            return dict(weeks=weeks, fetchedAt=data["fetchedAt"], pairs=pairs, warning=warning,
                        size=len(entities), categories=CATEGORIES,
                        questions={slug:dict(text=info["text"],category=info["category"])
                                   for slug,info in questions.items()},
                        entities=[dict(**entity, direct=eid in direct,
                                       questions=[slug for slug,info in questions.items() if eid in info["ids"]])
                                  for eid,entity in entities.items() if eid in related])

    def _load_rows(self, path, *, week):
        slug = path.split("/")[1]
        if slug not in self.catalog["questions"] or week not in self.window:
            raise ValueError
        idx = (slug, week)
        if idx not in self.rows:
            name = f"week-{slug}-{week}.json"
            row = self._read(name)
            if row:
                try:
                    row = _weekly(row)
                    if row["question"]["slug"] != slug or row["week_start"] != week:
                        raise ValueError
                except (TypeError, AttributeError, KeyError, ValueError, DataError):
                    row = None
            if not row:
                row = _weekly(self._fetch(path, week=week))
                if row["week_start"] != week or row["question"]["slug"] != slug:
                    raise ValueError
                self._write(name, row)
            self.rows[idx] = row
        return self.rows[idx]

    def _build(self, data, info):
        slug, ids = info["slug"], info["ids"]
        question = data["questions"][slug]
        aliases = info.get("aliases", self.verified_aliases)
        selected = [dict(data["entities"][eid], aliases=aliases.get(eid, [])) for eid in ids]
        item = build_case(self._load_rows, self.window, slug, selected)
        return dict(pair=info["pair"], item=item, weeks=list(self.window),
                    fetchedAt=data["fetchedAt"], category=question["category"],
                    kind=CATEGORIES[question["category"]], reason=info["reason"], level=info["level"])

    def compare(self, pair, weeks):
        with self._request(weeks):
            info = self.known.get(pair)
            if not info:
                raise DataError("검색 목록이 변경되었습니다. 다시 검색해 후보를 선택하세요.")
            return self._build(self._ensure(), info)

    def manual(self, ids, slug, weeks):
        with self._request(weeks):
            data = self._ensure()
            q = data["questions"].get(slug)
            if not q or len(ids) != 2 or ids[0] == ids[1] or not set(ids) <= set(q["ids"]):
                raise DataError("같은 질문에 등장한 서로 다른 두 등록명을 선택해 주세요.")
            token = _pair_key(weeks, slug, ids)
            hint = self._match(*(dict(data["entities"][eid],aliases=self.verified_aliases.get(eid, []))
                                 for eid in ids))
            if not hint:
                hint = dict(level="manual", reason="직접 선택한 두 ID입니다. 자동 일치 근거가 없어 모델명과 세부 사양을 확인해야 합니다.")
            return self._build(data, dict(pair=token, slug=slug, ids=ids, **hint))

