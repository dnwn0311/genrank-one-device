"""The licence check against invented register pages. No network."""

from contextlib import redirect_stdout
from copy import deepcopy
import io
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import check_licences as check

DEVICE = dict(slug="22-1", licence="수인 22-1호", kind="혈압계", category="c", questions=["q"], maker="만든 곳",
              company="(주)가나", note="구형은 다른 허가(수인 20-7호)입니다.", plates=[
                  dict(name="가나 HEM-1", model="HEM-1", seller=None, match=["가나 HEM-1"], sources=[]),
                  dict(name="다라 L30", model="Audeo L30·L50", seller="다라", match=["다라 L30"],
                       sources=[dict(title="상품", url="https://example.org")])])


def row(number="수인22-1호", state="정상", day="", model="HEM-1", brand="", company="(주)가나"):
    return dict(ITEM_NO_FULLNAME=number, ITEM_STATE=state, RTRCN_WDRW_DT=day, TYPE_NAME=model,
                BRAND_NAME=brand, ENTP_NAME=company, EXTRA=None)


def page(*rows, total=None):
    return (f'<input id="totSearchCnt" value="{len(rows) if total is None else total}"/>'
            f"<script>var excelItemList = {json.dumps(rows)};\nvar x = [];</script>")


GOOD = {check.CONTROL: [page(row(check.CONTROL))], "수인20-7호": [page(row("수인20-7호"))],
        "수인22-1호": [page(row(), row(model="Audeo L30-R"), row(model="Audeo L50-R"))]}


