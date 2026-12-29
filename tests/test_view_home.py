import json
from pathlib import Path
import re
import unittest
from urllib.parse import parse_qs, urlsplit
from html import unescape

import plates
import server
import view_home

ROOT = Path(__file__).resolve().parents[1]


class HomePageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.site = plates.load(ROOT / "data")
        cls.html = plates.body(cls.site, "/")["html"]

    def test_the_form_comes_right_after_the_example(self):
        order = [self.html.index(mark) for mark in ('class="hero"', 'id="mine"', "같은 주, AI",
                                                     'class="band list questions"', 'class="band list alike"',
                                                     "허가번호를 확인한 기기")]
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
        questions = 'class="band list questions"'
        for start, end in (("같은 주, AI", questions), (questions, 'class="band list alike"')):
            section = self.html[self.html.index(start):self.html.index(end)]
            self.assertIn(week, section)
            self.assertIn("genrank.com", section)

    def test_header_opens_the_workbench_before_the_main_content(self):
        html = server.render_plates("/", "https://example.org")
        header = html.split("<header>", 1)[1].split("</header>", 1)[0]
        self.assertIn('href="/#mine"', header)
        self.assertIn('href="/review/baro">연구 작업대</a>', header)

    def test_each_question_links_its_own_source_and_matching_research_only(self):
        cases = {case["slug"]: code for code, case in server.DEMO["cases"].items()}
        index = view_home.question_index(self.site)
        rows = re.findall(r"<li>(.*?)</li>", index, re.S)
        self.assertEqual(len(rows), len(self.site["questions"]))
        self.assertTrue(cases.keys() <= self.site["questions"].keys())
        week = self.site["weeks"][-1]
        for slug in self.site["questions"]:
            with self.subTest(question=slug):
                row, = [row for row in rows if f'href="/answers/{slug}"' in row]
                self.assertIn(f'<time datetime="{week}">{plates.day(week)} 주</time>', row)
                self.assertEqual(re.findall(r'href="https://www.genrank.com/ko-kr/q/([^"]+)"', row), [slug])
                self.assertEqual(re.findall(r'href="/review/([^"]+)"', row), [cases[slug]] if slug in cases else [])
                if slug in cases:
                    self.assertIn(server.CONTENT[cases[slug]]["name"], row)

    def test_example_distinguishes_two_models_from_one_model_with_two_names(self):
        intro = self.html.split('id="mine"', 1)[0]
        self.assertIn("케어센스 에어와 바로잰 Fit은 허가번호가 같아도 모델이 다르고", intro)
        self.assertIn("‘바로잰 Fit’과 ‘바로잰 핏’은 한 모델의 두 등록명", intro)
        self.assertEqual(self.html.count('href="/demo/baro"'), 1)
        self.assertIn('href="/demo/baro"', intro)
        self.assertEqual(view_home.review_example({"devices": {}}), "")
        items = self.site["devices"]["23-690"]["plates"]
        changed = [dict(p, match=[p["name"]]) for p in items]
        self.assertEqual(view_home.review_example({"devices": {"23-690": {"plates": changed}}}), "")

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
