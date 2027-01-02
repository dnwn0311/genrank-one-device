"""Local research workbench. No build step and no third-party runtime modules."""
import argparse
from copy import deepcopy
from datetime import date, datetime, timezone
from hashlib import sha256
from html import escape
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
import socket
from string import Template
import threading
import time
from urllib.parse import quote
import webbrowser

from data_service import refresh, DataError
from discovery import Discovery
from first_page import first_page, SITE
import plates
import public_pages
from view_scope import watch_index

HERE = Path(__file__).resolve().parent
CACHE = HERE / "data" / "latest.json"
DEMO = json.loads((HERE / "data/demo.json").read_text(encoding="utf-8"))
CONTENT = {
    "baro": dict(name="바로잰 Fit", kind="연속혈당측정기", vendor="한독",
                 category="products-health-monitors", categoryName="가정용 건강 측정기기",
                 link="https://www.handok.co.kr/product/detail?idx=244", picture="sensor",
                 evidence="한독은 제품명에 ‘바로잰Fit’, 같은 페이지의 태그에 ‘바로잰 핏’을 씁니다. 품목허가번호는 제허 23-690호입니다."),
    "hfs": dict(name="휴비딕 HFS-1000", kind="비접촉 적외선 체온계", vendor="휴비딕",
                category="products-health-monitors", categoryName="가정용 건강 측정기기",
                link="https://hubdic.co.kr/product/" + quote("비접촉-적외선-체온계-hfs-1000") + "/27",
                picture="thermometer", evidence="휴비딕은 비접촉 적외선 체온계에 모델명 HFS-1000을 씁니다. 접미사나 제품군이 다른지 확인한 뒤 판정하세요."),
    "alcon": dict(name="알콘 TOTAL30", kind="한 달용 콘택트렌즈", vendor="알콘",
                  category="products-health-contacts", categoryName="콘택트렌즈",
                  link="https://www.myalcon.com/kr/contact-lenses/monthly/total30/", picture="lens",
                  evidence="두 등록명은 같은 TOTAL30 제품군에 속합니다. 기본형·난시용·다초점용 중 어느 유형인지 확인할 수 없어 판정 보류를 권합니다."),
}
TYPES = {".mjs": "text/javascript; charset=utf-8", ".js": "text/javascript; charset=utf-8",
         ".css": "text/css; charset=utf-8", ".svg": "image/svg+xml", ".woff2": "font/woff2",
         ".png": "image/png", ".webp": "image/webp", ".jpg": "image/jpeg", ".jpeg": "image/jpeg",
         ".ico": "image/x-icon", ".json": "application/json; charset=utf-8",
         ".webmanifest": "application/manifest+json; charset=utf-8"}
LICENSES = {"/licenses/pretendard.txt", "/licenses/lucide.txt"}
STATIC_PATH = re.compile(r"/static/(?:[A-Za-z0-9_-]+/)*[A-Za-z0-9_-][A-Za-z0-9._-]*|/site\.webmanifest")
HEAD = Template((HERE/"index.html").read_text(encoding="utf-8")) if (HERE/"index.html").exists() else None
PAGE = Template((HERE / "page.html").read_text(encoding="utf-8"))
PLATES = plates.load(HERE / "data")

def iso():
    return datetime.now(timezone.utc).isoformat()


