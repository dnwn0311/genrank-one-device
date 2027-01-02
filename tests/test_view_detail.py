"""Licence, question and about pages: what a visitor from a search reads first. No network."""

from html import unescape
import json
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from urllib.parse import parse_qs, unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import plates
import public_pages
import server
import view_detail

WEEKS = ["2026-11-29", "2026-12-06", "2026-12-13", "2026-12-20"]


def device(slug, licence, *items, **more):
    return dict(slug=slug, licence=licence, kind="혈압계", category="products-health-monitors", questions=["q"], maker="가나",
                plates=[dict(name=n, model=m, seller=s, match=[n], sources=[]) for n, m, s in items]) | more


def answer(*names, unknown=0, model="a", status="ok", week=WEEKS[-1]):
    found = [dict(name=n, slug=n, id=n, rank=i, device=d, plate=n) for i, (d, n) in enumerate(names, 1)]
    return dict(week=week, model=model, status=status, version="1", total=len(found) + unknown, names=found)


def site(*devices, answers=()):
    return dict(checkedOn="2026-12-24", devices={d["slug"]: d for d in devices}, weeks=WEEKS,
                questions={"q": dict(text="질문 <b>?", category="products-health-monitors", answers=list(answers))})


ONE = device("1-1", "제인 21-1111호", ("하나", "M1", "판매1"), note="이름이 비슷한 둘은 제인 22-2222호, 목록에 없는 것은 체외 수허 18-51호입니다. 이 번호는 제인 21-1111호입니다.")
TWO = device("2-2", "제인 22-2222호", ("둘 <A>", "M2", "판매1"), ("둘 B", "M3", "판매2"))
THREE = device("3-3", "수허 23-333호", ("셋 가", "M4", "판매1"), ("셋 나", "M4", "판매1"), ("셋 다", None, "판매3"), kind="체온계")


def text(html):
    html = re.sub(r"<script.*?</script>", " ", html, flags=re.S)
    return re.sub(r"\s+", " ", unescape(re.sub(r"<[^>]+>", " ", html)))


