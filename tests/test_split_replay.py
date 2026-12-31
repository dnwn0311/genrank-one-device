"""A longer lookback must identify what contradicted an earlier candidate."""

from copy import deepcopy
import json
from pathlib import Path
import unittest

import plates
from split_replay import replay


WEEKS = ["2026-12-06", "2026-12-13", "2026-12-20", "2026-12-27", "2027-01-03"]


def mention(eid, label, spelling=None, rank=1):
    return dict(id=eid, name=spelling or label, device="meter", plate=label, rank=rank)


def study(*series):
    plates = [dict(name=c, model="M-" + c, match=[c, "alias " + c]) for c in "ABCDE"]
    plates.append(dict(name="family", model="M-A·M-B"))
    device = dict(licence="수인 22-1호", kind="혈압계", plates=plates)
    weeks = WEEKS[:len(series)]
    answers = [dict(week=week, model="ai", names=items, status="ok", total=len(items))
               for week, items in zip(weeks, series)]
    return dict(weeks=weeks, devices={"meter": device},
                questions={"q": dict(text="혈압계?", answers=answers)})


class ReplayTests(unittest.TestCase):
    def test_model_match_prioritized_and_same_licence_alone_kept(self):
        site = study([mention("old", "B", "alias B", 6), mention("a", "A")],
                     [mention("d", "D")],
                     [mention("a", "A"), mention("new", "B", rank=3), mention("c", "C")])
        original = deepcopy(site)
        result, = replay(site)
        self.assertEqual(site, original)
        self.assertEqual(json.loads(json.dumps(result)), result)
        self.assertEqual((result["target"], result["baseline"], result["restored"]),
                         (WEEKS[2], WEEKS[1], [WEEKS[0]]))
        self.assertEqual((result["before"], result["after"], result["remaining"]), (3, 1, ["C"]))
        model, exact = result["removed"]
        self.assertEqual((model["reason"], exact["reason"]), ("model", "id"))
        self.assertEqual(exact["now"]["id"], exact["past"]["id"])
        self.assertEqual(model["past"], dict(name="alias B", id="old", week=WEEKS[0],
                         model="ai", slug="q", question="혈압계?", rank=6, device="meter",
                         code="M-B", licence="수인 22-1호"))
        self.assertEqual((model["now"]["id"], model["now"]["rank"]), ("new", 3))

    def test_cross_question_and_multiple_matches_count_one_id(self):
        site = study([mention("a", "A")], [mention("a", "A")], [mention("d", "D")],
                     [mention("e", "E")])
        site["questions"]["other"] = dict(text="다른 질문?", answers=[
            dict(week=week, model="ai", names=[mention(eid, eid.upper())], status="ok")
            for week, eid in zip(site["weeks"], "ccca")])
        current = replay(site)[0]
        removed, = current["removed"]
        self.assertEqual((removed["now"]["slug"], removed["past"]["slug"]), ("other", "q"))
        self.assertEqual((removed["reason"], removed["past"]["week"]), ("id", WEEKS[1]))

    def test_future_observations_cannot_change_an_earlier_decision(self):
        site = study([mention("a", "A")], [mention("b", "B")], [mention("c", "C")])
        original, = replay(site)
        site["weeks"].append(WEEKS[3])
        site["questions"]["q"]["answers"].append(
            dict(week=WEEKS[3], model="ai", status="ok", names=[mention("c", "A")]))
        self.assertEqual(replay(site)[1], original)
        site["questions"]["q"]["answers"][-1]["status"] = "failed"
        self.assertEqual(replay(site), [original])

    def test_only_last_two_targets_and_maximum_three_prior_weeks(self):
        site = study(*[[mention(eid, eid.upper())] for eid in "abcda"])
        latest, previous = replay(site)
        self.assertEqual([latest["target"], previous["target"]], WEEKS[3:][::-1])
        self.assertEqual(latest["restored"], WEEKS[1:3])
        self.assertEqual(latest["remaining"], ["A"])

    def test_hold_is_not_evidence_of_a_model_match(self):
        site = study([mention("a", "family")], [mention("b", "B")], [mention("c", "C")])
        result, = replay(site)
        removed, = result["removed"]
        self.assertEqual(result["after"], 0)
        self.assertEqual((removed["reason"], removed["past"]), ("other", None))

    def test_no_claim_on_unusable_data(self):
        self.assertEqual(replay({}), [])
        self.assertEqual(replay(study([mention("a", "A")], [mention("b", "B")])), [])
        for cause in ("gap", "missing", "failed", "bad_count", "repeated", "no_links", "changed_ai"):
            with self.subTest(cause=cause):
                site = study(*[[mention(eid, eid.upper())] for eid in "abc"])
                question = site["questions"]["q"]
                first = question["answers"][0]
                if cause == "gap":
                    site["weeks"][0] = first["week"] = "2026-11-22"
                elif cause == "missing":
                    question["missing"] = [WEEKS[0]]
                elif cause == "failed":
                    first["status"] = "failed"
                elif cause == "bad_count":
                    first["total"] = 0
                elif cause == "repeated":
                    question["answers"].append(dict(first))
                elif cause == "no_links":
                    first["names"] = []
                else:
                    first["model"] = "other"
                self.assertEqual(replay(site), [])

    def test_saved_snapshot_counts_and_evidence(self):
        site = plates.load(Path(__file__).resolve().parents[1] / "data")
        for check in replay(site):
            self.assertEqual(check["after"], len(check["remaining"]))
            self.assertEqual(check["before"] - check["after"], len(check["removed"]))
            for lost in check["removed"]:
                now, past = lost["now"], lost["past"]
                self.assertEqual(now["week"], check["target"])
                if lost["reason"] != "other":
                    self.assertIn(past["week"], check["restored"])
                    self.assertEqual(past["id"] == now["id"], lost["reason"] == "id")
                    if lost["reason"] == "model":
                        self.assertEqual((past["licence"], past["code"]), (now["licence"], now["code"]))
