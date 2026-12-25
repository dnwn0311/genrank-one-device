"""Build a minimal Korean GenRank snapshot from completed national editions."""

from datetime import date, datetime, timezone
from http.client import HTTPSConnection, HTTPException
import json
import re
import time
import unicodedata
from urllib.parse import urlencode


_SLUGS = {
    "baro": "health-monitors-best-glucose-2",
    "hfs": "health-monitors-best-thermometer",
    "alcon": "health-contacts-best-general-2",
}
_MAX_BYTES = 8 * 1024 * 1024


class DataError(Exception):
    """Messages are safe for the UI. Never include response bodies or credentials."""

    def __init__(self, message, *, retry_after=None, status=None):
        super().__init__(message)
        self.retry_after = retry_after
        self.status = status  # HTTP status, when the server answered


def _unique_fields(pairs):
    # json.loads normally keeps the last occurrence, even for IDs and statuses.
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError
    return obj


def _get(key, path, **params):
    # A fixed origin, path and query set. HTTPSConnection does not follow redirects.
    url = "/api/v2/" + path + "?" + urlencode({"language": "ko", **params})
    conn = HTTPSConnection("www.genrank.com", timeout=10)
    try:
        conn.request("GET", url, headers={
            "Authorization": "Bearer " + key, "Accept": "application/json",
        })
        res = conn.getresponse()
        if res.status in (429, 503):
            header = res.getheader("Retry-After", "") or ""
            delay = int(header) if re.fullmatch(r"[0-9]{1,8}", header) else None
            reason = ("GenRank.com API 요청 한도에 도달했습니다."
                      if res.status == 429 else "GenRank.com이 잠시 응답하지 않습니다.")
            when = f"{delay}초 후" if delay else "잠시 후"
            raise DataError(f"{reason} {when} 다시 시도해 주세요.", retry_after=delay, status=res.status)
        if res.status in (401, 403):
            raise DataError("GenRank.com API 키와 조회 권한을 확인해 주세요.", status=res.status)
        if res.status != 200:
            raise DataError("GenRank.com에서 해당 주의 자료를 가져오지 못했습니다.", status=res.status)
        if res.getheader("X-GenRank-Stale") is not None:
            raise DataError("GenRank.com에 이전 응답만 있어 갱신을 보류했습니다.")
        size = res.getheader("Content-Length")
        if size is not None:
            if not re.fullmatch(r"[0-9]{1,12}", size.strip()) or int(size) > _MAX_BYTES:
                raise DataError("GenRank.com 응답 크기가 예상 범위를 넘었습니다.")
        body = res.read(_MAX_BYTES + 1)
        if len(body) > _MAX_BYTES:
            raise DataError("GenRank.com 응답 크기가 예상 범위를 넘었습니다.")
        # A bounded HTTPResponse.read can return a short body without raising.
        if size is not None and len(body) != int(size):
            raise DataError("GenRank.com 응답을 끝까지 받지 못했습니다. 잠시 후 다시 시도해 주세요.")
        return json.loads(body, object_pairs_hook=_unique_fields)
    finally:
        conn.close()


def _completed(runs):
    weeks = set()
    for row in runs:
        if (row["scope"] != "national" or row["status"] != "completed"
                or row.get("language") not in ("ko", None)):
            continue
        week = date.fromisoformat(row["week_start"])
        if week.weekday() != 6 or week.isoformat() != row["week_start"]:
            raise ValueError
        weeks.add(week.isoformat())
    if not weeks:
        raise DataError("측정이 끝난 한국어 전국 자료를 찾지 못했습니다.")
    return sorted(weeks)[-4:]


def _matches(case, text):
    # Only accept precise product names or model codes. Avoid substring matches
    # such as HFS-1000B or 바로잰 Fit Pro. These are candidates, not a merger.
    label = unicodedata.normalize("NFKC", text).casefold()
    label = re.sub(r"[\s‐‑-]+", "", label)
    if case == "baro":
        return bool(re.fullmatch(r"(?:바로잰|barozen)(?:fit|핏)(?:\((?:fit|핏)\))?", label))
    if case == "hfs":
        return bool(re.fullmatch(
            r"(?:(?:휴비딕|hubdic)(?:\(hubdic\))?[가-힣a-z]*)?(?:hfs1000|\(hfs1000\))", label
        ))
    # TOTAL30 has multiple correction types. Only the two reviewed IDs belong
    # to that fixed case. New candidates remain available through discovery.
    return False


def _string(value, limit=180):
    if (not isinstance(value, str) or not 0 < len(value) <= limit
            or not value.strip() or not value.isprintable()):
        raise ValueError
    return value


