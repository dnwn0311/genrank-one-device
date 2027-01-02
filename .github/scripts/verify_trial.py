"""Independently recount the December holdout and check the trial page's evidence.

Run python -B -X utf8 .github/scripts/verify_trial.py without an API key.
The expected values describe this verification branch, not a weekly update gate.
"""
from collections import defaultdict
from html import unescape
from itertools import product
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

import plates
from preregister import experiment
from split_followup import _panel
import view_trial

WEEKS = ["2026-12-06", "2026-12-13", "2026-12-20", "2026-12-27"]
BP = ("blood-pressure-monitors-seniors-ko", "serpapi/naver-ai-mode")
OTHER_AI = {"HEM-7180", "FS-300", "GM01IAC", "ACUVUE VITA"}
OTHER_QUESTION = {"imani i2Plus Pro"}
UNLINKED = "GENESIS AI 20 IIC NW"


def require(ok, reason):
    if not ok:
        raise SystemExit("한 주 가리기 검산 실패 · " + reason)


def select(first_three):
    """Intersect three weekly sets, then compare every possible three-row path."""
    groups = []
    owners = defaultdict(set)
    for rows in first_three:
        week = defaultdict(list)
        for r in rows:
            model = (r["licence"], r["code"])
            owners[r["id"]].add(model if r["valid"] else None)
            if r["valid"]:
                week[model, r["slug"], r["ai"]].append(r)
        groups.append(week)
    require(all(len(ids) == 1 for ids in owners.values()), "앞 3주 제품 ID 충돌")
    options = defaultdict(list)
    for item in set.intersection(*map(set, groups)):
        model, slug, ai = item
        for rows in product(*(week[item] for week in groups)):
            ids = tuple(r["id"] for r in rows)
            # A single ID spanning all three weeks wins, otherwise lexical order.
            priority = (len(set(ids)) != 1, slug, ai, ids)
            options[model].append((priority, rows))
    return {model: min(paths, key=lambda p: p[0])[1] for model, paths in options.items()}


def observation(row):
    if not row:
        return None
    anchor = plates.answer_anchor(row["week"], row["ai"], row["id"])
    return [row["rank"], f'/answers/{row["slug"]}#{anchor}', row["id"],
            row["ai"], row["slug"], row["name"]]


def main():
    site = plates.load(ROOT / "data")
    panel = _panel(site)
    require(panel and list(panel) == WEEKS and len(site["questions"]) == 13, "측정 주·질문 구성")
    answers = {(slug, a["model"]): a for slug, q in site["questions"].items()
               for a in q["answers"] if a["week"] == WEEKS[-1]}
    require(len(answers) == 13 * 6 and len({ai for _, ai in answers}) == 6, "AI 구성")
    selected = select([panel[w]["rows"] for w in WEEKS[:3]])
    require(len(selected) == len({code for _, code in selected}) == 36, "고정한 모델 집합")
    result = experiment(site)
    require(result and result["weeks"] == WEEKS, "서비스 측정 주")
    cases = {(c["licence"], c["code"]): c for c in result["cases"]}
    require(len(result["cases"]) == 36 and cases.keys() == selected.keys(), "서비스의 앞 3주 명단")
    html = view_trial.page(site)["html"]
    payload = json.loads(unescape(re.search('data-trial="([^"]+)"', html)[1]))
    rendered = {c["key"]: c for c in payload["cases"]}
    require(payload["weeks"] == WEEKS and len(rendered) == len(payload["cases"]) == 36, "화면 명단")
    fixed, same_question, anywhere, switched, zero, meters = set(), set(), set(), set(), {}, {}
    for model, path in selected.items():
        c = cases[model]
        code = model[1]
        slug, ai = pair = (path[0]["slug"], path[0]["ai"])
        require((c["slug"], c["ai"]) == pair and c["rows"] == list(path), "모델별 고정 조건·관찰행")
        if len({r["id"] for r in path}) > 1:
            switched.add(code)
        answer = answers[pair]
        coverage = [len(answer["names"]), answer["total"]]
        if not coverage[0]:
            zero[code] = coverage[1]
        hits = [r for r in panel[WEEKS[-1]]["rows"]
                if r["valid"] and (r["licence"], r["code"]) == model]
        if hits:
            anywhere.add(code)
        if any(r["slug"] == slug for r in hits):
            same_question.add(code)
        if any((r["slug"], r["ai"]) == pair for r in hits):
            fixed.add(code)
        found = min(hits, key=lambda r: (r["slug"] != slug, r["ai"] != ai,
                                         r["id"] != path[-1]["id"], r["slug"], r["ai"], r["id"]),
                    default=None)
        expected = "same" if code in fixed else "other" if hits else "missing"
        if code in fixed:
            require(found["id"] == path[-1]["id"], "직전 주 ID 유지")
        require((c["result"], c["found"]) == (expected, found), "모델별 네 번째 주 결과·대표 근거")
        screen = rendered[c["key"]]
        require((screen["licence"], screen["code"]) == model and (screen["slug"], screen["ai"]) == pair
                and screen["rows"] == list(map(observation, path)) and screen["found"] == observation(found)
                and screen["result"] == expected and screen["coverage"] == coverage, "화면의 모델별 결과·근거")
        if pair == BP:
            require(coverage == [5, 10] and found and found["slug"] == slug, "혈압계 근거 범위")
            meters[code] = ([r["rank"] for r in path], plates.MODELS[found["ai"]], found["rank"])
    require((len(fixed), len(same_question), len(anywhere)) == (29, 33, 34), "답변 범위별 합계")
    require(same_question - fixed == OTHER_AI and anywhere - same_question == OTHER_QUESTION, "추가 모델 5개")
    require({code for _, code in selected} - anywhere == {"IRT6520", UNLINKED}
            and zero == {UNLINKED: 8}, "표본 미확인과 연결 0건 구분")
    require(switched == {"CGM-ST-003", "Dailies Total1"} and switched <= fixed, "앞 3주 ID 변동")
    require(meters == {"HEM-7180": ([1, 2, 5], "Gemini", 3),
                       "HEM-7142T2": ([3, 1, 4], "네이버 AI탭", 5),
                       "HBP-1500": ([2, 3, 2], "네이버 AI탭", 2)}, "동일 조건 혈압계 3개")
    require(all(s in html for s in ("29/36개", "34/36개", "13.9%p", "29/35개", "34/35개")), "화면 요약")
    print("저장 자료 대조 · 2026-12-06~20 시작 주에 선정 · 12-27 시작 주에 검산")
    print("같은 질문·AI 29/36 · 같은 질문 33/36 · 전체 34/36 · 차이 5/36 (13.9%p)")
    print("다른 답변에만 5개 · 연결 표본 미확인 2개 · 그중 연결 0/8인 1개는 예상 판정 보류")
    print("연결 0개인 모델 제외 시 29/35 → 34/35 · 네 주 같은 ID 유지 27개")
    for code, (ranks, provider, rank) in sorted(meters.items()):
        print(f"혈압계 {code} · 네이버 AI탭 {'·'.join(map(str, ranks))}위 → {provider} {rank}위")
    print("한 주 가리기 검산 일치 · 저장 질문 13개 · AI 6곳 · 36개 모델 · 29 → 33 → 34개")


if __name__ == "__main__":
    main()
