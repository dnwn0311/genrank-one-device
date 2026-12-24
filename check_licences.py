"""Compare data/licences.json with the MFDS register. It reports and never edits the data.

Run: python check_licences.py [slug ...]
Exit 0: everything is as stored. 1: a person must look. 2: the register could not be read.
"""

from datetime import date
from http.client import HTTPException
import json
from pathlib import Path
import re
import sys
import time
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from collect import _fold, _norm, _today

LICENCES = Path(__file__).resolve().parent / "data" / "licences.json"
REGISTER = "https://emedi.mfds.go.kr/search/data/list?"
AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/142.0 Safari/537.36"
LIMIT = 15 * 60  # seconds for the whole run
CONTROL = "제허23-690호"  # Withdrawn licences stay in the register, so this number is always found.
STATES = {"정상", "취하", "만료", "취소", "전환", "양도"}
# Until 2015 regional offices gave numbers too: 경인제신 13-280호 and 서울제신 13-280호 are two licences.
NUMBER = r"((?:체외 |서울|부산|대구|대전|광주|경인)?D?[제수][허인신]) (\d\d-\d+)호"
# Names that must stay without a number, by reason. docs/licences.md explains each one.
OUTSIDE = {"브랜드·제품군", "번호가 여럿", "판매처·서비스", "앱", "음성증폭기", "렌즈 관리용품", "식약처 목록에 없음"}


class RegisterError(Exception):
    """The register gave no answer that can be trusted. It says nothing about any licence."""


def fetch(number, page):
    # searchYn=true always returns page 1.
    query = urlencode(dict(chkList=1, nowPageNum=page, tabGubun=1, pageNum=page, searchOn="Y",
                           searchYn="true" if page == 1 else "", itemNoFullname=number))
    for wait in (1, 5, 15):
        time.sleep(wait)
        try:
            with urlopen(Request(REGISTER + query, headers={"User-Agent": AGENT}), timeout=20) as response:
                return response.read().decode("utf-8")
        except HTTPError as error:
            if error.code in (401, 403, 429):
                raise RegisterError(f"식약처 목록이 요청을 거절했습니다(HTTP {error.code}).") from None
        except (OSError, HTTPException, UnicodeDecodeError):
            pass
    raise RegisterError("식약처 목록에 연결하지 못했습니다.")


def parse(page):
    """Return the number of results and the rows of this page, from the JSON the register puts in it."""
    changed = RegisterError("식약처 목록의 화면 형식이 바뀌었습니다. check_licences.py를 고쳐야 합니다.")
    total = re.search(r'id="totSearchCnt" value="(\d+)"', page)
    start = re.search(r"var excelItemList = (?=\[)", page)
    if not total or not start:
        raise changed
    try:
        rows = json.JSONDecoder().raw_decode(page, start.end())[0]
        rows = [{k: r[k].strip() for k in ("ITEM_NO_FULLNAME", "ITEM_STATE", "RTRCN_WDRW_DT", "TYPE_NAME",
                                          "BRAND_NAME", "ENTP_NAME")} for r in rows]
    except (ValueError, KeyError, TypeError, AttributeError):
        raise changed from None
    for row in rows:
        row["ITEM_STATE"] = row["ITEM_STATE"].split("(")[0]  # 만료(유효기간)
    if bool(int(total[1])) != bool(rows) or any(row["ITEM_STATE"] not in STATES for row in rows):
        raise changed
    return int(total[1]), rows


def lookup(number):
    """All rows of one number. The search also returns longer numbers: 제허23-690호 finds 체외제허23-690호."""
    total, rows = parse(fetch(number, 1))
    page = 1
    while len(rows) < total:
        page += 1
        more = parse(fetch(number, page))[1]
        if not more or more[0] in rows:
            raise RegisterError("식약처 목록의 다음 쪽을 읽지 못했습니다.")
        rows += more
    if any(number not in row["ITEM_NO_FULLNAME"] for row in rows):
        raise RegisterError("식약처 목록이 허가번호로 찾아 주지 않습니다.")
    return [row for row in rows if row["ITEM_NO_FULLNAME"] == number]


