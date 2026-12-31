"""Collect which weekly AI answers named products of one device licence.

Run with GENRANK_API_KEY set: python collect.py [--force | --check-api]
"""

import argparse
from datetime import date, datetime, timedelta, timezone
from hashlib import sha256
from http.client import HTTPException
import json
import os
from pathlib import Path
import re
import sys
import time
import unicodedata

from data_service import CGM_QUESTION, _completed, _string
from genrank_api import DataError, _get


_DATA = Path(__file__).resolve().parent / "data"
LICENCES = _DATA / "licences.json"
ANSWERS = _DATA / "answers.json"
_PAUSE = 6.5  # seconds between requests: a basic key allows 10 a minute
_MAX_WAIT = 60  # a longer Retry-After means a daily or monthly limit
_QUIET_DAYS = 13  # static/plate.mjs warns visitors after the same number of days
_ERRORS = (DataError, OSError, HTTPException, KeyError, IndexError, AttributeError,
           ValueError, TypeError, RecursionError)


class LimitError(DataError):
    """The key has no requests left, so no other question is asked."""


def _today():
    # A week starts on Sunday in Korea, when it is still Saturday in UTC.
    return (datetime.now(timezone.utc) + timedelta(hours=9)).date()


def _reason(error):
    # Only fixed messages: other exceptions can quote the response.
    if isinstance(error, DataError):
        return str(error)
    if isinstance(error, TimeoutError):
        return "GenRank.com 응답 시간이 초과됐습니다."
    if isinstance(error, (OSError, HTTPException)):
        return "GenRank.com에 연결하지 못했습니다."
    return "GenRank.com 자료 형식이 예상과 다릅니다."


def _fold(text):
    return unicodedata.normalize("NFKC", text).casefold()


def _norm(name):
    # Pd: hyphens and dashes. Ps, Pe: opening and closing brackets.
    return "".join(c for c in _fold(name) if not c.isspace()
                   and unicodedata.category(c) not in ("Pd", "Ps", "Pe"))


def _licences():
    """Return the devices, their distinct questions, {normalized name: (device, plate)}
    and the SHA-256 of the file."""
    try:
        raw = LICENCES.read_bytes()
        devices = json.loads(raw)["devices"]
        slugs = list(dict.fromkeys(slug for device in devices for slug in device["questions"]))
        if not slugs or not all(re.fullmatch(r"[a-z0-9-]+", slug) for slug in slugs):
            raise ValueError
        plates = {}
        for device in devices:
            for plate in device["plates"]:
                owner = (_string(device["slug"]), _string(plate["name"]))
                for name in plate["match"]:
                    label = _norm(_string(name))
                    if not label:
                        raise ValueError
                    if plates.setdefault(label, owner) != owner:
                        raise DataError(f"허가 자료의 이름 '{name}'이(가) 두 제품에 함께 "
                                        "등록되어 있습니다. data/licences.json을 고쳐 주세요.")
        return devices, slugs, plates, sha256(raw).hexdigest()
    except (OSError, KeyError, AttributeError, ValueError, TypeError):
        raise DataError("data/licences.json을 읽지 못했거나 형식이 올바르지 않습니다.") from None


def _stored():
    try:
        data = json.loads(ANSWERS.read_text(encoding="utf-8"))
        date.fromisoformat(data["weeks"][-1])
        datetime.fromisoformat(data["fetchedAt"])
        data["questions"].keys()
        return data
    except FileNotFoundError:
        return None
    except (OSError, KeyError, IndexError, AttributeError, ValueError, TypeError):
        # Overwriting it could drop a stored question or go back to an older week unnoticed.
        raise DataError("저장된 data/answers.json을 읽지 못했습니다. "
                        "파일을 고치거나 지운 뒤 다시 실행해 주세요.") from None


def _fetch(key, path, **params):
    """Request once, and once more after a short Retry-After, a server error or a broken connection."""
    for last in (False, True):
        try:
            return _get(key, path, **params)
        except (OSError, HTTPException):  # includes timeouts
            if last:
                raise
            wait = _PAUSE
        except DataError as error:
            wait = error.retry_after
            if wait is None and (error.status or 0) >= 500:
                wait = _PAUSE
            if last or wait is None or wait > _MAX_WAIT:
                if error.status == 429:
                    raise LimitError(str(error)) from None
                raise
        time.sleep(max(wait, _PAUSE))


