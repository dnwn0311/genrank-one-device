"""Find four-week model records that no single GenRank product ID spans.

The observation unit is a licence/model pair, across all measured questions
and services. A candidate is a review suggestion, never a persisted merge.
"""
from collections import defaultdict
from hashlib import sha256
import json

from split_audit import _identity
from split_followup import _panel


def _digest(value):
    raw = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return sha256(raw.encode()).hexdigest()


def continuity(site):
    """Return the most recent complete panel, or None when it cannot be measured."""
    if not isinstance(site, dict):
        return None
    try:
        panel = _panel(site)
    except (KeyError, TypeError, AttributeError):
        # A partial or malformed response must not look like an absent model.
        return None
    if not panel:
        return None
    weeks = list(panel)
    versions = [v["versions"] for v in panel.values()]
    rows = [row for week in panel.values() for row in week["rows"]]
    # _panel detects conflicts inside each week. Also discard IDs assigned to
    # two identities in different weeks, including unresolved assignments.
    identities = defaultdict(set)
    for row in rows:
        if any(not isinstance(row[field], str) or not row[field].strip()
               for field in ("id", "ai", "slug")):
            return None
        identities[row["id"]].add(_identity(row) if row["valid"] else None)

    grouped = defaultdict(lambda: defaultdict(list))
    observed = set()
    valid = 0
    for row in rows:
        if row["valid"] and len(identities[row["id"]]) == 1:
            grouped[_identity(row)][row["week"]].append(row)
            observed.add(row["week"])
            valid += 1
    if len(observed) != len(weeks):
        return None

    stable, items, watch = 0, [], {}
    for identity, observations in sorted(grouped.items()):
        dates = sorted(observations)
        evidence = [sorted(observations[w], key=lambda r: (r["slug"], r["ai"], r["id"]))
                    for w in dates]
        by_week = [{r["id"] for r in group} for group in evidence]
        spans = dates == weeks and bool(set.intersection(*by_week))
        example = min((r for group in evidence for r in group),
                      key=lambda r: (len(r["name"]), r["name"]))
        key = example["device"] + "-" + _digest(identity)[:12]
        if key in watch:
            return None
        model = {k: example[k] for k in ("device", "licence", "code", "name")}
        watch[key] = dict(model, weeks=dates, ids=sorted(set.union(*by_week)), stable=spans)
        if spans:
            stable += 1
        elif dates == weeks:
            # The address survives a correction; a saved decision must not.
            stamp = _digest([key, weeks, versions, evidence])[:20]
            items.append(dict(model, key=key, stamp=stamp, rows=evidence))

    items.sort(key=lambda m: (m["code"] != "CGM-ST-003", len(m["name"]), m["name"], m["key"]))
    return dict(weeks=weeks, valid=valid, linked=len(rows),
                total=sum(v["total"] for v in panel.values()), stable=stable,
                continuous=stable + len(items), items=items, watch=watch)
