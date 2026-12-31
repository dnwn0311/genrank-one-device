"""Independent checks on history length, panel omissions and the common IDs."""
from copy import deepcopy
import json
from pathlib import Path
import unittest

import plates
from split_audit import split_audit
from split_sensitivity import split_sensitivity


def sample():
    weeks = ["2026-12-06", "2026-12-13", "2026-12-20", "2026-12-27"]
    devices = {key: dict(licence=f"제인 26-{n}", kind="기기",
                         plates=[dict(name=key, model=f"M-{n}")])
               for n, key in enumerate("ABCDE", 1)}
    answers = []
    # C appears in the first week only on Alpha. Beta alone will see C as
    # new in the last week. D depends on Alpha. Only B is always new.
    for ai, series in [("Beta", ["A", "AE", "A", "ABCE"]), ("Alpha", ["AC", "AE", "A", "ABD"])]:
        for i, letters in enumerate(series):
            names = [dict(id=c.lower(), name=c, device=c, plate=c, rank=r)
                     for r, c in enumerate(letters, 1)]
            answers.append(dict(week=weeks[i], model=ai, status="ok", version=f"7.{i}",
                                total=len(names) + 2, names=names))
    return dict(weeks=weeks, devices=devices, questions={"q": dict(text="기기?", answers=answers)})


class SensitivityTests(unittest.TestCase):
    def test_recalculate_both_sides_of_split_and_keep_only_original_common_candidates(self):
        site = sample()
        original = deepcopy(site)
        result = split_sensitivity(site)
        self.assertEqual(site, original)
        self.assertEqual(json.loads(json.dumps(result)), result)
        self.assertTrue(result["complete"])
        self.assertEqual([(x["length"], x["fresh"], x["candidates"]) for x in result["windows"]],
                         [(1, 4, 4), (2, 3, 3), (3, 2, 2)])
        self.assertEqual([(x["ai"], [y["id"] for y in x["items"]]) for x in result["panels"]],
                         [("Alpha", ["b", "c"]), ("Beta", ["b", "d"])])
        self.assertEqual(result["stable"], [dict(id="b", name="B")])
        changed = result["panels"][0]["items"][1]
        self.assertEqual(changed["previous"]["ai"], "Alpha")
        self.assertEqual(changed["source"]["ai"], "Beta")
        self.assertEqual(changed["previous"]["id"], changed["source"]["id"])
        self.assertNotIn("previous", result["windows"][-1]["items"][0])
        self.assertEqual(result["weeks"][-1], dict(week=site["weeks"][-1], versions=["7.3"],
                                                    linked=7, total=11))

    def test_never_blend_partial_runs_across_failures(self):
        for cause in ("gap", "missing", "renamed", "stale", "panel", "failed", "no_current", "short"):
            with self.subTest(cause=cause):
                site = sample()
                q = site["questions"]["q"]
                if cause == "gap":
                    for record in q["answers"]:
                        if record["week"] == site["weeks"][0]:
                            record["week"] = "2026-11-29"
                    site["weeks"][0] = "2026-11-29"
                elif cause == "missing":
                    q["missing"] = [site["weeks"][0]]
                elif cause == "renamed":
                    q["renamed"] = ["A"]
                elif cause == "stale":
                    q["licences"] = None
                elif cause == "panel":
                    q["answers"].pop()
                elif cause == "failed":
                    q["answers"][0]["status"] = "failed"
                elif cause == "no_current":
                    q["answers"][-1].update(status="empty", names=[], total=0)
                    self.assertTrue(split_audit(site)["complete"])
                elif cause == "short":
                    site["weeks"].pop(0)
                result = split_sensitivity(site)
                self.assertFalse(result["complete"])
                self.assertEqual(len(result["weeks"]), len(site["weeks"]))
                for key in ("panels", "windows", "stable"):
                    self.assertEqual(result[key], [])

    def test_panel_must_be_shared_across_questions_and_allow_omission(self):
        site = sample()
        q2 = site["questions"]["q2"] = deepcopy(site["questions"]["q"])
        for row in q2["answers"]:
            if row["model"] == "Alpha":
                row["model"] = "Gamma"
        self.assertTrue(split_audit(site)["complete"])
        self.assertFalse(split_sensitivity(site)["complete"])
        for q in site["questions"].values():
            q["answers"] = [r for r in q["answers"] if r["model"] == "Beta"]
        self.assertFalse(split_sensitivity(site)["complete"])

    def test_version_metadata_and_selected_weeks_only(self):
        site = sample()
        answers = site["questions"]["q"]["answers"]
        answers[0]["version"] = "7.0a"
        answers.append(dict(answers[0], model="Unused", week="2026-11-29", version="6.0"))
        site["weeks"].insert(0, "2026-11-29")
        result = split_sensitivity(site)
        self.assertTrue(result["complete"])
        self.assertEqual(len(result["weeks"]), 4)
        self.assertEqual(result["weeks"][0]["versions"], ["7.0", "7.0a"])
        self.assertEqual(len(result["panels"]), 2)

    def test_snapshot_invariants_with_or_without_complete_measurements(self):
        site = plates.load(Path(__file__).resolve().parents[1] / "data")
        result = split_sensitivity(site)
        if result["complete"]:
            original = split_audit(site)
            self.assertEqual(result["windows"][-1]["fresh"], len(original["items"]))
            self.assertEqual(result["windows"][-1]["candidates"], original["counts"]["candidate"])
            self.assertEqual(result["weeks"][-1]["linked"], original["linked"])
            self.assertEqual(result["weeks"][-1]["total"], original["total"])
            runs = result["panels"] + [result["windows"][-1]]
            for trial in result["windows"] + result["panels"]:
                for candidate in trial["items"]:
                    self.assertNotEqual(candidate["source"]["ai"], trial.get("ai"))
                    if "previous" in candidate:
                        if "ai" in trial:
                            self.assertEqual(candidate["previous"]["ai"], trial["ai"])
                        else:
                            self.assertLess(candidate["previous"]["week"], original["weeks"][-trial["length"]])
            common = set.intersection(*[{x["id"] for x in row["items"]} for row in runs])
            self.assertEqual({x["id"] for x in result["stable"]}, common)
        else:
            self.assertEqual(result["panels"], [])
            self.assertEqual(result["windows"], [])
            self.assertEqual(result["stable"], [])
