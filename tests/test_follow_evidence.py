"""Check cross-service evidence separately from the archived API comparison."""
from copy import deepcopy
from pathlib import Path
import unittest

import plates
from follow_evidence import evidence
from split_followup import followups, saved_pool


def answer(site, slug, ai, week, *entries):
    rows = site["questions"][slug]["answers"]
    row = next(r for r in rows if r["model"] == ai and r["week"] == site["weeks"][week])
    names = [dict(id=eid, name=label, device="meter", plate=label, rank=i)
             for i, (eid, label) in enumerate(entries, 1)]
    row.update(names=names, total=len(names), status="ok" if names else "empty")


def sample():
    weeks = ["2026-12-06", "2026-12-13", "2026-12-20", "2026-12-27"]
    device = dict(licence="제인 26-1호", plates=[
        dict(name=label, model="M-" + label) for label in "ABCD"])
    questions = {}
    for slug in ("two", "one"):
        rows = [dict(week=w, model=ai, version="1", status="empty", total=0, names=[])
                for w in weeks for ai in ("Beta", "Empty", "Alpha")]
        questions[slug] = dict(text=slug, answers=rows)
    site = dict(weeks=weeks, questions=questions, devices=dict(meter=device))
    answer(site, "one", "Alpha", 0, ("old", "C"))
    answer(site, "one", "Alpha", 1, ("old", "C"))
    answer(site, "one", "Alpha", 2, ("a", "A"), ("b", "B"), ("d", "D"))
    answer(site, "one", "Beta", 3, ("alias", "A"), ("alias2", "A"), ("b2", "B"))
    answer(site, "two", "Beta", 3, ("a", "A"), ("b3", "B"))
    answer(site, "two", "Alpha", 3, ("other", "A"))
    return site


class EvidenceTests(unittest.TestCase):
    def test_distinct_services_with_empty_member_exact_id_and_aliases(self):
        site = sample()
        original = deepcopy(site)
        cases = followups(site)
        for case in (cases[0], cases[1], saved_pool(site)):
            result = evidence(site, case)
            self.assertEqual(result["ais"], ["Alpha", "Beta", "Empty"])
            support = result["by_id"]
            self.assertEqual(set(support), {"a", "b"})
            self.assertEqual([(r["ai"], r["id"]) for r in support["a"]],
                             [("Alpha", "other"), ("Beta", "a")])
            self.assertEqual([(r["ai"], r["id"]) for r in support["b"]], [("Beta", "b2")])
            self.assertTrue(all(r["week"] == case["next"] for rows in support.values() for r in rows))
        self.assertEqual(site, original)

    def test_conflicting_exact_id_and_conflicting_alias_do_not_count(self):
        site = sample()
        # Exact 'a' is ambiguous, so even its apparently valid aliases cannot rescue it.
        # 'b2' is ambiguous, but 'b3' is still valid in Beta.
        answer(site, "one", "Alpha", 3, ("a", "C"), ("b2", "C"))
        case = followups(site)[0]
        self.assertEqual(next(i["status"] for i in case["items"] if i["before"]["id"] == "a"), "hold")
        support = evidence(site, case)["by_id"]
        self.assertEqual(set(support), {"b"})
        self.assertEqual([r["id"] for r in support["b"]], ["b3"])

    def test_incomplete_panel_stale_observation_and_wrong_week_are_unavailable(self):
        site = sample()
        case = followups(site)[0]
        empty = dict(ais=[], by_id={})
        self.assertEqual(evidence(site, None), empty)
        self.assertEqual(evidence(site, dict(case, next=case["week"])), empty)
        self.assertEqual(evidence(site, dict(case, items=case["items"] * 2)), empty)
        stale = deepcopy(case)
        stale["items"][0]["after"]["id"] = "unrelated"
        self.assertEqual(evidence(site, stale), empty)
        site["questions"]["one"]["answers"].pop()
        self.assertEqual(evidence(site, case), empty)

    def test_current_snapshots_preserve_labels_and_service_count(self):
        site = plates.load(Path(__file__).resolve().parents[1] / "data")
        for case in followups(site):
            result = evidence(site, case)
            linked = {i["before"]["id"]: i["before"] for i in case["items"]
                      if i["status"] in ("model", "id")}
            self.assertEqual(set(result["by_id"]), set(linked))
            for eid, support in result["by_id"].items():
                self.assertTrue(support)
                self.assertEqual([r["ai"] for r in support], sorted({r["ai"] for r in support}))
                for row in support:
                    self.assertIn(row["ai"], result["ais"])
                    self.assertTrue(row["valid"])
                    self.assertEqual(row["week"], case["next"])
                    self.assertEqual((row["licence"], row["code"]),
                                     (linked[eid]["licence"], linked[eid]["code"]))
