"""Export into a temporary folder without a server, a key or network access."""

from copy import deepcopy
import json
from pathlib import Path
import re
import shutil
from string import Template
import sys
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from urllib.parse import quote, unquote
from xml.etree import ElementTree

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import build
import plates
import server

ORIGIN = "https://example.org"
KOREAN = "바로잰-핏"


def device(slug, licence, *names):
    return dict(slug=slug, licence=licence, kind="혈당 측정기", category="products-health-monitors", maker="만든 곳",
                questions=["first-question"], plates=[dict(name=n, model=n, seller=n, match=[n], sources=[]) for n in names])


# Invented and small: the real files change every week, and most tests here export several times.
LICENCES = {"checkedOn": "2026-12-24", "devices": [device("23-1", "제허 23-1호", "가 에어", "나 핏"),
                                                    device("23-2", "제허 23-2호", "다 & 라")]}
ANSWERS = {"weeks": ["2026-12-06", "2026-12-13", "2026-12-20", "2026-12-27"], "questions": {
    slug: dict(text=text, category="products-health-monitors", answers=[dict(
        week="2026-12-27", model="openai/gpt-6-luna", status="ok", version="1", total=3, names=[
            dict(id=n, slug=n, name=n, rank=i, device="23-1", plate=n) for i, n in enumerate(("가 에어", "나 핏"), 1)])])
    for slug, text in (("first-question", "첫 질문?"), ("second-question", "둘째 <질문>?"))}}


