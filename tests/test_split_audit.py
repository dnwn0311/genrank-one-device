"""A new registration ID is not necessarily a new evaluation model."""

import json
from pathlib import Path
import unittest

import plates
from split_audit import split_audit


WEEKS = ["2026-11-29", "2026-12-06", "2026-12-13", "2026-12-20", "2026-12-27"]


def mention(eid, plate="A", spelling=None, device="a", rank=1):
    return dict(id=eid, device=device, plate=plate, name=spelling or plate, rank=rank)


def sample(**series):
    """One slot per question/week. Empty lists are measured empty results."""
    devices = {
        "a": dict(licence="제인 26-1", kind="측정기", questions=["unrelated"],
                  plates=[dict(name="A", model="M-1", match=["A", "A alias"]),
                          dict(name="B", model="M-2"), dict(name="C", model="M-3"),
                          dict(name="family", model="M-1·M-2"), dict(name="unknown")]),
        "b": dict(licence="제인 26-2", kind="기기", plates=[dict(name="D", model="X-1")]),
    }
    count = len(next(iter(series.values())))
    weeks = WEEKS[-count:]
    questions = {}
    for slug, slots in series.items():
        answers = [dict(week=w, model="AI/1", status="ok" if rows else "empty",
                        names=rows, total=len(rows) + 1)
                   for w, rows in zip(weeks, slots)]
        questions[slug] = dict(answers=answers, text=slug + "?", missing=[])
    return dict(weeks=weeks, questions=questions, devices=devices)


