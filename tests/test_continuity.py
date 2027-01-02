"""Validate four-week continuity without relying on a particular weekly refresh."""
from copy import deepcopy
import json
from pathlib import Path
import unittest

import plates
from continuity import continuity
from split_followup import _panel


WEEKS = ["2026-12-06", "2026-12-13", "2026-12-20", "2026-12-27"]
ROOT = Path(__file__).resolve().parents[1]


def row(eid, name):
    return dict(id=eid, device="meter", plate=name[-1], name=name, rank=1)


def sample():
    device = dict(licence="제인 26-1호", plates=[
        dict(name="A", model="M-A", match=["A", "alias A"]),
        dict(name="B", model="M-B"), dict(name="C", model="M-C"),
        dict(name="X", model="M-A·M-B")])
    answers = []
    for i, week in enumerate(WEEKS):
        names = [row("a", "A") if not i else row("a2", "alias A"), row("b", "B")]
        if i == 0:
            names.extend([row("c", "C"), row("x", "X")])
        answers.append(dict(week=week, model="Alpha", version=str(i), names=names,
                            total=len(names) + 1, status="ok"))
        answers.append(dict(week=week, model="Beta", version=str(i), names=[],
                            total=0, status="empty"))
    return dict(weeks=WEEKS.copy(), questions={"question": dict(text="Test?", answers=answers)},
                devices={"meter": device})


class ContinuityTests(unittest.TestCase):
    def test_model_count_with_simultaneous_aliases_and_repeated_evidence(self):
        site = sample()
        # Week two bridges a and a2. Pairwise adjacent overlap is not enough.
        site["questions"]["question"]["answers"][3].update(
            status="ok", total=2, names=[row("a", "A"), row("a2", "alias A")])
        original = deepcopy(site)
        result = continuity(site)
        self.assertEqual(original, site)
        self.assertEqual(json.loads(json.dumps(result)), result)
        self.assertEqual((result["total"], result["linked"], result["valid"]), (16, 12, 11))
        self.assertEqual((result["stable"], result["continuous"]), (1, 2))
        item, = result["items"]
        self.assertEqual(item["code"], "M-A")
        self.assertEqual(list(map(len, item["rows"])), [1, 3, 1, 1])
        self.assertEqual(result["watch"][item["key"]]["ids"], ["a", "a2"])
        by_code = {m["code"]: m for m in result["watch"].values()}
        self.assertEqual(set(by_code), {"M-A", "M-B", "M-C"})
        self.assertTrue(by_code["M-B"]["stable"])
        self.assertEqual(by_code["M-C"]["weeks"], WEEKS[:1])

    def test_two_ids_each_spanning_the_panel_count_as_one_model(self):
        site = sample()
        for answer in site["questions"]["question"]["answers"][1::2]:
            answer.update(status="ok", total=2, names=[row("a", "A"), row("a2", "alias A")])
        result = continuity(site)
        self.assertEqual((result["stable"], result["continuous"], result["items"]), (2, 2, []))

    def test_id_conflict_across_weeks_and_unresolved_mapping_cannot_bridge(self):
        for spelling in ("C", "X"):
            site = sample()
            site["questions"]["question"]["answers"][-1].update(
                status="ok", total=1, names=[row("a", spelling)])
            result = continuity(site)
            self.assertEqual(result["items"], [])
            self.assertEqual(result["stable"], 1)
            self.assertFalse(any("a" in m["ids"] for m in result["watch"].values()))
            self.assertEqual(next(m for m in result["watch"].values()
                                  if m["code"] == "M-A")["weeks"], WEEKS[1:])

    def test_stamp_is_order_independent_but_changes_with_evidence_and_weeks(self):
        site = sample()
        item = continuity(site)["items"][0]
        rows = site["questions"]["question"]["answers"]
        rows.reverse()
        self.assertEqual(continuity(site)["items"][0], item)
        rows[-1]["names"][0]["rank"] = 4
        edited = continuity(site)["items"][0]
        self.assertEqual(edited["key"], item["key"])
        self.assertNotEqual(edited["stamp"], item["stamp"])
        site["weeks"].append("2027-01-03")
        rows.extend([dict(r, week="2027-01-03") for r in rows[-2:]])
        shifted = continuity(site)
        self.assertEqual(shifted["weeks"], WEEKS[1:] + ["2027-01-03"])
        self.assertEqual(shifted["items"][0]["key"], item["key"])
        self.assertNotEqual(shifted["items"][0]["stamp"], edited["stamp"])

    def test_incomplete_invalid_and_empty_weeks_do_not_certify_continuity(self):
        for malformed in [None, {}, {"weeks": WEEKS}, {"weeks": None}]:
            self.assertIsNone(continuity(malformed))
        for change in [dict(status="failed"), dict(total=0), dict(names=[]),
                       dict(names=[row("x", "X")]), dict(names=[{}]), dict(model="Beta")]:
            site = sample()
            site["questions"]["question"]["answers"][0].update(change)
            self.assertIsNone(continuity(site))

    def test_saved_answers_and_fixture(self):
        site = plates.load(ROOT / "data")
        fixture = json.loads((ROOT / "tests/fixtures/answers.json").read_text(encoding="utf-8"))
        # The build fixture has a missing / changed response panel.
        self.assertIsNone(continuity(dict(fixture, devices=site["devices"])))
        if not _panel(site):
            self.assertIsNone(continuity(site))
            return
        result = continuity(site)
        self.assertEqual(result["continuous"], result["stable"] + len(result["items"]))
        self.assertEqual(result["continuous"],
                         sum(len(w["weeks"]) == 4 for w in result["watch"].values()))
        if result["weeks"] == WEEKS and result["total"] == 1525:
            self.assertEqual((result["valid"], result["linked"]), (770, 867))
            self.assertEqual((result["stable"], result["continuous"]), (38, 47))
            baro = result["items"][0]
            self.assertEqual(baro["code"], "CGM-ST-003")
            evidence = [r for group in baro["rows"] for r in group
                        if r["slug"] == "health-monitors-best-glucose-2"
                        and r["ai"] == "serpapi/naver-ai-overview"]
            self.assertEqual([r["rank"] for r in evidence], [4] * 4)
            self.assertEqual([r["name"] for r in evidence], ["바로잰 핏"] + ["바로잰 Fit"] * 3)