def _names(entities, plates):
    """Return the number of distinct entities and those that are a licensed product."""
    for entity in entities:
        rank = entity.get("rank")
        if rank is not None and (type(rank) is not int or rank < 1):
            raise ValueError
    seen, names = set(), []
    # Best rank first, so a repeated entity keeps its best rank.
    for entity in sorted(entities, key=lambda e: (e.get("rank") is None, e.get("rank"))):
        eid = _string(entity["id"])
        if eid in seen:
            continue
        seen.add(eid)
        owner = plates.get(_norm(entity["name"]))
        if owner:
            slug = entity["slug"]
            names.append(dict(id=eid, slug=None if slug is None else _string(slug),
                              name=_string(entity["name"]), rank=entity.get("rank"),
                              device=owner[0], plate=owner[1]))
    return len(seen), names


def _week(key, slug, week, plates, known):
    """Return the text and category of a question, its answers in one week, and the names in
    known = {id: name} that GenRank has since changed to one the licence file does not list."""
    time.sleep(_PAUSE)
    payload = _fetch(key, f"questions/{slug}/results", week=week)
    question = payload["question"]
    if payload["week_start"] != week or question["slug"] != slug:
        raise DataError("요청한 질문 또는 측정 주와 응답이 일치하지 않습니다.")
    if not payload["responses"]:
        if question.get("status") == "retired":
            new = question.get("replaced_by")
            named = isinstance(new, str) and re.fullmatch(r"[a-z0-9-]{1,180}", new)
            raise DataError("GenRank.com이 더는 묻지 않는 질문입니다. data/licences.json의 questions에서 "
                            + (f"{new}(으)로 바꿔 주세요." if named else "빼 주세요."))
        raise DataError("해당 주의 AI 응답 목록이 비어 있습니다.")
    head = dict(text=_string(question["text"], 500), category=_string(question["categories"][0]))
    version, seen, answers, renamed = _string(payload["methodology_version"]), set(), [], set()
    for row in payload["responses"]:
        model, status = _string(row["model_id"]), row["status"]
        if row["week_start"] != week or model in seen:
            raise DataError("측정 주가 섞였거나 같은 AI 응답이 중복됐습니다.")
        seen.add(model)
        if status not in ("ok", "empty", "failed"):
            raise ValueError
        entities = row["entities"] if status == "ok" else []
        total, names = _names(entities, plates)
        renamed |= {known[e["id"]] for e in entities if e["id"] in known and _norm(e["name"]) not in plates
                    and _norm(e["name"]) != _norm(known[e["id"]])}
        answers.append(dict(week=week, model=model, status=status, version=version,
                            total=total, names=names))
    return head, answers, renamed


def _write(data, key):
    text = json.dumps(data, ensure_ascii=False, indent=1) + "\n"
    if json.dumps(key)[1:-1] in text:
        raise DataError("결과에 API 키가 포함되어 저장하지 않았습니다.")
    tmp = ANSWERS.with_suffix(".tmp")
    try:
        tmp.write_text(text, encoding="utf-8")
        tmp.replace(ANSWERS)
    except OSError:
        raise DataError("data/answers.json을 저장하지 못했습니다.") from None
    finally:
        tmp.unlink(missing_ok=True)


def _summary(data, devices):
    week = data["weeks"][-1]
    for device in devices:
        rows = [row for slug in device["questions"] if slug in data["questions"]
                for row in data["questions"][slug]["answers"]
                if row["week"] == week and row["status"] == "ok"]
        both = sum(len({n["plate"] for n in row["names"] if n["device"] == device["slug"]}) > 1 for row in rows)
        names = " · ".join(plate["name"] for plate in device["plates"])
        print(f"{week} 주 {device['licence']} ({names}): "
              f"정상 답변 {len(rows)}건 중 {both}건이 두 이름 이상을 언급")


def _warn_renamed(renamed):
    for name in sorted(set().union(*renamed.values())):
        print(f"GenRank.com이 '{name}'의 등록명을 바꿔 더는 세지 못합니다. 새 이름을 확인해 "
              "data/licences.json의 match에 넣어 주세요.", file=sys.stderr)


def _weeks(key, today):
    runs = _fetch(key, "runs", scope="national", weeks=26)["runs"]
    # A week from the future would block every later week, so it does not count as measured.
    return _completed([run for run in runs if run["week_start"] <= today.isoformat()])


