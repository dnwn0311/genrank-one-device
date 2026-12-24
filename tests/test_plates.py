"""Counts and sentences on the public pages, from invented answers. No network."""

from copy import deepcopy
from html import unescape
import json
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import plates

WEEKS = ["2026-11-29", "2026-12-06", "2026-12-13", "2026-12-20"]
LICENCES = json.loads((ROOT / "data" / "licences.json").read_text(encoding="utf-8"))


def answer(*names, unknown=0, model="openai/gpt-6-luna", status="ok", week=WEEKS[-1]):
    return dict(week=week, model=model, status=status, version="7.2", total=len(names) + unknown, 
                names=[dict(id=n, slug=n, name=n, rank=i, device="stale", plate="stale") for i, n in enumerate(names, 1)])


class PlatePageTests(unittest.TestCase):
    def site(self, *answers, licences=LICENCES):
        folder = self.enterContext(TemporaryDirectory())
        question = dict(text="질문 <b>", category="products-health-monitors", answers=list(answers))
        for name, data in (("licences", licences), ("answers", dict(weeks=WEEKS, questions={"q": question}))):
            Path(folder, name + ".json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        return plates.load(folder)

    def text(self, site, path):
        html = plates.body(site, path)["html"]
        html = re.sub(r"<(script|template).*?</\1>", " ", html, flags=re.S)
        return re.sub(r"\s+", " ", unescape(re.sub(r"<[^>]+>", " ", html)))

    def head(self, *names, **kw):
        return plates.headline(plates.fold(self.site(answer(*names, **kw))["questions"]["q"]["answers"][0]))

    def test_headline_never_claims_a_shared_number_that_is_not_there(self):
        self.assertEqual(self.head("Dexcom G7", "케어센스 에어", "바로잰 핏"), "이름 3개, 허가번호로 세면 2개")
        self.assertEqual(self.head(unknown=5), "이름 5개, 허가번호를 확인한 이름은 없습니다")
        self.assertEqual(self.head("Dexcom G7", unknown=5), "이름 6개 중 1개의 허가번호를 확인했습니다")
        self.assertEqual(self.head("케어센스 에어", "바로잰 Fit", unknown=1), "이름 3개 중 2개는 허가번호가 같습니다")
        self.assertEqual(self.head("케어센스 에어", "바로잰 Fit", "지씨핏", "GC Fit Pro", unknown=1),
                         "이름 5개 중 4개는 허가번호 2개를 나눠 씁니다")
        self.assertEqual(self.head(), "GenRank.com 자료에 연결된 제품 이름이 없습니다")

    def test_home_counts_only_answers_with_the_two_products_shown(self):
        site = self.site(answer("케어센스 에어", "바로잰 Fit", "Dexcom G7"),
                         answer("지씨핏", "GC Fit Pro", model="a"), answer("지씨핏", "네오첵 혈당케어", model="b"),
                         answer(model="c", status="failed"))
        home = self.text(site, "/")
        self.assertIn("AI가 답한 연속혈당측정기 이름 3개, 허가번호로 세면 2개", home)
        self.assertIn("AI 3곳 중 1곳이 이 두 제품을 함께 답했습니다", home)
        self.assertIn("정상 답변 3건 중 1건이 그랬습니다.", home)
        self.assertIn("정상 답변 3건 중 3건이 허가번호가 같은 제품을 둘 이상 답했습니다", home)
        self.assertIn("AI 3곳 중 3곳이 허가번호가 같은 제품을 둘 이상", self.text(site, "/answers/q"))

    def test_home_example_is_the_short_list_of_two_sellers(self):
        site = self.site(answer("Dexcom G7", "케어센스 에어", "바로잰 핏", model="b"),
                         answer("Dexcom G7", "프리스타일 리브레 2", "케어센스 에어", "바로잰 핏", model="c"),
                         answer("지씨핏", "GC Fit Pro", model="d"))
        _, _, chosen, device = plates.featured(site)
        self.assertEqual((chosen["model"], device), ("b", "23-690"))

    def test_two_spellings_of_one_product_are_not_two_products(self):
        site = self.site(answer("바로잰 Fit", "바로잰 핏"))
        self.assertIsNone(plates.featured(site))
        self.assertIn("겹치는 제품이 없었습니다", self.text(site, "/answers/q"))
        self.assertEqual(self.head("바로잰 Fit", "바로잰 핏", "Dexcom G7"), "이름 2개, 허가번호로 세면 2개")
        self.assertEqual(self.head("바로잰 Fit", "바로잰 핏", unknown=1), "이름 2개 중 1개의 허가번호를 확인했습니다")

    def test_question_page_without_usable_answers_says_so(self):
        site = self.site(answer(status="failed"), answer(status="empty", model="b"))
        page = self.text(site, "/answers/q")
        self.assertIn("정상 답변이 없었습니다", page)
        self.assertNotIn("겹치는 제품이 없었습니다", page)
        self.assertEqual(page.count("이 주에는 정상 답변이 없습니다."), 4)

    def test_corrected_licences_win_over_stored_matches(self):
        fixed = deepcopy(LICENCES)
        old = next(d for d in fixed["devices"] if d["slug"] == "16-4962")
        moved = old["plates"].pop()
        fixed["devices"].append(old | dict(slug="99-1", licence="제인 99-1호", plates=[moved]))
        fixed["devices"] = [d for d in fixed["devices"] if d["slug"] != "23-325"]
        site = self.site(answer("인바디 BP170", "바로잰 HBP170", "Dexcom G7"), licences=fixed)
        self.assertIn("이름 3개 중 2개의 허가번호를 확인했습니다", self.text(site, "/answers/q"))
        self.assertIsNone(plates.featured(site))
        plates.body(site, "/")

    def test_how_much_was_checked_is_shown(self):
        home = self.text(self.site(answer("Dexcom G7", unknown=3), answer("케어센스 에어", "바로잰 Fit", week=WEEKS[0])), "/")
        self.assertIn("이름 6개 중 허가번호를 확인한 3개만", home)
        self.assertIn("이름 4개 중 1개 확인", home)

    def test_withdrawn_licence_and_empty_week_are_said(self):
        site = self.site(answer("케어센스 에어", week=WEEKS[0]))
        self.assertIn("2023년 6월 20일 취하", self.text(site, "/"))
        site["questions"]["health-monitors-best-glucose-2"] = site["questions"].pop("q")
        page = self.text(site, "/licences/23-690")
        self.assertIn("12월 20일 주 답변에서는 이 이름을 찾지 못했습니다", page)
        self.assertIn("정상 답변 1건 중 1건에 나왔습니다", page)

    def test_unknown_fields_are_listed_instead_of_no_difference(self):
        page = self.text(self.site(), "/licences/15-1518")
        self.assertIn("모르는 것 모델명", page)
        self.assertNotIn("다른 것 없습니다", page)

    def test_api_text_is_escaped(self):
        site = self.site(answer("케어센스 에어", "바로잰 Fit", model="x/<img src=x>"))
        for path in ("/", "/answers/q"):
            html = plates.body(site, path)["html"]
            self.assertNotIn("<img", html)
            self.assertNotIn("질문 <b>", html)


if __name__ == "__main__":
    unittest.main()
