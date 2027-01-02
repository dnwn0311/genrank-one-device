"""A missing product needs an address for the entire answer, including zero matches."""
import unittest

from plates import answer_anchor
from view_detail import _trace


class TraceGroupTests(unittest.TestCase):
    def test_each_week_exposes_its_sample_and_folded_answers_with_distinct_targets(self):
        weeks = ["2026-12-20", "2026-12-27"]
        rows = []
        for week in weeks:
            item = dict(id="product", name="A", plate="A", rank=1, device="meter")
            rows.extend([
                dict(week=week, model="Alpha", status="ok", total=1, names=[item]),
                dict(week=week, model="Beta", status="ok", total=8, names=[]),
                dict(week=week, model="Gamma", status="empty", total=0, names=[]),
            ])
        site = dict(weeks=weeks, questions={"q": dict(text="질문", answers=rows)},
                    devices={"meter": dict(licence="L", plates=[dict(name="A", model="M-A")])})
        html = _trace(site, "q")
        for week in weeks:
            section = html.split(f'id="trace-{week}"', 1)[1].split("</section>", 1)[0]
            sample = section.split('<article class="trace-sample"', 1)[1].split("</article>", 1)[0]
            folded = [chunk.split("</details>", 1)[0] for chunk in section.split("<details>")[1:]]
            self.assertEqual(len(folded), 2)
            for model, body in zip(("Alpha", "Beta", "Gamma"), [sample, *folded]):
                anchor = f'id="{answer_anchor(week, model, "")}"'
                self.assertEqual(html.count(anchor), 1)
                self.assertIn(anchor, body)
                self.assertIn(f"<code>{model}</code>", body)
            self.assertIn(f'<li id="{answer_anchor(week, "Alpha", "product")}">', sample)
            self.assertIn("등록명 8개 중 0개 연결", folded[0])
            self.assertIn("빈 응답", folded[1])
