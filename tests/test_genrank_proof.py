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
            self.assertIn("2026-12-30T15:01:57+09:00", before)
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
        run = repo + "/actions/runs/52691296534"
        ref = repo + "/blob/c5adcddfd68eab45cd064a9ee0bdba96f72ddca7/"
        page = unescape(server.render_plates("/genrank-api", ""))
        home = server.render_plates("/", "")
        readme = (view_api.ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn(f'href="{run}"', home.split('id="mine"')[0])
        self.assertIn("GenRank API 검증 기록", home)
        for link in (run, run + "/job/163068440626", ref + "data_service.py#L37-L56",
                     ref + "verify_pressure.py#L25-L95", ref + "data/answers.json",
                     ref + ".github/workflows/verify-pressure.yml#L19-L23"):
            self.assertIn(f'href="{link}"', page)
            self.assertIn(f"({link})", readme)
        self.assertIn("docs/genrank-run-52691296534.txt", readme)
        lines = (view_api.ROOT / "docs/genrank-run-52691296534.txt").read_text(encoding="utf-8").splitlines()
        self.assertIn("\n".join(lines), page)
        self.assertEqual(len(lines), 7)
        self.assertTrue(lines[1].startswith("HTTP 200 GET /api/v2/runs completed=4"))
        for line, day, counts in zip(lines[2:6], ("06", "13", "20", "27"), ("17/20", "13/19", "14/24", "17/27")):
            self.assertEqual(line, f"HTTP 200 GET /api/v2/questions/{view_api.QUESTION}/results?language=ko"
                                   f"&week=2026-12-{day} matched=6/6 ok=6 linked={counts} changed=none")
            self.assertIn(counts, readme)
        self.assertEqual(lines[-1], "PASS matched=24/24 ok=24 linked=61/90 weeks=4")
        self.assertNotRegex("\n".join(lines), r"(?i)grk_|bearer|authorization|api_key")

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