class ExportTests(TestCase):
    def setUp(self):
        self.folder = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.data = self.folder / "data"
        self.data.mkdir()
        self.enterContext(patch.object(build, "DATA", self.data))
        self.load(LICENCES, ANSWERS)
        self.store = server.Store("", self.folder / "absent.json")
        self.store.latest = deepcopy(server.DEMO)
        self.store.latest["cases"]["baro"]["entities"][-1]["id"] = KOREAN

    def load(self, licences, answers):
        for name, value in (("licences", licences), ("answers", answers)):
            (self.data / f"{name}.json").write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")
        self.enterContext(patch.object(server, "PLATES", plates.load(self.data)))

    def export(self, base="/one/"):
        out = self.folder / "site"
        shutil.rmtree(out, ignore_errors=True)
        build.build(self.store, ORIGIN, base, out)
        return out

    def source(self):
        """A copy of the public folders that a test may add files to."""
        here = self.folder / "source"
        for name in ("static", "licenses"):
            shutil.copytree(build.HERE / name, here / name)
        shutil.copy(build.HERE / "404.html", here)
        self.enterContext(patch.object(build, "HERE", here))
        return here

    def test_writes_one_page_per_route_except_live_search(self):
        for base in ("/", "/one/"):
            with self.subTest(base=base):
                out = self.export(base)
                routes = {unquote(r) for r in server.pages(self.store.latest)} - {"/search"}
                self.assertIn("/devices/" + KOREAN, routes)
                written = {"/" + p.parent.relative_to(out).as_posix().strip(".") for p in out.rglob("index.html")}
                self.assertEqual(written, routes)
                for page in out.rglob("*.html"):
                    html = page.read_text(encoding="utf-8")
                    self.assertIn("<h1>", html)
                    self.assertIn("<html data-static", html)
                    self.assertNotIn('/search"', html)
                    policy = re.search(r'http-equiv="Content-Security-Policy" content="([^"]+)"', html)[1]
                    self.assertIn("script-src 'self'", policy)
                    self.assertNotIn("frame-ancestors", policy)
                self.assertIn("페이지를 찾을 수 없습니다", (out / "404.html").read_text(encoding="utf-8"))

    def test_local_paths_carry_the_base(self):
        for base in ("/", "/one/"):
            with self.subTest(base=base):
                out = self.export(base)
                html = (out / "devices" / KOREAN / "index.html").read_text(encoding="utf-8")
                self.assertIn(f'href="{base}static/style.css"', html)
                self.assertIn(f'href="{base}static/follow.css"', html)
                weekly = (out / "static/weekly.mjs").read_text(encoding="utf-8")
                self.assertIn(f'href="{base}history/"', weekly)
                self.assertIn(f'href="{base}review/baro/"', html)
                self.assertIn(f'href="{base}" class="brand"', html)
                script = (out / "static/app.mjs").read_text(encoding="utf-8")
                self.assertIn(f"'{base}review/'+k", script)
                self.assertIn(f"'{base}demo/'+k", script)
                self.assertIn(f"location.pathname === '{base}history/'", script)
                self.assertIn(f'href="{base}static/icons.svg#', script)
        self.assertNotRegex(re.sub(r'\bdata-[\w-]+="[^"]*"', "", html) + script, r"[\"'`]/(static|review|demo|devices|questions|categories|history)\b")

    def test_demo_pages_replay_the_same_data_when_the_live_site_changes(self):
        for case in self.store.latest["cases"].values():
            for row in case["responses"]:
                row["ids"] = []
        old_link = '<a href="/review/baro?edition=demo#weekly-review">영상</a>'
        template = Template(server.HEAD.template.replace("</main>", old_link + "</main>"))
        with patch.object(server, "HEAD", template):
            out = self.export()
        for code in server.CONTENT:
            replay = (out / "demo" / code / "index.html").read_text(encoding="utf-8")
            live = (out / "review" / code / "index.html").read_text(encoding="utf-8")
            boot = json.loads(re.search(r'id="bootstrap">(.*?)</script>', replay, re.S)[1])
            self.assertTrue(boot["frozen"])
            self.assertEqual(boot["code"], code)
            self.assertEqual(boot["snapshot"], server.DEMO)
            self.assertIn('content="noindex, follow"', replay)
            self.assertIn('content="index, follow"', live)
            self.assertIn('href="/one/demo/baro/#weekly-review"', live)
            self.assertIn(f'href="/one/demo/{code}/"', live)
            self.assertIn(f'href="/one/review/{code}/"', replay)
            self.assertNotIn("?edition=demo", replay)
            self.assertIn("기준 ID 0건, 통합 가정 0건", live.split("<main", 1)[1])
            if code == "baro":
                self.assertIn("정상 AI 답변 26건 중 기준 ID 9건, 통합 가정 14건", replay.split("<main", 1)[1])

    def test_public_addresses_are_absolute_and_exist(self):
        for base in ("/", "/one/"):
            with self.subTest(base=base):
                out, site = self.export(base), ORIGIN + base
                pages = {site + quote(p.parent.relative_to(out).as_posix() + "/").removeprefix("./"): p
                         for p in out.rglob("index.html")}
                self.assertIn(f"{site}devices/{quote(KOREAN)}/", pages)
                self.assertIn(f"Sitemap: {site}sitemap.xml", (out / "robots.txt").read_text())
                listed = [e.text for e in ElementTree.parse(out / "sitemap.xml").findall(".//{*}loc")]
                self.assertIn(site, listed)
                self.assertEqual({url for url in listed if url.startswith(site + "review/")},
                                 {site + "review/" + code + "/" for code in server.CONTENT})
                self.assertIn(f"{site}devices/{quote(KOREAN)}/", listed)
                excluded = ("demo", "history", "search")
                prefixes = tuple(site + part + "/" for part in excluded)
                self.assertEqual(set(listed), {url for url in pages if not url.startswith(prefixes)})
                self.assertEqual(len(listed), len(set(listed)))
                for url, page in pages.items():
                    html = page.read_text(encoding="utf-8")
                    self.assertEqual('name="robots" content="index, follow"' in html, url in listed)
                    self.assertIn(f'rel="canonical" href="{url}"', html)
                    self.assertIn(f'property="og:url" content="{url}"', html)
                    data = json.loads(re.search(r'ld\+json">(.*?)</script>', html, re.S)[1])
                    self.assertEqual(data["url"], url)
                    self.assertIn(f'property="og:image" content="{data["image"]}"', html)
                    self.assertTrue((out / data["image"].removeprefix(site)).is_file())
                    for step in data.get("breadcrumb", {}).get("itemListElement", []):
                        self.assertIn(step["item"], pages)
                    if url.startswith(site + "categories/"):
                        for item in data["mainEntity"]["itemListElement"]:
                            self.assertIn(item["url"], listed)
                    self.assertNotIn(build.MARK, html)

    def test_copies_only_public_files(self):
        here = self.source()
        for name in ("server.py", ".env.local", "data/latest.json", "data/discovery/x.json", "tests/test_x.py",
                     "static/.env", "static/tool.py"):
            (here / name).parent.mkdir(parents=True, exist_ok=True)
            (here / name).write_text("PRIVATE")
        (here / "site.webmanifest").write_text('{"start_url": "/", "icons": [{"src": "/static/mark.svg"}]}')
        out = self.export()
        manifest = json.loads((out / "site.webmanifest").read_text())
        self.assertEqual(manifest, {"start_url": "/one/", "icons": [{"src": "/one/static/mark.svg"}]})
        routes = {unquote(r).split("/")[1] for r in server.pages(self.store.latest)} - {"", "search"}
        self.assertEqual({p.name for p in out.iterdir()} - routes,
                         {"static", "licenses", "site.webmanifest", "robots.txt", "sitemap.xml", "404.html", "index.html",
                          "build.txt"})
        for file in out.rglob("*"):
            self.assertFalse(file.suffix == ".py" or file.name.startswith("."), file)
        (here / "static/leak.svg").symlink_to(here / ".env.local")
        with self.assertRaisesRegex(SystemExit, "leak.svg"):
            self.export()

    def test_dead_links_and_key_shaped_text_stop_the_build(self):
        for extra in ('<a href="/review/gone">x</a>', '<img src="/static/gone.png">', '<a href="/gone">x</a>'):
            broken = Template(server.HEAD.template.replace("</main>", extra + "</main>"))
            for base in ("/", "/one/"):
                with self.subTest(extra=extra, base=base), patch.object(server, "HEAD", broken):
                    with self.assertRaisesRegex(SystemExit, r"index\.html: \S*gone\S* 에 해당하는 파일이 없습니다"):
                        self.export(base)
        here = self.source()
        for name, text in (("a.mjs", "import './gone.mjs';"), ("a.mjs", "x='/static/gone.svg'"),
                           ("a.css", "a{background:url(/static/gone.svg)}"), ("a.css", "/* grk_a1 */")):
            with self.subTest(text=text):
                file = here / "static" / name
                file.write_text(text)
                with self.assertRaisesRegex(SystemExit, "static/" + name):
                    self.export()
                file.unlink()

    def test_real_data_exports_completely(self):
        self.enterContext(patch.object(build, "DATA", build.HERE / "data"))
        self.enterContext(patch.object(server, "PLATES", plates.load(build.DATA)))
        out = self.export("/genrank-one-device/")
        self.assertEqual({p.parent.name for p in out.glob("licences/*/index.html")}, set(server.PLATES["devices"]))
        self.assertTrue(server.PLATES["weeks"])
        self.assertTrue((out / "build.txt").read_text().startswith(server.PLATES["weeks"][-1] + " "))

    def test_export_that_does_not_match_the_data_stops_the_build(self):
        twice = deepcopy(LICENCES)
        twice["devices"].append(device("23-2", "제허 23-9호", "마"))
        self.load(twice, ANSWERS)
        with self.assertRaisesRegex(SystemExit, "자료는 3건인데 만든 쪽은 2개"):
            self.export()
        self.load(LICENCES, ANSWERS)
        for name, change, message in (
                ("answers", lambda d: d["weeks"].append("2027-01-03"), 'data-week="2027-01-03"'),
                ("answers", lambda d: d["questions"].update(new=dict(text="셋째")), "자료는 3건인데 만든 쪽은 2개"),
                ("licences", lambda d: d["devices"][1].update(licence="제허 23-3호"), "쪽에 '제허 23-3호'이"),
                ("licences", lambda d: d["devices"].clear(), "허가가 없습니다")):
            with self.subTest(message):
                # The file changes after the pages were rendered from it.
                value = deepcopy(dict(answers=ANSWERS, licences=LICENCES)[name])
                change(value)
                file = self.data / f"{name}.json"
                before = file.read_text(encoding="utf-8")
                file.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")
                with self.assertRaisesRegex(SystemExit, message):
                    self.export()
                file.write_text(before, encoding="utf-8")
        with patch.object(server, "PAGE", Template(server.PAGE.template.replace("$body", ""))):
            with self.assertRaisesRegex(SystemExit, "첫 화면에 <h1> 부분이 없습니다"):
                self.export()

    def test_build_line_names_the_week_and_the_exact_files(self):
        line = (self.export() / "build.txt").read_text()
        self.assertRegex(line, r"\A2026-12-27 [0-9a-f]{64}\n\Z")
        self.assertEqual((self.export() / "build.txt").read_text(), line)
        changed = deepcopy(LICENCES)
        changed["devices"][1]["maker"] = "다른 곳"
        self.load(changed, ANSWERS)
        self.assertNotEqual((self.export() / "build.txt").read_text(), line)

    def test_never_clears_a_folder_it_did_not_create(self):
        kept = self.folder / "mine.txt"
        kept.write_text("keep")
        with self.assertRaisesRegex(SystemExit, "비어 있지 않습니다"):
            build.build(self.store, ORIGIN, "/", self.folder)
        self.assertEqual(kept.read_text(), "keep")
