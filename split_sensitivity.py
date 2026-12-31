"""Re-run the same eligibility rule under shorter histories and AI omissions.

These are deterministic sensitivity checks on the stored, linked observations.
The intersection refers to registration IDs and is not a confidence interval.
"""
from split_audit import split_audit

# Shared reference case for the week-by-week API trace and command-line verifier.
QUESTION = "blood-pressure-monitors-seniors-ko"
OMITTED = "serpapi/naver-ai-mode"


def _summary(audit):
    return [dict(id=x["id"], name=x["name"], source=x["rows"][0])
            for x in audit["items"] if x["status"] == "candidate"]


def _previous(site, weeks):
    # Recover the earlier observations a shorter history / smaller AI panel hides.
    # Only label an exact ID witness. A model-level change needs separate verification.
    seen = {}
    for slug, q in sorted(site["questions"].items()):
        for row in q["answers"]:
            if row["week"] not in weeks or row["status"] != "ok":
                continue
            for name in row["names"]:
                seen.setdefault(name["id"], []).append(dict(
                    id=name["id"], name=name["name"], week=row["week"], slug=slug,
                    question=q["text"], ai=row["model"], rank=name.get("rank")))
    return {key: sorted(records, key=lambda x: x["week"]) for key, records in seen.items()}


def _without(site, ai):
    # Removing an AI only from the evaluation week would leave its prior
    # sightings in the history. Rebuild both sides of the split together.
    questions = {slug: dict(q, answers=[row for row in q["answers"] if row["model"] != ai])
                 for slug, q in site["questions"].items()}
    return dict(site, questions=questions)


def split_sensitivity(site):
    """Return complete comparisons or just the available weekly denominators.

    Each omission uses the original three-week history. Each shorter history
    keeps the original AI panel. Never combine two changes in the same run.
    """
    weeks = sorted(set(site["weeks"]))[-4:]
    rows = {week: [] for week in weeks}
    panels = set()
    questions = site.get("questions", {})
    for q in questions.values():
        by_week = {week: set() for week in weeks}
        for row in q["answers"]:
            if row["week"] in rows:
                rows[row["week"]].append(row)
                by_week[row["week"]].add(row["model"])
        panels.update(map(frozenset, by_week.values()))
    coverage = []
    for week, records in rows.items():
        ok = [r for r in records if r["status"] == "ok"]
        coverage.append(dict(week=week, versions=sorted({r["version"] for r in records if r.get("version")}),
                             linked=sum(len(r["names"]) for r in ok),
                             total=sum(r.get("total", len(r["names"])) for r in ok)))
    unavailable = dict(complete=False, weeks=coverage, windows=[], panels=[], stable=[])
    if len(weeks) != 4 or len(panels) != 1:
        return unavailable
    models, = panels
    if len(models) < 2 or any(q.get("renamed") or "licences" in q for q in questions.values()):
        return unavailable
    if any(c["linked"] == 0 or c["total"] < c["linked"] for c in coverage):
        return unavailable
    original = split_audit(site)
    if not original["complete"]:
        return unavailable
    windows = []
    for length in range(1, 4):
        audit = original if length == 3 else split_audit(site, start=weeks[-length - 1])
        if not audit["complete"]:
            return unavailable
        items = _summary(audit)
        windows.append(dict(length=length, fresh=len(audit["items"]), candidates=len(items), items=items))
    observed = _summary(original)
    common = {x["id"] for x in observed}
    omissions = []
    for ai in sorted(models):
        audit = split_audit(_without(site, ai))
        if not audit["complete"]:
            return unavailable
        items = _summary(audit)
        common.intersection_update(x["id"] for x in items)
        omissions.append(dict(ai=ai, candidates=len(items), items=items))
    previous = _previous(site, weeks[:-1])
    for variant in windows + omissions:
        for x in variant["items"]:
            if x["id"] in previous:
                x["history"] = previous[x["id"]]
                x["previous"] = x["history"][-1]
    return dict(complete=True, weeks=coverage, windows=windows, panels=omissions,
                stable=[dict(id=x["id"], name=x["name"]) for x in observed if x["id"] in common])