class LicencePageTests(unittest.TestCase):
    def page(self, target, *answers, devices=(ONE, TWO, THREE)):
        return view_detail.licence(site(*devices, answers=answers), target)

    def test_first_lines_say_what_the_names_share_and_what_differs(self):
        self.assertIn("확인한 이름은 하나입니다. 식약처 기록에는 다른 이름이 더 있을 수 있습니다.", text(self.page("1-1")["html"]))
        self.assertIn("이름 2개의 식약처 허가번호가 같습니다. 모델명, 파는 곳이 다릅니다.", text(self.page("2-2")["html"]))
        three = text(self.page("3-3")["html"])
        self.assertIn("이름 3개의 식약처 허가번호가 같습니다. 파는 곳이 다릅니다. 모델명을 확인하지 못한 이름이 있습니다.", three)
        same = device("4-4", "제허 24-444호", ("넷 가", "M", "S"), ("넷 나", "M", "S"))
        self.assertIn("허가번호가 같습니다. 모델명과 파는 곳도 같습니다.", text(self.page("4-4", devices=(same,))["html"]))

    def test_withdrawn_licence_is_said_before_the_plate(self):
        html = self.page("1-1", devices=(ONE | dict(ended="2023년 6월 20일"),))["html"]
        self.assertLess(html.index("2023년 6월 20일 취하"), html.index('class="stage"'))
        listed = self.page("2-2", devices=(ONE | dict(ended="2023년 6월 20일"), TWO))["html"]
        self.assertIn("제인 21-1111호 취하</span>", listed)

    def test_three_names_can_be_chosen_and_are_readable_without_a_script(self):
        page = self.page("3-3")
        # The two that differ most are shown first, so the seller difference is visible at once.
        self.assertEqual(re.findall(r'<article class="plate \w+"><h3>(.*?)</h3>', page["html"]), ["셋 가", "셋 다"])
        first, second = re.findall(r"<select.*?</select>", page["html"], re.S)
        for select, chosen, other in ((first, "셋 가", "셋 다"), (second, "셋 다", "셋 가")):
            self.assertEqual(re.findall(r"<option[^>]* selected>(.*?)<", select), [chosen])
            self.assertEqual(re.findall(r"<option[^>]* disabled>(.*?)<", select), [other])
        listed = text(page["html"].split("이 번호로 확인한 이름 3개")[1])
        for name in ("셋 가 모델명 M4 · 파는 곳 판매1", "셋 나 모델명 M4", "셋 다 모델명 확인하지 못함 · 파는 곳 판매3"):
            self.assertIn(name, listed)
        for target in ("1-1", "2-2"):
            self.assertNotIn("<select", self.page(target)["html"])
        self.assertIn(".pick{display:none", (ROOT / "page.html").read_text(encoding="utf-8").split("<noscript>")[1])

    def test_licence_numbers_in_a_note_become_links_and_link_back(self):
        html = self.page("1-1")["html"]
        links = dict(re.findall(r'<a class="number" href="([^"]*)">(.*?)</a>', html))
        self.assertEqual(links.pop("/licences/2-2"), "제인 22-2222호")
        (url, number), = links.items()
        self.assertEqual(number, "체외 수허 18-51호")
        self.assertEqual(parse_qs(urlsplit(unescape(url)).query)["itemNoFullname"], ["체외수허18-51호"])
        self.assertIn('href="/licences/1-1"', self.page("2-2")["html"].split("헷갈리기 쉬운 다른 허가번호")[1].split("</section>")[0])

    def test_a_regional_number_is_never_cut_to_another_number(self):
        plain = device("13-280", "제신 13-280호", ("가", None, None))
        region = device("k13-280", "경인제신 13-280호", ("나", None, None))
        noted = device("9-9", "제인 29-9999호", ("다", None, None), note="경인제신 13-280호와 서울 수신 14-2475호는 다른 기기입니다.")
        html = self.page("9-9", devices=(plain, region, noted))["html"]
        found = dict(re.findall(r'<a class="number" href="([^"]*)">(.*?)</a>', html))
        self.assertEqual(found.pop("/licences/k13-280"), "경인제신 13-280호")
        self.assertEqual(list(found.values()), ["서울 수신 14-2475호"])
        self.assertNotIn("/licences/13-280", html.split("헷갈리기 쉬운")[1].split("</section>")[0])

    def test_each_question_has_its_week_its_counts_and_its_source(self):
        html = self.page("2-2", answer(("2-2", "둘 B"), unknown=2), answer(("1-1", "하나"), model="b"),
                         answer(("2-2", "둘 <A>"), week=WEEKS[0]), answer(status="failed", model="c"))["html"]
        found = text(html)
        self.assertIn("12월 20일 주에는 AI 2곳 중 1곳이 이 허가번호의 제품을 하나 이상 답했습니다. 답에 적힌 이름: 둘 B.", found)
        self.assertIn("최근 4주 정상 답변 3건 중 2건에 나왔습니다.", found)
        self.assertIn(plates.GENRANK + "q/q", html)
        self.assertIn("AI 답변에서는 아직 찾지 못했습니다", text(self.page("3-3", answer(("1-1", "하나")))["html"]))

    def test_the_next_step_carries_the_name_and_a_correction_names_the_page(self):
        html = self.page("2-2")["html"]
        name = re.search(r'href="/\?a=([^"#]*)#mine"', html)[1]
        self.assertEqual(unquote(name), "둘 <A>")
        issue = urlsplit(unescape(re.search(r'href="(https://github\.com/[^"]*/issues/new[^"]*)"', html)[1]))
        self.assertEqual(parse_qs(issue.query)["title"], ["[정정] 제인 22-2222호 둘 <A>, 둘 B"])
        self.assertNotIn("<A>", html)


