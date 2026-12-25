"""Confirm that the public address serves the build that was just deployed.

Run: python3 .github/scripts/live_check.py https://dnwn0311.github.io/genrank-one-device/ ["content of build.txt"]
Without the second part it checks whatever build is live now.
"""
from http.client import HTTPException
import re
import sys
import time
from urllib.error import HTTPError
from urllib.parse import urljoin
from urllib.request import urlopen

TRIES, PAUSE = 20, 15  # a new deployment reaches every edge within a few minutes


def fetch(url):
    try:
        with urlopen(url, timeout=20) as response:
            return response.status, response.read().decode("utf-8", "replace")
    except HTTPError as error:
        return error.code, ""
    except (OSError, HTTPException):
        return 0, ""


def look(home, expected):
    """Return what is wrong with the live site, or an empty list."""
    fresh = "?check=" + str(time.time_ns())  # a new address each time, so no cache answers
    build = fetch(home + "build.txt" + fresh)[1].strip()
    if not re.fullmatch(r"\S+ [0-9a-f]{64}", build):
        return ["공개 주소에서 build.txt를 읽지 못했습니다."]
    if expected and build != expected:
        return [f"공개 주소가 아직 이전 배포({build.split()[0]} 주 자료)를 보여 줍니다."]
    week = build.split()[0]
    listed = re.findall(r"<loc>([^<]+)</loc>", fetch(home + "sitemap.xml" + fresh)[1])
    pages = {home: "<form"}
    for folder in ("licences/", "answers/"):
        found = [url for url in listed if url.startswith(home + folder)]
        if not found:
            return [f"공개된 sitemap.xml에 {folder} 쪽이 없습니다."]
        pages[found[0]] = pages[found[-1]] = "<h1>"
    problems = []
    for url, part in pages.items():
        status, html = fetch(url + fresh)
        if status != 200:
            problems.append(f"{url} 쪽이 열리지 않습니다(HTTP {status}).")
        elif part not in html or f'data-week="{week}"' not in html:
            problems.append(f"{url} 쪽의 내용이 {week} 주 자료가 아닙니다.")
    html = fetch(home + fresh)[1]
    for name in dict.fromkeys(re.findall(r'(?:src|href)="([^"]+\.(?:mjs|css))"', html)):
        if fetch(urljoin(home, name) + fresh)[0] != 200:
            problems.append(f"{name} 파일이 열리지 않습니다.")
    if fetch(home + "no-such-page" + fresh)[0] != 404:
        problems.append("없는 주소를 열었을 때 404가 나오지 않습니다.")
    return problems


def main(home, expected=""):
    home = home.rstrip("/") + "/"
    for left in reversed(range(TRIES)):
        problems = look(home, expected.strip())
        if not problems or not expected or not left:
            break
        time.sleep(PAUSE)
    if problems:
        print("\n".join(problems), file=sys.stderr)
        return 1
    print(f"{home} 주소가 정상입니다.")
    return 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:3]))
