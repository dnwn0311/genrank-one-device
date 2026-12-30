"""Read the four saved Korean blood-pressure weeks again. Never save an API response."""
from datetime import datetime, timezone
from hashlib import sha256
import os
import re
import sys

import collect

SLUG = "blood-pressure-monitors-seniors-ko"
WEEKS = ("2026-12-06", "2026-12-13", "2026-12-20", "2026-12-27")


def indexed(rows):
    """An AI may reorder its entities. Preserve all stored fields, including rank."""
    output = {}
    for row in rows:
        names = {item["id"]: item for item in row["names"]}
        if len(names) != len(row["names"]) or row["model"] in output:
            raise ValueError
        output[row["model"]] = {**row, "names": names}
    return output


def compare(head, rows, question, week):
    saved = indexed([r for r in question["answers"] if r["week"] == week])
    live = indexed(rows)
    differences = set()
    if head != {k: question[k] for k in ("text", "category")}:
        differences.add("question")
    if saved.keys() != live.keys():
        differences.add("model")
    matches = 0
    for model in saved.keys() & live.keys():
        before, after = saved[model], live[model]
        matches += before == after
        for field in ("week", "status", "version", "total"):
            if before[field] != after[field]:
                differences.add(field)
        a, b = before["names"], after["names"]
        if a.keys() != b.keys():
            differences.add("linked_id")
        for eid in a.keys() & b.keys():
            for field in ("name", "slug", "rank", "device", "plate"):
                if a[eid][field] != b[eid][field]:
                    differences.add(field)
    if not saved or saved != live:
        differences.add("rows")
    return matches, len(saved), sorted(differences)


def main():
    key = os.environ.pop("GENRANK_API_KEY", "").strip()
    if not re.fullmatch(r"grk_[!-~]+", key):
        print("STOP: missing or malformed API credential")
        return 1
    stage = "snapshot"
    try:
        saved = collect._stored()
        _, _, plates, digest = collect._licences()
        lf = collect.LICENCES.read_bytes().replace(b"\r\n", b"\n")
        if saved["licences"] not in {digest, sha256(lf).hexdigest()}:
            raise ValueError
        question = saved["questions"][SLUG]
        if tuple(saved["weeks"]) != WEEKS or question.get("missing"):
            raise ValueError
        print(datetime.now(timezone.utc).isoformat(timespec="seconds"), "GenRank.com", SLUG)
        stage = "GET /api/v2/runs"
        runs = collect._fetch(key, "runs", scope="national", weeks=26)["runs"]
        completed = collect._completed([r for r in runs if r["week_start"] in WEEKS])
        if tuple(completed) != WEEKS:
            print("HTTP 200", stage, "STOP: requested weeks are not all completed")
            return 1
        print("HTTP 200", stage, "completed=4 language=ko scope=national")
        matched = expected = normal = linked = registrations = 0
        passed = True
        for week in WEEKS:
            stage = f"GET /api/v2/questions/{SLUG}/results?language=ko&week={week}"
            head, rows, _ = collect._week(key, SLUG, week, plates, {})
            count, n, changes = compare(head, rows, question, week)
            ok = sum(r["status"] == "ok" for r in rows)
            connected = sum(len(r["names"]) for r in rows)
            total = sum(r["total"] for r in rows)
            print("HTTP 200", stage, f"matched={count}/{n} ok={ok} linked={connected}/{total}",
                  "changed=" + (",".join(changes) or "none"))
            matched += count
            expected += n
            normal += ok
            linked += connected
            registrations += total
            if changes or not connected or not ok:
                passed = False
        print("PASS" if passed else "FAIL", f"matched={matched}/{expected} ok={normal}",
              f"linked={linked}/{registrations} weeks=4")
        return 0 if passed else 1
    except Exception as error:
        status = getattr(error, "status", None)
        reason = f"HTTP {status}" if type(status) is int and 100 <= status <= 599 else "validation or connection error"
        print("STOP", stage, reason)
        return 1


if __name__ == "__main__":
    sys.exit(main())
