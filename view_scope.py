"""A matched-question sensitivity analysis of the user's four-week set."""
from html import escape
import json

import collection_health
from continuity import continuity
from plates import SITE, GENRANK, question_link, MODELS, answer_anchor
from scope_audit import scope_audit
from split_audit import _identity
from split_followup import _panel
from view_continuity import _trace, _date, _text
from view_directory import model_path

PATH = "/continuity/check"


def _json(value):
    return escape(json.dumps(value, ensure_ascii=False, separators=(",", ":")), quote=True)


def _recent(site, panel, offset=-1):
    # Look beyond the four-week cohort. A saved pair may now be present in
    # only the newest week. Restrict IDs to the conflict-checked catalogue.
    last = panel["weeks"][offset]
    lookup = {_identity(m): (k, set(m["ids"])) for k, m in panel["watch"].items()}
    recent = {}
    for r in _panel(site)[last]["rows"]:
        if not r["valid"] or _identity(r) not in lookup:
            continue
        key, allowed = lookup[_identity(r)]
        if r["id"] in allowed:
            recent.setdefault(key, []).append([r["slug"], r["ai"], r["rank"], _trace(r)])
    return recent


def _model(site, key, m, a, opened):
    n = sum(bool(r) for r in a["rows"])
    anchor = next(filter(None, a["rows"]))
    title = escape(site["questions"][anchor["slug"]]["text"])
    question = f'<a href="/answers/{anchor["slug"]}">{title}</a>'
    rows = []
    for r, matched in zip(a["example"], a["rows"]):
        same = r["slug"] == anchor["slug"]
        rank = f'{r["rank"]}위' if r.get("rank") else "순위 없음"
        label = _text(r)
        change = "" if matched else ("다른 질문" if not same else "다른 AI")
        other = "" if same else f'<small>{escape(site["questions"][r["slug"]]["text"])}</small>'
        # Both the source row and the reason for excluding it remain visible.
        rows.append(f"""<li class="{'hit' if matched else 'gap'}" data-id="{escape(r['id'])}"
 data-question="{escape(r['slug'])}" data-ai="{escape(r['ai'])}" data-rank="{r['rank'] or ''}">
<a href="{_trace(r)}"><time datetime="{r['week']}">{_date(r)}</time>
<span><b>{label}</b> {rank}{other}</span>
<em>{change or '확인'}</em></a></li>""")
    reason = (f'네 주 모두 나온 질문·AI 조합이 {a["pairs"]}개입니다. 그중 한 조합을 표시합니다.'
              if a["mode"] == "fixed" else
              '한 조합으로 네 주 모두 나오지만 ID가 달라져 따로 검토해야 합니다.'
              if a["mode"] == "review" else
              f'한 조합으로는 최대 {n}주입니다. 나머지 {4-n}주는 다른 답변에서 확인했습니다.')
    url = model_path(m["device"], m["code"])
    check = "" if m["stable"] else f'<a href="/continuity#case-{key}">연결 판정 열기</a>'
    code = escape(m["code"])
    name = escape(m["name"])
    subtype = "" if code.lower() in name.lower() else f'<small>{code}</small>'
    org = dict.fromkeys(r["slug"] for r in a["example"])
    source = " · ".join(question_link(s, "출처: GenRank.com" if i == 0 else "다른 질문 원문")
                        for i,s in enumerate(org))
    return f"""<details class="s-row" id="m-{key}" data-key="{key}" data-mode="{a['mode']}"
 data-stable="{int(m['stable'])}" data-count="{n}" data-pairs="{a['pairs']}"
 data-code="{code}" data-name="{name}" data-licence="{escape(m['licence'])}"
 data-base-ai="{escape(anchor['ai'])}" data-base-slug="{escape(anchor['slug'])}"{' open' if opened else ''}>
<summary><span>{name}{subtype}</span><span><b data-weeks>{n}/4주</b>
<small data-state>{'같은 ID' if m['stable'] else '판정 전'}</small></span></summary>
<div class="s-proof"><p class="s-question">{question} <strong>{_text(anchor)}</strong></p>
<ol>{''.join(rows)}</ol><p class="s-reason">{reason}</p>
<div class="s-links"><a href="{url}">모델 근거</a>{check}{source}</div>
<div class="s-actions" hidden><button type="button" data-pin>다음 주 추적</button>
<button type="button" data-share>근거 링크 복사</button></div></div></details>"""


