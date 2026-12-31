"""Reproduce the saved panel experiment, optionally checking its blood pressure question online.

python -B -X utf8 verify_genrank.py [--live]
"""
from collections import Counter, defaultdict
from datetime import date, datetime, timezone
from hashlib import sha256
import os
import re
import sys

import collect
from split_sensitivity import QUESTION, OMITTED, split_sensitivity

RUNS = "/api/v2/runs?language=ko&scope=national&weeks=26"
RESULTS = f"/api/v2/questions/{QUESTION}/results?language=ko&week="


class VerificationError(Exception):
    """Only fixed diagnostics, validated dates, counts and HTTP status reach the terminal."""


def _snapshot(today):
    devices, slugs, plates, digest = collect._licences()
    saved = collect._stored()
    if not saved or QUESTION not in slugs or set(saved["questions"]) != set(slugs):
        raise VerificationError("저장된 질문과 허가 자료 구성이 일치하지 않습니다.")
    # Git may check out the same catalogue with CRLF on Windows and LF on Linux.
    lf = collect.LICENCES.read_bytes().replace(b"\r\n", b"\n")
    if saved["licences"] not in {digest, sha256(lf).hexdigest(), sha256(lf.replace(b"\n", b"\r\n")).hexdigest()}:
        raise VerificationError("수집 시점과 현재 허가 자료가 다릅니다.")
    weeks = saved["weeks"]
    dates = [date.fromisoformat(w) for w in weeks]
    if len(dates) != 4 or any(w != d.isoformat() or d.weekday() != 6 or d > today for w, d in zip(weeks, dates)):
        raise VerificationError("저장된 측정 주를 확인할 수 없습니다.")
    if any((b - a).days != 7 for a, b in zip(dates, dates[1:])):
        raise VerificationError("연속된 네 주의 자료가 필요합니다.")
    return dict(weeks=weeks, devices={d["slug"]: d for d in devices}, questions=saved["questions"]), plates


def _rows(rows, plates):
    """Compare all persisted fields independently of API ordering."""
    result = {}
    for r in rows:
        model = collect._string(r["model"])
        status = r["status"]
        names = r["names"]
        total = r["total"]
        if (model in result or status not in ("ok", "empty", "failed") or type(total) is not int
                or not isinstance(names, list) or total < len(names) or (status != "ok" and total)):
            raise VerificationError("AI 응답 상태 또는 등록명 집계를 확인할 수 없습니다.")
        linked = {}
        for n in names:
            eid = collect._string(n["id"])
            name = collect._string(n["name"])
            rank = n["rank"]
            if (eid in linked or plates.get(collect._norm(name)) != (n["device"], n["plate"])
                    or (rank is not None and (type(rank) is not int or rank < 1))):
                raise VerificationError("등록 ID, 허가 대응 또는 순위가 올바르지 않습니다.")
            linked[eid] = (name, n["slug"], rank, n["device"], n["plate"])
        result[model] = (r["week"], status, collect._string(r["version"]), total, linked)
    return result


def _get(path, request, *args):
    # The production collector accepts only validated HTTP 200 responses.
    try:
        value = request(*args)
    except Exception as exc:
        status = getattr(exc, "status", None)
        failure = f"HTTP {status}" if type(status) is int and 100 <= status <= 599 else "요청 또는 응답 검증 실패"
        raise VerificationError(f"GET {path} · {failure}") from None
    print(f"GET {path} · HTTP 200", flush=True)
    return value


def _experiment(site):
    check = split_sensitivity(site)
    if not check["complete"]:
        raise VerificationError("측정 주·응답 구성·허가 자료가 불완전해 제외 실험을 재현할 수 없습니다.")
    panel = next((p for p in check["panels"] if p["ai"] == OMITTED), None)
    if panel is None:
        raise VerificationError("저장된 응답에 네이버 AI탭이 없습니다.")
    prior = defaultdict(set)
    for item in panel["items"]:
        for row in item.get("history", []):
            if row["slug"] == QUESTION and row["ai"] == OMITTED:
                prior[row["week"]].add(item["id"])
    remaining = {x["id"] for x in panel["items"]}
    print(f"전체 질문 · 기준 3주 후보 {check['windows'][-1]['candidates']}개 · 네이버 AI탭 제외 후 {len(remaining)}개")
    # Same ordering as the browser. An ID in both answers is removed only once.
    steps = [str(len(remaining))]
    for week in sorted(prior, key=lambda w: (-len(prior[w]), w)):
        dropped = remaining & prior[week]
        if dropped:
            remaining -= dropped
            steps.append(str(len(remaining)))
            print(f"{week} 혈압계 답변 대조 · 같은 ID {len(prior[week])}개 · 추가 제외 {len(dropped)}개")
    print("대조 후 후보 수 · " + " → ".join(steps))


def verify(live):
    today = collect._today()
    site, plates = _snapshot(today)
    weeks = site["weeks"]
    question = site["questions"][QUESTION]
    header = {k: collect._string(question[k], 500) for k in ("text", "category")}
    print(f"GenRank.com · {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S')} UTC")
    print(("실시간 대조 · " if live else "오프라인 재현 · API 호출 없음 · ") + QUESTION)
    baseline = {}
    for week in weeks:
        rows = [r for r in question["answers"] if r["week"] == week]
        baseline[week] = _rows(rows, plates)
        counts = Counter(r["status"] for r in rows)
        linked = sum(len(r["names"]) for r in rows)
        print(f"{week} 저장본 · 정상 {counts['ok']} · 빈 응답 {counts['empty']} · 실패 {counts['failed']} · "
              f"허가 연결 {linked}/{sum(r['total'] for r in rows)}회")
        if not linked:
            raise VerificationError("허가 자료와 연결된 혈압계 기록이 없는 주가 있습니다.")
    if live:
        key = os.environ.pop("GENRANK_API_KEY", "").strip()
        if not re.fullmatch(r"grk_[!-~]+", key):
            raise VerificationError("GENRANK_API_KEY 환경 변수를 확인하세요.")
        completed = _get(RUNS, collect._weeks, key, today)
        if weeks != completed:
            raise VerificationError("최근 완료된 측정 4주와 저장본이 다릅니다. 기준 기간을 확인하세요.")
        fresh = []
        for week in weeks:
            head, rows, _ = _get(RESULTS + week, collect._week, key, QUESTION, week, plates, {})
            if head != header or _rows(rows, plates) != baseline[week]:
                raise VerificationError(f"{week} 질문·응답·등록명 중 저장본과 다른 항목이 있습니다.")
            fresh.extend(rows)
        # Feed the checked, fresh answers into the same calculation as the browser.
        # Keep the remaining questions frozen and never overwrite the snapshot.
        site["questions"][QUESTION] = dict(question, answers=fresh)
    _experiment(site)
    if live:
        print(f"실시간 일치 · 혈압계 질문 1개 · 4주 · AI 응답 {len(fresh)}건 · 나머지 질문은 저장 자료 사용")


def main(argv=None):
    # Do not let an argument parser echo an accidentally pasted key.
    args = sys.argv[1:] if argv is None else list(argv)
    if args not in ([], ["--live"]):
        print("python -B -X utf8 verify_genrank.py [--live]")
        return 0 if args in (["-h"], ["--help"]) else 2
    try:
        verify(bool(args))
    except VerificationError as exc:
        sys.stdout.flush()
        print(f"검증 중단 · {exc}", file=sys.stderr)
        return 1
    except Exception:
        print("검증 중단 · 저장 자료와 허가 자료의 파일 및 형식을 확인하세요.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
