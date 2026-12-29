from pathlib import Path
import sys
from unittest import TestCase

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import build


class CollectionNoticeTests(TestCase):
    def test_only_the_unavailable_feed_gets_a_warning(self):
        for route in ("index.html", "answers/b/index.html", "licences/a/index.html"):
            raw = '<main id="main">자료</main>'
            self.assertIn("새 측정 자료를 받지 못해", build.collection_status(raw, route, "failure", "success"))
            self.assertEqual(raw, build.collection_status(raw, route, "success", "failure"))
        raw = '<main id="main" class="wrap">자료</main>'
        for section in ("review", "questions", "devices", "categories"):
            route = section + "/baro/index.html"
            warn = build.collection_status(raw, route, "success", "failure")
            self.assertTrue(warn.endswith(raw))
            self.assertIn('role="status"', warn)
            self.assertEqual(raw, build.collection_status(raw, route, "failure", "success"))
            self.assertEqual(raw, build.collection_status(raw, route, None, None))

    def test_replay_and_personal_records_never_claim_a_refresh(self):
        raw = '<main id="main">자료</main>'
        for route in ("demo/baro/index.html", "history/index.html", "404.html"):
            self.assertEqual(raw, build.collection_status(raw, route, "failure", "failure"))
