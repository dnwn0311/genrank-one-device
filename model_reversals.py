"""Find pairs whose *mention counts* change order solely through licence grouping.

Both counts use the same successful answers to one question in one week. The
counterfactual retains just the earliest explicit model per licence per answer.
This is not a change in GenRank's published ranking, or a week-to-week trend.
"""

from collections import Counter, defaultdict
from itertools import combinations

from collect import _norm
from model_audit import group_models


def _evidence(device, entries):
    """Return the first registration for each confirmed model in response order."""
    first = {}
    for entry in sorted(entries, key=lambda e: (e.get("rank") is None, e.get("rank"))):
        first.setdefault(entry["plate"], entry)
    groups, _ = group_models(device, {plate: e["name"] for plate, e in first.items()})
    models = []
    for group in groups:
        plate = group["names"][0]
        entry = first[plate]
        models.append(dict(code=group["code"], name=plate, spelling=entry["name"],
                           rank=entry.get("rank"), id=entry.get("id")))
    return models


def _pairs(rows):
    """Only a strict lead changing hands qualifies. Never break a tie by row order."""
    before, after, labels = Counter(), Counter(), {}
    for row in rows:
        models = row["models"]
        if not models:
            continue
        # No unique first model can be proven for this licence. Dropping the
        # ambiguous answer would change the cohort, so omit this whole case.
        if len(models) > 1 and (any(m["rank"] is None for m in models)
                                or models[0]["rank"] == models[1]["rank"]):
            return
        for model in models:
            key = _norm(model["code"])
            labels.setdefault(key, (model["code"], model["name"]))
            before[key] += 1
        after[_norm(models[0]["code"])] += 1

    def result(key):
        code, name = labels[key]
        return dict(code=code, name=name, before=before[key], after=after[key])

    for a, b in combinations(sorted(before), 2):
        if before[a] < before[b]:
            a, b = b, a
        if before[a] > before[b] and after[a] < after[b]:
            yield result(a), result(b)


def reversals(site):
    """Return every strict pair reversal, most recent first, with full denominators.

    The winner is the original leader. Its "before" count includes all confirmed
    mentions, and "after" measures the first-model-only assumption. Rows include
    successful answers with zero or one matched model. Repeated spellings count
    once per answer, and models from other licences never compete for first.
    """
    found = []
    for week in sorted(set(site["weeks"]), reverse=True):
        for slug, question in sorted(site["questions"].items()):
            answers = {}
            for answer in question["answers"]:
                if answer["week"] == week and answer["status"] == "ok":
                    answers.setdefault(answer["model"], answer)
            versions = {a["version"] for a in answers.values() if a.get("version")}
            version = next(iter(versions)) if len(versions) == 1 else ""
            entries = defaultdict(lambda: defaultdict(list))
            for ai, answer in answers.items():
                for entry in answer["names"]:
                    entries[entry["device"]][ai].append(entry)
            for key, by_ai in sorted(entries.items()):
                device = site["devices"][key]
                if not device.get("licence"):
                    continue
                rows = [dict(ai=ai, models=_evidence(device, by_ai.get(ai, ())))
                        for ai in sorted(answers)]
                for winner, other in _pairs(rows):
                    found.append(dict(slug=slug, question=question["text"], device=key,
                                      licence=device["licence"], week=week, version=version,
                                      total=len(rows), winner=winner, other=other, rows=rows))
    return found