def check_api(key):
    """Probe the production request and matching path without reading or writing saved answers."""
    _, _, plates, _ = _licences()
    try:
        week = _weeks(key, _today())[-1]
    except DataError as error:
        raise DataError(f"GET /api/v2/runs · {error}", status=error.status) from None
    path = f"/api/v2/questions/{CGM_QUESTION}/results"
    try:
        _, rows, _ = _week(key, CGM_QUESTION, week, plates, {})
    except DataError as error:
        # A retired question can include a replacement slug from the response.
        if error.status is not None:
            raise DataError(f"GET {path} · {error}", status=error.status) from None
        raise DataError("연속혈당측정기 질문의 응답을 검증하지 못했습니다.") from None
    valid = [row for row in rows if row["status"] == "ok"]
    if not valid:
        raise DataError("해당 주에 연속혈당측정기 질문의 정상 답변이 없습니다.")
    total = sum(row["total"] for row in valid)
    matched = sum(len(row["names"]) for row in valid)
    if not total or not matched:
        raise DataError("API 두 경로 모두 HTTP 200이지만 허가 자료와 연결된 등록명이 없어 검증을 보류했습니다.")
    print("HTTP 200 · GET https://www.genrank.com/api/v2/runs?language=ko&scope=national&weeks=26")
    print(f"HTTP 200 · GET https://www.genrank.com{path}?language=ko&week={week}")
    print(f"GenRank.com API · {week} 시작 주 · 연속혈당측정기 · 정상 답변 {len(valid)}건 · "
          f"등록명 {total}개 중 허가 자료와 일치한 이름 {matched}개")


def _measured(rows):
    # An empty answer is an observation. Retry a whole question-week only for a total outage.
    return any(row["status"] in ("ok", "empty") for row in rows)


