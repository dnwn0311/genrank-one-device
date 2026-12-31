"""Distinct next-week AI services supporting an already selected candidate.

Freeze both the cohort and the identity decisions before checking how many
services support a match. Two services preserve the observation after removing
any one service. This does not assume independent sources or clinical validity.
"""
from collections import defaultdict

from split_audit import _identity
from split_followup import _case, _panel


def evidence(site, case):
    """Return the complete AI panel and one valid next-week row per supporting AI."""
    empty = dict(ais=[], by_id={})
    if not isinstance(case, dict) or not site:
        return empty
    panel = _panel(site)
    if not panel:
        return empty
    weeks = list(panel)
    week, following, length = case.get("week"), case.get("next"), case.get("length")
    if (week, following, length) not in (
            (weeks[1], weeks[2], 1), (weeks[2], weeks[3], 1),
            (weeks[2], weeks[3], 2), (weeks[2], weeks[3], 0)):
        return empty
    # Check the frozen cohort against this snapshot. Reuse the original match
    # rules so a conflicting ID cannot be rescued by a different spelling.
    try:
        ids = {item["before"]["id"] for item in case["items"]}
    except (KeyError, TypeError):
        return empty
    expected = _case(panel, week, following, length, ids)
    if any(case.get(field) != value for field, value in expected.items()):
        return empty

    # The panel was checked across all questions. Its linked rows alone omit
    # services with an empty response or no registrations in the catalogue.
    ais = sorted({a["model"] for q in site["questions"].values()
                  for a in q["answers"] if a["week"] == following})
    matches = defaultdict(list)
    for row in panel[following]["rows"]:
        if row["valid"]:
            matches[_identity(row)].append(row)

    by_id = {}
    for item in expected["items"]:
        if item["status"] not in ("id", "model"):
            continue
        before = item["before"]
        eid = before["id"]
        # Prefer an exact ID *within* each service, then a stable question,
        # rank and ID. Repeated answers and aliases do not increase support.
        candidates = sorted(matches[_identity(before)], key=lambda r: (
            r["ai"], r["id"] != eid, r["slug"], r["rank"] is None, r["rank"], r["id"]))
        witnesses = {}
        for row in candidates:
            witnesses.setdefault(row["ai"], row)
        if witnesses:
            by_id[eid] = list(witnesses.values())
    return dict(ais=ais, by_id=by_id)
