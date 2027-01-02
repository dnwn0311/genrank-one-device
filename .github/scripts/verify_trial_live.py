"""Compare all four stored weeks with GenRank, then redo the 36-model holdout in memory.

This branch-only audit intentionally uses the production collector's 6.5 s spacing.
No API payload, key or user selection is written to disk or sent to the logs.
"""
from datetime import datetime, timezone
import os
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import collect
from preregister import experiment
from verify_genrank import QUESTION, RUNS, VerificationError, _experiment, _get, _rows, _snapshot
from verify_trial import WEEKS


def check(value, message):
    if not value:
        raise VerificationError(message)


def compare(site, plates, key, today):
    weeks = site["weeks"]
    questions = site["questions"]
    check(weeks == WEEKS and len(questions) == 13 and QUESTION in questions, "검증 대상과 다른 측정 기간 또는 질문 구성")
    stored = experiment(site)
    check(stored and len(stored["cases"]) == 36, "저장본의 선정 모델 수")
    completed = _get(RUNS, collect._weeks, key, today)
    check(completed == weeks, "최근 완료 4주와 기준 주가 다릅니다.")
    observed = {}
    n = linked = total = 0
    for slug in [QUESTION, *sorted(set(questions) - {QUESTION})]:
        q = questions[slug]
        expected_head = {field: q[field] for field in ("text", "category")}
        rows = []
        for week in weeks:
            ref = _rows([a for a in q["answers"] if a["week"] == week], plates)
            head, fresh, _ = _get(f"/api/v2/questions/{slug}/results?language=ko&week={week}",
                                  collect._week, key, slug, week, plates, {})
            check(head == expected_head and len(ref) == 6 and _rows(fresh, plates) == ref,
                  f"{slug} · {week} 저장 항목 불일치")
            rows.extend(fresh)
        observed[slug] = dict(head, answers=rows)
        n += len(rows)
        linked += sum(len(r["names"]) for r in rows)
        total += sum(r["total"] for r in rows)
        if slug == QUESTION:
            print(f"혈압계 실시간 일치 · 4주 · AI 응답 {n}건 · 허가 연결 {linked}/{total}회")
        print(f"질문 대조 완료 {len(observed)}/13 · {slug} · AI 응답 {len(rows)}건")
    check((n, linked, total) == (312, 867, 1525), "실시간 응답 또는 등록명 집계")
    live = dict(site, questions=observed)
    print(f"전체 실시간 일치 · 13개 질문 × 4주 × AI 6곳 · 응답 {n}건 · 허가 연결 {linked}/{total}회")
    _experiment(live)
    result = experiment(live)
    check(result == stored, "실시간 응답으로 다시 만든 36개 모델의 명단·판정·근거가 다릅니다.")
    cases = result["cases"]
    fixed = sum(c["result"] in ("same", "alias") for c in cases)
    same_q = fixed + sum(c["result"] == "other" and c["found"]["slug"] == c["slug"] for c in cases)
    broad = fixed + sum(c["result"] == "other" for c in cases)
    check((fixed, same_q, broad) == (29, 33, 34), "실시간 재등장 검산")
    print(f"실시간 재검산 일치 · {len(cases)}개 모델 · {fixed} → {same_q} → {broad}개 · 차이 {(broad-fixed)/len(cases)*100:.1f}%p")


def main():
    try:
        key = os.environ.pop("GENRANK_API_KEY", "").strip()
        check(re.fullmatch(r"grk_[!-~]+", key), "저장된 API 키 설정 확인 필요")
        print("GenRank.com · " + datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"))
        today = collect._today()
        site, plates = _snapshot(today)
        compare(site, plates, key, today)
    except VerificationError as error:
        print(f"검증 중단 · {error}", file=sys.stderr)
        return 1
    except Exception:
        print("검증 중단 · 저장 파일 또는 응답 형식 확인 필요", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
