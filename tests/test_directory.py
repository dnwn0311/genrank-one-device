"""The searchable index must also work as ordinary HTML in a first visit."""
from copy import deepcopy
from pathlib import Path
import re
import sys
from unittest import TestCase

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import plates
import public_pages
import server
import view_directory as directory


class DirectoryTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.site = server.PLATES
        cls.models = directory.model_routes(cls.site["devices"])
        cls.routes = public_pages.routes(cls.site)
        cls.index = public_pages.body(cls.site, "/directory")["html"]

    def test_index_and_topic_have_every_associated_address_without_scripts(self):
        for name, label in directory.topics(self.site).items():
            path = "/topics/" + name
            self.assertIn(f'href="{path}"', self.index)
            topic = public_pages.body(self.site, path)
            self.assertIn(label, topic["title"])
            self.assertIn(f'href="{plates.GENRANK}c/{name}"', topic["html"])
            for group, prefix in (("questions", "answers"), ("devices", "licences")):
                for slug, row in self.site[group].items():
                    anchor = f'href="/{prefix}/{slug}"'
                    self.assertIn(anchor, self.index)
                    self.assertEqual(anchor in topic["html"], row["category"] == name, slug)
                    if group == "questions" and row["category"] == name:
                        self.assertIn(f'href="{plates.GENRANK}q/{slug}"', topic["html"])
        self.assertIn('type="search"', self.index)
        self.assertIn('role="status"', self.index)

    def test_addresses_are_per_licence_and_model_not_list_position(self):
        for code in ["CGM-ST-002", "CGM-ST-003"]:
            path = directory.model_path("23-690", code)
            self.assertEqual(path, "/models/23-690/" + code.lower())
            self.assertIn(f'href="{path}"', self.index)
            self.assertIn(f'href="{path}"', public_pages.body(self.site, "/licences/23-690")["html"])
            self.assertNotEqual(path, directory.model_path("abc", code))
        self.assertNotEqual(directory.model_path("abc", "A+B"), directory.model_path("abc", "A B"))
        self.assertEqual(directory.model_path("abc", None), "")
        for bad in ("/models/23-690/unknown", "/models/notfound/cgm-st-003", "/topics/missing"):
            self.assertIsNone(public_pages.body(self.site, bad))

    def test_model_links_point_to_the_matching_question_observation(self):
        answers = {slug: public_pages.body(self.site, "/answers/" + slug)["html"]
                   for slug in self.site["questions"]}
        expected = {(slug, p["model"]) for slug, d in self.site["devices"].items()
                    for p in d["plates"] if p.get("model")}
        self.assertEqual(set(self.models.values()), expected)
        self.assertEqual(len(self.models), len(expected))
        for path, (slug, code) in self.models.items():
            self.assertIn(f'href="{path}"', self.index)
            detail = public_pages.body(self.site, path)
            self.assertIn(code, detail["title"])
            self.assertIn(f'href="/licences/{slug}"', detail["html"])
            self.assertTrue((ROOT / "static" / f"og-{detail['cover']}.png").is_file())
            for key, anchor in re.findall(r'href="\/answers\/([^"#]+)#(obs-[a-f0-9]+)"', detail["html"]):
                self.assertIn(f'id="{anchor}"', answers[key], path)
                self.assertIn(f'href="{plates.GENRANK}q/{key}"', detail["html"])

    def test_links_copy_controls_and_search_metadata(self):
        origin = "https://example.org"
        sitemap = server.sitemap(server.DEMO, origin)
        for path in ("/directory", "/topics/products-health-monitors", "/licences/23-690",
                     "/models/23-690/cgm-st-003", "/answers/health-monitors-best-glucose-2"):
            html = server.render_plates(path, origin)
            self.assertIn('<loc>' + origin + path + '</loc>', sitemap)
            self.assertIn(f'rel="canonical" href="{origin + path}"', html)
            self.assertIn(f'property="og:url" content="{origin + path}"', html)
            self.assertIn('data-copy-record', html)
            self.assertIn('/static/record-links.mjs', html)

    def test_model_excludes_another_model_on_the_same_licence(self):
        site = deepcopy(self.site)
        date, key = site["weeks"][-1], next(iter(site["questions"]))
        names = [dict(name=n, device="23-690", plate=n, rank=rank, id=n)
                 for rank, n in enumerate(("바로잰 Fit", "케어센스 에어"), 1)]
        site["questions"] = {key: dict(text="<확인>", category="products-health-monitors",
                                      answers=[dict(status="ok", week=date, model="a", names=names)])}
        model = public_pages.body(site, "/models/23-690/cgm-st-003")["html"]
        self.assertNotIn("케어센스 에어", model)
        self.assertIn("바로잰 Fit", model)
        self.assertIn("&lt;확인&gt;", model)
        self.assertNotIn("<확인>", model)
        self.assertIn(plates.answer_anchor(date, "a", "바로잰 Fit"), model)
        self.assertNotIn(plates.answer_anchor(date, "a", "케어센스 에어"), model)

    def test_browser_without_any_answers(self):
        site = dict(self.site, weeks=[], questions={})
        self.assertIn("아직 받은 답변이 없습니다", public_pages.body(site, "/directory")["html"])
        self.assertIn("아직 받은 답변이 없습니다", public_pages.body(site, "/models/23-690/cgm-st-003")["html"])
        self.assertNotIn('href="/answers/', public_pages.body(site, "/directory")["html"])
