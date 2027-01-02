"""What a phone downloads for its first page, and the promises the shared style sheet makes."""

import gzip
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import struct
import sys
from tempfile import TemporaryDirectory
from unittest import TestCase

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import build
import server

STATIC = server.HERE / "static"
# Bytes on the line, compressed the way GitHub Pages does it. The 2 MB font once made this 2,078,000.
BUDGET, REQUESTS = {"": 170_000, "split": 170_000, "licences": 140_000, "answers": 140_000, "about": 140_000, "404.html": 140_000}, 14
BUDGET["genrank-api"] = 140_000
BUDGET["continuity"] = 170_000
BUDGET.update(directory=140_000, topics=140_000, models=140_000)
SHEETS = ("plate.css", "home.css", "detail.css", "split.css", "api-proof.css", "followup.css", "continuity.css", "scope.css", "trial.css")


class Page(HTMLParser):
    """The characters a page shows at once, and the files it asks for."""
    HIDDEN = {"head", "script", "style", "template", "datalist", "noscript"}

    def __init__(self, html):
        super().__init__()
        self.inside, self.text, self.files = [], [], []
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag in self.HIDDEN:
            self.inside.append(tag)
        if tag == "script" and attrs.get("type") == "module" or tag == "link" and attrs.get("rel") == "stylesheet":
            self.files.append((attrs.get("src") or attrs["href"]).rpartition("/")[2])
        self.text.append(attrs.get("placeholder", ""))

    def handle_endtag(self, tag):
        if self.inside and self.inside[-1] == tag:
            self.inside.pop()

    def handle_data(self, data):
        if not self.inside:
            self.text.append(data)


def fonts():
    """[(file, [(first, last)])] in the order in which a browser tries them: the last rule first."""
    rules = re.findall(r"url\((font/[\w-]+\.woff2)\)[^}]*unicode-range:([^}]+)\}", (STATIC / "plate.css").read_text(encoding="utf-8"))
    spans = lambda text: [tuple(int(x, 16) for x in (part + "-" + part).split("-")[:2]) for part in text.replace("U+", "").split(",")]
    return [(file, spans(text)) for file, text in reversed(rules)]


def font_for(code, rules):
    return next((file for file, spans in rules if any(a <= code <= b for a, b in spans)), None)


def modules(names):
    """A script and every module that it imports at once. import() waits for a press."""
    seen, todo = [], list(names)
    while todo:
        name = todo.pop()
        if name not in seen:
            seen.append(name)
            if name.endswith(".mjs"):
                todo += re.findall(r"^(?:import|export)\b[^;(]*?[\"']\./([\w-]+\.mjs)", (STATIC / name).read_text(encoding="utf-8"), re.M)
    return seen


class FirstVisitTests(TestCase):
    def test_every_public_page_stays_within_its_budget(self):
        rules = fonts()
        with TemporaryDirectory() as folder:
            out = Path(folder).resolve() / "site"
            build.build(server.Store("", out / "absent.json"), "https://example.org", "/", out)
            packed = {}

            def size(path):
                if path not in packed:
                    data = path.read_bytes()
                    packed[path] = len(data if path.suffix == ".woff2" else gzip.compress(data, 6))
                return packed[path]
            words = "".join(re.findall(r'content:"([^"]*)"', "".join((STATIC / n).read_text(encoding="utf-8") for n in SHEETS)))
            for route in (*server.public_pages.routes(server.PLATES), "/404.html"):
                file = out / route.strip("/") if route.endswith(".html") else out / route.strip("/") / "index.html"
                html = file.read_text(encoding="utf-8")
                page = Page(html)
                shown = {ord(c) for c in "".join(page.text) + words + "…" if c.isprintable()}
                # The continuity controller is loaded immediately after parsing the page.
                controllers = ["continuity.mjs"] if 'data-continuity="' in html else []
                if not controllers and 'id="model-data"' in html:
                    controllers.append("model-check.mjs")
                files = [file, *(out / "static" / name for name in modules([*page.files, *controllers])),
                         *(out / "static" / name for name in sorted({font_for(c, rules) for c in shown} - {None}))]
                total, kind = sum(map(size, files)), route.split("/")[1]
                detail = ", ".join(f"{f.name} {size(f):,}" for f in files)
                with self.subTest(route=route):
                    self.assertLessEqual(total, BUDGET[kind], f"{detail}. New characters? Run make_fonts.py.")
                    self.assertLessEqual(len(files), REQUESTS, detail)


class StyleTests(TestCase):
    def test_every_korean_syllable_has_a_font_file(self):
        rules = fonts()
        self.assertEqual([hex(c) for c in range(0xAC00, 0xD7A4) if not font_for(c, rules)], [])
        self.assertEqual({f.name for f in (STATIC / "font").iterdir()}, {Path(file).name for file, _ in rules})

    def test_weights_exist_in_the_cut_font(self):
        for name in SHEETS:
            text = (STATIC / name).read_text(encoding="utf-8")
            for weight in re.findall(r"font-weight:(\d+)[;}]|font:(\d+) ", text):
                self.assertTrue(500 <= int("".join(weight)) <= 850, f"{name}: {weight}")

    def test_text_and_inks_have_enough_contrast(self):
        colours = dict(re.findall(r"--(\w+):(#[0-9a-f]{3,6})\b", (STATIC / "plate.css").read_text(encoding="utf-8")))

        def light(name):
            digits = colours[name][1:]
            digits = digits if len(digits) == 6 else "".join(d * 2 for d in digits)
            parts = [int(digits[i:i + 2], 16) / 255 for i in (0, 2, 4)]
            red, green, blue = (p / 12.92 if p <= .04045 else ((p + .055) / 1.055) ** 2.4 for p in parts)
            return .2126 * red + .7152 * green + .0722 * blue
        for text, ground in (("ink", "case"), ("soft", "case"), ("soft", "label"), ("red", "label"), ("cyan", "label"), ("label", "ink")):
            low, high = sorted((light(text), light(ground)))
            self.assertGreaterEqual((high + .05) / (low + .05), 4.5, f"{text} on {ground}")

    def test_manifest_icons_have_the_size_they_claim(self):
        manifest = json.loads((server.HERE / "site.webmanifest").read_text(encoding="utf-8"))
        for icon in manifest["icons"]:
            header = (server.HERE / icon["src"][1:]).read_bytes()[:24]
            self.assertEqual("{}x{}".format(*struct.unpack(">II", header[16:24])), icon["sizes"])