def validate_cache(record, key=""):
    """Only restore complete, renderable snapshots. Keep the demo intact on failure."""
    def require(condition):
        if not condition:
            raise ValueError("Invalid snapshot")

    def text(value):
        return isinstance(value, str) and bool(value.strip()) and value.isprintable()

    data = record["snapshot"]
    # Validate the same public schema for disk restores and fresh snapshots.
    # No API secret, whole upstream response, or extra fields may reach HTML.
    if key:
        require(key not in json.dumps(data, ensure_ascii=False))
    require(set(data) == {"weeks", "fetchedAt", "cases"})
    for stamp in (record["checked"], data["fetchedAt"]):
        require(datetime.fromisoformat(stamp).tzinfo is not None)
    weeks = data["weeks"]
    require(isinstance(weeks, list) and len(weeks) == 4 and weeks == sorted(set(weeks)))
    for value in weeks:
        sunday = date.fromisoformat(value)
        require(sunday.isoformat() == value and sunday.weekday() == 6)
    require(weeks[-1] >= DEMO["weeks"][-1] and set(data["cases"]) == set(CONTENT))
    for code in CONTENT:
        case, baseline = data["cases"][code], DEMO["cases"][code]
        require(set(case) == set(baseline) and case["slug"] == baseline["slug"] and text(case["question"]))
        require(isinstance(case["entities"], list) and isinstance(case["responses"], list))
        ids = []
        for item in case["entities"]:
            require(set(item) == {"id", "name", "slug", "aliases"})
            require(re.fullmatch(r"[A-Za-z0-9_-]+", item["id"]) and item["id"] not in ids)
            require(text(item["name"]) and text(item["slug"]))
            require(isinstance(item["aliases"], list) and all(map(text, item["aliases"])))
            ids.append(item["id"])
        original = [item["id"] for item in baseline["entities"]]
        require(ids[:len(original)] == original)
        if code == "alcon":
            require(case["entities"] == baseline["entities"])
        seen = set()
        for row in case["responses"]:
            require(set(row) == {"week", "model", "status", "ids", "version"})
            require(text(row["model"]) and text(row["version"]))
            pair = row["week"], row["model"]
            require(pair not in seen and row["status"] in ("ok", "empty", "failed"))
            require(isinstance(row["ids"], list) and set(row["ids"]).issubset(ids))
            require(len(set(row["ids"])) == len(row["ids"]))
            seen.add(pair)
        require({w for w, _ in seen} == set(weeks))


class Store:
    def __init__(self, key, path=CACHE):
        self.key = key
        self.path = path
        self.discovery = Discovery(key, path.parent / "discovery")
        self.discovery.reference_ids = {item["slug"]: item["entities"][0]["id"]
                                        for item in DEMO["cases"].values()}
        self.lock = threading.Lock()
        self.retry = 0
        self.note = ""
        self.latest = DEMO
        self.checked = DEMO["fetchedAt"]
        if path.exists():
            try:
                record = json.loads(path.read_text(encoding="utf-8"))
                # A two-case installation can use the verified lens rows only
                # for the exact same four weeks. Do not rewrite its file here.
                snapshot = record["snapshot"]
                if set(snapshot["cases"]) == {"baro", "hfs"} and snapshot["weeks"] == DEMO["weeks"]:
                    snapshot["cases"]["alcon"] = deepcopy(DEMO["cases"]["alcon"])
                    snapshot["fetchedAt"] = max(snapshot["fetchedAt"], DEMO["fetchedAt"],
                                                key=datetime.fromisoformat)
                validate_cache(record, key)
                self.latest, self.checked = record["snapshot"], record["checked"]
            except (OSError, KeyError, ValueError, TypeError, RecursionError, OverflowError):
                self.note = "저장본을 읽지 못해 검증한 4주 자료를 표시합니다."
    def sync(self, force=False, pause=0):
        if not self.key:
            raise DataError("저장된 API 자료를 보고 있습니다. 최신 자료를 받으려면 서버에 키를 설정해 주세요.")
        if not self.lock.acquire(False):
            raise DataError("이미 새 측정 주를 확인하고 있습니다. 잠시 후 확인해 주세요.")
        try:
            wait = self.retry - time.monotonic()
            if wait > 0:
                raise DataError(f"{int(wait)+1}초 뒤에 다시 확인해 주세요.",retry_after=int(wait)+1)
            self.retry = time.monotonic() + 60
            value = refresh(self.key, self.latest, force=force, pause=pause)
            if value["weeks"][-1] < self.latest["weeks"][-1]:
                raise DataError("완료된 측정 주가 저장본보다 이전입니다. 기존 자료를 유지합니다.")
            updated = value is not self.latest
            checked = iso()
            record = {"checked": checked, "snapshot": value}
            try:
                validate_cache(record, self.key)
            except (KeyError, ValueError, TypeError, RecursionError, OverflowError):
                raise DataError("새 자료의 형식을 확인할 수 없어 기존 자료를 유지합니다.") from None
            tmp = self.path.with_suffix(".tmp")
            tmp.write_text(json.dumps(record, ensure_ascii=False),encoding="utf-8")
            tmp.replace(self.path)
            self.latest, self.checked, self.note = value, checked, ""
            return updated
        except DataError as exc:
            if exc.retry_after:
                self.retry = max(self.retry, time.monotonic()+exc.retry_after)
            if self.key in str(exc):
                self.note = "자료를 불러오지 못했습니다."
                raise DataError(self.note, retry_after=exc.retry_after) from None
            self.note = str(exc)
            raise
        except OSError:
            self.note = "저장에 실패해 기존 데이터를 유지합니다. 폴더의 쓰기 권한을 확인해 주세요."
            raise DataError(self.note) from None
        except Exception:
            self.note = "갱신 중 오류가 발생해 기존 자료를 유지합니다. 잠시 후 다시 시도해 주세요."
            raise DataError(self.note) from None
        finally:
            self.lock.release()
    def stale(self):
        return bool(self.key and time.time()-datetime.fromisoformat(self.checked).timestamp()>12*3600)
    def auto(self):
        if self.stale() and time.monotonic()>=self.retry:
            try:
                self.sync()
            except DataError:
                pass

