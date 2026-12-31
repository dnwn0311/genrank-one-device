"""Follow a known candidate once, even when several aliases return."""
from copy import deepcopy
import json
from pathlib import Path
import unittest

import plates
from split_followup import followups, saved_pool


WEEKS = ["2026-12-06", "2026-12-13", "2026-12-20", "2026-12-27", "2027-01-03"]


def sample(*observed):
    # A and B share a licence; the family entry does not resolve to one model.
    device = dict(licence="제인 26-1호", kind="측정기", plates=[
        dict(name="A", model="M-A", match=["A", "alias A"]),
        dict(name="B", model="M-B"), dict(name="family", model="M-A·M-B")])
    other = dict(licence="제인 26-2호", kind="기기", plates=[dict(name="C", model="M-C")])
    weeks, questions = WEEKS[:len(observed)], {}
    for slug in ("one", "two"):
        answers = []
        for i, names in enumerate(observed):
            for ai in ("Alpha", "Beta"):
                selected = []
                for eid, name in names:
                    # Follow-up is in a different question and AI.
                    if (slug, ai) != (("two", "Beta") if i == 3 else ("one", "Alpha")):
                        continue
                    selected.append(dict(id=eid, name=name, plate=name.removeprefix("alias "),
                                         device="other" if name == "C" else "meter", rank=len(selected)+1))
                answers.append(dict(week=weeks[i], model=ai, names=selected,
                                    status="ok" if selected else "empty", version=f"7.{i}",
                                    total=len(selected)+int(bool(selected))))
        questions[slug] = dict(text=slug, answers=answers)
    return dict(weeks=weeks, devices={"meter": device, "other": other}, questions=questions)


def study(*last):
    return sample([("a", "A")], [("c", "C")], [("a", "A"), ("b", "B")], last)


class FollowupTests(unittest.TestCase):
    def test_rolling_windows_and_distinct_follow_up_source(self):
        site = study(("new", "alias A"), ("b", "B"))
        original = deepcopy(site)
        cases = followups(site)
        self.assertEqual(site, original)
        self.assertEqual(json.loads(json.dumps(cases)), cases)
        self.assertEqual([(c["week"], c["next"], c["length"]) for c in cases],
                         [(WEEKS[2], WEEKS[3], 1), (WEEKS[2], WEEKS[3], 2), (WEEKS[1], WEEKS[2], 1)])
        short, longer, earlier = cases
        self.assertEqual((short["versions"], short["linked"], short["total"]), (["7.2", "7.3"], 2, 3))
        alias, exact = short["items"]
        self.assertEqual((alias["status"], exact["status"]), ("model", "id"))
        self.assertEqual((alias["before"]["slug"], alias["after"]["slug"]), ("one", "two"))
        self.assertEqual((alias["before"]["ai"], alias["after"]["ai"]), ("Alpha", "Beta"))
        self.assertEqual(alias["after"]["name"], "alias A")
        self.assertEqual(longer["items"], [exact])
        self.assertEqual(earlier["items"][0]["status"], "missing")
        self.assertIsNone(earlier["items"][0]["after"])
        self.assertEqual(earlier, followups(study(("c", "C")))[2])

    def test_aliases_count_once_with_exact_id_first(self):
        aliases = (("new", "alias A"), ("other", "A"))
        case = followups(study(*aliases))[0]
        self.assertEqual([x["status"] for x in case["items"]], ["model", "missing"])
        both = followups(study(*aliases, ("a", "A")))[0]
        self.assertEqual([x["status"] for x in both["items"]], ["id", "missing"])
        self.assertEqual(both["items"][0]["after"]["id"], "a")

    def test_conflicts_and_ambiguous_models_are_not_positive_or_negative_matches(self):
        for last in [(("a", "B"), ("new", "A")), (("f", "family"),)]:
            with self.subTest(last=last):
                item = next(x for x in followups(study(*last))[0]["items"] if x["before"]["id"] == "a")
                self.assertEqual(item["status"], "hold")
                self.assertEqual(item["after"]["id"], last[0][0])
        # Two answers disagree about the identity of the same registration.
        site = study(("a", "A"))
        row = site["questions"]["one"]["answers"][-1]
        row.update(names=[dict(id="a", device="meter", plate="B", name="B", rank=2)], status="ok", total=1)
        self.assertEqual(followups(site)[0]["items"][0]["status"], "hold")

    def test_pool_contains_all_previous_valid_ids_once_not_only_new_candidates(self):
        site = sample([("a", "A")], [("c", "C")],
                      [("a", "A"), ("c", "C"), ("f", "family")], [("a", "A")])
        question = site["questions"]["one"]
        question["answers"][5].update(question["answers"][4], model="Beta")
        pool = saved_pool(site)
        self.assertEqual((pool["week"], pool["next"], pool["length"]), (WEEKS[2], WEEKS[3], 0))
        self.assertEqual([(i["before"]["id"], i["status"]) for i in pool["items"]],
                         [("a", "id"), ("c", "missing")])
        self.assertTrue(all(i["before"]["valid"] for i in pool["items"]))

    def test_incomplete_or_invalid_panel_blocks_both_routes(self):
        for problem in ("missing", "gap", "failed", "bad count", "deleted", "duplicate", "renamed",
                        "bad id", "zero linked", "only one AI"):
            with self.subTest(problem=problem):
                site = study(("b", "B"))
                q = site["questions"]["one"]
                rows = q["answers"]
                if problem == "missing":
                    q["missing"] = [WEEKS[1]]
                elif problem == "gap":
                    site["weeks"][1] = "2026-12-12"
                elif problem == "failed":
                    rows[-1]["status"] = "failed"
                elif problem == "bad count":
                    rows[0]["total"] = 0
                elif problem == "deleted":
                    rows.pop(0)
                elif problem == "duplicate":
                    rows.append(rows[-1])
                elif problem == "renamed":
                    q["renamed"] = ["B"]
                elif problem == "bad id":
                    rows[0]["names"][0]["id"] = ""
                elif problem == "zero linked":
                    rows[0]["names"] = []
                else:
                    for q in site["questions"].values():
                        q["answers"] = q["answers"][::2]
                self.assertEqual(followups(site), [])
                self.assertIsNone(saved_pool(site))

    def test_shift_uses_last_four_weeks(self):
        site = sample(*[[(x.lower(), x)] for x in "ABCAA"])
        self.assertEqual([x["next"] for x in followups(site)], [WEEKS[4], WEEKS[4], WEEKS[3]])
        self.assertEqual(saved_pool(site)["week"], WEEKS[3])

    def test_saved_pair_has_one_record_per_id_and_no_future_candidate_leak(self):
        site = plates.load(Path(__file__).resolve().parents[1] / "data")
        for case in followups(site):
            seen = set()
            for item in case["items"]:
                before, after = item["before"], item["after"]
                self.assertNotIn(before["id"], seen)
                seen.add(before["id"])
                self.assertEqual(before["week"], case["week"])
                if after:
                    self.assertEqual(after["week"], case["next"])
                if item["status"] in ("model", "id"):
                    self.assertEqual(item["status"] == "id", before["id"] == after["id"])
                    self.assertEqual((before["licence"], before["code"]), (after["licence"], after["code"]))
