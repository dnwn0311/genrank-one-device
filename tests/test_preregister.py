"""A later result must not select its own denominator, label or answer."""
from collections import Counter
from copy import deepcopy
from pathlib import Path
import unittest

import plates
from continuity import continuity
from preregister import experiment


WEEKS = ["2026-12-06", "2026-12-13", "2026-12-20", "2026-12-27"]


def sample(**questions):
    """Each string lists IDs for one AI. Capital B is another model on the same licence."""
    devices = {"meter": dict(licence="제인 26-1호", plates=[
        dict(name="A", model="M-A", match=["A", "other spelling"]),
        dict(name="B", model="M-B"), dict(name="X", model="M-A·M-B")])}
    site = dict(weeks=WEEKS.copy(), questions={}, devices=devices)
    for slug, weeks in questions.items():
        answers = []
        for week, pair in zip(WEEKS, weeks):
            for ai, ids in zip(("Alpha", "Beta"), pair):
                names = []
                for i, eid in enumerate(ids, 1):
                    plate = eid if eid in ("B", "X") else "A"
                    names.append(dict(id=eid, name=plate, device="meter", plate=plate, rank=i))
                answers.append(dict(week=week, model=ai, names=names,
                                    status="ok" if names else "empty"))
        site["questions"][slug] = dict(text=slug, answers=answers)
    return site


def one(site):
    case, = experiment(site)["cases"]
    return case


