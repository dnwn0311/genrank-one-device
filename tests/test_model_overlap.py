"""The home page counts answers, not product names or pairs of models."""

from pathlib import Path
import unittest

import plates


def device(number, **models):
    return dict(licence=number, plates=[dict(name=name, model=model) for name, model in models.items()])


WEEKS = ["2026-12-27", "2027-01-03"]
DEVICES = {
    "a": device("제허 26-1호", x="M-1", y="M-2", z="M-3", alias="m 1", blank=None, family="M-1·M-2"),
    "b": device("제허 26-2호", x="B", y="B", z="C", blank=""),
    "c": device(None, x="C", y="D"),
}


def answer(*items, status="ok", week=WEEKS[0]):
    names = [dict(device=slug, plate=name, name=name, rank=i) for i, (slug, name) in enumerate(items)]
    return dict(names=names, total=len(names), week=week, status=status)


def render(*answers):
    question = dict(text="기기 <가> & 나", answers=answers)
    return plates.model_overlap(dict(weeks=WEEKS, devices=DEVICES, questions={"check": question}))


class ModelOverlapTests(unittest.TestCase):
    def test_an_answer_counts_once_even_with_three_models_and_two_shared_licences(self):
        html = render(
            answer(("a", "x"), ("a", "y"), ("a", "z"), ("b", "x"), ("b", "z")),
            answer(("a", "x"), ("a", "alias"), ("b", "x"), ("b", "y")),
            answer(("a", "x"), ("a", "blank"), ("b", "x"), ("b", "y")),
            answer(("a", "x"), ("a", "y"), ("a", "blank"), ("b", "x"), ("b", "blank")),
        )
        self.assertIn("AI 답변 4건 중 2건", html)
        self.assertIn("모델명 다름 2건 · 같음 1건 · 확인 부족 1건", html)
        self.assertIn("M-1 / M-2 / M-3", html)
        self.assertIn('href="/licences/b"', html)

    def test_only_distinct_products_on_a_verified_number_in_a_valid_answer_count(self):
        pair = (("a", "x"), ("a", "y"))
        html = render(answer(*pair), answer(*pair, week=WEEKS[-1]), answer(*pair, status="failed"),
                      answer(*pair, week="2026-12-20"), answer(("a", "x"), ("a", "x")),
                      answer(("a", "x"), ("b", "x")), answer(("c", "x"), ("c", "y")), answer())
        self.assertIn("정상 답변 6건", html)
        self.assertIn("AI 답변 2건 중 2건", html)
        self.assertIn("2026년 12월 27일 주부터 2027년 1월 3일 주까지", html)
        self.assertIn('href="https://www.genrank.com/ko-kr/q/check"', html)
        self.assertIn("기기 &lt;가&gt; &amp; 나", html)
        self.assertEqual(html.count("M-1 / M-2"), 1)

    def test_missing_or_multiple_codes_do_not_establish_different_models(self):
        html = render(answer(("a", "x"), ("a", "blank")), answer(("a", "x"), ("a", "family")))
        self.assertNotIn("모델명이 다릅니다", html)
        self.assertIn("모델명 다름 0건 · 같음 0건 · 확인 부족 2건", html)
        self.assertNotIn("M-1·M-2", html)

    def test_empty_period_has_no_finding(self):
        self.assertEqual(render(), "")
        self.assertEqual(render(answer(("a", "x"))), "")
        self.assertEqual(plates.model_overlap(dict(weeks=[], questions={}), "<p>예시</p>"), "<p>예시</p>")

    def test_live_home_links_every_contributing_question_without_fixing_a_week(self):
        site = plates.load(Path(__file__).resolve().parents[1] / "data")
        home = plates.body(site, "/")["html"]
        html = home.partition('<section class="model-overlap list">')[2].partition("</section>")[0]
        for slug in site["questions"]:
            hits, _ = plates.pair_count(site, slug, every_week=True)
            self.assertEqual(html.count(f'href="{plates.GENRANK}q/{slug}"'), int(hits > 0))