class QuestionPageTests(unittest.TestCase):
    def page(self, *answers):
        return view_detail.answers(site(ONE, TWO, THREE, answers=answers), "q")

    def test_finding_and_checked_share_come_before_the_answers(self):
        html = self.page(answer(("2-2", "둘 <A>"), ("2-2", "둘 B"), ("1-1", "하나"), unknown=2), answer(("1-1", "하나"), model="b"))["html"]
        top = text(html.split("</section>")[0])
        self.assertIn("AI 2곳 중 1곳이 허가번호가 같은 제품을 둘 이상 답했습니다.", top)
        self.assertIn("더하면 6개이고, 그중 허가번호를 확인한 4개만 셌습니다. 나머지에도 겹치는 제품이 있을 수 있습니다.", top)
        self.assertIn("둘 <A>, 둘 B 제인 22-2222호", top)
        self.assertNotIn("나머지에도", text(self.page(answer(("1-1", "하나")))["html"]))

    def test_only_the_older_weeks_are_folded(self):
        html = self.page(answer(("1-1", "하나")), answer(("2-2", "둘 <A>"), ("2-2", "둘 B"), week=WEEKS[1]))["html"]
        newest, older = html.split("이전 3주의 답")
        self.assertNotIn("<details", newest)
        self.assertEqual(re.findall(r"<summary><h3>(.*?)</h3><span>(.*?)</span>", older),
                         [("12월 13일 주", "정상 답변 없음"), ("12월 6일 주", "AI 1곳 중 1곳"), ("11월 29일 주", "정상 답변 없음")])
        self.assertNotIn("<details open", older)


    def test_a_week_that_was_not_received_is_not_called_empty(self):
        data = site(ONE, TWO, THREE, answers=[answer(("1-1", "하나"), week=WEEKS[0])])
        data["questions"]["q"]["missing"] = [WEEKS[-1], WEEKS[1]]
        html = view_detail.answers(data, "q")["html"]
        self.assertIn("이 주의 답변은 아직 받지 못했습니다.", text(html.split("</section>")[0]))
        self.assertEqual(re.findall(r"<summary><h3>(.*?)</h3><span>(.*?)</span>", html),
                         [("12월 13일 주", "정상 답변 없음"), ("12월 6일 주", "받지 못함"), ("11월 29일 주", "겹침 없음")])
        self.assertEqual(text(html).count("이 주에는 정상 답변이 없습니다."), 1)
        found = text(view_detail.licence(data, "1-1")["html"])
        self.assertIn("12월 20일 주의 답변은 아직 받지 못했습니다.", found)
        self.assertNotIn("이 이름을 찾지 못했습니다", found)

    def test_equal_counts_do_not_make_equal_descriptions(self):
        data = site(ONE, answers=[answer(("1-1", "하나"))])
        data["questions"]["r"] = data["questions"]["q"] | dict(text="다른 질문")
        self.assertNotEqual(*(view_detail.answers(data, slug)["description"] for slug in ("q", "r")))


class AboutPageTests(unittest.TestCase):
    def test_numbers_come_from_the_data(self):
        page = view_detail.about(site(ONE, TWO, THREE, answers=[answer(("1-1", "하나"), unknown=1234), answer(status="failed", model="b")]))
        found = text(page["html"])
        for part in ("질문 1개의 정상 답변 1건", "허가 3건과 이름 6개", "2026년 12월 24일", "1,235개이고, 허가번호를 확인한 것은 1개", "나머지 1,234개"):
            self.assertIn(part, found)

    def test_register_is_named_as_a_source_only_when_it_is_there(self):
        file = Path(self.enterContext(TemporaryDirectory()), "index.json")
        with patch.object(view_detail, "REGISTER", file):
            self.assertNotIn("공공데이터포털", view_detail.about(site(ONE))["html"])
            file.write_text(json.dumps(dict(checkedOn="2027-01-03", count=12345)))
            found = text(view_detail.about(site(ONE))["html"])
        self.assertIn("받은 12,345건이고, 2027년 1월 3일에 받았습니다.", found)

    def test_works_before_the_first_answers(self):
        empty = site(ONE) | dict(weeks=[], questions={})
        self.assertIn("아직 받은 답변이 없습니다.", text(view_detail.about(empty)["html"]))
        view_detail.licence(empty, "1-1")

    def test_what_it_says_about_the_browser_is_true(self):
        """/about says that only the first field is kept and that nothing goes to another site."""
        scripts = {p.name: p.read_text(encoding="utf-8") for p in (ROOT / "static").glob("*.mjs")}
        # app.mjs is the research workbench, which /about describes on its own.
        public = "".join(code for name, code in scripts.items() if name != "app.mjs")
        self.assertEqual(set(re.findall(r"(?:local|session)Storage\.setItem\(\s*'(\w+)'", public)), {"mine"})
        for name, code in scripts.items():
            self.assertNotRegex(code, r"sendBeacon|XMLHttpRequest|document\.cookie|fetch\(\s*[`'\"]https?:", name)
        self.assertNotRegex((ROOT / "page.html").read_text(encoding="utf-8"), r'<script[^>]*src="https?:')


