"""The status panel describes the stored snapshot without a network request."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from collection_health import summary, versions


def sample():
    dates = ["2026-12-06", "2026-12-13", "2026-12-20", "2026-12-27"]
    rows = [dict(week=w, model=model, status="ok", version=f"7.{i}")
            for i, w in enumerate(dates) for model in ("A", "B")]
    return dict(weeks=dates, fetchedAt="2026-12-26T23:40:20+00:00",
                questions={"meter-2": dict(answers=rows, text="혈압계?")})


class HealthTests(unittest.TestCase):
    def test_ordered_versions_and_snapshot_time(self):
        site = sample()
        site["questions"]["meter-2"]["answers"].reverse()
        self.assertEqual(versions(site), "7.0 → 7.1 → 7.2 → 7.3")
        html = summary(site, True)
        self.assertIn("측정 방법 7.0 → 7.3 변경", html.split("<details>")[0])
        self.assertIn("정상 8건 · 빈 답변 0건 · 실패 0건", html)
        self.assertIn("2026-12-27 08:40 KST", html)
        self.assertIn("05:17", html)
        self.assertNotIn("비교를 보류", html)

    def test_missing_units_are_not_counted_as_failed_answers(self):
        site = sample()
        question = site["questions"]["meter-2"]
        question["answers"][0]["status"] = "empty"
        question["answers"][2]["status"] = "failed"
        question["answers"] = question["answers"][:-2]
        question["missing"] = site["weeks"][-1:]
        html = summary(site, False)
        self.assertIn("정상 4건 · 빈 답변 1건 · 실패 1건 · 미수집 1건", html)
        self.assertIn('href="/answers/meter-2#trace-2026-12-27"', html)
        self.assertIn('href="/continuity"', html)
        self.assertIn("비교를 보류", html)
        for row in question["answers"]:
            row["status"] = "empty"
        self.assertIn("정상 답변이 없습니다.", summary(site, False))

    def test_incompatible_panel_and_unchanged_method(self):
        site = sample()
        rows = site["questions"]["meter-2"]["answers"]
        for row in rows:
            row["version"] = "7.0"
        rows[-1]["model"] = "C"
        html = summary(site, False)
        self.assertIn("참여한 AI가 다릅니다", html)
        self.assertNotIn("변경", html)

    def test_unknown_and_malformed_values_do_not_make_links(self):
        self.assertIn("측정 방법 미확인", summary({}, False))
        site = sample()
        q = site["questions"].pop("meter-2")
        site["questions"]["../unsafe"] = q
        site["fetchedAt"] = "2026-12-27T01:00:00"
        site["weeks"].append("<script>")
        q["answers"][0].update(version="<script>", status="failed")
        q["text"] = "<script>"
        html = summary(site, False)
        self.assertIn("시각 미확인", html)
        self.assertNotIn("<script>", html)
        self.assertNotIn("unsafe", html)