class PreregisterTests(unittest.TestCase):
    def test_changing_last_week_never_reselects_an_answer_or_name(self):
        original = None
        for pair, expected in [(("a", "b"), "same"), (("c", "b"), "alias"),
                               (("", "b"), "other"), (("B", ""), "missing"),
                               (("X", ""), "hold")]:
            site = sample(p=[("a", "b")] * 3 + [pair])
            if expected == "other":
                site["questions"]["p"]["answers"][-2].update(status="ok", total=8)
            if expected == "alias":
                site["questions"]["p"]["answers"][-2]["names"][0]["name"] = "other spelling"
            case = one(site)
            self.assertEqual(case.pop("result"), expected)
            found = case.pop("found")
            self.assertEqual(found is None, expected == "missing")
            self.assertEqual((case["slug"], case["ai"], case["name"]), ("p", "Alpha", "A"))
            self.assertEqual([r["week"] for r in case["rows"]], WEEKS[:3])
            if original is None:
                original = case
            self.assertEqual(case, original)

    def test_choose_common_id_then_lexical_pair_and_id_independent_of_rank(self):
        site = sample(a=[("z", "cb"), ("y", "bc"), ("x", "bc"), ("x", "ab")],
                      b=[("a", "")] * 4)
        before = deepcopy(site)
        case = one(site)
        self.assertEqual(site, before)
        self.assertEqual((case["slug"], case["ai"]), ("a", "Beta"))
        self.assertEqual([r["id"] for r in case["rows"]], ["b"] * 3)
        self.assertEqual((case["result"], case["found"]["id"]), ("same", "b"))
        self.assertIn(case["key"], continuity(site)["watch"])
        site["questions"] = dict(reversed(site["questions"].items()))
        for q in site["questions"].values():
            q["answers"].reverse()
            for a in q["answers"]:
                a["names"].reverse()
        self.assertEqual(one(site), case)

    def test_no_common_id_compares_with_third_week_only(self):
        for last, expected in [("a", "alias"), ("c", "same")]:
            site = sample(p=[("a", ""), ("b", ""), ("cd", ""), (last, "")])
            self.assertEqual(one(site)["result"], expected)
            self.assertEqual([r["id"] for r in one(site)["rows"]], list("abc"))

    def test_other_answer_prefers_unchanged_question(self):
        site = sample(z=[("a", "")] * 3 + [("", "c")], a=[("", "")] * 3 + [("a", "")])
        site["questions"]["z"]["answers"][-2].update(status="ok", total=8)
        case = one(site)
        self.assertEqual(case["result"], "other")
        self.assertEqual((case["found"]["slug"], case["found"]["ai"]), ("z", "Beta"))

    def test_empty_original_defers_only_the_fixed_pair_but_unlinked_names_are_observed(self):
        for elsewhere, expected in [("B", "missing"), ("a", "other")]:
            site = sample(p=[("a", "a")] * 3 + [("", elsewhere)])
            answer = site["questions"]["p"]["answers"][-2]
            frozen = one(site)
            self.assertEqual((frozen["result"], frozen["found"]), ("hold", None))
            answer.update(status="ok", total=0)
            self.assertEqual(one(site), frozen)
            answer["total"] = 8
            observed = one(site)
            self.assertEqual(observed["result"], expected)
            for field in ("key", "slug", "ai", "name", "rows"):
                self.assertEqual(observed[field], frozen[field])

        site = sample(p=[("a", "B")] * 3 + [("", "B")])
        results = {c["name"]: c["result"] for c in experiment(site)["cases"]}
        self.assertEqual(results, {"A": "hold", "B": "same"})

    def test_conflicting_id_overrides_alias_without_altering_history(self):
        site = sample(p=[("a", "")] * 3 + [("b", "a")])
        site["questions"]["p"]["answers"][-1]["names"][0].update(plate="B", name="B")
        case = one(site)
        self.assertEqual((case["result"], case["found"]["id"]), ("hold", "a"))
        self.assertEqual([r["id"] for r in case["rows"]], ["a"] * 3)
        site = sample(p=[("a", "B"), ("a", ""), ("a", ""), ("B", "")])
        site["questions"]["p"]["answers"][-2]["names"][0].update(plate="A", name="A")
        self.assertEqual(one(site)["result"], "hold")

    def test_no_joint_pair_or_conflicting_history_cannot_qualify(self):
        mixed = sample(p=[("a", ""), ("", "a")] * 2, q=[("", "a"), ("a", "")] * 2)
        self.assertIsNone(experiment(mixed))
        bad = sample(p=[("a", "")] * 4, q=[("", "a")] + [("", "")] * 3)
        bad["questions"]["q"]["answers"][1]["names"][0].update(plate="B", name="B")
        self.assertIsNone(experiment(bad))

    def test_incomplete_panel_never_becomes_a_negative(self):
        for invalid in (None, {}, sample(p=[("a", "")] * 3), sample(p=[("a", "")] * 3 + [("", "")])):
            self.assertIsNone(experiment(invalid))
        for change in ({"status": "failed"}, {"model": "Delta"}, {"total": -1}):
            site = sample(p=[("a", "")] * 4)
            site["questions"]["p"]["answers"][-1].update(change)
            self.assertIsNone(experiment(site))

    def test_saved_answers(self):
        site = plates.load(Path(__file__).resolve().parents[1] / "data")
        panel = continuity(site)
        if not panel or panel["weeks"] != WEEKS or panel["total"] != 1525:
            self.skipTest("Reference four-week snapshot not installed")
        result = experiment(site)
        self.assertEqual(result["weeks"], WEEKS)
        cases = result["cases"]
        self.assertEqual(Counter(c["result"] for c in cases), {"same": 29, "other": 5, "missing": 2})
        self.assertTrue(all(c["key"] in panel["watch"] for c in cases))
        other = [c for c in cases if c["result"] == "other"]
        self.assertEqual({c["code"] for c in other},
                         {"HEM-7180", "ACUVUE VITA", "FS-300", "imani i2Plus Pro", "GM01IAC"})
        self.assertEqual(sum(c["slug"] == c["found"]["slug"] for c in other), 4)
        self.assertEqual({c["code"] for c in cases if len({r["id"] for r in c["rows"]}) > 1},
                         {"CGM-ST-003", "Dailies Total1"})
