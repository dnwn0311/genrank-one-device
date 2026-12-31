"""Audit a prospective device-model evaluation set against preceding weeks.

An ID is 'new' only among registrations mapped into this snapshot. Neither an
unobserved product's market launch nor actual model training can be inferred.
"""
from collections import defaultdict
from datetime import date
import re

from collect import _norm
from model_audit import group_models

_STATES = ("seen", "hold", "candidate", "duplicate")


def _period(weeks, start, target):
    ordered = sorted(set(weeks))
    target = target if target is not None else (ordered[-1] if ordered else "")
    if target and target not in ordered:
        raise ValueError("대상 주가 저장된 기간에 없습니다.")
    earlier = [w for w in ordered if w < target]
    if start is not None and start not in earlier:
        raise ValueError("기준 시작 주는 대상 주보다 앞선 저장 주여야 합니다.")
    return ([w for w in earlier if w >= start] if start is not None else earlier[-3:]), target


def _catalog(devices):
    """Keep ambiguous catalogue entries inspectable but never infer a match from them."""
    numbers, codes, names = defaultdict(set), defaultdict(set), defaultdict(set)
    entries = defaultdict(list)
    for key, device in devices.items():
        number = (device.get("licence") or "").strip()
        if number:
            numbers[_norm(number)].add(key)
        for plate in device.get("plates", []):
            label = plate["name"]
            owner = (key, label)
            for spelling in plate.get("match", [label]):
                names[_norm(spelling)].add(owner)
            groups, _ = group_models({"plates": [plate]}, {label: label})
            code = groups[0]["code"] if groups else ""
            if re.search(r"[/,;|、]", code):
                code = ""
            if code:
                codes[_norm(code)].add(owner)
            entries[owner].append(code)

    def resolve(n):
        key, label = n.get("device") or "", n.get("plate") or ""
        owner = (key, label)
        device = devices.get(key, {})
        number = (device.get("licence") or "").strip()
        if _norm(number) in ("", "미확인", "없음", "알수없음", "확인하지못함", "unknown", "n/a"):
            number = ""
        matching = entries.get(owner, [])
        spelling = _norm(n.get("name") or "")
        code = matching[0] if len(matching) == 1 else ""
        owners = names.get(spelling, set())
        valid = bool(number and code and spelling and len(numbers[_norm(number)]) == 1
                     and len(codes[_norm(code)]) == 1 and owners == {owner})
        return dict(device=key, plate=label, kind=device.get("kind") or "",
                    code=code, licence=number), valid
    return resolve


def _identity(row):
    return _norm(row["licence"]), _norm(row["code"])


def _decision(item, valid, complete):
    if not valid:
        return "hold", "허가번호와 단일 모델의 연결이 불명확합니다."
    key = _identity(item)
    prior = item["prior"]
    if any(_identity(r) == key for r in prior):
        return "seen", "이전 주에 다른 등록 ID로 같은 허가번호와 모델이 확인됩니다."
    if any(not r["code"] for r in prior):
        return "hold", "같은 허가번호의 이전 기록에 모델명이 없어 중복 여부를 확인할 수 없습니다."
    if not complete:
        return "hold", "비교 자료가 충분하지 않아 처음 등장한 모델인지 확인할 수 없습니다."
    if item["peers"]:
        return "duplicate", "대상 주에 같은 모델의 등록 ID가 여러 개입니다. 대표 ID를 검토하세요."
    if prior:
        return "candidate", "이전 주에 같은 허가번호가 있지만 확인된 모델은 모두 다릅니다."
    return "candidate", "비교한 기간의 연결 자료에서는 이 허가번호와 모델이 처음입니다."


