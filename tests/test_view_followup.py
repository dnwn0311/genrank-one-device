"""Check the exported cohort summaries and their links without running JavaScript."""
from collections import Counter
from copy import deepcopy
from datetime import date, timedelta
from html import escape, unescape
import json
from pathlib import Path
import re
import unittest
from unittest.mock import patch
from urllib.parse import quote

import plates
import server
from split_followup import followups, saved_pool
import view_followup


ROOT = Path(__file__).resolve().parents[1]
ROUTE = "/split/follow"


def fixture(common_only=False):
    # The oldest fixture week has two extra AIs. Keep that mismatch for the
    # refusal test, then use a balanced subset to exercise the positive path.
    raw = json.loads((ROOT / "tests/fixtures/answers.json").read_text(encoding="utf-8"))
    site = dict(server.PLATES, weeks=raw["weeks"], questions=raw["questions"], fetchedAt=raw["fetchedAt"])
    if common_only:
        panels = [{r["model"] for r in q["answers"] if r["week"] == week}
                  for q in site["questions"].values() for week in site["weeks"]]
        common = set.intersection(*panels)
        for question in site["questions"].values():
            question["answers"] = [r for r in question["answers"] if r["model"] in common]
    return site


class FollowupViewTests(unittest.TestCase):
    def assert_unavailable(self, site):
        page = view_followup.page(site)["html"]
        self.assertEqual(view_followup.home_link(site), "")
        self.assertIn("연속 4주", page)
        self.assertIn("보류", page)
        for attr in ('data-case=', 'data-item=', 'id="saved-pool"', 'class="export-follow"'):
            self.assertNotIn(attr, page)

    def test_missing_and_unbalanced_snapshots_never_imply_zero_returns(self):
        self.assert_unavailable(dict(weeks=[], questions={}, devices={}))
        self.assert_unavailable(fixture())
        site = fixture(True)
        next(iter(site["questions"].values()))["answers"].pop()
        self.assert_unavailable(site)

    def check_rows(self, section, case, pages):
        rows = re.findall(r'<details [^>]*data-item="([^"]+)"[^>]*>(.*?)</details>', section, re.S)
        self.assertEqual(len(rows), len(case["items"]))
        self.assertEqual(len({x["before"]["id"] for x in case["items"]}), len(rows))
        for (payload, markup), item in zip(rows, case["items"]):
            self.assertEqual(json.loads(unescape(payload)), item)
            self.assertIn(view_followup.LABELS[item["status"]], markup)
            self.assertEqual(markup.split('class="follow-pair"')[1].count("#obs-"), 2 if item["after"] else 1)
            for source_path, source_anchor in re.findall(r'href="(/answers/[^"#]+)#(obs-[a-f0-9]+)"', markup):
                if source_path not in pages:
                    pages[source_path] = server.render_plates(source_path, "")
                self.assertEqual(pages[source_path].count(f'<li id="{source_anchor}">'), 1)
            for row in (item["before"], item["after"]):
                if row is None:
                    continue
                slug = quote(row["slug"], safe="")
                path = "/answers/" + slug
                anchor = plates.answer_anchor(row["week"], row["ai"], row["id"])
                self.assertIn(f'href="{path}#{anchor}"', markup)
                self.assertIn(f'href="{plates.GENRANK}q/{slug}"', markup)
                self.assertIn(f'href="/licences/{quote(row["device"], safe="")}"', markup)
                if path not in pages:
                    pages[path] = server.render_plates("/answers/" + row["slug"], "")
                marker = f'<li id="{anchor}">'
                self.assertEqual(pages[path].count(marker), 1, (path, anchor))
                source = pages[path].split(marker, 1)[1].split("</li>", 1)[0]
                for text in (escape(row["id"]), escape(row["name"])):
                    self.assertIn(text, source)
                    self.assertIn(text, markup)
                if row["rank"]:
                    self.assertIn(f'{row["rank"]}위', source)

    def check_site(self, site):
        self.assertIn(ROUTE, plates.routes(site))
        cases = followups(site)
        if not cases:
            self.assert_unavailable(site)
            return
        pages = {}
        with patch.object(server, "PLATES", site):
            page = server.render_plates(ROUTE, "https://example.org")
            self.assertIn('href="/genrank-api"', page)
            self.assertIn('src="/static/followup.mjs"', page)
            for case in cases:
                key = f'w{case["week"]}-{case["length"]}'
                self.assertIn(f'href="#{key}"', page)
                section = page.split(f'id="{key}"', 1)[1].split("</section>", 1)[0]
                meta = json.loads(unescape(re.search(r'data-case="([^"]+)"', section)[1]))
                self.assertEqual(meta, {k: v for k, v in case.items() if k != "items"})
                counts = Counter(x["status"] for x in case["items"])
                matched = counts["model"] + counts["id"]
                self.assertIn(f'class="base-count">{len(case["items"])}</span>', section)
                self.assertIn(f'<em>{matched}개</em>', section)
                self.assertIn(f'같은 ID {counts["id"]}개', section)
                self.assertIn(f'다른 ID로 나온 같은 모델 {counts["model"]}개', section)
                self.assertIn(f'판정 보류 {counts["hold"]}개', section)
                self.assertIn(f'표본 미확인 {counts["missing"]}개', section)
                self.assertIn(f'{case["total"]}회', section)
                self.assertIn(f'{case["linked"]}회', section)
                self.assertEqual("두 주의 측정 방법이 다릅니다" in section, len(set(case["versions"])) > 1)
                self.check_rows(section, case, pages)
            # The full pool is only an inert source for the user's local selection.
            saved = page.split('id="saved"', 1)[1].split("</section>", 1)[0]
            self.assertIn("hidden", saved.split(">", 1)[0])
            template = saved.split('<template id="saved-pool">', 1)[1].split("</template>", 1)[0]
            self.check_rows(template, saved_pool(site), pages)
        self.assertTrue(pages)

    def test_static_route_on_fixed_and_current_snapshots(self):
        fixed = fixture(True)
        self.assertTrue(followups(fixed))
        self.check_site(fixed)
        self.check_site(plates.load(ROOT / "data"))

    def test_rollover_moves_both_date_and_observation_anchor(self):
        site = fixture(True)
        earlier = followups(site)[0]
        shifted = deepcopy(site)
        dates = {w: (date.fromisoformat(w) + timedelta(days=28)).isoformat() for w in site["weeks"]}
        shifted["weeks"] = list(dates.values())
        for q in shifted["questions"].values():
            for answer in q["answers"]:
                answer["week"] = dates[answer["week"]]
        content = view_followup.page(shifted)["html"]
        self.assertNotIn(f'#w{earlier["week"]}-1', content)
        self.assertIn(f'#w{dates[earlier["week"]]}-1', content)
        self.assertIn(f'{dates[earlier["next"]]} 주 대조', content)
        self.check_site(shifted)
