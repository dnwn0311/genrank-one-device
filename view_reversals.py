"""Initial HTML for a reproducible, within-week comparison. No network requests."""
from collections import Counter
from html import escape
from hashlib import sha256
import json
from urllib.parse import quote

from collect import _norm
from model_reversals import reversals
from plates import MODELS, day, question_link


def trace_table(case):
    """Visible, fixed-denominator evidence before the full list of registrations."""
    rows = []
    for answer in case["rows"]:
        who = escape(MODELS.get(answer["ai"], answer["ai"]))
        models = [f'{m["rank"]}위 {escape(m["code"])}' if m["rank"] is not None else escape(m["code"])
                  for m in answer["models"]]
        rows.append(f'<tr><th scope="row">{who}</th><td>{models[0] if models else "미확인"}</td>'
                    f'<td>{" · ".join(models[1:]) if models[1:] else "없음"}</td></tr>')
    return (f'<table class="trace-proof"><caption>{escape(case["licence"])} · 첫 모델만 남긴 경우</caption>'
            f'<thead><tr><th>AI</th><th>유지</th><th>제외</th></tr></thead><tbody>{"".join(rows)}</tbody></table>'
            '<p class="fine">이 허가번호와 연결된 모델만 표시합니다. 아래에서 각 답변의 등록명과 제품 ID를 확인하세요.</p>')


def _trial(case, i):
    a, b = case["winner"], case["other"]
    week, number, slug = case["week"], case["licence"], case["slug"]
    name_a, name_b = map(escape, (a["name"], b["name"]))
    total = case["total"]
    date = day(week)
    version = f' · 측정 v{escape(case["version"])}' if case["version"] else ""
    positions = {_norm(a["code"]): 0, _norm(b["code"]): 1}
    data = [dict(ai=r["ai"], models=[dict(m, side=positions.get(_norm(m["code"]))) for m in r["models"]])
            for r in case["rows"]]
    evidence = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("<", r"\u003c")
    # A report must never silently select another experiment after the weekly refresh.
    run_id = sha256(json.dumps(case, ensure_ascii=False, sort_keys=True).encode()).hexdigest()[:20]
    trace = f'/answers/{quote(slug, safe="")}#trace-{week}'
    heading = f'“{escape(case["question"])}”'
    switches = []
    for answer in case["rows"]:
        models = answer["models"]
        for entry in models[1:]:
            pos = next((k for k, m in enumerate((a, b)) if _norm(m["code"]) == _norm(entry["code"])), None)
            if pos is None:
                continue
            who = escape(MODELS.get(answer["ai"], answer["ai"]))
            rank = entry["rank"]
            title = (name_a, name_b)[pos]
            switches.append(f'<label><input type="checkbox" data-side="{pos}" data-who="{who}" data-ai="{escape(answer["ai"])}">'
                            f'<span>{who}<small>{rank}번째 · {title}</small></span></label>')

    def row(item, name):
        detail = "" if item["code"] in item["name"] else f'<small>{escape(item["code"])}</small>'
        return (f'<tr data-model="{escape(item["code"])}"><th scope="row">{name}{detail}</th>'
                f'<td>{item["before"]}곳</td><td data-count="{item["after"]}">{item["after"]}곳</td></tr>')

    return f"""<article class="trial" id="trial-{i}" data-question="{escape(slug)}" data-run="{run_id}"
 data-period="{week}" data-device="{escape(case["device"])}" data-total="{total}" data-licence="{escape(number)}">
<div class="trial-info"><h2>{heading}</h2><p>{date} 시작 주 · 정상 답변 {total}건{version} · {escape(number)}</p></div>
<div class="trial-body">
<div><table aria-label="각 모델을 언급한 AI 수"><thead><tr><th scope="col">모델</th><th scope="col">모델별</th><th scope="col" data-rule>첫 모델만</th></tr></thead>
<tbody>{row(a, name_a)}{row(b, name_b)}</tbody></table>
<p class="finding" aria-live="polite" aria-atomic="true"><b>순서 역전</b> <span>{name_b} 언급이 {b["after"] - a["after"]}곳 더 많습니다.</span></p></div>
<div class="restore"><p>답변마다 같은 허가번호의 첫 모델만 세면 뒤에 나온 모델은 빠집니다.</p>
<fieldset hidden><legend>빠진 언급을 하나씩 복원해 보세요</legend>{"".join(switches)}</fieldset>
<p class="proof-links"><a href="{trace}">답변 {total}건과 등록 ID</a> <a href="/licences/{quote(case["device"], safe="")}">허가 근거</a></p></div></div>
<div class="trial-tools" hidden><button type="button" data-report>보고서 문장 복사</button>
<button type="button" data-trial-csv>검산 CSV 저장</button>
<button type="button" data-follow>이 주를 기준으로 저장</button>
<a href="#model-check" data-continue>주별 비교</a></div>
<p class="trial-note" role="status"></p>
<p class="trial-foot">복사한 문장에 실험 링크가 포함됩니다. 기준은 이 브라우저에 하나만 저장합니다. <span>출처: {question_link(slug, "GenRank.com")}</span></p>
<script class="trial-evidence" type="application/json">{evidence}</script>
</article>"""


def opening(site):
    cases = reversals(site)
    if not cases:
        return ""
    options, trials = [], []
    labels = []
    for case in cases:
        kind = site["devices"][case["device"]].get("kind") or case["licence"]
        labels.append(f'{case["week"][5:].replace("-", ".")} {kind.removeprefix("연속")}')
    repeated = Counter(labels)
    for i, (case, label) in enumerate(zip(cases, labels)):
        if repeated[label] > 1:
            label += f' · {case["winner"]["code"]} / {case["other"]["code"]} ({i+1})'
        options.append(f'<a href="#trial-{i}" aria-controls="trial-{i}">{escape(label)}</a>')
        trials.append(_trial(case, i))
    return f"""<section id="recheck" aria-labelledby="recheck-title">
<p class="trial-kicker">의료 AI 주간 보고서 <span>최근 {len(site["weeks"])}주 · 순서가 바뀐 사례 {len(cases)}건</span></p>
<div id="recheck-title"><h1>같은 답변, 뒤집힌 결론</h1></div>
<p class="trial-intro">허가번호로 묶으면 어떤 의료기기의 언급이 사라지는지 확인하세요.</p>
<p class="replay-note" role="status" hidden></p>
<nav aria-label="집계 결과가 뒤집힌 사례">{"".join(options)}</nav>
{"".join(trials)}</section>"""