def _listed(model, text):
    """Every word must be there: "Audeo L30·L50" stands for two models, and HEM-7121 is not HEM-7121J."""
    return all(re.search(rf"(?<![0-9a-z가-힣]){re.escape(word)}(?![0-9a-z가-힣])", text)
               for word in re.split(r"[\s·]+", _fold(model)))


def compare(device, rows):
    """Return what no longer matches the register."""
    if not rows:
        return ["식약처 목록에 이 번호가 없습니다"]
    out = []
    state, day = rows[0]["ITEM_STATE"], rows[0]["RTRCN_WDRW_DT"]
    ended = re.sub(r"(\d+)-0?(\d+)-0?(\d+)", r"\1년 \2월 \3일", day)
    if state == "정상" and "ended" in device:
        out.append(f"끝난 허가로 적었지만 식약처 상태는 정상입니다(적은 날짜 {device['ended']})")
    elif state != "정상" and device.get("ended") != ended:
        out.append(f"식약처 상태가 {state}입니다(날짜 {day or '없음'}, 적은 날짜 {device.get('ended', '없음')})")
    companies = {row["ENTP_NAME"] for row in rows}
    if companies != {device["company"]}:
        out.append(f"업체가 {', '.join(sorted(companies))}입니다(적은 업체 {device['company']})")
    text = _fold(re.sub("[™®©ⓡ]", "", " / ".join(f'{r["TYPE_NAME"]} / {r["BRAND_NAME"]}' for r in rows)))
    for plate in device["plates"]:
        listed = plate["model"] and _listed(plate["model"], text)
        # A model that only a seller prints is allowed when the note tells the buyer so.
        if plate["model"] and not listed and plate["model"] not in device.get("note", ""):
            out.append(f"{plate['name']}의 모델명 {plate['model']}이(가) 식약처 목록에 없습니다")
        # Without a source page, the register itself has to name the product, with or without the shop name.
        names = {_norm(name).removeprefix(_norm(plate["seller"] or "")) for name in [plate["name"], *plate["match"]]}
        if not plate["sources"] and not listed and not any(name and name in _norm(text) for name in names):
            out.append(f"{plate['name']}의 이름이 식약처 목록에 없고 출처도 없습니다")
    return out


def compare_noted(number, note, rows):
    """A number that a note sends the buyer to must exist, and the note must say so if it has ended."""
    if not rows:
        return [f"설명에 적은 {number}가 식약처 목록에 없습니다"]
    state = rows[0]["ITEM_STATE"]
    return [] if state == "정상" or state in note else [f"설명에 적은 {number}의 상태가 {state}입니다"]


