"""Integration checks for the two views over one frozen evaluation split."""

from html import escape
import json
from pathlib import Path
import re
import unittest
from urllib.parse import quote

import plates
from split_audit import split_audit
from view_split import home_split, page, VOTES


def study():
    weeks = ["2026-12-27", "2027-01-03"]

    def response(index, *entries):
        names = [dict(device="meter", plate=label, name=label, id=eid, rank=i)
                 for i, (eid, label) in enumerate(entries, 1)]
        return dict(week=weeks[index], status="ok" if entries else "empty", model="ai",
                    total=len(names), names=names)

    return dict(weeks=weeks, devices={"meter": dict(
        licence="제인 26-123", kind="측정기", plates=[dict(name="가", model="M-1"),
                                                  dict(name="나", model="M-2")])},
        questions={
            "old": dict(text="기존 질문", answers=[response(0, ("m", "가")), response(1)]),
            "new": dict(text="새 질문", answers=[response(0),
                response(1, ("m", "가"), ("alias", "가"), ("new", "나"))]),
        })


def render(site, blind=False):
    html = page(site, blind)["html"]
    data = json.loads(re.search(r'<script [^>]*id="split-data"[^>]*>(.*?)</script>', html, re.S)[1])
    run = re.search(r'data-run="([^"]+)"', html)[1]
    return html, data, run


class SplitViewTests(unittest.TestCase):
    def test_blind_view_has_evidence_without_verdict_or_group_order(self):
        site = study()
        auto, data, run = render(site)
        blind, public, other = render(site, True)
        self.assertEqual(run, other)
        check = data.pop("sensitivity")
        self.assertEqual(data.pop("ai_names"), plates.MODELS)
        self.assertFalse(check["complete"])
        self.assertNotIn("sensitivity", public)
        self.assertEqual(data, split_audit(site))
        combined = sorted(data["items"] + data["moved"], key=lambda r: (r["name"], r["id"]))
        self.assertEqual(public["items"], [
            {k: v for k, v in item.items() if k not in ("status", "reason")} for item in combined])
        self.assertTrue({"moved", "counts", "candidate"}.isdisjoint(public))
        self.assertNotIn('class="verdict"', blind)
        self.assertNotIn("data-choice=", auto)
        self.assertCountEqual(re.findall(r'data-choice="([^"]+)"', blind), VOTES)
        for item in combined:
            self.assertIn(escape(item["reason"]), auto)
            self.assertNotIn(item["reason"], blind)
        self.assertEqual(re.findall(r'<article [^>]*id="id-([^"]+)"', blind), [x["id"] for x in combined])

    def test_an_old_review_cannot_silently_apply_after_a_correction(self):
        site = study()
        initial = render(site)[2]
        site["questions"] = dict(reversed(list(site["questions"].items())))
        self.assertEqual(initial, render(site, True)[2])
        site["questions"]["old"]["answers"][0]["version"] = "v7.2"
        self.assertNotEqual(initial, render(site, True)[2])
        del site["questions"]["old"]["answers"][0]["version"]
        site["questions"]["old"]["answers"][0]["names"][0]["rank"] = 7
        corrected = render(site, True)[2]
        self.assertNotEqual(initial, corrected)
        site["devices"]["meter"]["plates"][1]["model"] = "M-9"
        self.assertNotEqual(corrected, render(site)[2])

    def test_names_ids_and_questions_survive_html_and_json_round_trip(self):
        site = study()
        payload = '</script><img src=x onerror="bad">&한글'
        site["questions"]["new"]["text"] = payload
        site["questions"]["new"]["answers"][1]["names"][-1].update(id=payload, name=payload)
        snapshot = home_split(site)
        self.assertIn(escape(payload), snapshot)
        self.assertNotIn(payload, snapshot)
        for blind in (False, True):
            html, data, _ = render(site, blind)
            self.assertNotIn(payload, html)
            self.assertIn(escape(payload), html)
            self.assertIn('id="id-' + quote(payload, safe="") + '"', html)
            item = next(i for i in data["items"] if i["id"] == payload)
            self.assertEqual(item["name"], payload)
            self.assertEqual(item["rows"][0]["question"], payload)

    def test_a_gap_suppresses_teaser_and_candidate_but_keeps_known_matches(self):
        site = study()
        self.assertTrue(home_split(site))
        site["questions"]["new"]["answers"].pop(0)
        self.assertFalse(home_split(site))
        auto, data, _ = render(site)
        self.assertFalse(data["complete"])
        self.assertEqual(data["counts"]["candidate"], 0)
        self.assertEqual(data["counts"]["seen"], 1)
        self.assertTrue(data["warnings"])
        for warning in data["warnings"]:
            self.assertIn(escape(warning), auto)
            self.assertIn(escape(warning), render(site, True)[0])

    def test_no_saved_answers(self):
        site = dict(weeks=[], devices={}, questions={})
        self.assertFalse(home_split(site))
        for blind in (False, True):
            html, data, _ = render(site, blind)
            self.assertFalse(data["items"])
            self.assertNotIn('class="sheet"', html)
            self.assertNotIn('id="save"', html)
            self.assertNotIn('id="candidates"', html)

    def test_frozen_data_has_a_direct_comparison_for_each_first_appearance(self):
        site = plates.load(Path(__file__).resolve().parents[1] / "data")
        auto, data, run = render(site)
        blind, public, other = render(site, True)
        self.assertEqual(run, other)
        self.assertEqual(len(public["items"]), len(data["moved"]) + len(data["items"]))
        for item in public["items"]:
            key = "id-" + quote(item["id"], safe="")
            for html in (auto, blind):
                self.assertEqual(html.count(f'id="{key}"'), 1)
                self.assertIn(f'href="#{key}"', html)
                for row in item["rows"][:1] + item["prior"][:1]:
                    slug = quote(row["slug"], safe="")
                    self.assertIn(f'/answers/{slug}#trace-{row["week"]}', html)
                    self.assertIn(plates.GENRANK + "q/" + slug, html)
