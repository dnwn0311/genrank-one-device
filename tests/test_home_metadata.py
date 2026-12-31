"""Search and sharing should describe only the work available on this home page."""
import json
import re
import unittest
from unittest.mock import patch

import server
import view_home


class HomeMetadataTests(unittest.TestCase):
    def test_research_routes_have_distinct_stable_share_images(self):
        with patch.object(view_home, "home_split", return_value='<a id="weekly-follow">후보</a>'):
            for page, name in (("/", "research"), ("/split", "split"), ("/split/blind", "blind"),
                               ("/split/follow", "follow"), ("/genrank-api", "genrank-api")):
                html = server.render_plates(page, "https://example.org")
                self.assertIn(f'property="og:image" content="https://example.org/static/og-{name}.png"', html)

    def test_weekly_follow_is_described_consistently_without_fixed_dates_or_counts(self):
        follow = '<a id="weekly-follow" href="/split/follow">지난주 후보 추적</a>'
        with patch.object(view_home, "home_split", return_value=follow):
            html = server.render_plates("/", "https://example.org")
        schema = json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>', html, re.S)[1])
        title, desc = schema["name"], schema["description"]
        self.assertIn("의료 AI 평가 후보", title)
        self.assertIn("지난주 후보", title)
        for phrase in ("이번 주", "언급", "GenRank.com API", "허가 자료에 연결된 등록명만"):
            self.assertIn(phrase, desc)
        self.assertNotRegex(desc, r"\d")
        self.assertIn(f"<title>{title}</title>", html)
        self.assertIn(f'property="og:title" content="{title}"', html)
        self.assertIn(f'name="description" content="{desc}"', html)
        self.assertIn(f'property="og:description" content="{desc}"', html)

    def test_missing_follow_link_and_empty_data_keep_fallbacks(self):
        with patch.object(view_home, "home_split", return_value="<section></section>"):
            split = view_home.page(server.PLATES)
        self.assertIn("중복 기기", split["title"])
        blank = view_home.page(dict(server.PLATES, weeks=[], questions={}))
        self.assertIn("허가번호로 다시 세기", blank["title"])
        for page in (split, blank):
            self.assertNotIn("지난주 후보", page["title"] + page["description"])