def measurements(site, panel):
    weeks = panel["weeks"]
    responses = [(slug, a) for slug, q in site["questions"].items()
                 for a in q["answers"] if a["week"] == weeks[-1]]
    return dict(weeks=weeks,recent=_recent(site,panel),
                empty=[[s,a["model"]] for s,a in responses if a["status"] == "empty" or a.get("total") == 0],
                unlinked=[[s,a["model"]] for s,a in responses if a.get("total") and not a["names"]],
                questions={k:q["text"] for k,q in site["questions"].items()},
                services=sorted({a["model"] for _,a in responses}))


def watch_index(site):
    """Compact public observations for returning visitors. No selections are transmitted."""
    panel = continuity(site)
    if not panel:
        return "{}"
    record = measurements(site,panel)
    record["recent"] = {k:[r[:2] for r in rows] for k,rows in record["recent"].items()}
    return json.dumps(record,ensure_ascii=False,separators=(",", ":"))


def _evidence(site, panel, audit):
    watch = panel["watch"]
    keys = sorted(audit, key=lambda k: (not watch[k]["stable"], audit[k]["mode"] == "fixed",
                  watch[k]["code"] not in ("HEM-7180","HBP-1500","CGM-ST-003"), watch[k]["name"]))
    n = panel["stable"]
    keep = sum(watch[k]["stable"] and a["mode"] == "fixed" for k,a in audit.items())
    pending = len(audit) - n
    extra = sum(not watch[k]["stable"] and a["mode"] == "fixed" for k,a in audit.items())
    groups = []
    for i,(flag, text) in enumerate([("lost","고정하면 빠지는 모델"),("keep","고정해도 남는 모델"),("wait","판정이 필요한 후보")]):
        subset = [k for k in keys if flag == ("wait" if not watch[k]["stable"] else
                  "keep" if audit[k]["mode"] == "fixed" else "lost")]
        items = "".join(_model(site,k,watch[k],audit[k],k == keys[0]) for k in subset)
        groups.append(f'<section class="s-list" id="{flag}"><h2>{text} <span>{len(subset)}개</span></h2>'
                      f'<button hidden type="button" data-bulk>모두 추적</button><div data-rows>{items}</div></section>')
    weeks = panel["weeks"]
    payload = dict(**measurements(site,panel),items=[dict(key=m["key"],stamp=m["stamp"],licence=m["licence"],code=m["code"],
                   ids=watch[m["key"]]["ids"]) for m in panel["items"]],
                   versions=collection_health.versions(site),previous=_recent(site,panel,-2),ai=MODELS,
                   anchors={w:{a["model"]:answer_anchor(w,a["model"],"") for q in site["questions"].values()
                               for a in q["answers"] if a["week"]==w} for w in weeks[-2:]})
    return f"""<div id="scope-check" class="s-book c-book" data-scope="{_json(payload)}">
<h1>질문과 AI를 고정해도<br>4주가 이어질까요?</h1>
<p class="s-period">{weeks[0]} ~ {weeks[-1]} 시작 주 · 질문 {len(site["questions"])}개</p>
<p class="s-lead">모델별로 네 주 모두 나온 질문과 AI를 찾습니다.</p>
<div class="s-choice" hidden role="group" aria-label="답변 범위">
<button type="button" data-pick="all" aria-pressed="false">전체 답변 <b>{n}개</b></button>
<button type="button" data-pick="fixed" aria-pressed="true">같은 질문·AI <b>{keep}개</b></button></div>
<p class="s-outcome" aria-live="polite">같은 ID의 모델 {n}개 중 {keep}개가 남습니다.</p>
<p class="s-note" data-unresolved>추가 검토 {pending}개 중 {extra}개가 같은 질문·AI에서 4주 확인됩니다.</p>
<p class="s-note" data-alert role="status" data-wait></p>
<nav class="s-nav" aria-label="모델 목록으로 이동"><a href="#lost">제외 {n-keep}개</a>
<a href="#keep">유지 {keep}개</a><a href="#wait">후보 {pending}개</a><a hidden href="#s-results">CSV</a><a hidden href="#watch">추적</a></nav>
<section class="s-watch" id="watch" hidden aria-label="다음 주 추적">
<h2 tabindex="-1">다음 주 추적 <span data-size></span></h2>
<p data-counts role="status"></p>
<p class="s-note" data-instruction></p>
<div class="w-tools"><button type="button" data-filter aria-pressed="false">변동만</button>
<button type="button" data-watch-csv>추적 CSV</button></div>
<div data-roster></div>
<a href="#lost">목록에서 더 선택</a><a href="/continuity/trial">4주차 가리고 검산</a>
</section>
<noscript>저장 자료의 기본 결과입니다. 개인 판정과 파일 저장은 자바스크립트를 켜면 사용할 수 있습니다.</noscript>
{''.join(groups)}
<section id="s-results"><h2>분석 기록 남기기</h2>
<p class="s-note">모델별로 네 주의 대표 답변을 저장합니다. 보류·미검토는 분석에서 제외합니다.</p>
<div class="s-files" hidden><button type="button" data-save="main">선택 기준 CSV</button>
<button type="button" data-save="lost">제외 근거 CSV</button>
<button type="button" data-sentence>결과 문장 복사</button></div>
<a href="/continuity">4주 검토로 돌아가 다음 주 기준 저장</a></section>
{collection_health.summary(site,True)}
<details class="s-method"><summary>어떤 답변을 남겼나요?</summary>
<p>허가번호와 모델명이 같은 기록을 묶은 뒤 질문과 AI의 조합별로 관찰한 주를 셉니다. 네 주 모두 나온 조합이 한 곳 이상이면 한 모델로 셉니다. 해당 조합 안에서도 ID를 이어야 한다면 확인된 연결만 포함합니다.</p>
<p>가장 많은 주에 등장한 조합 한 곳을 예로 들고 같은 ID가 이어지는 기록을 우선합니다. 다른 답변은 해당 날짜를 눌러 확인하세요. 확인되지 않은 주가 실제 미언급을 뜻하지는 않습니다. 순위는 의료기기 성능을 의미하지 않습니다.</p>
</details>
<script type="module" src="/static/scope.mjs"></script></div>"""


def page(site):
    panel = continuity(site)
    audit = scope_audit(site,panel)
    if not audit:
        html = ('<div class="c-book"><h1>같은 질문과 AI로 4주 검산</h1>'
                + collection_health.summary(site,bool(panel))
                + ('<p>네 주가 이어진 모델이 없습니다.</p>' if panel else
                   '<p>연속된 4주 자료가 부족해 계산을 멈췄습니다.</p>')
                + '<a class="c-back" href="/continuity">기록 확인하기</a></div>')
    else:
        html = _evidence(site,panel,audit)
    return dict(html=html,title=f"같은 질문과 AI로 의료기기 4주 기록 검산 | {SITE}",
                description="의료 AI 평가에서 여러 답변을 합칠 때만 네 주가 이어지는 모델을 찾습니다. 같은 질문과 AI를 고정해 남는 기록과 제외 근거를 대조하세요.",
                cover="scope-check",category="",kind="WebPage",trail=[("/", "처음"),("/continuity","4주 검토"),(PATH,"고정 검산")],
                sources=[GENRANK+"q/"+s for s in site["questions"]])