def pages(snapshot):
    routes={"/":("baro", ""), "/history":("baro","판정 기록"),
            "/search": ("baro", "의료기기 검색")}
    for code,meta in CONTENT.items():
        item = snapshot["cases"][code]
        routes.setdefault("/categories/"+meta["category"], (code, meta["categoryName"]))
        routes["/review/"+code]=(code,"")
        routes["/demo/"+code]=(code,"")
        routes["/questions/"+item["slug"]]=(code,item["question"])
        for e in item["entities"]:
            routes["/devices/"+e["id"]]=(code,e["name"])
    # The licence pages take over the home page.
    routes.update(dict.fromkeys(public_pages.routes(PLATES)))
    return routes


PUBLIC_RESEARCH = ("/review/", "/categories/", "/devices/", "/questions/")


def sitemap(snapshot, origin):
    """Use the same routes as HTML rendering, excluding private and replay views."""
    entries = "".join(
        "<url><loc>" + escape(origin + path) + "</loc></url>"
        for path, research in pages(snapshot).items()
        if research is None or path.startswith(PUBLIC_RESEARCH)
    )
    return ('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' + entries + '</urlset>')


def script_json(value):
    """Serialize JSON for raw script text without permitting HTML end tags."""
    return (json.dumps(value, ensure_ascii=False, separators=(",", ":"))
            .replace("<", r"\u003c").replace(">", r"\u003e").replace("&", r"\u0026"))


def breadcrumb(trail, origin):
    return {
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": position, "name": label, "item": origin + route}
            for position, (route, label) in enumerate(trail, 1)
        ],
    }


def render_plates(path, origin):
    page = public_pages.body(PLATES, path)
    if page is None:
        return None
    url = origin + path
    name = f"og-{page['cover']}.png"
    image = origin + "/static/" + (name if (HERE / "static" / name).exists() else "og-plates.png")
    schema = {"@context": "https://schema.org", "@type": page["kind"], "url": url, "name": page["title"],
              "description": page["description"], "inLanguage": "ko-KR", "image": image}
    if page["sources"]:
        schema["isBasedOn"] = page["sources"]
    if page.get("trail"):
        schema["breadcrumb"] = breadcrumb(page["trail"], origin)
    return PAGE.substitute(
        title=escape(page["title"]), description=escape(page["description"]), url=escape(url),
        cover=escape(image), cover_alt=escape(page["title"]), schema=script_json(schema),
        genrank=plates.GENRANK + ("c/" + page["category"] if page["category"] else ""),
        view_css=('<link rel="stylesheet" href="/static/api-proof.css">' if path == "/genrank-api" else
                  '<link rel="stylesheet" href="/static/continuity.css"><link rel="stylesheet" href="/static/scope.css">' if path == "/continuity/check" else
                  '<link rel="stylesheet" href="/static/continuity.css"><link rel="stylesheet" href="/static/trial.css">' if path == "/continuity/trial" else
                  '<link rel="stylesheet" href="/static/continuity.css">' if path == "/continuity" else
                  '<link rel="stylesheet" href="/static/followup.css">' if path == "/split/follow" else
                  '<link rel="stylesheet" href="/static/split.css">' if path.startswith("/split") else
                  '<link rel="stylesheet" href="/static/home.css"><link rel="stylesheet" href="/static/detail.css">' +
                  ('<link rel="stylesheet" href="/static/continuity.css">' if path == "/" else "")),
        body=page["html"], checked=PLATES["checkedOn"], week=(PLATES["weeks"] or [""])[-1])


