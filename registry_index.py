"""Build static/registry/ from MFDS open data, so the browser can look up any licence number of the kinds below.

Run: DATA_GO_KR_KEY=... python registry_index.py
Sources, terms and the first run: docs/registry.md
"""

from collections import Counter
from datetime import datetime, timedelta, timezone
import gzip
from http.client import HTTPException
import json
import os
from pathlib import Path
import re
import sys
import time
from urllib.error import HTTPError
from urllib.parse import unquote, urlencode
from urllib.request import urlopen

from collect import _norm


HERE = Path(__file__).resolve().parent
OUT = HERE / "static" / "registry"
API = "https://apis.data.go.kr/1471000/"
LICENCES = "MdlpPrdlstPrmisnInfoService06/getMdlpPrdlstPrmisnItem05"  # one row per licence
MODELS = "MdeqModlInfoService01/getMdeqModlInq01"  # one row per model
# Class code in the register: the kind we show. A code without a suffix is the class before it was divided.
KINDS = {
    "A26110.02": "개인용 체내 연속혈당 측정 시스템", "J04010.01": "개인용 혈당측정기",
    "A23010.04": "자동 전자 혈압계", "A23010": "혈압계",
    "A21010.03": "전자 체온계", "A21010.04": "귀 적외선 체온계", "A21010.05": "피부 적외선 체온계",
    "A21010": "체온계", "A78010.01": "골도형 보청기", "A78010.02": "기도형 보청기", "A78010": "보청기",
    "E2BXXA2": "디지털의료기기(보청기 등)",
    "A77030.01": "매일착용 소프트 콘택트렌즈", "A77030.02": "연속착용 소프트 콘택트렌즈",
    "A77030": "소프트 콘택트렌즈", "A39050.01": "수동식 모유 착유기", "A39050.02": "전동식 모유 착유기",
    "A39050": "모유 착유기", "A83060.01": "개인용 온열기", "A83060": "개인용 온열기"}
# The register spells one kind with and without spaces, so each search is one unbroken word.
WORDS = ["혈당", "혈압계", "체온계", "보청기", "E2BXXA2", "콘택트렌즈", "착유기", "온열기"]
# Looked up on emedi.mfds.go.kr on 2026-12-24. The open data has an undocumented code instead of a status:
# these four tell what each code means, and stop the build if an ended licence would be shown as valid.
ENDED = {"수인 21-4296호": "만료", "수인 14-897호": "취하", "수허 11-154호": "취소", "제허 06-431호": "양도"}
NUMBER = re.compile(r"(체외)?(D)?([제수])([허인신])(\d\d)-(\d+)호")
PAUSE = 1
SHOWN = 12  # names and models kept for one licence
BIG = 60_000


class Stop(Exception):
    """Nothing was written. The message is shown as it is, so it never holds the address with the key."""


def _call(key, path, **query):
    """Total and rows of one page. The model API often needs most of a minute."""
    url = API + path + "?" + urlencode(dict(query, serviceKey=unquote(key), type="json"))
    for wait in (5, 30, None):
        time.sleep(PAUSE)
        try:
            with urlopen(url, timeout=120) as response:
                data = json.load(response)
            break
        except HTTPError as error:
            if error.code < 500:
                raise Stop(f"공공데이터포털이 요청을 거절했습니다(HTTP {error.code}). 서비스 키, 두 자료의 활용신청, "
                           "하루 요청 한도를 확인해 주세요.") from None
        except (OSError, HTTPException, ValueError):  # ValueError: an error page instead of JSON
            pass
        if wait is None:
            raise Stop("공공데이터포털의 응답을 받지 못했습니다. 잠시 뒤 다시 실행해 주세요.")
        time.sleep(wait)
    data = data.get("response", data)
    code = data["header"]["resultCode"] if "header" in data else "키 확인 필요"
    if code == "03":  # no data
        return 0, []
    if code != "00":
        raise Stop(f"공공데이터포털이 오류를 돌려주었습니다({code}).")
    items = data["body"].get("items") or []
    if isinstance(items, dict):  # {"item": [...]} or {"item": {...}}
        items = items["item"] if isinstance(items["item"], list) else [items["item"]]
    return int(data["body"]["totalCount"]), [item.get("item", item) for item in items]


def _rows(key, path, **query):
    seen, first, page = set(), None, 1
    while True:
        total, rows = _call(key, path, pageNo=page, **query)
        first = total if first is None else first
        if total > 200_000:
            raise Stop("품목명으로 거르지 않은 전체 자료가 왔습니다. 요청 형식이 바뀌었는지 확인해 주세요.")
        before = len(seen)
        for row in rows:
            mark = row["MDEQ_PRDLST_SN"], row.get("SEQ")
            if mark not in seen:
                seen.add(mark)
                yield row
        if len(seen) >= total or len(seen) == before:
            break
        page += 1
    if len(seen) < min(first, total):  # a record added while paging is not a gap
        raise Stop(f"자료를 일부만 받았습니다({total}건 가운데 {len(seen)}건).")


