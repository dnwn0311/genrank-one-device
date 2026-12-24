"""Compare two selected catalog IDs using only the weekly response links."""

from datetime import date
from http.client import HTTPException
import re

from data_service import DataError, _string


class MissingEvidence(DataError):
    """A valid four-week window did not contain both selected IDs."""

    def __init__(self, missing_ids):
        self.missing_ids = tuple(missing_ids)
        target = "두 등록명 모두" if len(self.missing_ids) == 2 else "한쪽 등록명이"
        super().__init__(
            f"최근 4주 동안 이 질문의 정상 응답에 {target} 연결되지 않았습니다. "
            "다른 질문이나 등록명을 선택해 주세요."
        )


def _identifier(value):
    if not re.fullmatch(r"[A-Za-z0-9_-]+", _string(value)):
        raise ValueError
    return value


def _entity(item):
    aliases = item["aliases"]
    if not isinstance(aliases, list):
        raise ValueError
    return {
        "id": _identifier(item["id"]),
        "name": _string(item["name"]),
        "slug": _string(item["slug"]),
        "aliases": [_string(alias) for alias in aliases],
    }


def _week_rows(payload, week, slug, selected):
    question = payload["question"]
    if payload["week_start"] != week or question["slug"] != slug:
        raise DataError("요청한 질문 또는 측정 주와 응답이 일치하지 않습니다.")
    title = _string(question["text"], 500)
    version = _string(payload["methodology_version"])
    if not isinstance(payload["responses"], list) or not payload["responses"]:
        raise DataError("해당 주의 AI 응답 목록이 비어 있거나 올바르지 않습니다.")
    rows, seen = [], set()
    for row in payload["responses"]:
        model = _string(row["model_id"])
        if row["week_start"] != week or model in seen:
            raise DataError("측정 주가 섞였거나 같은 AI 응답이 중복됐습니다.")
        seen.add(model)
        status = row["status"]
        if status not in ("ok", "empty", "failed"):
            raise ValueError
        links = row.get("entities")
        if status != "ok" and links is None:
            links = []
        if not isinstance(links, list):
            raise ValueError
        # Deduplicate repeated links within one answer. Neither the catalog,
        # four-week cells nor a name occurring in the answer proves an ID link.
        linked = {_identifier(item["id"]) for item in links} if status == "ok" else set()
        ids = [eid for eid in selected if eid in linked]
        rows.append(dict(week=week, model=model, status=status, ids=ids, version=version))
    return title, rows


def build_case(get, weeks, slug, entities):
    """Use the supplied authenticated getter. No credential or cache handling here."""
    try:
        if not re.fullmatch(r"[\w-]+(?:\.[\w-]+)*", _string(slug)):
            raise ValueError
        if not isinstance(weeks, (list, tuple)) or len(weeks) != 4 or len(set(weeks)) != 4:
            raise DataError("서로 다른 완료 주 4개가 필요합니다.")
        for week in weeks:
            start = date.fromisoformat(week)
            if week != start.isoformat() or start.weekday() != 6:
                raise ValueError
        if not isinstance(entities, (list, tuple)) or len(entities) != 2:
            raise DataError("비교할 등록명 두 개를 선택해 주세요.")
        devices = [_entity(item) for item in entities]
        selected = [e["id"] for e in devices]
        if selected[0] == selected[1]:
            raise DataError("서로 다른 등록명 두 개를 선택해 주세요.")
        responses = []
        for week in sorted(weeks):
            payload = get(f"questions/{slug}/results", week=week)
            title, rows = _week_rows(payload, week, slug, selected)
            responses.extend(rows)
        observed = {eid for row in responses for eid in row["ids"]}
        missing = [eid for eid in selected if eid not in observed]
        if missing:
            raise MissingEvidence(missing)
        responses.sort(key=lambda row: (row["week"], row["model"]))
        return dict(slug=slug, question=title, entities=devices, responses=responses)
    except (OSError, HTTPException):
        raise DataError("GenRank.com에 연결하지 못했습니다. 잠시 후 다시 시도해 주세요.") from None
    except (KeyError, TypeError, ValueError, IndexError, AttributeError, RecursionError):
        raise DataError("질문과 등록명 또는 주간 응답 형식이 올바르지 않습니다.") from None
