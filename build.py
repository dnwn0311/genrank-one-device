"""Export the pages that server.py renders as static files. No server, no API key."""
import argparse
from hashlib import sha256
from html import escape
from html.parser import HTMLParser
import json
import os
from pathlib import Path
import re
import shutil
from urllib.parse import quote, unquote, urljoin, urlsplit

import server

HERE = Path(__file__).resolve().parent
DATA = HERE / "data"
LIVE_ONLY = "/search"
# Stands in for the origin while rendering, so only this site's own absolute URLs are rewritten.
MARK = "https://export.invalid"
KEY = re.compile(rb"grk_[A-Za-z0-9]")


def policy():
    """Ask the live handler for its CSP. A meta tag cannot carry frame-ancestors."""
    handler, headers = object.__new__(server.Handler), {}
    handler.command, handler.path = "HEAD", "/"
    handler.send_response = lambda *args: None
    handler.send_header = headers.__setitem__
    handler.end_headers = lambda: None
    handler.send(200, "")
    rules = [rule.strip() for rule in headers["Content-Security-Policy"].split(";")]
    return "; ".join(rule for rule in rules if not rule.startswith("frame-ancestors"))


class Attributes(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.links = []
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        for name, value in attrs:
            if name == "srcset":
                self.links += [part.split()[0] for part in (value or "").split(",") if part.strip()]
            elif value and (name in ("href", "src", "poster", "action")
                            or value.startswith("/") and not name.startswith("data-")):
                self.links.append(value)


def links(suffix, text, origin):
    found = re.findall(re.escape(origin) + r"/[^\"'<\s\\]*", text)
    if suffix == ".html":
        found += Attributes(text).links
    elif suffix in (".mjs", ".js"):
        # Paths assembled at run time cannot be checked here.
        for pattern in (r"\b(?:from|import)\s*\(?\s*[\"'](\.[^\"']+)", r"href=\"(/[^\"$]*)\"",
                        r"[\"'`](/[\w%./-]+\.\w+)(?=[\"'`?#])"):
            found += re.findall(pattern, text)
    elif suffix == ".css":
        found += re.findall(r"url\(\s*[\"']?([^\"')]+)", text)
    elif suffix == ".webmanifest":
        found += re.findall(r'"(?:start_url|scope|src|url)"\s*:\s*"([^"]*)"', text)
    return found


def incomplete(out):
    """Compare the pages with the data files themselves, not with the routes they were made from."""
    devices = json.loads((DATA / "licences.json").read_text(encoding="utf-8"))["devices"]
    try:
        answers = json.loads((DATA / "answers.json").read_text(encoding="utf-8"))
    except FileNotFoundError:
        answers = {"weeks": [""], "questions": {}}
    problems = []
    for folder, texts in (("licences", [(d["slug"], d["licence"] or "") for d in devices]),
                          ("answers", [(slug, q["text"]) for slug, q in answers["questions"].items()])):
        made = len(list((out / folder).glob("*/index.html")))
        if made != len(texts):
            problems.append(f"{folder}: 자료는 {len(texts)}건인데 만든 쪽은 {made}개입니다.")
        for slug, text in texts:
            page = out / folder / slug / "index.html"
            if page.is_file() and escape(text) not in page.read_text(encoding="utf-8"):
                problems.append(f"{folder}/{slug}: 쪽에 '{text}'이(가) 없습니다.")
    if not devices:
        problems.append("data/licences.json에 허가가 없습니다.")
    home = (out / "index.html").read_text(encoding="utf-8")
    for part in ("<h1>", "<form", "/licences/", f'data-week="{answers["weeks"][-1]}"'):
        if part not in home:
            problems.append(f"index.html: 첫 화면에 {part} 부분이 없습니다.")
    return problems


def check(out, origin, base):
    """Stop the release on a missing page, a dead internal link or anything shaped like an API key."""
    files = {p.relative_to(out).as_posix() for p in out.rglob("*") if p.is_file()}
    problems = incomplete(out)
    for name in sorted(files):
        body = (out / name).read_bytes()
        if KEY.search(body):
            problems.append(f"{name}: API 키 형식의 문자열이 있습니다.")
        suffix = Path(name).suffix
        if suffix not in (".html", ".mjs", ".js", ".css", ".webmanifest", ".xml", ".txt"):
            continue
        for link in dict.fromkeys(links(suffix, body.decode("utf-8"), origin)):
            url = urljoin(origin + base + quote(name), link)
            if not url.startswith(origin + "/"):
                continue
            path = urlsplit(url).path
            target = unquote(path.removeprefix(base)) + ("index.html" if path.endswith("/") else "")
            if not path.startswith(base) or target not in files:
                problems.append(f"{name}: {link} 에 해당하는 파일이 없습니다.")
    if problems:
        raise SystemExit("정적 사이트를 만들지 못했습니다.\n" + "\n".join(problems))


def build(store, origin, base, out):
    out = Path(out).resolve()
    if out == HERE / "dist" and out.exists():
        shutil.rmtree(out)
    if out.exists() and any(out.iterdir()):
        raise SystemExit(f"{out} 폴더가 비어 있지 않습니다. 비우거나 다른 폴더를 지정하세요.")
    out.mkdir(parents=True, exist_ok=True)

    private = shutil.ignore_patterns(".*", "*.py", "__pycache__")
    for name in ("static", "licenses"):
        shutil.copytree(HERE / name, out / name, symlinks=True, ignore=private)
    for file in HERE.glob("*.webmanifest"):
        shutil.copy(file, out, follow_symlinks=False)
    # The rewrites below would follow a link back into the source folder.
    if linked := [p.name for p in out.rglob("*") if p.is_symlink()]:
        raise SystemExit("심볼릭 링크는 내보낼 수 없습니다: " + ", ".join(linked))
    (out / "static/watch-week.json").write_text(server.watch_index(server.PLATES), encoding="utf-8")

    routes = {unquote(route): route for route in server.pages(store.latest)}
    exported = routes.keys() - {LIVE_ONLY}
    names = {route.split("/")[1] for route in routes} - {""}
    names |= {file.name for file in out.iterdir()} | {"robots.txt", "sitemap.xml"}
    # Scripts join data-* paths to the home address themselves, so those stay as they are.
    local = re.compile(
        r"\bdata-[\w-]+=\"[^\"]*\"|(?:(?<=[\"'`])|(?<=, )|(?<=url\())/(?:" + "|".join(map(re.escape, sorted(names)))
        + r")(?![\w.-])[^\"'`\s<$)]*|(?<=href=[\"'])/(?=[\"'?#])")

    def address(path):
        path, mark, rest = re.fullmatch(r"([^?#]*)([?#]?)(.*)", path).groups()
        route = unquote(path)
        # A static host serves the same HTML regardless of query parameters.
        # Point legacy video links directly to the frozen file, retaining anchors.
        if route.startswith("/review/") and mark == "?" and rest.partition("#")[0] == "edition=demo":
            route = "/demo/" + route.removeprefix("/review/")
            _, mark, rest = rest.partition("#")
        # Pages serves <route>/index.html at <route>/ and redirects the bare route there.
        slash = "/" if route in exported and route != "/" else ""
        return base + quote(route[1:]) + slash + mark + rest

    def rebase(text):
        text = local.sub(lambda m: address(m[0]) if m[0].startswith("/") else m[0], text)
        return re.sub(re.escape(MARK) + r"(/[^\"'<\s\\]*)?", lambda m: origin + address(m[1] or "/"), text)

    meta = f'\n<meta http-equiv="Content-Security-Policy" content="{policy()}">'

    def write_page(file, html):
        html = collection_status(html, file, os.environ.get("ANSWERS_STATUS"), os.environ.get("WORKBENCH_STATUS"))
        html = re.sub(rf'<a\b[^>]*\shref="{LIVE_ONLY}["?#][^>]*>.*?</a>', "", html, flags=re.S)
        html, changed = re.subn(r"<html\b([^>]*>\s*<head>)", lambda m: "<html data-static" + m[1] + meta, html, count=1)
        if not changed:
            raise SystemExit(f"{file}: <html>과 <head>를 찾지 못해 보안 정책을 넣을 수 없습니다.")
        target = out / file
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(rebase(html), encoding="utf-8")

    for route in exported:
        write_page(route.strip("/") + "/index.html" if route != "/" else "index.html",
                   server.render(store, routes[route], MARK))
    write_page("404.html", (HERE / "404.html").read_text(encoding="utf-8"))
    (out / "sitemap.xml").write_text(rebase(server.sitemap(store.latest, MARK)), encoding="utf-8")
    (out / "robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {origin}{base}sitemap.xml\n", encoding="utf-8")
    for file in [*out.rglob("*.mjs"), *out.rglob("*.js"), *out.rglob("*.css")]:
        file.write_text(rebase(file.read_text(encoding="utf-8")), encoding="utf-8")
    for file in out.rglob("*.webmanifest"):
        text = file.read_text(encoding="utf-8")
        file.write_text(re.sub(r'(?<=")/(?!/)[^"]*(?=")', lambda m: address(m[0]), text), encoding="utf-8")
    check(out, origin, base)
    # The live check compares this line, so it can tell this build from the one before it.
    digest, files = sha256(), sorted(p for p in out.rglob("*") if p.is_file())
    for file in files:
        digest.update(f"{file.relative_to(out).as_posix()}\0{file.stat().st_size}\0".encode() + file.read_bytes())
    week = (server.PLATES["weeks"] or ["-"])[-1]
    (out / "build.txt").write_text(f"{week} {digest.hexdigest()}\n", encoding="utf-8")
    return len(exported), sum(file.stat().st_size for file in files) / 1e6


def collection_status(html, file, answers, workbench):
    """Only fixed wording reaches the page. The two collections can fail independently."""
    if file == "404.html" or file.startswith(("demo/", "history/")):
        return html
    research = file.split("/")[0] in {"review", "devices", "questions", "categories"}
    if (workbench if research else answers) != "failure":
        return html
    message = ("새 측정 자료를 받지 못해 저장된 답변을 표시합니다. "
               "화면의 측정 주를 확인하세요. 다음 자동 수집 때 다시 시도합니다.")
    if research:
        # Outside the JS mount so the notice remains when the initial HTML is replaced.
        return html.replace('<main id="main"', f'<div class="wrap"><p class="notice" role="status">{message}</p></div><main id="main"', 1)
    return html.replace('<main id="main">', f'<main id="main"><p class="note" role="status">{message}</p>', 1)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--origin", required=True, help="https://example.org")
    parser.add_argument("--base", default="/", help="/genrank-one-device/")
    parser.add_argument("--out", default="dist")
    args = parser.parse_args()
    origin = args.origin.rstrip("/")
    base = f"/{args.base.strip('/')}/".replace("//", "/")
    if not re.fullmatch(r"https?://[A-Za-z0-9.-]+(:[0-9]+)?", origin):
        parser.error("--origin에는 https://example.org처럼 경로 없는 주소를 넣으세요.")
    if not re.fullmatch(r"/([A-Za-z0-9._~-]+/)*", base):
        parser.error("--base에는 /genrank-one-device/처럼 영문 경로를 넣으세요.")
    count, size = build(server.Store(""), origin, base, args.out)
    print(f"{count}쪽, {size:.0f} MB를 {args.out}에 만들었습니다: {origin}{base}")


if __name__ == "__main__":
    main()
