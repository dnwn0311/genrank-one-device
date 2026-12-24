import json
from pathlib import Path
import re
import unittest
from urllib.parse import parse_qs, urlsplit
from html import unescape

import plates

ROOT = Path(__file__).resolve().parents[1]


class HomePageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.site = plates.load(ROOT / "data")
        cls.html = plates.body(cls.site, "/")["html"]

    def test_the_form_comes_right_after_the_example(self):
        order = [self.html.index(mark) for mark in ('class="hero"', 'id="mine"', "같은 주, AI", "질문 ", 'class="band list alike"', "허가번호를 확인한 기기")]
        self.assertEqual(order, sorted(order))

    def test_everything_the_script_looks_for_is_there(self):
        script = (ROOT / "static/compare.mjs").read_text(encoding="utf-8")
        for name in set(re.findall(r"\$\('(\w+)'\)", script)):
            self.assertIn(f'id="{name}"', self.html)
        for name in ("data-compare", "data-keep", "data-warn", "data-wait", "data-swap", "data-official",
                     'data-clear="a"', 'data-clear="b"', 'name="a"', 'name="b"', 'name="na"', 'name="nb"'):
            self.assertEqual(self.html.count(name), 1, name)

    def test_the_places_other_pages_link_to_exist(self):
        for name in ("mine", "answer", "licences"):
            self.assertEqual(self.html.count(f'id="{name}"'), 1, name)

    def test_the_form_works_as_a_plain_link_without_the_script(self):
        self.assertIn('action="#mine"', self.html)
        self.assertNotIn('method="post"', self.html.lower())

    def test_every_measured_number_names_its_week_and_source(self):
        week = plates.day(self.site["weeks"][-1])
        for start, end in (("같은 주, AI", "질문 "), ("질문 ", 'class="band list alike"')):
            section = self.html[self.html.index(start):self.html.index(end)]
            self.assertIn(week, section)
            self.assertIn("genrank.com", section)

    def test_lookalike_links_open_two_different_numbers(self):
        listed = {p["name"]: d["licence"] for d in self.site["devices"].values() for p in d["plates"]}
        section = self.html[self.html.index('class="band list alike"'):]
        links = [parse_qs(urlsplit(unescape(url)).query) for url in re.findall(r'href="(/\?[^"]+)#answer"', section)]
        self.assertEqual(len(links), 3)
        for link in links:
            self.assertNotEqual(listed[link["a"][0]], listed[link["b"][0]])

    def test_the_page_data_is_what_the_matcher_reads(self):
        data = json.loads(re.search(r'id="devices">(.*?)</script>', self.html)[1])
        self.assertEqual(len(data), len(self.site["devices"]))
        self.assertIn("ended", next(d for d in data if d["slug"] == "14-897"))


if __name__ == "__main__":
    unittest.main()