def _require_week(responses):
    if not isinstance(responses, list) or not responses:
        raise DataError("해당 주의 AI 응답 목록이 비어 있거나 올바르지 않습니다.")
    # An explicitly empty answer is a measured outcome. An outage is not.
    if all(row["status"] == "failed" for row in responses):
        raise DataError("한 주의 AI 응답이 모두 실패해 해당 기간의 집계를 보류했습니다.")


def _read_case(key, weeks, case, previous, pause=0):
    slug = _SLUGS[case]
    # Preserve the original display order and verified aliases from the snapshot.
    # The results route supplies names and slugs, not an alias directory.
    devices = {entry["id"]: {
        "id": entry["id"], "name": entry["name"], "slug": entry["slug"],
        "aliases": list(entry["aliases"]),
    } for entry in previous["entities"]}
    answers = []
    question = previous["question"]

    def register(entity):
        eid = _string(entity["id"])
        if eid not in devices and entity.get("name") and _matches(case, entity["name"]):
            devices[eid] = {
                "id": eid, "name": _string(entity["name"]),
                "slug": _string(entity["slug"]), "aliases": [],
            }
        return eid

    for week in weeks:
        time.sleep(pause)
        payload = _get(key, f"questions/{slug}/results", week=week)
        if payload["week_start"] != week or payload["question"]["slug"] != slug:
            raise DataError("요청한 질문 또는 측정 주와 응답이 일치하지 않습니다.")
        question = _string(payload["question"].get("text") or question, 500)
        version = _string(payload["methodology_version"])
        # The catalog can cover several weeks. Count only IDs actually present
        # in each weekly response. cells_4w is never added to the weekly rows.
        catalog = payload.get("entities", [])
        if not isinstance(catalog, list):
            raise ValueError
        for item in catalog:
            register(item)
        seen = set()
        _require_week(payload["responses"])
        for row in payload["responses"]:
            model = _string(row["model_id"])
            if row["week_start"] != week or model in seen:
                raise DataError("측정 주가 섞였거나 같은 AI 응답이 중복됐습니다.")
            seen.add(model)
            status = row["status"]
            if status not in ("ok", "empty", "failed"):
                raise ValueError
            if status == "ok" and not isinstance(row.get("entities"), list):
                raise ValueError
            ids = {register(item) for item in row["entities"]} if status == "ok" else set()
            answers.append(dict(week=week, model=model, status=status, ids=ids, version=version))
        # The model lineup may change from week to week. For the same completed
        # measurement, do not silently discard models present in a saved result.
        prior = {r["model"] for r in previous["responses"] if r["week"] == week}
        if not prior <= seen:
            raise DataError("기존 측정 주의 일부 AI 응답이 누락되어 갱신을 보류했습니다.")

    # Resolve after all weeks, in case a new candidate's full name came later.
    for row in answers:
        row["ids"] = [eid for eid in devices if eid in row["ids"]]
    answers.sort(key=lambda row: (row["week"], row["model"]))
    return dict(slug=slug, question=question, entities=list(devices.values()), responses=answers)


def refresh(key: str, previous: dict, *, force=False, pause=0) -> dict:
    """Check once, then fetch four weekly results per case without mutating the snapshot."""
    if not isinstance(key, str) or not re.fullmatch(r"grk_[!-~]+", key):
        raise DataError("GenRank.com API 키를 확인해 주세요.")
    try:
        weeks = _completed(_get(key, "runs", scope="national", weeks=26)["runs"])
        if not force and weeks[-1] == previous["weeks"][-1]:
            return previous
        if len(weeks) != 4:
            raise DataError("측정을 완료한 4개 주를 모두 확인할 수 없습니다.")
        cases = {case: _read_case(key, weeks, case, previous["cases"][case], pause)
                 for case in _SLUGS}
        snapshot = dict(weeks=weeks, fetchedAt=datetime.now(timezone.utc).isoformat(), cases=cases)
        if key in json.dumps(snapshot, ensure_ascii=False):
            raise ValueError
        return snapshot
    except TimeoutError:
        raise DataError("GenRank.com 응답 시간이 초과됐습니다. 잠시 후 다시 시도해 주세요.") from None
    except (OSError, HTTPException):
        raise DataError("GenRank.com에 연결하지 못했습니다. 잠시 후 다시 시도해 주세요.") from None
    except (KeyError, IndexError, AttributeError, ValueError, TypeError, RecursionError):
        raise DataError("GenRank.com 자료 형식이 예상과 달라 갱신을 보류했습니다.") from None
