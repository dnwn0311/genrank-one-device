"""Questions expose selected fields of saved answers without revealing other API data."""

import json
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory
from unittest import TestCase

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import plates
import view_detail


class AnswerTraceTests(TestCase):
    def setUp(self):
        self.days = ["2026-12-06", "2026-12-13", "2026-12-20", "2026-12-27"]
        self.items = [
            dict(id="B", rank=4, name="베타 핏"),
            dict(id="A", rank=3, name="알파"),
            dict(id="B2", rank=None, name="베타 Fit"),
        ]
        self.question = dict(text="질문 <A>?", category="test", missing=[self.days[0]], answers=[
            dict(week=self.days[1], model="test/one", status="failed", version="7.1", total=0, names=[]),
            dict(week=self.days[2], model="test/one", status="empty", version="7.2", total=0, names=[]),
            dict(week=self.days[3], model="test/one", status="ok", version="7.3", total=4,
                 names=self.items, response_text="PRIVATE_BODY", headers={"Authorization": "PRIVATE_TOKEN"}),
        ])

    def render(self, fetched="2026-12-26T23:40:20+00:00"):
        source = dict(weeks=self.days, fetchedAt=fetched, questions={"test": self.question})
        licences = dict(checkedOn="2026-12-25", devices=[
            dict(slug="23-1", licence="제허 23-1호", plates=[
                dict(name="알파", match=["알파"], model="X-2"),
                dict(name="베타 Fit", match=["베타 Fit", "베타 핏"], model="X-3"),
            ])
        ])
        with TemporaryDirectory() as folder:
            for name, payload in (("answers", source), ("licences", licences)):
                Path(folder, name + ".json").write_text(json.dumps(payload), encoding="utf-8")
            site = plates.load(folder)
        return view_detail.answers(site, "test")["html"]

    def test_every_week_has_a_visible_anchor_and_the_correct_request(self):
        html = self.render()
        self.assertIn("전체 답변 원문은 보관하지 않습니다", html)
        for day in self.days:
            with self.subTest(day=day):
                self.assertIn(f'href="#trace-{day}"', html)
                start = f'<section id="trace-{day}"'
                self.assertEqual(html.count(start), 1)
                before, after = html.split(start)
                self.assertEqual(before.count("<details"), before.count("</details>"))
                section = after.split("</section>")[0]
                self.assertIn(f'GET /api/v2/questions/test/results?language=ko&amp;week={day}', section)
                self.assertIn("자료 파일 갱신 2026-12-27 08:40 KST", section)
                self.assertIn("조회한 시각과 다를 수 있습니다", section)
                self.assertIn("https://www.genrank.com/ko-kr/q/test", section)

    def test_raw_spellings_and_rank_survive_alias_grouping(self):
        section = self.render().split('id="trace-2026-12-27"')[1].split("</section>")[0]
        self.assertIn("측정 방법 v7.3", section)
        self.assertIn("정상 · 등록명 4개 중 3개 연결", section)
        self.assertIn("4위 · 베타 핏</b> · 대표명 베타 Fit", section)
        self.assertIn("순위 미확인 · 베타 Fit", section)
        self.assertEqual(re.findall(r"제품 ID <code>(.*?)</code>", section), ["A", "B", "B2"])
        self.assertIn('href="/licences/23-1">X-2 · 제허 23-1호', section)
        self.assertIn('href="/licences/23-1">X-3 · 제허 23-1호', section)

    def test_missing_failed_and_empty_have_distinct_labels(self):
        html = self.render(None)
        self.assertIn("주간 자료 미수신", html)
        self.assertIn("정상 0건 · 빈 응답 0건 · 실패 1건", html)
        self.assertIn("정상 0건 · 빈 응답 1건 · 실패 0건", html)
        self.assertIn("자료 파일 갱신 시각 미확인", html)
        self.assertIn("측정 방법 미확인", html)

    def test_untrusted_text_is_escaped_and_non_public_fields_are_ignored(self):
        self.items[0]["id"] = "<script>unexpected</script>"
        self.question["answers"][-1]["version"] = "<img>"
        html = self.render("2026-12-26T23:40:20")
        self.assertNotIn("PRIVATE_", html)
        self.assertNotIn("<img>", html)
        self.assertNotIn("<script>", html)
        self.assertIn("&lt;script&gt;unexpected&lt;/script&gt;", html)
        self.assertIn("자료 파일 갱신 시각 미확인", html)