def split_audit(site, start=None, target=None):
    """Compare one week with all questions in [start, target), defaulting to up to three weeks.

    Screens only IDs absent from the earlier slice. The separate 'moved'
    collection identifies IDs new to one or more questions but observed in
    other questions in the earlier slice. Each ID gets one decision,
    retaining every observed question, AI and rank. No representative from a
    duplicated candidate group is chosen arbitrarily. A gap blocks novelty
    claims, but does not invalidate a positive match already observed.
    """
    weeks, target = _period(site["weeks"], start, target)
    selected = weeks + ([target] if target else [])
    audit = dict(start=weeks[0] if weeks else "", target=target, weeks=weeks, complete=False,
                 warnings=[], baseline_ids=0, target_ids=0, total=0, linked=0, responses=0,
                 counts=dict.fromkeys(_STATES, 0), items=[], moved=[])
    warnings = audit["warnings"]
    if not weeks:
        warnings.append("이전 측정 주가 필요합니다.")
    if any((date.fromisoformat(b) - date.fromisoformat(a)).days != 7 for a, b in zip(selected, selected[1:])):
        warnings.append("선택한 기간에 연속되지 않은 측정 주가 있습니다.")
    resolve = _catalog(site.get("devices", {}))
    baseline, current = defaultdict(list), defaultdict(list)
    invalid, identities = set(), defaultdict(set)
    missing, failed, unequal, ambiguous = 0, 0, 0, 0
    questions = site.get("questions", {})
    if any(q.get("renamed") or "licences" in q for q in questions.values()):
        warnings.append("등록명 변경 또는 허가 자료 갱신이 끝나지 않아 평가 후보를 보류합니다.")
    for slug, q in sorted(questions.items()):
        panels = {week: set() for week in selected}
        for a in q["answers"]:
            week, ai = a["week"], a["model"]
            if week not in panels:
                continue
            if ai in panels[week]:
                ambiguous += 1
                continue
            panels[week].add(ai)
            if a["status"] != "ok":
                failed += a["status"] != "empty"
                continue
            if week == target:
                audit["responses"] += 1
                audit["total"] += a.get("total", len(a["names"]))
            ids = set()
            for n in a["names"]:
                eid = n.get("id")
                if not eid or eid in ids:
                    ambiguous += 1
                    if eid:
                        invalid.add(eid)
                    continue
                ids.add(eid)
                attrs, valid = resolve(n)
                if not valid:
                    invalid.add(eid)
                row = dict(**attrs, id=eid, name=n.get("name") or "", slug=slug, question=q["text"],
                           week=week, ai=ai, rank=n.get("rank"))
                identities[eid].add((attrs["device"], attrs["plate"], _identity(row)))
                (current if week == target else baseline)[eid].append(row)
        missing += sum(not panels[w] or w in q.get("missing", ()) for w in selected)
        unequal += len({frozenset(p) for p in panels.values() if p}) > 1
    if missing:
        warnings.append(f"자료가 빠진 질문과 측정 주 조합이 {missing}개입니다.")
    if unequal:
        warnings.append(f"응답 AI 구성이 달라진 질문이 {unequal}개입니다.")
    if failed or ambiguous:
        warnings.append(f"응답 실패 {failed}건, 중복 응답 또는 등록 ID 이상 {ambiguous}건이 있습니다.")
    if not baseline or not current:
        warnings.append("기준 기간 또는 대상 주에 허가 자료와 연결한 등록 ID가 없습니다.")
    invalid.update(eid for eid, keys in identities.items() if len(keys) > 1)
    audit.update(complete=not warnings, baseline_ids=len(baseline), target_ids=len(current),
                 linked=sum(map(len, current.values())))

    prior_rows = [r for group in baseline.values() for r in group]
    target_rows = [r for group in current.values() for r in group]
    fields = ("id", "name", "plate", "code", "licence", "device", "kind")
    for eid in sorted(current):
        rows = current[eid]
        if eid in baseline:
            sources = {r["slug"] for r in baseline[eid]}
            arrivals = [r for r in rows if r["slug"] not in sources]
            if arrivals:
                item = {k: arrivals[0][k] for k in fields}
                item.update(status="moved", reason="이 질문에서는 처음이지만 다른 질문에 같은 등록 ID가 있었습니다.",
                            rows=arrivals, prior=sorted(baseline[eid], key=lambda r: r["week"], reverse=True),
                            peers=[])
                audit["moved"].append(item)
            continue
        first = rows[0]
        number, code = key = _identity(first)
        prior = [r for r in prior_rows if number and _identity(r)[0] == number]
        prior.sort(key=lambda r: (_identity(r) == key, r["week"]), reverse=True)
        peers = [r for r in target_rows if r["id"] != eid and number and code and _identity(r) == key]
        valid = eid not in invalid and not any(r["id"] in invalid for r in prior + peers)
        item = {k: first[k] for k in fields}
        item.update(rows=rows, prior=prior, peers=peers)
        status, reason = _decision(item, valid, audit["complete"])
        item.update(status=status, reason=reason)
        audit["counts"][status] += 1
        audit["items"].append(item)
    for collection in ("items", "moved"):
        audit[collection].sort(key=lambda x: (x["name"], x["id"]))
    return audit