class RealDataTests(unittest.TestCase):
    """Every page of the published data, as the server sends it."""

    @classmethod
    def setUpClass(cls):
        cls.pages = {path: server.render_plates(path, "https://example.org") for path in public_pages.routes(server.PLATES)}

    def test_titles_descriptions_and_headings(self):
        titles, descriptions = set(), set()
        for path, html in self.pages.items():
            with self.subTest(path=path):
                title, description = (unescape(re.search(p, html)[1]) for p in (r"<title>(.*?)</title>", r'name="description" content="(.*?)"'))
                titles.add(title)
                descriptions.add(description)
                self.assertGreater(len(description), 40)
                self.assertEqual(len(re.findall(r"<h1\b", html)), 1)
                levels = [int(n) for n in re.findall(r"<h(\d)\b", re.sub(r"<template.*?</template>", "", html, flags=re.S))]
                if path != "/":
                    self.assertTrue(all(b <= a + 1 for a, b in zip(levels, levels[1:])), levels)
        self.assertEqual((len(titles), len(descriptions)), (len(self.pages), len(self.pages)))

    def test_every_licence_and_name_can_be_read_on_its_page(self):
        for slug, d in server.PLATES["devices"].items():
            with self.subTest(slug=slug):
                self.assertTrue(view_detail.NUMBER.fullmatch(d["licence"]), "a new form of number needs a look at NUMBER")
                found = text(self.pages["/licences/" + slug])
                for name in [d["licence"], *(p["name"] for p in d["plates"])]:
                    self.assertIn(name, found)

    def test_internal_links_exist(self):
        known = set(public_pages.routes(server.PLATES))
        for path, html in self.pages.items():
            for link in re.findall(r'href="(/[^"]*)"', html):
                route = unquote(urlsplit(link).path)
                if route.startswith(("/licences/", "/answers/", "/about")):
                    self.assertIn(route, known, path)

    def test_a_page_without_a_picture_uses_the_common_one(self):
        with patch.object(server, "HERE", ROOT / "no-such-folder"):
            html = server.render_plates("/licences/23-690", "https://example.org")
        self.assertIn('property="og:image" content="https://example.org/static/og-plates.png"', html)
        self.assertTrue((ROOT / "static/og-plates.png").exists())


class PictureTests(unittest.TestCase):
    def test_question_pictures_do_not_go_stale_when_the_weekly_counts_change(self):
        sys.path.insert(0, str(ROOT / "og"))
        self.addCleanup(sys.path.remove, str(ROOT / "og"))
        import render
        before = render.cards(site(ONE, TWO, answers=[answer(("1-1", "하나"))]))
        after = render.cards(site(ONE, TWO, answers=[answer(("2-2", "둘 B"), ("2-2", "둘 <A>"), unknown=9)]))
        self.assertEqual(before, after)
        self.assertEqual(set(before), {"1-1", "2-2", "q-q", "plates"})
        self.assertNotIn("<A>", "".join(before.values()))


if __name__ == "__main__":
    unittest.main()
