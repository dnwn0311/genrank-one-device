"""Recount the reviewed December panel and exercise the actual browser CSV encoder.

Run from the repo root with python -B -X utf8 .github/scripts/verify_follow.py.
This frozen reference is for the submission commit, not a weekly update gate.
"""
from collections import Counter
import csv
import io
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

import plates
from follow_evidence import evidence
from split_followup import _panel, followups

# candidates, same ID, other ID with same model, unobserved, held, 1/2/3 services
EXPECTED = {
    ("2026-12-20", "2026-12-27", 1): (20, 7, 1, 12, 0, 7, 1, 0),
    ("2026-12-20", "2026-12-27", 2): (14, 5, 0, 9, 0, 5, 0, 0),
    ("2026-12-13", "2026-12-20", 1): (26, 8, 2, 16, 0, 7, 2, 1),
}
LOSSES = {"네이버 AI탭": 2, "Gemini": 2, "ChatGPT": 1, "Claude": 1,
          "구글 AI 개요": 1, "네이버 AI 브리핑": 0}
JS = """
import {readFileSync} from 'node:fs';
import {followCSV} from './static/followup-rows.mjs';
const [c, sources, labels, modes] = JSON.parse(readFileSync(0,'utf8'));
const rows = c.items.map(x=>({...x, sources:sources[x.before.id]||[]}));
process.stdout.write(JSON.stringify(modes.map(([f,omit])=>followCSV(c,rows,labels,f,omit))));
"""


def require(ok, reason):
    if not ok:
        raise SystemExit("재등장 검산 실패 · " + reason)


def check_csv(case, proof, reference):
    modes = [("single", ""), ("multi", "")] + [("all", ai) for ai in proof["ais"]]
    payload = [case, proof["by_id"], plates.MODELS, modes]
    out = subprocess.run(["node", "--input-type=module", "-e", JS], cwd=ROOT, check=True,
                         input=json.dumps(payload).encode(), stdout=subprocess.PIPE)
    exports = json.loads(out.stdout)
    require(len(exports) == 8, "CSV 수")
    for (kind, omit), raw in zip(modes, exports):
        ids = {eid for eid, ais in reference.items()
               if (ais == {omit} if omit else (len(ais) == 1) == (kind == "single"))}
        reader = csv.DictReader(io.StringIO(raw.removeprefix("\ufeff"), newline=""))
        rows = list(reader)
        require(len(reader.fieldnames) == 31 and len(rows) == len(ids)
                and {r["선정 주 제품 ID"] for r in rows} == ids, "CSV 열·행·대상")
        for row in rows:
            ais = reference[row["선정 주 제품 ID"]]
            labels = {s.split(" · ")[0] for s in row["AI별 대표 답변 (AI · 순위 · 제품 ID · 질문)"].split(" | ")}
            require(row["다음 주 AI 수"] == str(len(ais)) and labels == {plates.MODELS[a] for a in ais},
                    "CSV AI별 근거")
            if omit:
                require(row["다음 주에서 제외한 AI"] == plates.MODELS[omit]
                        and row["제외 전 재확인 수"] == str(len(reference))
                        and row["제외 후 재확인 수"] == str(len(reference) - len(ids))
                        and row["제외 후 판정"] == "표본 미확인", "CSV 제외 결과")
    return len(exports)


def main():
    site = plates.load(ROOT / "data")
    panel = _panel(site)
    require(panel and len(site["questions"]) == 13, "측정 자료 구성")
    pending = EXPECTED.copy()
    total = 0
    for case in followups(site):
        start, end, length = key = case["week"], case["next"], case["length"]
        items = case["items"]
        before = {item["before"]["id"]: item["before"] for item in items}
        require(len(before) == len(items), "후보 ID 중복")
        counts = Counter(item["status"] for item in items)
        proof = evidence(site, case)
        require(len(proof["ais"]) == 6 and {plates.MODELS[a] for a in proof["ais"]} == set(LOSSES), "AI 구성")
        # Recount from every eligible row without using the representative-selection logic.
        ref = {}
        for eid, src in before.items():
            rows = [r for r in panel[end]["rows"] if r["valid"]
                    and (r["licence"], r["code"]) == (src["licence"], src["code"])]
            if rows:
                ref[eid] = {r["ai"] for r in rows}
            selected = proof["by_id"].get(eid, [])
            require(all(r in rows for r in selected) and len(selected) == len(ref.get(eid, ())), "대표 답변")
        require({i: {r["ai"] for r in values} for i, values in proof["by_id"].items()} == ref,
                "제품별 AI 집합")
        hist = Counter(map(len, ref.values()))
        signature = (len(items), counts["id"], counts["model"], counts["missing"], counts["hold"],
                     hist[1], hist[2], hist[3])
        require(signature == pending.pop(key, None) and len(ref) == counts["id"] + counts["model"], "구간별 집계")
        print(f"{start} → {end} · 이전 {length}주 · 후보 {len(items)} · 같은 ID {counts['id']} · "
              f"다른 ID 같은 모델 {counts['model']} · 미확인 {counts['missing']} · 보류 {counts['hold']} · "
              f"재확인 {len(ref)} · 한 곳 {hist[1]} · 두 곳 {hist[2]} · 세 곳 {hist[3]}")
        if key == ("2026-12-20", "2026-12-27", 1):
            for ai in proof["ais"]:
                lost = [before[i] for i, services in ref.items() if services == {ai}]
                label = plates.MODELS[ai]
                require(len(lost) == LOSSES[label], "제외 효과")
                print(f"AI 제외 · {label} · {len(ref)} → {len(ref)-len(lost)} · 추가 검토 {len(lost)}개")
                if label == "네이버 AI탭":
                    require({(r["name"], r["code"]) for r in lost}
                            == {("양쪽 돌핀스", "JH-DW5A"), ("녹십자MS 지씨핏", "GGP-100")}, "네이버 AI탭 제외 대상")
                    print("추가 검토 · 양쪽 돌핀스 JH-DW5A · 녹십자MS 지씨핏 GGP-100")
            multi = [(before[i]["name"], plates.MODELS[r["ai"]], r["rank"])
                     for i, rows in proof["by_id"].items() if len(rows) > 1 for r in rows]
            require(sorted(multi) == [("바슈롬 울트라 원데이", "Gemini", 3),
                                      ("바슈롬 울트라 원데이", "네이버 AI 브리핑", 4)], "복수 AI 답변")
            print("두 곳 확인 · 바슈롬 울트라 원데이 · Gemini 3위 · 네이버 AI 브리핑 4위")
        total += check_csv(case, proof, ref)
    require(not pending and total == 24, "검산 누락")
    print("재등장 검산 일치 · 저장 질문 13개 · 3구간 · AI 6곳 · CSV 24종 각 31열")


if __name__ == "__main__":
    main()