def render(store, path, origin, frozen=False):
    page = render_plates(path, origin)
    if page is not None:
        return page
    frozen = frozen or path.startswith("/demo/")
    data = DEMO if frozen else store.latest
    route = pages(data).get(path)
    if route is None:
        return None
    code = route[0]
    page = first_page(path, code, data, CONTENT, frozen, answers=PLATES["questions"])
    url = origin+path
    image = origin + "/static/og-" + page["cover"] + ".png"
    image_alt = {"home": SITE, "monitors": "바로잰 Fit과 휴비딕 HFS-1000 명칭 판정"}.get(
        page["cover"], CONTENT[code]["name"] + " 명칭 판정")
    schema = {
        "@context": "https://schema.org", "@type": page["schema_type"],
        "url": url, "name": page["title"], "description": page["description"],
        "inLanguage": "ko-KR", "image": image,
        "isPartOf": {"@type": "WebSite", "name": SITE, "url": origin + "/"},
    }
    if page["sources"]:
        schema["isBasedOn"] = page["sources"]
        schema["temporalCoverage"] = data["weeks"][0] + "/" + data["weeks"][-1]
    if page["trail"]:
        schema["breadcrumb"] = breadcrumb(page["trail"], origin)
    if page.get("about"):
        schema["about"] = page["about"]
    if page["schema_type"] == "CollectionPage":
        items = [dict(name=meta["name"], url=origin+"/review/"+key) for key, meta in CONTENT.items()
                 if meta["category"] == page["category_slug"]]
        schema["mainEntity"] = {
            "@type": "ItemList", "numberOfItems": len(items),
            "itemListElement": [{"@type": "ListItem", "position": i, **item} for i, item in enumerate(items, 1)]}
    data_obj = {"snapshot":data, "code":code, "meta":CONTENT, "hasKey":bool(store.key) and not frozen,
                "checked":data["fetchedAt"] if frozen else store.checked,
                "note":"" if frozen else store.note, "frozen":frozen,
                "hasArchive":store.latest["weeks"]!=DEMO["weeks"],"archiveWeeks":DEMO["weeks"]}
    robots = "noindex, follow"
    if path == "/history":
        robots = "noindex, nofollow"
    elif path.startswith(PUBLIC_RESEARCH) and not frozen:
        robots = "index, follow"
    return HEAD.substitute(
        title=escape(page["title"]), description=escape(page["description"]), url=escape(url),
        cover=escape(image), cover_alt=escape(image_alt), category_slug=page["category_slug"],
        robots=robots,
        first=page["body"], boot=script_json(data_obj), schema=script_json(schema))

