"""Retrospective checks using the current licence catalogue and observed answers only."""

from split_audit import _catalog, _identity, split_audit


def _record(row):
    return dict(name=row["name"], id=row["id"], week=row["week"], model=row["ai"],
                slug=row["slug"], question=row["question"], rank=row["rank"],
                device=row["device"], code=row["code"], licence=row["licence"])


def _earlier(site, weeks, baseline):
    """Recover exact IDs even when the longer audit no longer lists them as new."""
    resolve = _catalog(site["devices"])
    observed = set()
    by_id = {}
    for slug, question in sorted(site["questions"].items()):
        for answer in question["answers"]:
            week = answer["week"]
            if week not in weeks or answer["status"] != "ok":
                continue
            if answer.get("total", len(answer["names"])) < len(answer["names"]):
                return None
            for name in answer["names"]:
                observed.add(week)
                if week >= baseline:
                    continue
                eid = name["id"]
                if eid not in by_id or by_id[eid]["week"] < week:
                    attrs, _ = resolve(name)
                    by_id[eid] = dict(name=name["name"], id=eid, week=week, model=answer["model"],
                                      slug=slug, question=question["text"], rank=name.get("rank"),
                                      device=attrs["device"], code=attrs["code"], licence=attrs["licence"])
    return by_id if observed == set(weeks) else None


def _compare(site, target):
    full = split_audit(site, target=target)
    if not full["complete"] or len(full["weeks"]) < 2:
        return None
    restored, baseline = full["weeks"][:-1], full["weeks"][-1]
    short = split_audit(site, start=baseline, target=target)
    if not short["complete"]:
        return None
    earlier = _earlier(site, [*full["weeks"], target], baseline)
    if earlier is None:
        return None
    before = [x for x in short["items"] if x["status"] == "candidate"]
    after = {x["id"]: x for x in full["items"]}
    remaining = [x["name"] for x in after.values() if x["status"] == "candidate"]
    removed = []
    for item in before:
        current = after.get(item["id"])
        if current and current["status"] == "candidate":
            continue
        past = earlier.get(item["id"])
        reason = "id" if past else "other"
        # A shared licence alone or an ambiguous match cannot prove a model match.
        if not past and current and current["status"] == "seen":
            witness = next(r for r in current["prior"] if r["week"] in restored
                           and _identity(r) == _identity(item))
            past = _record(witness)
            reason = "model"
        removed.append(dict(reason=reason, now=_record(item["rows"][0]), past=past))
    removed.sort(key=lambda x: ("model", "id", "other").index(x["reason"]))
    return dict(target=target, baseline=baseline, restored=restored, before=len(before),
                after=len(remaining), removed=removed, remaining=remaining)


def replay(site):
    """Re-run the last two eligible targets, never using observations after a target."""
    weeks = sorted(site.get("weeks", []))
    if len(weeks) != len(set(weeks)) or not site.get("questions") or not site.get("devices"):
        return []
    result = []
    for target in reversed(weeks[2:]):
        check = _compare(site, target)
        if check is not None:
            result.append(check)
            if len(result) == 2:
                break
    return result