def collect(key, force=False):
    """Refresh missing, entirely failed, or outdated question-weeks.

    A question object can carry three optional fields. "missing": weeks in "weeks" that could not be
    fetched, so they have no answers. "licences": the licence hash its answers were matched against,
    when that is not the hash at the top of the file. Both are fetched again in the next run.
    "renamed": names counted before that GenRank has changed, so they are no longer counted.
    """
    devices, slugs, plates, licences = _licences()
    stored = _stored() or {}
    today = _today()
    weeks = _weeks(key, today)
    if stored and weeks[-1] < stored["weeks"][-1]:
        raise DataError(f"측정이 끝난 최신 주({weeks[-1]})가 저장된 주({stored['weeks'][-1]})보다 "
                        "이전이어서 기존 자료를 그대로 둡니다.")
    if (today - date.fromisoformat(weeks[-1])).days > _QUIET_DAYS:
        print(f"GenRank.com에 {weeks[-1]} 주 뒤로 새 측정이 없습니다.", file=sys.stderr)

    before = stored.get("questions", {})
    known = {name["id"]: name["name"] for question in before.values()
             for row in question["answers"] for name in row["names"]}
    kept, todo, renamed = {}, {}, {}
    for slug in slugs:
        old = before.get(slug, {"answers": []})
        kept[slug] = {week: [row for row in old["answers"] if row["week"] == week] for week in weeks}
        current = not force and old.get("licences", stored.get("licences")) == licences
        # Newest first: it matters most if the run is cut short.
        todo[slug] = [week for week in reversed(weeks) if not current or not _measured(kept[slug][week])]
        renamed[slug] = set(old.get("renamed", ())) if current else set()
    count = sum(map(len, todo.values()))
    if not count and stored["weeks"] == weeks:
        print("새 측정 주와 허가 자료 변경이 없어 기존 자료를 그대로 둡니다.")
        _warn_renamed(renamed)
        return
    if len(weeks) != 4:
        raise DataError("측정을 완료한 4개 주를 모두 확인할 수 없습니다.")
    print(f"질문 자료를 최대 {count}회 요청합니다. 약 {count * _PAUSE / 60:.0f}분 걸립니다.", flush=True)

    questions, fetched, stop = {}, 0, None
    for slug in slugs:
        old, rows, left = before.get(slug, {}), kept[slug], list(todo[slug])
        head = {field: old[field] for field in ("text", "category") if field in old}
        while left and not stop:
            week = left[0]
            try:
                new, answers, changed = _week(key, slug, week, plates, known)
                if (_measured(answers) and _measured(rows[week])
                        and {row["model"] for row in rows[week]} - {row["model"] for row in answers}):
                    raise DataError("저장된 AI 답변의 일부가 새 응답에서 빠졌습니다.")
            except LimitError as error:
                stop = error
            except _ERRORS as error:
                if isinstance(error, DataError) and error.status == 401:
                    # Authentication is shared. Do not commit a partial week or spend more requests.
                    raise
                # The other weeks of this question would most likely fail too.
                print(f"질문 {slug} {week} 주 실패: {_reason(error)}", file=sys.stderr)
                break
            else:
                if not _measured(answers):
                    # Abort before the atomic write, even if other questions succeeded.
                    if _measured(rows[week]):
                        raise DataError(f"질문 {slug} {week} 주의 AI 응답이 모두 실패해 "
                                        "갱신을 중단하고 기존 자료를 그대로 둡니다.")
                    print(f"질문 {slug} {week} 주의 AI 응답이 모두 실패했습니다. "
                          "다음 실행에서 다시 확인합니다.", file=sys.stderr)
                    if rows[week]:
                        # Repeating the same outage must not advance the snapshot timestamp.
                        left.pop(0)
                        continue
                if not head or week == weeks[-1]:
                    head = new
                rows[week], fetched = answers, fetched + 1
                renamed[slug] |= changed
                left.pop(0)
        for week in left:
            # The licence file may have changed since these were stored, so match the names again.
            rows[week] = [{**row, "names": _names(row["names"], plates)[1]} for row in rows[week]]
        answers = [row for week in weeks for row in rows[week]]
        if not answers:
            continue
        questions[slug] = dict(**head, answers=answers)
        if missing := [week for week in weeks if not rows[week]]:
            questions[slug]["missing"] = missing
        if any(rows[week] for week in left):
            questions[slug]["licences"] = old.get("licences", stored.get("licences"))
        if renamed[slug]:
            questions[slug]["renamed"] = sorted(renamed[slug])
    if stop:
        print(f"{stop} 받지 못한 질문은 다음 실행에서 이어서 받습니다.", file=sys.stderr)
    _warn_renamed(renamed)
    if not fetched:
        if all(todo.values()):
            raise DataError("새로 받은 자료가 없어 기존 자료를 그대로 둡니다.")
        return  # only questions that failed before failed again; the others are up to date
    newest = [[row for row in question["answers"] if row["week"] == weeks[-1]]
              for question in questions.values()]
    # The home page counts the newest week, so a few questions must not stand for all of them.
    if weeks != stored.get("weeks") and sum(map(bool, newest)) * 2 < len(slugs):
        raise DataError("최신 주 자료를 받은 질문이 절반이 안 되어 기존 자료를 그대로 둡니다.")
    # One question without answers is a result to show. A week without any is an outage.
    if not any(row["status"] == "ok" for rows in newest for row in rows):
        raise DataError("최신 주에 정상 답변이 하나도 없어 기존 자료를 그대로 둡니다.")
    data = dict(weeks=weeks, fetchedAt=datetime.now(timezone.utc).isoformat(), licences=licences,
                questions=questions)
    _write(data, key)
    _summary(data, devices)


def main(argv=None):
    parser = argparse.ArgumentParser(description="GenRank 답변에서 같은 허가번호의 제품명을 모읍니다.")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--force", action="store_true", help="바뀐 것이 없어도 다시 가져옵니다.")
    mode.add_argument("--check-api", action="store_true",
                      help="최근 측정 주의 질문 하나를 실제 조회해 집계만 출력합니다. 파일은 바꾸지 않습니다.")
    args = parser.parse_args(argv)
    key = os.environ.pop("GENRANK_API_KEY", "").strip()
    try:
        if not key:
            raise DataError("환경 변수 GENRANK_API_KEY가 없습니다. GenRank.com에서 발급받은 키를 "
                            "이 변수에 설정한 뒤 다시 실행해 주세요.")
        if not re.fullmatch(r"grk_[!-~]+", key):
            raise DataError("GENRANK_API_KEY 형식이 올바르지 않습니다. grk_로 시작하는 키인지 확인해 주세요.")
        if args.check_api:
            check_api(key)
        else:
            collect(key, args.force)
    except Exception as error:  # a traceback could quote the response
        print(_reason(error), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