class Handler(BaseHTTPRequestHandler):
    timeout = 10
    server_version = "OneDevice"
    sys_version = ""

    def log_message(self,*args):
        pass

    def handle_one_request(self):
        self.started = False
        try:
            super().handle_one_request()
        except (ConnectionError, TimeoutError):
            self.close_connection = True
        except Exception:
            # Do not expose request data, filesystem paths or exception text on the wire.
            self.close_connection = True
            if not self.started:
                try:
                    self.send_error(500)
                except OSError:
                    pass

    def parse_request(self):
        if not super().parse_request():
            return False
        # BaseHTTPRequestHandler normalizes // paths. Accept only unambiguous origin-form URLs.
        if (not self.path.startswith("/") or self.path != self.requestline.split()[1]
                or "#" in self.path):
            self.send_error(400)
            return False
        return True

    def send_error(self, code, message=None, explain=None):
        self.close_connection = True
        detail = "요청을 확인해 주세요." if code < 500 or code == 501 else "응답을 만들지 못했습니다. 잠시 후 다시 시도해 주세요."
        self.send(code, detail)

    def send(self, status, body, mime="text/plain; charset=utf-8", *, etag=None, retry_after=None):
        if isinstance(body,str):
            body=body.encode("utf-8")
        self.started = True
        self.send_response(status)
        self.send_header("Content-Type",mime)
        if status != 304:
            self.send_header("Content-Length",str(len(body)))
        self.send_header("Cache-Control", "no-cache" if etag else "no-store")
        if etag:
            self.send_header("ETag", etag)
        if isinstance(retry_after, int) and retry_after > 0:
            self.send_header("Retry-After", str(retry_after))
        if status >= 400 or self.command == "POST" or self.path.partition("?")[0] == "/history":
            self.send_header("X-Robots-Tag", "noindex, nofollow")
        self.send_header("X-Content-Type-Options","nosniff")
        self.send_header("Referrer-Policy","no-referrer")
        self.send_header("Content-Security-Policy","default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'")
        self.end_headers()
        if self.command != "HEAD" and status != 304:
            self.wfile.write(body)

    def host(self):
        p=self.server.server_port
        return self.headers.get_all("Host") in ([f"127.0.0.1:{p}"], [f"localhost:{p}"])

    def do_HEAD(self):
        self.do_GET()

    def send_asset(self, path):
        asset = HERE / path[1:]
        mime = "text/plain; charset=utf-8" if path in LICENSES else TYPES.get(asset.suffix)
        if not mime:
            return self.send(404, "파일을 찾을 수 없습니다.")
        try:
            # Refuse redirects through symlinks, including parent folders and Windows junctions.
            if asset.resolve(strict=True) != asset or not asset.is_file():
                return self.send(404, "파일을 찾을 수 없습니다.")
            body = asset.read_bytes()
        except (FileNotFoundError, NotADirectoryError):
            return self.send(404, "파일을 찾을 수 없습니다.")
        except (OSError, RuntimeError):
            return self.send(503, "파일을 열지 못했습니다. 잠시 후 다시 시도해 주세요.")
        if path in LICENSES:
            return self.send(200, body, mime)
        etag = '"' + sha256(body).hexdigest() + '"'
        tags = {part.strip() for value in self.headers.get_all("If-None-Match", []) for part in value.split(",")}
        status = 304 if tags.intersection({"*", etag, "W/" + etag}) else 200
        return self.send(status, body, mime, etag=etag)

    def do_GET(self):
        if not self.host():
            return self.send(403,"Local requests only")
        # Both loopback aliases use the same canonical host. Never reflect incoming Host values.
        origin = f"http://127.0.0.1:{self.server.server_port}"
        path, _, query = self.path.partition("?")
        store=self.server.store
        if path=="/static/watch-week.json":
            return self.send(200,watch_index(PLATES),TYPES[".json"])
        if path in LICENSES or STATIC_PATH.fullmatch(path):
            return self.send_asset(path)
        if path=="/robots.txt":
            return self.send(200,"User-agent: *\nAllow: /\nSitemap: "+origin+"/sitemap.xml\n")
        if path=="/sitemap.xml":
            return self.send(200, sitemap(store.latest, origin), "application/xml; charset=utf-8")
        frozen = path.startswith("/demo/") or "edition=demo" in query.split("&")
        page = render(store, path, origin, frozen)
        if page is None:
            return self.send(404,"페이지를 찾을 수 없습니다.")
        self.send(200,page,"text/html; charset=utf-8")
        if self.command == "GET" and not frozen and store.stale() and not store.lock.locked():
            threading.Thread(target=store.auto,daemon=True).start()

    def discovery_input(self, action):
        """Read a UTF-8 JSON request without accepting duplicate keys or oversized bodies."""
        sizes = self.headers.get_all("Content-Length", [])
        if ("Transfer-Encoding" in self.headers or len(sizes) != 1
                or not re.fullmatch(r"[0-9]{1,10}", sizes[0])):
            raise ValueError
        size = int(sizes[0])
        if size > 2048:
            raise OverflowError
        raw = self.rfile.read(size)
        if len(raw) != size:
            raise ValueError

        def unique_fields(pairs):
            fields = dict(pairs)
            if len(fields) != len(pairs):
                raise ValueError
            return fields

        payload = json.loads(raw.decode("utf-8"), object_pairs_hook=unique_fields)
        if not isinstance(payload, dict):
            raise ValueError
        if action == "search":
            q = payload.get("q")
            if set(payload) != {"q"} or not isinstance(q, str):
                raise ValueError
            if q and (not q.isprintable() or len(q) > 100 or len(q.strip()) < 2):
                raise ValueError
            return {"q": q.strip()}
        if set(payload) == {"pair"}:
            if not isinstance(payload["pair"], str) or not re.fullmatch(r"[a-f0-9]{24}", payload["pair"]):
                raise ValueError
            return payload
        if set(payload) == {"ids", "slug"}:
            ids = payload["ids"]
            if (isinstance(ids, list) and len(ids) == 2 and ids[0] != ids[1]
                    and all(isinstance(x, str) and re.fullmatch(r"[A-Za-z0-9_-]{1,180}", x)
                            for x in (*ids, payload["slug"]))):
                return payload
        raise ValueError

    def reject_unread(self, status, message):
        """Discard small pending bodies so Windows delivers the error before closing."""
        self.send(status, json.dumps({"error": message}), "application/json; charset=utf-8")
        length = self.headers.get("Content-Length", "")
        if re.fullmatch(r"[0-9]{1,10}", length) and int(length):
            try:
                self.connection.settimeout(0.2)
                self.rfile.read(min(int(length), 4096))
            except OSError:
                pass

    def do_POST(self):
        action = {"/api/refresh": "refresh", "/api/search": "search", "/api/compare": "compare"}.get(self.path)
        if (not action or not self.host()
                or self.headers.get_all("Origin") != ["http://" + self.headers["Host"]]
                or self.headers.get_all("X-Local-Review") != [action]):
            return self.reject_unread(403, "Local requests only")
        mime = "application/json; charset=utf-8"
        if action == "refresh":
            if "Transfer-Encoding" in self.headers or self.headers.get_all("Content-Length", []) not in ([], ["0"]):
                return self.reject_unread(400, "갱신 요청에는 본문을 넣지 마세요.")
        else:
            if (len(self.headers.get_all("Content-Type", [])) != 1
                    or self.headers.get_content_type() != "application/json"):
                return self.reject_unread(415, "JSON 형식으로 요청해 주세요.")
            try:
                payload = self.discovery_input(action)
            except OverflowError:
                return self.reject_unread(413, "요청 크기가 너무 큽니다.")
            except (ValueError, RecursionError):
                return self.send(400, json.dumps({"error": "검색어나 비교 대상을 확인해 주세요."}), mime)
        store = self.server.store
        retry_after = None
        try:
            if action == "refresh":
                updated = store.sync()
                out = {"updated": updated, "checked": store.checked, "end": store.latest["weeks"][-1]}
            elif action == "search":
                out = store.discovery.search(payload["q"], store.latest["weeks"])
            elif "pair" in payload:
                out = store.discovery.compare(payload["pair"], store.latest["weeks"])
            else:
                out = store.discovery.manual(payload["ids"], payload["slug"], store.latest["weeks"])
            body = json.dumps(out, ensure_ascii=False, allow_nan=False)
            if store.key and store.key in body:
                raise ValueError
            status = 200
        except DataError as err:
            status = 429 if err.retry_after else 503
            retry_after = err.retry_after
            msg = str(err)
            if store.key and store.key in msg:
                msg = "자료를 불러오지 못했습니다."
            body = json.dumps({"error": msg}, ensure_ascii=False)
        except Exception:
            status = 500
            body = json.dumps({"error": "자료를 처리하지 못했습니다. 잠시 후 다시 시도해 주세요."})
        self.send(status, body, mime, retry_after=retry_after)