class CheckTests(unittest.TestCase):
    def run_check(self, pages=None, device=DEVICE, fetch=None):
        pages = GOOD | (pages or {})
        text = io.StringIO()
        data = json.dumps(dict(checkedOn="2026-12-24", devices=[device]))
        with patch.object(check, "fetch", fetch or (lambda number, n: pages[number][n - 1])), \
                patch.object(Path, "read_text", return_value=data), redirect_stdout(text):
            code = check.main([])
        return code, text.getvalue()

    def test_everything_as_stored(self):
        code, text = self.run_check()
        self.assertEqual(code, 0)
        self.assertIn("번호 2개가 모두 적은 대로입니다. 허가 1건", text)

    def test_changes_need_a_person(self):
        rest = [row(model="Audeo L30-R"), row(model="Audeo L50-R")]
        for rows, words in (
                ([row(state="취하", day="2026-12-20")], "식약처 상태가 취하입니다(날짜 2026-12-20"),
                ([row(state="만료(유효기간)", day="2026-12-01")], "식약처 상태가 만료입니다"),
                ([row(model="HEM-1J"), *rest], "HEM-1이(가) 식약처 목록에 없습니다"),
                ([row(), rest[0]], "Audeo L30·L50이(가)"),
                ([row(company="(주)새회사"), *rest], "업체가 (주)가나, (주)새회사입니다"),
                ([], "이 번호가 없습니다"),
                ([row("체외수인22-1호")], "이 번호가 없습니다")):
            with self.subTest(words):
                code, text = self.run_check({"수인22-1호": [page(*rows)]})
                self.assertEqual(code, 1)
                self.assertIn(words, text)

    def test_numbers_in_notes_are_checked(self):
        for rows, words in (([], "수인 20-7호가 식약처 목록에 없습니다"),
                            ([row("수인20-7호", "취하", "2026-01-01")], "수인 20-7호의 상태가 취하입니다")):
            code, text = self.run_check({"수인20-7호": [page(*rows)]})
            self.assertEqual(code, 1)
            self.assertIn(words, text)

    def test_ended_licence_is_fine_only_with_the_same_date(self):
        old = {"수인22-1호": [page(row(state="취하", day="2023-06-20"), row(model="Audeo L30 L50", state="취하", day="2023-06-20"))]}
        self.assertEqual(self.run_check(old, DEVICE | dict(ended="2023년 6월 20일"))[0], 0)
        self.assertEqual(self.run_check(old, DEVICE | dict(ended="2023년 6월 21일"))[0], 1)
        self.assertEqual(self.run_check(device=DEVICE | dict(ended="2023년 6월 20일"))[0], 1)

    def test_a_broken_register_is_never_fine_or_withdrawn(self):
        good = GOOD["수인22-1호"][0]
        for name, bad in {"empty": "", "no list": good.replace("excelItemList", "list"),
                          "no total": good.replace("totSearchCnt", "count"), "field gone": good.replace("ITEM_STATE", "STATE"),
                          "new status": page(row(state="점검")), "rows without total": page(row(), total=0),
                          "total without rows": page(total=3), "other numbers": page(row("수인99-9호"))}.items():
            with self.subTest(name):
                code, text = self.run_check({"수인22-1호": [bad]})
                self.assertEqual(code, 2)
                self.assertIn("나머지는 알 수 없습니다", text)
                self.assertNotIn("취하", text)
                self.assertNotIn("적은 대로", text)

    def test_nothing_found_at_all_is_a_changed_search(self):
        code, text = self.run_check(fetch=lambda number, n: page())
        self.assertEqual(code, 2)
        self.assertIn("검색 방식이 바뀐", text)

    def test_one_empty_reply_is_asked_again(self):
        replies = iter([page()])
        code, _ = self.run_check(fetch=lambda number, n: next(replies, GOOD[number][n - 1])
                                 if number == "수인22-1호" else GOOD[number][n - 1])
        self.assertEqual(code, 0)

    def test_no_connection_and_refusal(self):
        refused = HTTPError("u", 403, "no", {}, None)
        for error, calls, words in ((TimeoutError(), 3, "연결하지 못했습니다"), (refused, 1, "거절했습니다(HTTP 403)")):
            with patch.object(check, "urlopen", side_effect=error) as opened, patch.object(check.time, "sleep") as slept:
                code, text = self.run_check(fetch=check.fetch)
            self.assertEqual((code, opened.call_count), (2, calls))
            self.assertIn(words, text)
            self.assertGreaterEqual(slept.call_args_list[0].args[0], 1)

    def test_time_limit(self):
        with patch.object(check, "LIMIT", -1):
            code, text = self.run_check()
        self.assertEqual(code, 2)
        self.assertIn("0개까지만", text)

    def test_every_page_is_read(self):
        rows = [row(model=f"M{i}") for i in range(10)]
        rest = [row(), row(model="Audeo L30 L50")]
        self.assertEqual(self.run_check({"수인22-1호": [page(*rows, total=12), page(*rest, total=12)]})[0], 0)
        # The register answers with page 1 again when it ignores the page number.
        self.assertEqual(self.run_check({"수인22-1호": [page(*rows, total=12)] * 2})[0], 2)

    def test_a_plate_needs_a_source_or_the_register(self):
        device = deepcopy(DEVICE)
        device["plates"][0].update(model=None, name="마바", match=["마바"])
        self.assertIn("출처도 없습니다", self.run_check(device=device)[1])
        pages = {"수인22-1호": [page(row(brand="마바®"), row(model="Audeo L30 L50"))]}
        self.assertEqual(self.run_check(pages, device)[0], 0)
        device["plates"][0].update(name="가게 마바", match=["가게 마바"], seller="가게")
        self.assertEqual(self.run_check(pages, device)[0], 0)

    def test_the_file_itself(self):
        self.assertEqual(check.validate(json.loads(check.LICENCES.read_text(encoding="utf-8"))), [])
        good = dict(checkedOn="2026-12-24", devices=[DEVICE], outside={"앱": ["글루코"]})
        self.assertEqual(check.validate(good), [])

        def broken(change):
            data = deepcopy(good)
            change(data)
            return "\n".join(check.validate(data))
        first = lambda data: data["devices"][0]
        for change, words in (
                (lambda d: d["devices"].append(deepcopy(DEVICE)), "slug가 겹치거나"),
                (lambda d: first(d)["plates"][1]["match"].append("가나-hem 1"), "에도 있습니다"),
                (lambda d: d["outside"]["앱"].append("다라 (L30)"), "에도 있습니다"),
                (lambda d: d["outside"].update(etc=[]), "모르는 이유"),
                (lambda d: first(d).update(licence="22-1"), "허가번호가 겹치거나"),
                (lambda d: first(d).update(ended="2023-06-20"), "ended 형식"),
                (lambda d: first(d).update(questions=[]), "questions가"),
                (lambda d: first(d).update(maker=""), "빈 항목"),
                (lambda d: first(d).update(plates=[]), "명판이 없습니다"),
                (lambda d: first(d)["plates"][0].pop("seller"), "항목이 다르거나"),
                (lambda d: first(d)["plates"][1]["sources"][0].update(url="javascript:0"), "출처 형식"),
                (lambda d: first(d).pop("company"), "형식이 다릅니다(KeyError"),
                (lambda d: d.update(checkedOn="2999-01-01"), "checkedOn")):
            with self.subTest(words):
                self.assertIn(words, broken(change))


if __name__ == "__main__":
    unittest.main()