def place(number):
    """("si22", "4114", "수인 22-4114호") for "수인 22-4114 호". None for a number with a region, such as "서울 수신 14-2475 호"."""
    found = NUMBER.fullmatch("".join(number.split()))
    if not found:
        return None
    vitro, digital, made, level, year, serial = found.groups()
    code = ("v" * bool(vitro) + "d" * bool(digital) + {"제": "j", "수": "s"}[made]
            + {"허": "h", "인": "i", "신": "s"}[level])
    return code + year, serial, f"{'체외 ' if vitro else ''}{digital or ''}{made}{level} {year}-{serial}호"


def _texts(values):
    return list(dict.fromkeys(text for value in values if (text := " ".join((value or "").split()))))


def index(licences, models):
    """{file: {number: record}} with every name and model, and a count of what was left out."""
    left, codes, records, twice = Counter(), {}, {}, set()
    for row in licences:
        where = place(row["PRDUCT_PRMISN_NO"] or "")
        if not where:
            left["지역이 붙은 번호"] += 1
            continue
        file, serial, licence = where
        code = row["RTRCN_DSCTN_DIVS_CD"] or ""
        if licence in ENDED:
            codes.setdefault(code, set()).add(ENDED[licence])
        rows = sorted(models.get(row["MDEQ_PRDLST_SN"], []), key=lambda m: int(m["SEQ"]))
        home = [m for m in rows if m["EXPORT_YN"] != "예"]
        if rows and not home:
            left["수출용"] += 1
            continue
        # Without model rows only the summary is left: "MC-E533외 1건" is that model and one more.
        summary = re.fullmatch(r"(.*?)\s*외\s*(\d+)\s*건", row["TYPE_NAME"] or "")
        found = _texts(m["TYPE_INFO"] for m in home) or _texts([summary[1] if summary else row["TYPE_NAME"]])
        left["모델 목록이 없어 대표 모델만 적은 허가"] += not rows
        ended = re.sub(r"\D", "", row["RTRCN_DSCTN_DT"] or "")[:8]
        if (file, serial) in records:
            twice.add((file, serial))
        records[file, serial] = dict(
            licence=licence, status=code, endedOn=f"{ended[:4]}-{ended[4:6]}-{ended[6:]}" if len(ended) == 8 else None,
            kind=KINDS[_class(row)], company=" ".join(row["ENTRPS"].split()),
            maker=next(iter(_texts([row["MANUF_NM"], row["MNFT_CLNT_NM"]])), None),
            names=_texts(m["PRDT_NM_INFO"] for m in home), models=found,
            modelCount=1 + int(summary[2]) if summary and not rows else len(found))
    for where in twice:  # two records claim one number, so neither may be shown for it
        del records[where]
        left["두 기록이 함께 쓰는 번호"] += 1

    if missing := [n for n in ENDED if place(n)[:2] not in records]:
        raise Stop(f"식약처 화면에서 확인한 허가가 받은 자료에 없습니다: {', '.join(missing)}")
    if "" in codes:
        raise Stop(f"끝난 허가가 정상으로 나옵니다: {', '.join(n for n in ENDED if not records[place(n)[:2]]['status'])}. "
                   "docs/registry.md의 '첫 실행'을 봐 주세요.")
    files = {}
    for (file, serial), record in sorted(records.items(), key=lambda r: (r[0][0], int(r[0][1]))):
        code = record["status"]
        if code and code not in codes:
            raise Stop(f"뜻을 모르는 상태 코드입니다: {code}({record['licence']}). docs/registry.md의 '첫 실행'을 봐 주세요.")
        record["status"] = "·".join(sorted(codes[code])) if code else "정상"
        files.setdefault(file, {})[serial] = record
    return files, left


def _class(row):
    return re.sub(r"\(.*", "", row["MEA_CLASS_NO"] or "").strip()


def differences(files, devices):
    """What the index says otherwise than the hand-checked data/licences.json."""
    for device in devices:
        licence, where = device["licence"], place(device["licence"])
        if not where:  # regional numbers are left out of the index
            continue
        record = files.get(where[0], {}).get(where[1])
        if not record:
            yield f"{licence}: 목록에 없음"
            continue
        if (record["status"] == "정상") == bool(device.get("ended")):
            yield f"{licence}: 상태가 {record['status']}"
        known = _norm(" ".join(record["names"] + record["models"]))
        for plate in device["plates"]:
            if plate["model"] and _norm(plate["model"]) not in known:
                yield f"{licence}: 모델 {plate['model']} 없음"


