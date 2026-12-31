"""The public page and both verification commands must point at the production client."""
from hashlib import sha256
from html import unescape
import json
import os
from pathlib import Path
import re
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import collect
import data_service
import discovery
import genrank_api
import server
import view_api


class ProofTests(unittest.TestCase):
    def test_same_sender_and_visible_source(self):
        for module in (collect, data_service, discovery):
            self.assertIs(module._get, genrank_api._get)
        private = 'grk_' + 'unit_test_never_print'
        with patch.dict(os.environ, {"GENRANK_API_KEY": private, "GENRANK_SOURCE_REVISION": "local"}), \
                patch.object(genrank_api, "HTTPSConnection", side_effect=AssertionError("network")):
            page = unescape(server.render_plates("/genrank-api", "https://example.org"))
            self.assertNotIn(private, page)
            self.assertNotIn("blob/main/", page)
            # The dated, captured run is the only place that can claim HTTP success.
            before, run = page.split('<section id="run"', 1)
            archive, after = run.split("</section>", 1)
            self.assertNotIn("HTTP 200", before + after)
            self.assertIn("2026-12-31T11:34:31+09:00", before)
            self.assertIn("실시간 인증 상태는 표시하지 않습니다", before)
            self.assertIn("HTTP 200", archive)
            self.assertIn(genrank_api.GENRANK_API_BASE, page)
            self.assertIn('conn.request("GET", url', page)
            self.assertIn('"Authorization": "Bearer " + key', page)
            self.assertIn('runs = _fetch(key, "runs"', page)
            self.assertIn('payload = _fetch(key, f"questions/{slug}/results"', page)
            self.assertIn('entities = row["entities"]', page)
            self.assertIn("verify_genrank.py --live", page)
            self.assertNotIn("210–210", page)
            self.assertIn('href="/genrank-api"', server.render_plates("/", "https://example.org"))

    def test_evidence_is_visible_without_github_or_javascript(self):
        repo = "https://github.com/dnwn0311/genrank-one-device"
        run = repo + "/actions/runs/52887281110"
        sha = "7e7a1ac3b9543a37b0c36afbfc44e781433e0563"
        ref = repo + "/blob/" + sha + "/"
        page = unescape(server.render_plates("/genrank-api", ""))
        home = server.render_plates("/", "")
        readme = (view_api.ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn(f'href="{run}"', home.split('id="mine"')[0])
        self.assertIn("GenRank API 검증 기록", home)
        for link in (run, run + "/job/163730452914", repo + "/commit/" + sha,
                     ref + "genrank_api.py#L32-L41", ref + "collect.py#L144-L174",
                     ref + "verify_genrank.py#L120-L138", ref + "data/answers.json",
                     ref + "data/licences.json", ref + "split_followup.py",
                     ref + ".github/workflows/verify-qualification.yml#L16-L73"):
            self.assertIn(f'href="{link}"', page)
            self.assertIn(f"({link})", readme)
        self.assertNotIn("verify_pressure.py", page + readme)
        self.assertNotIn("52691296534", page + home)
        self.assertNotIn("52880316711", page + home + readme)
        self.assertIn("docs/genrank-run-52887281110.txt", readme)
        lines = (view_api.ROOT / "docs/genrank-run-52887281110.txt").read_text(encoding="utf-8").splitlines()
        self.assertIn("\n".join(lines), page)
        self.assertEqual(len(lines), 26)
        self.assertEqual(lines[0], "Verified checkout " + sha)
        self.assertIn("Ran 10 tests", lines[1])
        self.assertEqual(lines[2:6], ["OK", "# tests 3", "# pass 3", "# fail 0"])
        self.assertEqual(len([s for s in lines if s.endswith("HTTP 200")]), 5)
        for num, (date, end, length, count, ids, models, missing) in enumerate((
                ("20", "27", 1, 20, 7, 1, 12), ("20", "27", 2, 14, 5, 0, 9),
                ("13", "20", 1, 26, 8, 2, 16))):
            self.assertEqual(lines[6+num], f"2026-12-{date} → 2026-12-{end} · 이전 {length}주 기준 · "
                             f"후보 {count}개 · 같은 ID {ids} · 다른 ID 같은 모델 {models} · "
                             f"표본 미확인 {missing} · 보류 0")
            self.assertIn(f"<strong>{ids+models}/{count}</strong>", page)
        self.assertIn("저장된 13개 질문", page)
        self.assertIn("JH-DW5A", page)
        self.assertNotRegex("\n".join(lines), r"(?i)grk_|bearer|authorization|api_key")
        lines = [lines[0], *lines[9:]]
        self.assertEqual(lines[1], "GenRank.com · 2026-12-31 02:34:31 UTC")
        self.assertEqual(lines[2], "실시간 대조 · " + view_api.QUESTION)
        self.assertEqual(lines[7], "GET /api/v2/runs?language=ko&scope=national&weeks=26 · HTTP 200")
        for i, counts in enumerate(("17/20", "13/19", "14/24", "17/27")):
            date = f"2026-12-{6+i*7:02}"
            self.assertEqual(lines[3+i], f"{date} 저장본 · 정상 6 · 빈 응답 0 · 실패 0 · 허가 연결 {counts}회")
            self.assertEqual(lines[8+i], f"GET /api/v2/questions/{view_api.QUESTION}/results?language=ko"
                                         f"&week={date} · HTTP 200")
            self.assertIn(counts, readme)
        self.assertEqual(lines[-3], "대조 후 후보 수 · 5 → 2 → 1")
        self.assertIn("실시간 일치 · 혈압계 질문 1개 · 4주 · AI 응답 24건", lines[-2])
        self.assertEqual(lines[-1], "Stored answers and licence catalogue unchanged")
        self.assertNotRegex("\n".join(lines), r"(?i)grk_|bearer|authorization|api_key")
        for text in (readme, page):
            self.assertIn("61회", text)
            self.assertIn("29회", text)
            self.assertIn("5개 → 2개 → 1개", text)

    def test_tracking_is_separate_from_the_live_question(self):
        from copy import deepcopy
        import view_followup
        # Both CI fixtures and the real snapshot should detect even a one-rank change elsewhere.
        site = deepcopy(server.PLATES)
        def digest(data):
            return sha256(json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
        key = view_api.QUESTION
        full = digest([site["weeks"], site["questions"], site["devices"]])
        bp = digest([key, site["weeks"], site["questions"][key]])
        with patch.object(view_api, "CHECKED_PANEL", full), patch.object(view_api, "CHECKED_QUESTION", bp):
            doc = view_api.page(site)["html"]
            self.assertIn('/split/follow#w2026-12-20-1.model', doc)
            with patch.object(view_api, "CHECKED_TRACKING", "0" * 64):
                self.assertNotIn('/split/follow#w', view_api.page(site)["html"])
            name = next(n for slug,q in site["questions"].items() if slug != key
                        for r in q["answers"] for n in r["names"] if n.get("rank"))
            name["rank"] += 1
            self.assertTrue(view_api._same_question(site))
            self.assertFalse(view_api.same_tracking(site))
            doc = view_api.page(site)["html"]
            self.assertIn("검증 당시 저장본과 같습니다", doc)
            self.assertIn("현재 자료나 추적 코드가 검증 당시와 다릅니다", doc)
            self.assertNotIn("/split/follow#w", doc)
            self.assertNotIn("세 구간 검산 기록", view_followup.page(site)["html"])
            self.assertIn("8/20", doc)

    def test_changed_code_or_log_does_not_get_original_attestation(self):
        with patch.object(view_api, "CHECKED_CODE", "0" * 64):
            page = view_api.page(server.PLATES)["html"]
            self.assertIn("코드가 검증한 버전과 다릅니다", page)
            self.assertNotIn("세 파일은 검증한 버전과 같습니다", page)
        with patch.object(view_api, "CHECKED_LOG", "0" * 64):
            with self.assertRaises(ValueError):
                view_api._history(True)

    def test_product_links_land_on_observations(self):
        page = view_api.page(server.PLATES)["html"]
        rows = re.findall(r'href="(/answers/[^"#]+)#(obs-[a-f0-9]+)"', page)
        self.assertTrue(rows)
        for path, anchor in rows:
            self.assertIn(f'id="{anchor}"', server.render_plates(path, ""))

    def test_new_data_does_not_inherit_the_archive_result(self):
        # Simulate a later data refresh that changes rank but preserves all counts and weeks.
        saved = json.loads((view_api.ROOT / "tests/fixtures/answers.json").read_text(encoding="utf-8"))
        question = saved["questions"][view_api.QUESTION]
        site = dict(weeks=saved["weeks"], questions={view_api.QUESTION: question}, devices={})
        digest = sha256(json.dumps([view_api.QUESTION, site["weeks"], question], ensure_ascii=False,
                                   sort_keys=True, separators=(",", ":")).encode()).hexdigest()
        self.assertFalse(view_api._same_question(site))
        with patch.object(view_api, "CHECKED_QUESTION", digest):
            self.assertIn("24/24", view_api.shortcut(site))
            self.assertIn("검증 당시 저장본과 같습니다", view_api.page(site)["html"])
            question["answers"][0]["names"][0]["rank"] += 1
            self.assertNotIn("24/24", view_api.shortcut(site))
            changed = view_api.page(site)["html"]
            self.assertIn("검증 당시와 다릅니다", changed)
            self.assertNotIn("검증 당시 저장본과 같습니다", changed)
            self.assertNotIn("매주 6건", changed)
            self.assertIn(view_api.RUN, changed)

    def test_ci_links_match_build_source_and_real_week(self):
        rev = "ab" * 20
        with patch.dict(os.environ, {"GENRANK_SOURCE_REVISION": rev}):
            page = server.render_plates("/genrank-api", "")
        matches = re.findall('/blob/' + rev + r'/(\w+\.py)#L(\d+)-L(\d+)', page)
        self.assertEqual([x[0] for x in matches], ["genrank_api.py"] + ["collect.py"] * 3)
        for name, first, last in matches:
            lines = (view_api.ROOT / name).read_text(encoding="utf-8").splitlines()
            self.assertIn(lines[int(first)-1].strip(), unescape(page))
            self.assertIn(lines[int(last)-1].strip(), unescape(page))
        slug = view_api.QUESTION
        if slug in server.PLATES["questions"]:
            for week in server.PLATES["weeks"]:
                self.assertIn(f'href="/answers/{slug}#trace-{week}"', page)

    def test_no_week_does_not_claim_a_result(self):
        page = view_api.page(dict(weeks=[], questions={}, devices={}))["html"]
        self.assertIn("측정 주가 없습니다", page)
        self.assertNotIn("entity-id", page)
        self.assertNotIn("HTTP 200", page)
        self.assertNotIn('#follow-up', page)
