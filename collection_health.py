"""Report what is in the stored four-week panel, not a live API status."""
from collections import Counter
from datetime import date
from html import escape
import re

from view_detail import _file_time


def _weeks(site):
    dates = set()
    for value in site.get("weeks") or []:
        try:
            if date.fromisoformat(value).isoformat() == value:
                dates.add(value)
        except (TypeError, ValueError):
            continue
    return sorted(dates)[-4:]


def _version(rows):
    values = {str(r.get("version")) for r in rows}
    if not values or not all(re.fullmatch(r"[0-9]+(?:\.[0-9]+){0,4}", v) for v in values):
        return "미확인"
    return ", ".join(sorted(values))


def versions(site):
    """Return a plain-text sequence, retaining unknown and mixed weeks."""
    questions = site.get("questions") or {}
    return " → ".join(_version(r for q in questions.values() for r in q.get("answers", ())
                               if r.get("week") == w) for w in _weeks(site)) or "미확인"


def _counts(c, show_missing=False):
    text = f'정상 {c["ok"]}건 · 빈 답변 {c["empty"]}건 · 실패 {c["failed"]}건'
    if show_missing or c["missing"]:
        text += f' · 미수집 {c["missing"]}건'
    return text


def summary(site, complete):
    """A missing question-week has no observable number of AI responses."""
    weeks = _weeks(site)
    questions = site.get("questions") or {}
    total = Counter()
    details, methods = [], []
    groups = set()
    issues = set()
    if len(weeks) != 4 or not questions:
        issues.add("네 주의 자료가 아직 없습니다.")
    elif any((date.fromisoformat(b) - date.fromisoformat(a)).days != 7
             for a, b in zip(weeks, weeks[1:])):
        issues.add("측정 주가 이어지지 않습니다.")
    for week in weeks:
        rows, links = [], []
        n = Counter()
        for slug, q in questions.items():
            group = [r for r in q.get("answers", ()) if r.get("week") == week]
            rows.extend(group)
            missing = not group or week in q.get("missing", ())
            n["missing"] += int(missing)
            states = {r.get("status") for r in group}
            if group:
                groups.add(frozenset(r.get("model") for r in group))
            if q.get("renamed") or "licences" in q:
                issues.add("바뀐 등록명이나 허가 자료를 다시 대조해야 합니다.")
            if missing or states & {"empty", "failed"}:
                if isinstance(slug, str) and re.fullmatch(r"[a-z0-9-]+", slug):
                    title = escape(str(q.get("text") or slug))
                    links.append(f'<a href="/answers/{slug}#trace-{week}">{title}</a>')
        n.update(r.get("status") for r in rows)
        total.update(n)
        method = _version(rows)
        methods.append(method)
        details.append(f'<li>{week} · 방법 {method}<br>{_counts(n)}'
                       + ("<br>" + " · ".join(links) if links else "") + "</li>")

    if total["empty"] and not total["ok"]:
        issues.add("비교할 수 있는 정상 답변이 없습니다.")
    if total["failed"]:
        issues.add("답변 수집이 실패한 곳이 있습니다.")
    if total["missing"]:
        issues.add("질문별로 자료를 받지 못한 주가 있습니다.")
    if len(groups) > 1:
        issues.add("질문이나 주에 따라 참여한 AI가 다릅니다.")
    if not complete and not issues:
        issues.add("확인할 수 있는 모델이나 답변이 부족합니다.")
    if not methods or "미확인" in methods:
        note = "측정 방법 미확인 · 변화의 원인을 단정할 수 없습니다."
    elif any("," in m for m in methods) or len(set(methods)) > 1:
        change = (f"{methods[0]} → {methods[-1]} 변경"
                  if methods[0] != methods[-1] and not any("," in m for m in methods)
                  else "버전 차이")
        note = f"측정 방법 {change} · 변화의 원인을 단정할 수 없습니다."
    else:
        note = "측정 방법 " + methods[0]
    warning = ""
    if not complete:
        warning = ('<p role="status">' + " ".join(sorted(issues)) +
                   ' 비교를 보류합니다. <a href="/continuity">저장 자료 다시 확인</a></p>')
    stamp = escape(_file_time(site.get("fetchedAt")))
    return f"""<div class="c-health">
<p>{note}</p>{warning}
<details><summary>저장 답변 · {_counts(total, not complete)}</summary>
<ul>{"".join(details)}</ul>
<p>빈 답변이나 실패, 미수집만으로는 기기 언급 여부를 알 수 없습니다. 한 질문에서 한 주를 받지 못하면 미수집 1건으로 셉니다.</p>
<p>자료 파일 저장 {stamp} · 실시간 조회 결과가 아닙니다. 공개 사이트는 매일 05:17(한국 시간)에 새 측정 주를 확인하도록 설정했습니다. 수집에 실패하면 저장된 자료를 유지합니다.</p>
<a href="/genrank-api#records">API 수집과 검증 범위</a> · <a href="/directory">질문별 답변 확인</a></details></div>"""
