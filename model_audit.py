"""Weekly, per-question evidence for distinct models sharing a licence in one AI answer."""

from collections import defaultdict

from collect import _norm
from plates import MISSING, fold, plate_of


_UNKNOWN = {_norm(label) for label in (
    "", MISSING, "모델명 미확인", "미확인", "미상", "불명", "확인 불가", "총칭", "없음", "unknown", "N/A",
)}


def group_models(device, names):
    """Keep each reviewed product name aligned with its spelling in the answer."""
    groups, unknown = {}, []
    for name, spelling in names.items():
        code = (plate_of(device, name).get("model") or "").strip()
        key = _norm(code)
        # A family such as Audeo L30·L50 is not an individual model.
        if key in _UNKNOWN or "·" in code:
            unknown.append(spelling)
        else:
            group = groups.setdefault(key, dict(code=code, names=[], spellings=[]))
            group["names"].append(name)
            group["spellings"].append(spelling)
    # fold() orders names by rank and retains source order for ties. Keep that
    # ordering so the first model corresponds to the first explicit suggestion.
    return list(groups.values()), unknown


def audit_cases(site) -> list[dict]:
    """One case per question and licence, including weeks without a valid answer.

    A hit is an AI answer, never a pair of names. One answer can be evidence
    for several licences, so these per-licence totals must not be added together
    to get the site-wide answer count.
    """
    weeks = sorted(set(site["weeks"]))[-4:]
    cases = []
    for slug, question in sorted(site["questions"].items()):
        ok = {week: set() for week in weeks}
        versions = {week: set() for week in weeks}
        hits = defaultdict(dict)
        for answer in question["answers"]:
            week = answer["week"]
            if week not in ok:
                continue
            # The methodology belongs to the entire question/week payload,
            # even when one model failed. Never guess between different versions.
            if answer.get("version"):
                versions[week].add(answer["version"])
            if answer["status"] != "ok":
                continue
            ai = answer["model"]
            ok[week].add(ai)
            folded = fold(answer)
            for key in folded["shared"]:
                device = site["devices"][key]
                if not device.get("licence"):
                    continue
                models, unknown = group_models(device, folded["rows"][key])
                if len(models) > 1:
                    hits[key].setdefault((week, ai), dict(ai=ai, models=models, unknown=unknown))

        for key, records in sorted(hits.items()):
            device = site["devices"][key]
            rows = []
            for week in weeks:
                ais = sorted(ok[week])
                matches = [records[week, ai] for ai in ais if (week, ai) in records]
                version = next(iter(versions[week])) if len(versions[week]) == 1 else ""
                rows.append(dict(week=week, version=version, ok=ais, hits=matches))
            cases.append(dict(slug=slug, question=question["text"], device=key,
                              licence=device["licence"], kind=device.get("kind", ""), weeks=rows))

    def priority(case):
        seen = [row for row in case["weeks"] if row["hits"]]
        return seen[-1]["week"], sum(len(row["hits"]) for row in seen)

    return sorted(cases, key=priority, reverse=True)
