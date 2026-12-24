"""Offline tests. The server is fake: it filters and pages like the two open data services."""

from contextlib import redirect_stderr, redirect_stdout
import gzip
import io
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.parse import parse_qs, urlsplit


sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import registry_index
from registry_index import ENDED, KINDS, OUT, Stop, _call, differences, place


KEY = "secret%2Bkey"
# A row as the service sent it in November 2026, kept by github.com/itso-wavy/korean-onlabel-mcp (MIT).
RECORDED = {
    "ENTRPS": "한국오므론헬스케어(주)", "PRDUCT": "귀 적외선 체온계", "GRADE": "2", "PRDUCT_PRMISN_NO": "수인 26-4414 호",
    "PRMISN_DT": "20260615", "USE_PURPS": "환자의 귀 온도를 적외선 발광을 통하여 측정함으로써 체온을 측정하기 위한 측정기",
    "MEA_CLASS_NO": "A21010.04(2)", "TYPE_NAME": "MC-E533외 1건", "RTRCN_DSCTN_DIVS_CD": None, "RTRCN_DSCTN_DT": None,
    "MDEQ_PRDLST_SN": "2026003594", "BRNO": "1058685308", "MNFT_CLNT_NM": "OMRON HEALTHCARE Co., Ltd.",
    "MANUF_NM": "AViTA Corporation / AViTA (Wujiang) Co., Ltd.", "CHG_DT": "2026-06-15"}
# The answer to a request without a key on 2026-12-24, with HTTP 401.
REFUSED = {"OpenAPI_ServiceResponse": {"cmmMsgHeader": {
    "errMsg": "SERVICE_KEY_IS_NULL", "returnAuthMsg": "서비스 접근거부", "returnReasonCode": "20"}}}


def page(rows, total=None, code="00"):
    return {"header": {"resultCode": code, "resultMsg": "-"}, "body": {
        "pageNo": 1, "totalCount": len(rows) if total is None else total, "numOfRows": 100, "items": rows}}


def licence(number, kind, **more):
    """A made-up row in the recorded shape."""
    return RECORDED | dict(PRDUCT_PRMISN_NO=number, MEA_CLASS_NO=kind + "(2)", MDEQ_PRDLST_SN="sn " + number,
                           PRDUCT=KINDS[kind] if kind != "E2BXXA2" else kind, TYPE_NAME="TB-1") | more


def model(number, seq, name, **more):
    """A made-up row with the fields of the service's specification."""
    return dict(MDEQ_PRDLST_SN="sn " + number, SEQ=str(seq), TYPE_INFO=name, PRDT_NM_INFO=None, EXPORT_YN="아니오") | more


class Server:
    def __init__(self):
        ended = zip(ENDED, ["9", "3", "2", "7"], ["20260624", "2023-06-20 00:00:00", None, "20061221"])
        self.licences = [licence(f"제허 20-{n} 호", kind) for n, kind in enumerate(KINDS, 1)] + [
            licence(n.replace("호", " 호"), "A23010.04", RTRCN_DSCTN_DIVS_CD=c, RTRCN_DSCTN_DT=d) for n, c, d in ended]
        self.models, self.urls = [], []

    def __call__(self, url, timeout):
        self.urls.append(url)
        query = {k: v[0] for k, v in parse_qs(urlsplit(url).query).items()}
        if "PRDUCT" in query:
            rows = [r for r in self.licences if query["PRDUCT"] in r["PRDUCT"]]
        else:
            numbers = {r["MDEQ_PRDLST_SN"] for r in self.licences if query["PRDLST_NM"] == r["PRDUCT"]}
            rows = [r for r in self.models if r["MDEQ_PRDLST_SN"] in numbers]
        size, start = int(query["numOfRows"]), (int(query["pageNo"]) - 1) * int(query["numOfRows"])
        return io.BytesIO(json.dumps(page([{"item": r} for r in rows[start:start + size]], len(rows))).encode())


class RegistryTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.out, self.server = Path(folder.name) / "registry", Server()
        for item in (patch.object(registry_index, "OUT", self.out), patch.object(registry_index.time, "sleep"),
                     patch.dict(os.environ, DATA_GO_KR_KEY=KEY)):
            item.start()
            self.addCleanup(item.stop)

    def run_main(self, urlopen=None):
        with patch.object(registry_index, "urlopen", urlopen or self.server), \
                redirect_stdout(io.StringIO()) as out, redirect_stderr(io.StringIO()) as err:
            return registry_index.main(), out.getvalue(), err.getvalue()

    def files(self):
        return {p.name: p.read_bytes() for p in self.out.glob("*")} if self.out.exists() else {}

    def read(self, name):
        return json.loads((self.out / f"{name}.json").read_text(encoding="utf-8"))

    def assertRefused(self, text, urlopen=None):
        before = self.files()
        code, _, err = self.run_main(urlopen)
        self.assertEqual(1, code)
        self.assertIn(text, err)
        self.assertNotIn("secret", err)
        self.assertEqual(before, self.files())

    def test_file_and_key_follow_the_contract(self):
        for number, file, serial, shown in (
                ("제허 23-690 호", "jh23", "690", "제허 23-690호"), ("수허23-397호", "sh23", "397", "수허 23-397호"),
                ("제인 10-213호", "ji10", "213", "제인 10-213호"), ("수인 22-4114 호", "si22", "4114", "수인 22-4114호"),
                ("제신 26-462 호", "js26", "462", "제신 26-462호"), ("수신 12-3 호", "ss12", "3", "수신 12-3호"),
                ("체외 수허 18-52 호", "vsh18", "52", "체외 수허 18-52호"), ("D 제인 25-4017 호", "dji25", "4017", "D제인 25-4017호")):
            self.assertEqual((file, serial, shown), place(number))
        self.assertIsNone(place("서울 수신 14-2475 호"))  # another region has its own 14-2475

    def test_records(self):
        many = "수허 21-7 호"
        self.server.licences += [
            RECORDED, licence(many, "A77030.01", TYPE_NAME="LENS 1외 14건"), licence("서울 수신 14-2475 호", "A39050.01"),
            licence("수허 21-8 호", "A77030.01"), licence("수허 21-9 호", "A77030.01"),
            licence("수허 21-9 호", "A77030.01", MDEQ_PRDLST_SN="again"),
            licence("수허 21-10 호", "A77030.01", PRDUCT="혈당 검사지", MEA_CLASS_NO="J14010.01(3)")]
        self.server.models = [model(many, n, f"LENS {n}", PRDT_NM_INFO="하루 렌즈") for n in range(15, 0, -1)] + [
            model(many, 16, "FOR EXPORT", EXPORT_YN="예"), model(many, 17, "LENS 1"), model("수허 21-8 호", 1, "X", EXPORT_YN="예")]
        code, out, err = self.run_main()
        self.assertEqual(0, code)
        # The small sample lacks most reviewed licences. Those lines go to the owner's issue, and nothing else does.
        self.assertTrue(all(line.startswith("data/licences.json을 확인하세요.") for line in err.splitlines()), err)
        self.assertEqual({
            "licence": "수인 26-4414호", "status": "정상", "endedOn": None, "kind": "귀 적외선 체온계",
            "company": "한국오므론헬스케어(주)", "maker": "AViTA Corporation / AViTA (Wujiang) Co., Ltd.",
            "names": [], "models": ["MC-E533"], "modelCount": 2}, self.read("si26")["items"]["4414"])
        lens = self.read("sh21")["items"]
        self.assertEqual(["7"], list(lens))  # 8 is for export, two records claim 9, and 10 is a test strip
        self.assertEqual((["하루 렌즈"], [f"LENS {n}" for n in range(1, 13)], 15),
                         (lens["7"]["names"], lens["7"]["models"], lens["7"]["modelCount"]))
        for number, status, day in (("수인 21-4296호", "만료", "2026-06-24"), ("수인 14-897호", "취하", "2023-06-20"),
                                    ("수허 11-154호", "취소", None), ("제허 06-431호", "양도", "2006-12-21")):
            file, serial, _ = place(number)
            record = self.read(file)["items"][serial]
            self.assertEqual((status, day), (record["status"], record["endedOn"]))
        for text in ("지역이 붙은 번호: 1건", "수출용: 1건", "두 기록이 함께 쓰는 번호: 1건", "제허 23-690호: 목록에 없음"):
            self.assertIn(text, out)
        index = self.read("index")
        self.assertEqual({p.stem for p in self.out.glob("*.json")} - {"index"}, set(index["files"]))
        self.assertEqual(len(KINDS) + len(ENDED) + 2, index["count"])

    def test_a_refresh_changes_only_what_changed(self):
        self.server.licences += [licence(f"제허 19-{n} 호", "A23010.04") for n in range(1, 251)]
        self.assertEqual(0, self.run_main()[0])
        self.assertTrue(any("PRDUCT=" in url and "pageNo=3" in url for url in self.server.urls))
        before = self.files()
        (self.out / "jh01.json").write_text('{"items":{}}', encoding="utf-8")  # left from an earlier build
        self.server.licences.reverse()
        self.server.licences.append(licence("제허 19-251 호", "A23010.04"))
        self.assertEqual(0, self.run_main()[0])
        after = self.files()
        self.assertEqual(before.keys(), after.keys())
        self.assertEqual({"jh19.json", "index.json"}, {name for name in after if after[name] != before[name]})
        self.assertEqual(253, len(after["jh19.json"].splitlines()))  # a record a line
        self.server.licences = [r for r in self.server.licences if not r["PRDUCT_PRMISN_NO"].startswith("제허 06")]
        self.assertRefused("제허 06-431호")

    def test_a_bad_answer_leaves_the_files(self):
        self.assertEqual(0, self.run_main()[0])
        good = list(self.server.licences)

        self.server.licences = [r | dict(RTRCN_DSCTN_DIVS_CD=None) if "21-4296" in r["PRDUCT_PRMISN_NO"] else r for r in good]
        self.assertRefused("끝난 허가가 정상으로 나옵니다: 수인 21-4296호")
        self.server.licences = good + [licence("제허 20-99 호", "A23010.04", RTRCN_DSCTN_DIVS_CD="X")]
        self.assertRefused("뜻을 모르는 상태 코드입니다: X(제허 20-99호)")
        self.server.licences = [r for r in good if "A83060" not in r["MEA_CLASS_NO"]]
        self.assertRefused("개인용 온열기 기록이 하나도 없습니다")
        self.server.licences = good

        def short(url, timeout):  # the total promises one row more than any page holds
            answer = json.load(self.server(url, timeout))
            answer["body"]["totalCount"] += 1
            return io.BytesIO(json.dumps(answer).encode())
        self.assertRefused("일부만 받았습니다", short)
        self.assertRefused("거르지 않은", lambda url, timeout: io.BytesIO(json.dumps(page([], 213_578)).encode()))
        self.assertRefused("오류를 돌려주었습니다(22)", lambda url, timeout: io.BytesIO(json.dumps(page([], code="22")).encode()))
        self.assertRefused("키 확인 필요", lambda url, timeout: io.BytesIO(json.dumps(REFUSED).encode()))
        self.assertRefused("형식이 예상과 다르거나", lambda url, timeout: io.BytesIO(b'{"header": {"resultCode": "00"}}'))
        self.assertRefused("응답을 받지 못했습니다", lambda url, timeout: io.BytesIO(b"<html>"))

        def refuse(url, timeout):
            raise HTTPError(url, 401, "Unauthorized", {}, io.BytesIO(json.dumps(REFUSED).encode()))
        self.assertRefused("HTTP 401", refuse)
        with patch.dict(os.environ, DATA_GO_KR_KEY=""):
            self.assertRefused("DATA_GO_KR_KEY")
        with patch.object(registry_index.os, "replace", side_effect=OSError):
            self.assertRefused("파일을 다루지 못했습니다")

    def test_a_sudden_drop_leaves_the_files(self):
        extra = [licence(f"제허 19-{n} 호", "A23010.04") for n in range(1, 101)]
        self.server.licences += extra
        self.assertEqual(0, self.run_main()[0])
        self.server.licences = [r for r in self.server.licences if r not in extra[:20]]
        self.assertRefused("자동 전자 혈압계 기록이 105건에서 85건으로")

    def test_every_answer_shape_and_the_retry(self):
        for items in ([{"item": RECORDED}], [RECORDED], {"item": [RECORDED]}, {"item": RECORDED}):
            for wrap in (lambda answer: answer, lambda answer: {"response": answer}):
                answers = [HTTPError("", 503, "", {}, None), TimeoutError(), io.BytesIO(json.dumps(wrap(page(items, 1))).encode())]
                with patch.object(registry_index, "urlopen", side_effect=answers) as urlopen:
                    self.assertEqual((1, [RECORDED]), _call(KEY, "x"))
        self.assertIn("serviceKey=secret%2Bkey", urlopen.call_args[0][0])  # an encoded key is not encoded twice
        with patch.object(registry_index, "urlopen", return_value=io.BytesIO(json.dumps(page([], code="03")).encode())):
            self.assertEqual((0, []), _call(KEY, "x"))

    def test_differences_from_the_checked_licences(self):
        record = dict(status="정상", names=["CareSens Air, 바로잰 Fit"], models=["CGM-ST-002"])
        device = dict(licence="제허 23-690호", plates=[dict(model="CGM ST 002"), dict(model="바로잰 핏"), dict(model=None)])
        files = {"jh23": {"690": record}}
        self.assertEqual(["제허 23-690호: 모델 바로잰 핏 없음"], list(differences(files, [device])))
        self.assertEqual(["제허 23-690호: 상태가 정상"], list(differences(files, [device | dict(ended="2026년", plates=[])])))
        self.assertEqual(["제허 21-1호: 목록에 없음"], list(differences(files, [dict(licence="제허 21-1호", plates=[])])))
        # Regional numbers are left out of the index on purpose, so they are no difference.
        self.assertEqual([], list(differences(files, [dict(licence="경인제신 13-280호", plates=[])])))


@unittest.skipUnless((OUT / "index.json").exists(), "static/registry has not been built yet")
class PublishedTests(unittest.TestCase):
    def test_files(self):
        index = json.loads((OUT / "index.json").read_text(encoding="utf-8"))
        files = {}
        for name in index["files"]:
            raw = (OUT / f"{name}.json").read_bytes()
            self.assertLess(len(gzip.compress(raw)), registry_index.BIG, name)
            files[name] = json.loads(raw)["items"]
            for serial, record in files[name].items():
                self.assertEqual((name, serial, record["licence"]), place(record["licence"]))
                self.assertIn(record["kind"], index["kinds"])
        self.assertEqual({p.stem for p in OUT.glob("*")}, {*index["files"], "index"})
        self.assertEqual(index["count"], sum(map(len, files.values())))


if __name__ == "__main__":
    unittest.main()
