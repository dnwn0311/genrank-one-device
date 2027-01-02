"""Check pooled four-week model histories under a fixed question and AI.

The unit is a licence/model, not the number of answers, ranks or AI services.
Representative rows explain the result. All valid IDs determine it.
"""
from collections import defaultdict

from split_audit import _identity
from split_followup import _panel


def _common(groups, field):
    """Intersection across observed weeks; never count a missing week as present."""
    return set.intersection(*({r[field] for r in group if r[field]} for group in groups))


def _pick(group, preferred, rank=None):
    return min(group, key=lambda r: (r["id"] not in preferred, r["rank"] != rank,
                                     r["slug"], r["ai"], r["id"]))


def _audit(weeks, observations):
    # Do not intersect the AI and question independently. Both must be in the
    # same answer, and a continuous ID must occur within that same pair.
    pairs = defaultdict(lambda: defaultdict(list))
    for week, group in observations.items():
        for row in group:
            pairs[row["slug"], row["ai"]][week].append(row)
    pooled_ids = _common(observations.values(), "id")
    complete = sum(len(group) == len(weeks) for group in pairs.values())

    def order(pair):
        values = pairs[pair].values()
        ids = _common(values, "id")
        return (-len(values), not bool(ids & pooled_ids), not bool(ids),
                not bool(_common(values, "rank")), pair)

    chosen = pairs[min(pairs, key=order)]
    same_ids = _common(chosen.values(), "id")
    if not complete:
        mode = "mixed"
    elif pooled_ids and not same_ids:
        mode = "review"
    else:
        mode = "fixed"
    # Prefer one continuous ID to a constant rank across different IDs.
    # If an ID is not continuous, keep the constant-rank example if available.
    common_rank = min(_common(chosen.values(), "rank"), default=None)
    preferred = same_ids & pooled_ids or same_ids or pooled_ids
    if preferred:
        preferred = {min(preferred)}
    rows = [_pick(chosen[w], preferred, common_rank) if w in chosen else None for w in weeks]
    example = [r or _pick(observations[w], pooled_ids) for w, r in zip(weeks, rows)]
    return dict(mode=mode, rows=rows, example=example, pairs=complete)


def scope_audit(site, panel):
    """Return evidence by continuity(site)['watch'] key for complete models.

    rows covers four ordered weeks of a single question/AI pair, with None
    for a missing observation. example fills those gaps from pooled answers.
    pairs counts distinct question/AI pairs observing the model in all weeks.
    A fixed pair may still require the user's original alias decision. review
    means a continuous pooled ID does not hold within any complete pair.
    """
    if not panel or not site:
        return {}
    data = _panel(site)
    if not data or list(data) != panel["weeks"]:
        return {}
    weeks = panel["weeks"]
    models = {_identity(m): (key, set(m["ids"])) for key, m in panel["watch"].items()
              if m["weeks"] == weeks}
    # Preserve continuity's conflict exclusion across the entire panel, even
    # when the row causing the conflict belongs to a different AI or question.
    rows = [r for week in data.values() for r in week["rows"]]
    identities = defaultdict(set)
    for row in rows:
        identities[row["id"]].add(_identity(row) if row["valid"] else None)
    grouped = defaultdict(lambda: defaultdict(list))
    for row in rows:
        if not row["valid"] or len(identities[row["id"]]) != 1:
            continue
        identity = _identity(row)
        if identity in models:
            key, allowed = models[identity]
            if row["id"] in allowed:
                grouped[key][row["week"]].append(row)
    return {k: _audit(weeks, g) for k, g in sorted(grouped.items()) if len(g) == len(weeks)}