def _guard(files):
    """A register only grows: ended licences stay in it."""
    new = Counter(record["kind"] for items in files.values() for record in items.values())
    old = Counter(record["kind"] for path in OUT.glob("*.json") if path.stem != "index"
                  for record in json.loads(path.read_text(encoding="utf-8"))["items"].values())
    for kind in KINDS.values():
        if not new[kind]:
            raise Stop(f"{kind} 기록이 하나도 없습니다.")
        if new[kind] < old[kind] * .95:
            raise Stop(f"{kind} 기록이 {old[kind]}건에서 {new[kind]}건으로 줄었습니다. "
                       "맞는 변화라면 static/registry 폴더를 지우고 다시 실행해 주세요.")
    return new


def _save(files, today, kinds):
    """One record a line, so a refresh changes few lines. The index goes last and never names a missing file."""
    def dump(value):
        return json.dumps(value, ensure_ascii=False, separators=(",", ":"))

    texts = {}
    for file, items in files.items():
        lines = (f"{dump(serial)}:" + dump(dict(r, names=r["names"][:SHOWN], models=r["models"][:SHOWN]))
                 for serial, r in items.items())
        texts[file] = f'{{"checkedOn":"{today}","items":{{\n' + ",\n".join(lines) + "\n}}\n"
    texts["index"] = dump(dict(checkedOn=today, kinds=kinds, files=list(files),
                               count=sum(map(len, files.values())))) + "\n"
    OUT.mkdir(parents=True, exist_ok=True)
    try:
        for name, text in texts.items():
            (OUT / f"{name}.tmp").write_text(text, encoding="utf-8")
        for name in texts:
            os.replace(OUT / f"{name}.tmp", OUT / f"{name}.json")
    finally:
        for path in OUT.glob("*.tmp"):
            path.unlink()
    for path in OUT.glob("*.json"):
        if path.stem not in texts:
            path.unlink()
    return {name: (len(text.encode()), len(gzip.compress(text.encode()))) for name, text in texts.items()}


def refresh(key):
    licences = {}
    for word in WORDS:
        for row in _rows(key, LICENCES, numOfRows=100, PRDUCT=word):
            if _class(row) in KINDS:
                licences[row["MDEQ_PRDLST_SN"]] = row
        print(f"{word}: 지금까지 허가 {len(licences)}건", flush=True)
    models = {}
    for name in sorted({row["PRDUCT"] for row in licences.values()}):
        for row in _rows(key, MODELS, numOfRows=500, PRDLST_NM=name):
            if row["MDEQ_PRDLST_SN"] in licences:
                rows = models.setdefault(row["MDEQ_PRDLST_SN"], {})
                rows[row["SEQ"]] = {k: row[k] for k in ("SEQ", "TYPE_INFO", "PRDT_NM_INFO", "EXPORT_YN")}
        print(f"모델, {name}: 지금까지 허가 {len(models)}건", flush=True)
    files, left = index(licences.values(), {sn: list(rows.values()) for sn, rows in models.items()})
    kinds = _guard(files)
    devices = json.loads((HERE / "data" / "licences.json").read_text(encoding="utf-8"))["devices"]
    differ = list(differences(files, devices))
    today = (datetime.now(timezone.utc) + timedelta(hours=9)).date().isoformat()
    sizes = _save(files, today, list(dict.fromkeys(KINDS.values())))

    print(f"허가 {sum(kinds.values())}건, 파일 {len(files)}개, 저장소 {sum(s for s, _ in sizes.values()) / 1e6:.1f}MB")
    for kind, count in kinds.items():
        print(f"  {kind}: {count}건")
    for reason, count in left.items():
        print(f"  {reason}: {count}건")
    big = [f"{name} {packed / 1000:.0f}KB" for name, (_, packed) in sizes.items() if packed > BIG]
    print("압축해도 60KB가 넘는 파일: " + (", ".join(big) or "없음"))
    print("data/licences.json과 다른 점: " + ("; ".join(differ) or "없음"))
    # A licence that ended is news for the owner, so register.yml puts these lines in its issue.
    for line in differ:
        if ": 모델 " not in line:
            print(f"data/licences.json을 확인하세요. {line}", file=sys.stderr)


def main():
    key = os.environ.get("DATA_GO_KR_KEY", "").strip()
    try:
        if not key:
            raise Stop("DATA_GO_KR_KEY 환경 변수에 공공데이터포털 서비스 키를 넣어 주세요. 받는 방법은 docs/registry.md에 있습니다.")
        refresh(key)
    except Stop as error:
        print(f"{error} 저장된 목록은 그대로 두었습니다.", file=sys.stderr)
        return 1
    except (OSError, LookupError, AttributeError, TypeError, ValueError) as error:
        print(f"자료 형식이 예상과 다르거나 파일을 다루지 못했습니다({type(error).__name__}). "
              "저장된 목록은 그대로 두었습니다.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