def validate(data):
    """Return what is wrong in the file itself."""
    out, slugs, licences, names = [], set(), set(), {}
    try:
        if date.fromisoformat(data["checkedOn"]) > _today():
            out.append("checkedOn이 오늘보다 뒤입니다")
        for device in data["devices"]:
            slug, start = device["slug"], len(out)
            if not re.fullmatch(r"[a-z0-9-]+", slug) or slug in slugs:
                out.append("slug가 겹치거나 형식이 다릅니다")
            if not re.fullmatch(NUMBER, device["licence"]) or device["licence"] in licences:
                out.append("허가번호가 겹치거나 형식이 다릅니다")
            slugs.add(slug)
            licences.add(device["licence"])
            if not all(device[k] and isinstance(device[k], str) for k in ("kind", "category", "maker", "company")):
                out.append("빈 항목이 있습니다")
            if not device["questions"] or not all(re.fullmatch(r"[a-z0-9-]+", q) for q in device["questions"]):
                out.append("questions가 비었거나 형식이 다릅니다")
            if not re.fullmatch(r"\d{4}년 \d\d?월 \d\d?일", device.get("ended", "2000년 1월 1일")):
                out.append("ended 형식이 다릅니다")
            if unknown := device.keys() - {"slug", "licence", "kind", "category", "questions", "maker", "company",
                                           "plates", "note", "ended"}:
                out.append(f"모르는 항목이 있습니다: {', '.join(sorted(unknown))}")
            if not device["plates"]:
                out.append("명판이 없습니다")
            for plate in device["plates"]:
                if plate.keys() != {"name", "model", "seller", "match", "sources"} or not plate["match"]:
                    out.append(f"{plate['name']}의 항목이 다르거나 match가 비었습니다")
                if any(not s["title"] or not re.match(r"https?://", s["url"]) for s in plate["sources"]):
                    out.append(f"{plate['name']}의 출처 형식이 다릅니다")
                for name in {_norm(name) for name in plate["match"]}:
                    if not name or name in names:
                        out.append(f"이름 '{name}'이(가) {names.get(name, '빈 값')}에도 있습니다")
                    names[name] = f"{slug} {plate['name']}"
            out[start:] = [f"{slug}: {line}" for line in out[start:]]
        for reason, listed in data.get("outside", {}).items():
            if reason not in OUTSIDE:
                out.append(f"outside: 모르는 이유입니다: {reason}")
            for name in map(_norm, listed):
                if not name or name in names:
                    out.append(f"outside: 이름 '{name}'이(가) {names.get(name, '빈 값')}에도 있습니다")
                names[name] = f"outside {reason}"
    except (KeyError, TypeError, ValueError, AttributeError) as error:
        out.append(f"data/licences.json의 형식이 다릅니다({type(error).__name__}: {error})")
    return out


def check(devices):
    """Return (problems, numbers compared, numbers in all, why it stopped or None)."""
    own = {d["licence"] for d in devices}
    jobs = [(d["slug"], d["licence"], lambda rows, d=d: compare(d, rows)) for d in devices]
    for d in devices:
        for kind, digits in re.findall(NUMBER, d.get("note", "")):
            if (number := f"{kind} {digits}호") not in own:
                own.add(number)
                jobs.append((d["slug"], number, lambda rows, a=(number, d["note"]): compare_noted(*a, rows)))
    problems, done, end = [], 0, time.monotonic() + LIMIT
    try:
        # Without this, a renamed search field would look like every licence had disappeared.
        if not lookup(CONTROL):
            raise RegisterError(f"늘 있어야 할 {CONTROL}를 찾지 못했습니다. 검색 방식이 바뀐 것 같습니다.")
        for slug, licence, test in jobs:
            if time.monotonic() > end:
                raise RegisterError(f"{LIMIT // 60}분 안에 끝나지 않았습니다.")
            number = licence.replace(" ", "")
            rows = lookup(number) or lookup(number)  # One empty reply is not enough to say a licence is gone.
            problems += [f"{slug} ({licence}): {line}" for line in test(rows)]
            done += 1
    except RegisterError as error:
        return problems, done, len(jobs), str(error)
    return problems, done, len(jobs), None


def main(slugs):
    try:
        data = json.loads(LICENCES.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        print("data/licences.json을 읽지 못했습니다.")
        return 1
    if problems := validate(data):
        print(f"파일에 고칠 곳이 {len(problems)}개 있습니다. 식약처에는 묻지 않았습니다.", *problems, sep="\n- ")
        return 1
    devices = [d for d in data["devices"] if not slugs or d["slug"] in slugs]
    if missing := set(slugs) - {d["slug"] for d in devices}:
        print("목록에 없는 slug입니다:", ", ".join(sorted(missing)))
        return 1
    print(f"허가 {len(devices)}건을 식약처 목록과 맞춥니다. 1초에 한 번씩 묻습니다.", flush=True)
    problems, done, total, stopped = check(devices)
    if stopped:
        print(f"{stopped} 번호 {total}개 중 {done}개까지만 맞췄고 나머지는 알 수 없습니다.")
    if problems:
        print(f"사람이 확인할 것이 {len(problems)}개 있습니다. 자료는 고치지 않았습니다.", *problems, sep="\n- ")
        return 1
    if stopped:
        return 2
    print(f"번호 {total}개가 모두 적은 대로입니다. 허가 {len(devices)}건, 나머지는 설명에 적은 번호입니다.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