class ReviewServer(ThreadingHTTPServer):
    # The browser loads the stylesheet, font, illustrations and ES modules together.
    request_queue_size = 64
    # On Windows, SO_REUSEADDR can allow a second process to serve the same
    # port, making reloads nondeterministic. Keep this address exclusive.
    allow_reuse_address = os.name != "nt"

    def server_bind(self):
        if os.name == "nt":
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--port",type=int,default=8765)
    parser.add_argument("--sync-only",action="store_true")
    parser.add_argument("--open",action="store_true")
    args=parser.parse_args()
    store=Store(os.environ.pop("GENRANK_API_KEY","").strip())
    if args.sync_only:
        try:
            # A basic key allows 10 requests a minute and a new week takes 13.
            store.sync(pause=6.5)
        except DataError as e:
            raise SystemExit(str(e))
        print("API sync OK",store.latest["weeks"],[len(v["responses"]) for v in store.latest["cases"].values()])
        return
    try:
        local = ReviewServer(("127.0.0.1",args.port),Handler)
    except OSError:
        raise SystemExit(f"127.0.0.1:{args.port}에서 시작할 수 없습니다. 실행 중인 서버를 확인하거나 --port로 다른 포트를 선택하세요.") from None
    with local as server:
        server.store=store
        url=f"http://127.0.0.1:{server.server_port}/"
        print(url,flush=True)
        if args.open:
            webbrowser.open(url)
        try: server.serve_forever()
        except KeyboardInterrupt: pass

if __name__ == "__main__":
    main()

