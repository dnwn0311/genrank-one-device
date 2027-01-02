"""A replay can be reproduced only against the same panel and controls."""
from copy import deepcopy
from html import unescape
import json
import re
import unittest

from test_preregister import sample, WEEKS
from plates import answer_anchor
from view_scope import watch_index, measurements
from continuity import continuity
from view_trial import page, challenge


def parse(site):
    html = page(site)["html"]
    raw = re.search('data-trial="([^"]+)"', html)[1]
    return json.loads(unescape(raw))


class ReplayViewTests(unittest.TestCase):
    def test_entry_control_and_revision_are_consistent(self):
        site = sample(p=[("aB", "")] * 4)
        data = parse(site)
        case = data["cases"][0]
        self.assertEqual(case["coverage"], [2,2])
        self.assertEqual(case["control"], "/answers/p#"+answer_anchor(WEEKS[-1],"Alpha",""))
        for choice in ("yes","no"):
            self.assertIn("#" + data["stamp"] + "." + case["key"] + "." + choice, challenge(site))
        site["questions"]["p"]["answers"][-2]["total"] = 7
        revised = parse(site)
        self.assertNotEqual(data["stamp"], revised["stamp"])
        self.assertEqual(case["rows"],revised["cases"][0]["rows"])

    def test_absent_and_unlinked_have_separate_messages(self):
        self.assertNotIn("data-trial=",page({})["html"])
        self.assertFalse(challenge({}))
        site = sample(p=[("a", "B")]*3+[("", "B")])
        site["questions"]["p"]["answers"][-2].update(status="ok",total=8)
        text = page(site)["html"]
        self.assertIn("1/2개",text)
        self.assertIn("1/1개",text)
        self.assertIn("등록명이 하나도 없는 모델이 1개",text)

    def test_return_summary_uses_the_same_pairs_as_the_full_board(self):
        site=sample(p=[("aB", "")]*3 + [("a", "B")])
        original=deepcopy(site)
        index=json.loads(watch_index(site))
        panel=measurements(site,continuity(site))
        self.assertEqual(index["recent"],{k:[r[:2] for r in rows] for k,rows in panel["recent"].items()})
        for key in ("empty","unlinked","weeks","services","questions"):
            self.assertEqual(index[key],panel[key])
        self.assertEqual(site,original)
        self.assertEqual(watch_index({}),"{}")