class SplitAuditTests(unittest.TestCase):
    def test_question_catalogue_pending_or_unreliable_prior_prevents_new_candidate(self):
        for flag in ("renamed", "licences"):
            data = sample(x=[[mention("old", "B")], [mention("new")]])
            data["questions"]["x"][flag] = ["A"]
            result = split_audit(data)
            self.assertFalse(result["complete"])
            self.assertEqual(result["counts"]["hold"], 1)
        data = sample(x=[[mention("old", "B", spelling="misassigned")], [mention("new")]])
        self.assertEqual(split_audit(data)["counts"]["hold"], 1)

    def test_new_id_known_model_and_another_model_under_same_licence(self):
        data = sample(x=[[mention("old")], [mention("b", "B")], []],
                      y=[[], [], [mention("new", spelling="A alias", rank=5), mention("c", "C")]])
        result = split_audit(data)
        self.assertEqual(json.loads(json.dumps(result)), result)
        self.assertTrue(result["complete"])
        self.assertEqual(result["counts"], dict(seen=1, candidate=1, hold=0, duplicate=0))
        self.assertEqual((result["baseline_ids"], result["target_ids"]), (2, 2))
        self.assertEqual((result["responses"], result["linked"], result["total"]), (1, 2, 3))
        same, distinct = result["items"]
        self.assertEqual(same["status"], "seen")
        self.assertEqual([r["id"] for r in same["prior"]], ["old", "b"])
        self.assertEqual(same["rows"], [dict(id="new", name="A alias", rank=5, plate="A",
                                             code="M-1", licence="제인 26-1", kind="측정기",
                                             device="a", ai="AI/1", week=WEEKS[-1],
                                             question="y?", slug="y")])
        self.assertEqual(distinct["status"], "candidate")
        self.assertEqual(len(distinct["prior"]), 2)

    def test_same_registration_moved_across_questions_is_counted_once(self):
        old, new = mention("existing"), mention("new", "C")
        result = split_audit(sample(first=[[old], [old]], second=[[], [old, new]], third=[[], [old, new]]))
        self.assertEqual([i["id"] for i in result["items"]], ["new"])
        self.assertEqual(len(result["items"][0]["rows"]), 2)
        self.assertEqual(result["items"][0]["peers"], [])
        moved, = result["moved"]
        self.assertEqual((moved["id"], moved["status"]), ("existing", "moved"))
        self.assertEqual([r["slug"] for r in moved["rows"]], ["second", "third"])
        self.assertEqual([r["slug"] for r in moved["prior"]], ["first"])
        self.assertEqual(moved.keys(), result["items"][0].keys())

    def test_no_arbitrary_first_representative_for_same_week_duplicates(self):
        a, b = mention("id1"), mention("id2", spelling="A alias")
        result = split_audit(sample(x=[[mention("old", "B")], [a, b]], y=[[], [b]]))
        self.assertEqual(result["counts"]["duplicate"], 2)
        self.assertEqual(result["counts"]["candidate"], 0)
        for item in result["items"]:
            self.assertEqual({r["id"] for r in item["peers"]}, {"id1", "id2"} - {item["id"]})

    def test_incomplete_or_ambiguous_model_identity(self):
        for label in ("unknown", "family"):
            with self.subTest(label=label):
                item, = split_audit(sample(x=[[mention("old")], [mention("id", label)]]))["items"]
                self.assertEqual((item["code"], item["status"]), ("", "hold"))
                reverse = sample(x=[[mention("old", label)], [mention("id")]])
                self.assertEqual(split_audit(reverse)["counts"]["hold"], 1)
        for change in (dict(licence="제인 261"), dict(plates=[dict(name="D", model="m 1")]),
                       dict(plates=[dict(name="D", model="D", match=["A"])])):
            with self.subTest(change=change):
                data = sample(x=[[mention("old", "B")], [mention("id")]])
                data["devices"]["b"].update(change)
                self.assertEqual(split_audit(data)["counts"]["hold"], 1)
        for change in (None, "", "미확인"):
            data = sample(x=[[mention("old", "D", device="b")], [mention("id")]])
            data["devices"]["a"]["licence"] = change
            self.assertEqual(split_audit(data)["counts"]["hold"], 1)
        wrong = sample(x=[[mention("old")], [mention("id", spelling="unreviewed")]])
        self.assertEqual(split_audit(wrong)["counts"]["hold"], 1)

    def test_conflicting_observations_of_a_single_id(self):
        result = split_audit(sample(x=[[mention("old")], [mention("one")]],
                                    y=[[], [mention("one", "B")]]))
        self.assertEqual(result["counts"]["hold"], 1)
        self.assertEqual(len(result["items"][0]["rows"]), 2)
        old_conflict = sample(x=[[mention("old")], [mention("new")]],
                              y=[[mention("old", "B")], []])
        self.assertEqual(split_audit(old_conflict)["counts"]["hold"], 1)

    def test_incomplete_measurement_blocks_novelty_but_preserves_observed_match(self):
        for defect in ("missing", "failed", "panel", "duplicate", "gap", "flag"):
            with self.subTest(defect=defect):
                data = sample(x=[[mention("old")], [], [mention("same"), mention("diff", "B")]])
                q = data["questions"]["x"]
                answers = q["answers"]
                if defect == "missing":
                    answers.pop(1)
                elif defect == "failed":
                    answers[1]["status"] = "failed"
                elif defect == "panel":
                    answers[1]["model"] = "AI/2"
                elif defect == "duplicate":
                    answers.append(answers[1])
                elif defect == "gap":
                    data["weeks"].pop(1)
                else:
                    q["missing"].append(WEEKS[-2])
                result = split_audit(data)
                self.assertFalse(result["complete"])
                self.assertTrue(result["warnings"])
                self.assertEqual(result["counts"], dict(seen=1, hold=1, candidate=0, duplicate=0))
        for series in ([[mention("id")]], [[], [mention("id")]]):
            self.assertEqual(split_audit(sample(x=series))["counts"]["hold"], 1)

    def test_default_window_and_explicit_historical_slice_exclude_future_rows(self):
        data = sample(x=[[mention("old")], [mention("b", "B")], [], [mention("then")], [mention("now")]])
        default = split_audit(data)
        self.assertEqual(default["weeks"], WEEKS[1:-1])
        self.assertEqual([r["id"] for r in default["items"][0]["prior"]], ["then", "b"])
        earlier = split_audit(data, WEEKS[1], WEEKS[-2])
        self.assertEqual(earlier["counts"]["candidate"], 1)
        self.assertEqual(earlier["items"][0]["peers"], [])
        self.assertEqual(split_audit(data, WEEKS[0], WEEKS[-2])["counts"]["seen"], 1)
        for start, target in ((WEEKS[-2], WEEKS[-2]), (WEEKS[-1], WEEKS[0]),
                              ("2000-01-02", None), (None, "2099-01-04")):
            with self.assertRaises(ValueError):
                split_audit(data, start, target)

    def test_stored_registration_sets_reconcile_without_assuming_fixed_dates(self):
        site = plates.load(Path(__file__).resolve().parents[1] / "data")
        audit = split_audit(site)
        before, after, local = set(), set(), set()
        for q in site["questions"].values():
            def ids(weeks):
                return {row["id"] for a in q["answers"] if a["status"] == "ok" and a["week"] in weeks
                        for row in a["names"]}
            previous, current = ids(audit["weeks"]), ids([audit["target"]])
            before.update(previous)
            after.update(current)
            local.update(current - previous)
        self.assertEqual({i["id"] for i in audit["items"]}, after - before)
        self.assertEqual({i["id"] for i in audit["moved"]}, local & before)
        self.assertEqual(len(audit["moved"]) + sum(audit["counts"].values()), len(local))
        self.assertEqual((audit["baseline_ids"], audit["target_ids"]), (len(before), len(after)))
