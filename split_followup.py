"""Follow a fixed group of candidate IDs into the next week's linked answers.

Two consecutive lists of new candidates cannot share an ID by construction.
Do not apply that filter to the follow-up week. A missing observation means
only that no matching model could be found in the linked part of this panel.
"""
from collections import defaultdict
from datetime import date

from split_audit import _catalog, _identity, split_audit


def _panel(site):
    """Use the most recent four complete weeks with the same AI panel."""
    weeks = sorted(site.get("weeks", []))[-4:]
    questions = site.get("questions", {})
    if len(weeks) != 4 or not questions or not site.get("devices"):
        return None
    try:
        dates = list(map(date.fromisoformat, weeks))
    except (ValueError, TypeError):
        return None
    if any((b - a).days != 7 for a, b in zip(dates, dates[1:])):
        return None
    resolve = _catalog(site["devices"])
    panel = {w: dict(rows=[], versions=set(), total=0) for w in weeks}
    groups = set()
    for slug, question in sorted(questions.items()):
        if (question.get("renamed") or "licences" in question
                or any(w in question.get("missing", ()) for w in weeks)):
            return None
        models = {w: set() for w in weeks}
        for answer in question.get("answers", []):
            week = answer["week"]
            if week not in panel:
                continue
            ai = answer["model"]
            if not ai or ai in models[week] or answer["status"] not in ("ok", "empty"):
                return None
            models[week].add(ai)
            current = panel[week]
            if answer.get("version"):
                current["versions"].add(str(answer["version"]))
            names = answer["names"]
            total = answer.get("total", len(names))
            if type(total) is not int or total < len(names) or (answer["status"] == "empty" and total):
                return None
            current["total"] += total
            seen = set()
            for item in names:
                eid = item.get("id")
                if not eid or eid in seen:
                    return None
                seen.add(eid)
                info, valid = resolve(item)
                current["rows"].append(dict(id=eid, name=item["name"], licence=info["licence"],
                                            code=info["code"], device=info["device"], ai=ai,
                                            rank=item.get("rank"), slug=slug, week=week, valid=valid))
        groups.update(map(frozenset, models.values()))
    if len(groups) != 1 or len(next(iter(groups))) < 2:
        return None
    for current in panel.values():
        if not current["rows"]:
            return None
        # A conflicting ID in another answer cannot be rescued by choosing
        # only one of its spellings. Check each week independently.
        identities = defaultdict(set)
        for row in current["rows"]:
            identities[row["id"]].add(_identity(row) if row["valid"] else None)
        for row in current["rows"]:
            if len(identities[row["id"]]) != 1:
                row["valid"] = False
        current["versions"] = ", ".join(sorted(current["versions"])) or "미확인"
    return panel


def _match(before, rows):
    """An exact but conflicting ID takes precedence over an apparent alias."""
    key = _identity(before)
    same = [row for row in rows if row["id"] == before["id"]]
    if same:
        conflict = next((r for r in same if not r["valid"] or _identity(r) != key), None)
        if conflict:
            return "hold", conflict
        return "id", same[0]
    uncertain = None
    for row in rows:
        other = _identity(row)
        if other[0] != key[0]:
            continue
        if not row["valid"]:
            uncertain = row
        elif other == key:
            return "model", row
    if uncertain:
        return "hold", uncertain
    return "missing", None


def _case(panel, week, following, length, ids=None):
    previous, current = panel[week], panel[following]
    rows = current["rows"]
    items = []
    seen = set()
    for before in previous["rows"]:
        eid = before["id"]
        if not before["valid"] or eid in seen or (ids is not None and eid not in ids):
            continue
        seen.add(eid)
        status, after = _match(before, rows)
        items.append(dict(before=before, after=after, status=status))
    order = ("model", "id", "hold", "missing")
    items.sort(key=lambda x: (order.index(x["status"]), x["before"]["name"], x["before"]["id"]))
    return dict(week=week, next=following, length=length, items=items,
                versions=[previous["versions"], current["versions"]], linked=len(rows), total=current["total"])


def followups(site):
    """Use only the weeks preceding each follow-up to select its candidates."""
    panel = _panel(site)
    if not panel:
        return []
    weeks = list(panel)
    cases = []
    for i, length in ((2, 1), (2, 2), (1, 1)):
        audit = split_audit(site, start=weeks[i-length], target=weeks[i])
        if not audit["complete"]:
            return []
        ids = {item["id"] for item in audit["items"] if item["status"] == "candidate"}
        cases.append(_case(panel, weeks[i], weeks[i+1], length, ids))
    return cases


def saved_pool(site):
    """One comparison per valid previous ID; the browser selects its saved subset."""
    panel = _panel(site)
    if not panel:
        return None
    week, following = list(panel)[-2:]
    return _case(panel, week, following, 0)
