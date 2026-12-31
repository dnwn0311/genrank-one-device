"""The archived comparison and exact source rows must work on the exported site."""
import re
import unittest
from html import unescape
from urllib.parse import unquote

import server
import view_replay
from split_replay import replay


class ReplayViewTests(unittest.TestCase):
    def test_every_candidate_and_past_link_targets_one_api_observation(self):
        pages = {}
        for path in ("/", "/split"):
            page = server.render_plates(path, "")
            for route, anchor in re.findall(r'href="(/answers/[^"#]+)#(obs-[0-9a-f]+)"', page):
                if route not in pages:
                    pages[route] = server.render_plates(unquote(route), "")
                self.assertEqual(pages[route].count(f'id="{anchor}"'), 1, (path, route, anchor))
        if any(x["removed"] for x in replay(server.PLATES)):
            self.assertTrue(pages)

    def test_report_is_absent_from_blind_mode_and_has_no_future_rows(self):
        public = server.render_plates("/split", "")
        blind = server.render_plates("/split/blind", "")
        for text in ('id="history-data"', 'id="past-results"', 'data-history='):
            self.assertNotIn(text, blind)
        for row in replay(server.PLATES):
            self.assertIn(f'id="past-{row["target"]}"', public)
            self.assertIn(f'후보 {row["before"]}개 → {row["after"]}개', public)
            for pair in row["removed"]:
                for item in (pair["now"],pair["past"]):
                    if item:
                        self.assertIn(item["id"], unescape(public))
                        self.assertLessEqual(item["week"], row["target"])

    def test_blank_or_incomplete_snapshots_never_advertise_a_saved_comparison(self):
        self.assertEqual(view_replay.history_view(dict(weeks=[], questions={}, devices={})), "")
        self.assertEqual(view_replay.week_picker({}, {"complete":False}), "")
