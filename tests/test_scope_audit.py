"""Fixed-question, fixed-service controls for the four-week model panel."""
from collections import Counter
from copy import deepcopy
from pathlib import Path
import unittest

import plates
from continuity import continuity
from scope_audit import scope_audit


WEEKS = ["2026-12-06", "2026-12-13", "2026-12-20", "2026-12-27"]


def sample(**questions):
    """Each character is an ID of model A. Two strings per week represent two AIs."""
    devices = {"meter": dict(licence="제인 26-1호", plates=[
        dict(name="A", model="M-A"), dict(name="B", model="M-B"),
        dict(name="X", model="M-A·M-B")])}
    site = dict(weeks=WEEKS.copy(), questions={}, devices=devices)
    for slug, rows in questions.items():
        answers = []
        for week, pair in zip(WEEKS, rows):
            for ai, ids in zip(("Alpha", "Beta"), pair):
                names = [dict(id=eid, name="A", device="meter", plate="A", rank=i)
                         for i, eid in enumerate(ids, 1)]
                answers.append(dict(week=week, model=ai, names=names,
                                    status="ok" if names else "empty"))
        site["questions"][slug] = dict(text=slug, answers=answers)
    return site


def one(site):
    result, = scope_audit(site, continuity(site)).values()
    return result


class ScopeAuditTests(unittest.TestCase):
    def test_requires_the_question_and_ai_in_the_same_answer(self):
        # Both questions and both AIs are present every week, but never a
        # single pair spanning more than two of the four weeks.
        site = sample(p=[("a", ""), ("", "a")] * 2, q=[("", "a"), ("a", "")] * 2)
        result = one(site)
        self.assertEqual((result["mode"], result["pairs"]), ("mixed", 0))
        self.assertEqual([r and r["week"] for r in result["rows"]],
                         [WEEKS[0], None, WEEKS[2], None])
        self.assertEqual([r["week"] for r in result["example"]], WEEKS)
        for row, example in zip(result["rows"], result["example"]):
            if row:
                self.assertEqual(row, example)
            else:
                self.assertNotEqual((example["slug"], example["ai"]), ("p", "Alpha"))

    def test_common_id_outside_the_complete_pair_cannot_certify_the_pair(self):
        site = sample(q=[("a", ""), ("a", ""), ("b", "a"), ("b", "a")])
        result = one(site)
        self.assertTrue(next(iter(continuity(site)["watch"].values()))["stable"])
        self.assertEqual((result["mode"], result["pairs"]), ("review", 1))
        self.assertEqual([r["id"] for r in result["rows"]], list("aabb"))
        # Removing the outside ID makes this a regular pooled alias candidate.
        site = sample(q=[("a", ""), ("a", ""), ("b", ""), ("b", "")])
        self.assertEqual(one(site)["mode"], "fixed")
        self.assertEqual(continuity(site)["stable"], 0)

    def test_prefer_one_id_despite_rank_and_row_order(self):
        site = sample(q=[("x", "ab"), ("y", "ba")] * 2)
        original = deepcopy(site)
        result = one(site)
        self.assertEqual(site, original)
        self.assertEqual((result["mode"], result["pairs"]), ("fixed", 2))
        self.assertEqual([r["id"] for r in result["rows"]], ["a"] * 4)
        self.assertEqual([r["ai"] for r in result["rows"]], ["Beta"] * 4)
        answers = site["questions"]["q"]["answers"]
        answers.reverse()
        for answer in answers:
            answer["names"].reverse()
        self.assertEqual(one(site), result)

    def test_conflicting_id_is_excluded_everywhere_and_partial_models_are_skipped(self):
        for plate in ("B", "X"):
            site = sample(q=[("a", "z"), ("a", "z"), ("a", "z"), ("", "z")],
                          other=[("", "")] * 3 + [("", "a")])
            site["questions"]["other"]["answers"][-1]["names"][0].update(name=plate, plate=plate)
            result = one(site)
            self.assertEqual(result["pairs"], 1)
            self.assertEqual([r["id"] for r in result["rows"]], ["z"] * 4)
            self.assertEqual({r["ai"] for r in result["rows"]}, {"Beta"})
            partial = sample(q=[("a", ""), ("a", ""), ("a", ""), ("", "b")])
            partial["questions"]["q"]["answers"][-1]["names"][0].update(name="B", plate="B")
            self.assertEqual(scope_audit(partial, continuity(partial)), {})

    def test_missing_or_shifted_panel_is_not_a_negative_observation(self):
        self.assertEqual(scope_audit({}, None), {})
        site = sample(q=[("a", "")] * 4)
        panel = continuity(site)
        self.assertEqual(scope_audit(site, dict(panel, weeks=WEEKS[1:])), {})
        site["questions"]["q"]["answers"][0]["status"] = "failed"
        self.assertEqual(scope_audit(site, panel), {})

    def test_saved_answers(self):
        site = plates.load(Path(__file__).resolve().parents[1] / "data")
        panel = continuity(site)
        result = scope_audit(site, panel)
        if not panel:
            self.assertEqual(result, {})
            return
        self.assertEqual(set(result), {k for k, m in panel["watch"].items()
                                       if m["weeks"] == panel["weeks"]})
        if panel["weeks"] != WEEKS or panel["total"] != 1525:
            return
        counts = Counter((panel["watch"][k]["stable"], r["mode"]) for k, r in result.items())
        self.assertEqual(counts, {(True, "fixed"): 29, (True, "mixed"): 9,
                                  (False, "fixed"): 2, (False, "mixed"): 7})
        self.assertEqual(sum(r["pairs"] for r in result.values()), 68)
        by_model = {panel["watch"][k]["code"]: r for k, r in result.items()}
        baro = by_model["CGM-ST-003"]
        self.assertEqual(baro["pairs"], 2)
        self.assertEqual([r["rank"] for r in baro["rows"]], [4] * 4)
        self.assertEqual({r["ai"] for r in baro["rows"]}, {"serpapi/naver-ai-overview"})
        omron = by_model["HEM-7180"]
        self.assertEqual([r and r["rank"] for r in omron["rows"]], [1, 2, 5, None])
        self.assertEqual(omron["example"][-1]["ai"], "google/gemini-3.5-flash-lite")
        self.assertEqual(by_model["TOTAL30"]["mode"], "mixed")
        self.assertEqual(by_model["HBP-1500"]["mode"], "fixed")
