"""Retrospective three-week selection, then a one-week holdout check.

Use the fixed local device catalogue and the same complete panel throughout.
This is a replay on archived answers, not evidence of prospective registration.
"""
from collections import defaultdict

from continuity import _digest
from split_audit import _identity
from split_followup import _panel


def _owners(rows):
    owners = defaultdict(set)
    for row in rows:
        owners[row["id"]].add(_identity(row) if row["valid"] else None)
    return owners


def _freeze(weeks, history, owners):
    """Choose one pair per model using history alone, independently of ranks."""
    models = defaultdict(lambda: defaultdict(lambda: defaultdict(list)))
    for row in history:
        if row["valid"] and len(owners[row["id"]]) == 1:
            pair = row["slug"], row["ai"]
            models[_identity(row)][pair][row["week"]].append(row)

    for identity, pairs in sorted(models.items()):
        options = []
        for pair, observations in pairs.items():
            if len(observations) != len(weeks):
                continue
            common = set.intersection(*({r["id"] for r in group}
                                        for group in observations.values()))
            options.append((not common, pair, common))
        if not options:
            continue
        # A common ID wins, then ascending slug, AI and ID. Without a common
        # ID, select the lowest ID in each week. Never use the holdout rank.
        _, (slug, ai), common = min(options)
        rows = [min(pairs[slug, ai][w], key=lambda r: (r["id"] not in common, r["id"]))
                for w in weeks]
        model = {field: rows[-1][field] for field in ("name", "device", "licence", "code")}
        key = model["device"] + "-" + _digest(identity)[:12]
        yield dict(model, key=key, slug=slug, ai=ai, rows=rows)


def _check(case, target, owners):
    """Same means week three's selected ID within the preselected answer."""
    identity = _identity(case)
    prior = case["rows"][-1]["id"]
    fixed = case["slug"], case["ai"]
    matches, uncertain = [], []
    for row in target:
        key = _identity(row)
        eid = row["id"]
        known = owners.get(eid, set())
        # A reassigned ID must not create an apparent absence for its old
        # owner or an apparent reappearance under its new owner.
        if identity in known and (not row["valid"] or key != identity):
            return "hold", row
        if not row["valid"] and key[0] == identity[0]:
            uncertain.append(row)
        elif key == identity:
            if known and known != {identity}:
                return "hold", row
            matches.append(row)

    exact = [r for r in matches if (r["slug"], r["ai"]) == fixed]
    for row in exact:
        if row["id"] == prior:
            return "same", row
    if exact:
        return "alias", exact[0]
    if uncertain:
        return "hold", uncertain[0]
    if matches:
        # Show the smallest relaxation first: same question, then same AI,
        # then both changed. The underlying list is sorted for tie-breaking.
        return "other", min(matches, key=lambda r: (r["slug"] != fixed[0], r["ai"] != fixed[1]))
    return "missing", None


def experiment(site):
    """Return None for an incomplete panel. Do not count unavailable data as misses."""
    try:
        panel = _panel(site)
    except (KeyError, TypeError, AttributeError, ValueError):
        return None
    if not panel:
        return None
    weeks = list(panel)
    if any(not isinstance(row[k], str) or not row[k].strip()
           for week in panel.values() for row in week["rows"] for k in ("id", "slug", "ai")):
        return None
    history = [r for w in weeks[:-1] for r in panel[w]["rows"]]
    owners = _owners(history)
    cases = list(_freeze(weeks[:-1], history, owners))
    if not cases or len({c["key"] for c in cases}) != len(cases):
        return None
    target = sorted(panel[weeks[-1]]["rows"], key=lambda r: (r["slug"], r["ai"], r["id"]))
    # total is the original product count. names only covers entries linked
    # to the local catalogue: an unlinked answer need not be an empty one.
    empty = {(slug, answer["model"]) for slug, question in site["questions"].items()
             for answer in question["answers"] if answer["week"] == weeks[-1]
             and answer.get("total", len(answer["names"])) == 0}
    for case in cases:
        if (case["slug"], case["ai"]) in empty:
            # No observation under the fixed conditions, even if another AI
            # mentions this model. Keep the selection and defer the verdict.
            case["result"], case["found"] = "hold", None
        else:
            case["result"], case["found"] = _check(case, target, owners)
    return dict(weeks=weeks, cases=cases)
