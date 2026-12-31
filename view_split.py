"""Time-split checks on registered medical device names. No training-set claims."""
from hashlib import sha256
from html import escape
import json
from urllib.parse import quote

from plates import GENRANK, MODELS, SITE, day, question_link
from split_audit import split_audit
from split_sensitivity import split_sensitivity
from view_api import shortcut
from view_followup import home_link
from view_replay import history_view, week_picker

STATES = dict(moved="다른 질문에 등장", seen="기존 모델", hold="판정 보류",
              duplicate="중복 검토", candidate="평가 후보")
VOTES = dict(moved="같은 ID 있음", seen="같은 모델 있음", hold="판정 보류", candidate="새 모델 후보")


def _json(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":")).replace("<", r"\u003c")


def _period(a):
    if not a["start"] or not a["target"]:
        return "기준 주 또는 평가 주 자료가 부족합니다."
    weeks = a["weeks"]
    first = day(weeks[0]) + ("~" + day(weeks[-1]) if len(weeks) > 1 else "")
    return f'기준 {first} 시작 주 · 평가 {day(a["target"])} 시작 주'


def _key(item):
    return "id-" + quote(item["id"], safe="")


def _name(item):
    return escape(item["name"])


def _all(a):
    return a["moved"] + a["items"]


def _sources(site):
    links = "".join(f'<li>{question_link(slug, q["text"])}</li>'
                    for slug, q in sorted(site["questions"].items()))
    return (f'<details class="split-sources" id="split-sources"><summary>출처: GenRank.com · 질문 {len(site["questions"])}개</summary>'
            f'<ul>{links}</ul></details>')


def home_split(site, jump=True):
    """A small, interactive preview that never hardcodes a completed week."""
    a = split_audit(site)
    items = _all(a)
    if not items or not a["complete"]:
        return ""
    n, all_ids, left = len(items), len(a["items"]), a["counts"]["candidate"]
    # Keep all outcomes visible on phones; on longer weeks show a representative of each first.
    sorted_items = sorted(items, key=lambda m: list(STATES).index(m["status"]))
    if n > 8:
        featured = {x["status"]: x for x in sorted_items}
        sorted_items = list(featured.values()) + [x for x in sorted_items if x not in featured.values()]
    rows = []
    for x in sorted_items[:8]:
        s = x["status"]
        prior = x["prior"]
        hint = prior[0]["name"] if s == "seen" and prior else x["code"]
        detail = f' · {escape(hint)}' if hint and hint != x["name"] and s != "moved" else ""
        rows.append(f'<li data-outcome="{s}"><a href="/split#{_key(x)}"><span>{_name(x)}</span>'
                    f'<small>{STATES[s]}{detail}</small></a></li>')
    more = f'<p>전체 {n}개 중 {len(rows)}개를 표시했습니다.</p>' if n > len(rows) else ""
    link = '<a href="#recheck" class="split-jump">언급 순서 실험</a>' if jump else ""
    check = split_sensitivity(site)
    challenge = ""
    stability = ""
    if check["complete"]:
        stability = f'AI를 한 곳씩 제외한 모든 조건에 공통으로 남은 후보는 {len(check["stable"])}개입니다. '
        changed = max(check["panels"], key=lambda p: abs(p["candidates"] - left))
        ai = escape(MODELS.get(changed["ai"], changed["ai"]))
        if changed["candidates"] != left:
            challenge = (f'<a class="split-challenge" href="/split#sensitivity">'
                         f'<span>{ai} 제외 시 후보 {left}개 → {changed["candidates"]}개</span> 이유 검산하기</a>')
        else:
            challenge = '<a class="split-challenge" href="/split#sensitivity">AI 한 곳씩 빼고 검산하기</a>'
    picker = week_picker(site, check)
    title = ('<span>의료 AI 평가에 쓸</span> <span>새 기기 고르기</span>' if picker else
             f'<span>질문별 첫 등장 ID {n}개,</span> <span>새 모델도 {n}개일까요?</span>')
    intro = (f'이번 주 답변을 이전 1주와 비교하면 후보 {check["windows"][0]["candidates"]}개, '
             f'이전 3주와 비교하면 {left}개입니다. 다른 이름으로 나온 같은 모델도 찾습니다.' if picker else
             '이번 주 평가에 넣을 의료기기를 고르세요. 이전 AI 답변에 다른 이름으로 나온 모델도 찾습니다.')
    return f"""<section id="new-model" aria-labelledby="split-head">
<div id="split-head"><h1>{title}</h1></div>
<p class="split-lede">{intro}</p>
<p class="split-period">{a["target"]} 주 · 허가 자료 연결 {a["linked"]}/{a["total"]}회　<a href="#split-sources">출처: GenRank.com 질문 {len(site["questions"])}개</a></p>
{shortcut(site)}
{home_link(site) if picker else ""}{picker}{challenge}
<div class="split-desk"><div class="split-rules"><h2>이전 {len(a["weeks"])}주 기준으로 검토하기</h2>
<div id="split-steps" role="group" aria-label="대조 범위" hidden>
<button type="button" aria-pressed="false">같은 질문의 ID <b>{n}개</b></button>
<button type="button" aria-pressed="false">모든 질문의 ID <b>{all_ids}개</b></button>
<button type="button" aria-pressed="true">허가번호와 모델 <b>{left}개</b></button></div>
<p id="split-summary" aria-live="polite">다른 질문에 있던 ID {len(a["moved"])}개, 기존 모델 {a["counts"]["seen"]}개, 보류 {a["counts"]["hold"] + a["counts"]["duplicate"]}개를 빼면 후보는 {left}개입니다.</p></div>
<div class="split-names"><p>평가 주 등록명 <span>눌러서 근거 보기</span></p>
<ul>{"".join(rows)}</ul>{more}</div></div>
<div class="split-actions"><a class="split-go" href="/split">이전 {len(a["weeks"])}주 기준 근거 검토와 CSV 저장</a>
<a href="/split/blind">자동 판정 가리고 검토</a>{link}</div>
<p class="split-caveat">{stability}등록명 {a["total"]}회 중 허가 자료에 연결된 {a["linked"]}회만 비교했습니다. 실제 출시 시점은 알 수 없습니다.</p>
{_sources(site)}
</section><script type="module" src="/static/split-home.mjs"></script>"""


def _observation(row):
    rank = f'{row["rank"]}위' if row["rank"] is not None else "순위 미확인"
    name = escape(MODELS.get(row["ai"], row["ai"]))
    href = f'/answers/{quote(row["slug"], safe="")}#trace-{escape(row["week"])}'
    return (f'<p class="observation">{day(row["week"])} 주 · {name} {rank} · {question_link(row["slug"],"GenRank.com")}'
            f'<a href="{href}">{escape(row["question"])} <span>근거 보기</span></a></p>')


def _record(row, title):
    return (f'<div class="record"><p>{title}</p><h3>{_name(row)}</h3>'
            f'<p>{escape(row["licence"] or "허가 미확인")} · <strong>{escape(row["code"] or "모델명 미확인")}</strong></p>'
            f'<code>{escape(row["id"])}</code>{_observation(row)}</div>')


def _evidence(item, blind):
    first = item["rows"][0]
    prior = item["prior"]
    earlier = _record(prior[0], "이전 기록") if prior else (
        '<div class="record absent"><p>이전 기록</p><h3>연결된 기록 없음</h3>'
        '<p>비교한 범위에 같은 ID나 허가번호로 연결된 등록명이 없습니다.</p></div>')
    more = ""
    for label, rows in [("평가 주의 다른 기록", item["rows"][1:]), ("이전 기록 더 보기", prior[1:]),
                        ("이번 주에 연결된 다른 ID", item["peers"])]:
        if rows:
            # Keep the primary comparison in HTML. Additional raw entries are rendered on expansion.
            more += f'<details data-rows="{len(rows)}"><summary>{label} {len(rows)}건</summary></details>'
    badge = "" if blind else (f'<p class="verdict"><b>{STATES[item["status"]]}</b> {escape(item["reason"])}</p>')
    licence = f'<a href="/licences/{quote(item["device"], safe="")}">허가 자료와 출처</a>' if item["device"] else ""
    return (f'<article class="sheet" id="{_key(item)}"><h2 tabindex="-1">{_name(item)}</h2>{badge}'
            f'<div class="records">{_record(first, "평가 주")}{earlier}</div>'
            f'<div class="references">{licence}{more}</div><p class="review-result"></p></article>')


def _sensitivity(check):
    if not check["complete"]:
        return '<p class="warning">같은 AI 구성으로 4주를 비교할 수 없어 조건별 재계산을 생략했습니다.</p>'
    windows, panels = check["windows"], check["panels"]
    n = windows[-1]["candidates"]
    stable = len(check["stable"])
    controls = []
    for key, title, rows in (("panels", "AI 한 곳 제외 · 기준 3주", panels),
                             ("windows", "기준 기간 변경 · AI 전체", windows)):
        controls.append(f'<fieldset><legend>{title}</legend>')
        for i, row in enumerate(rows):
            name = (MODELS.get(row["ai"], row["ai"]) if key == "panels" else str(row["length"]) + "주")
            controls.append(f'<button type="button" data-test="{key}" data-index="{i}" aria-pressed="false">'
                            f'{escape(name)}<b>{row["candidates"]}개</b></button>')
        controls.append("</fieldset>")
    return f"""<details id="sensitivity">
<summary>AI 한 곳씩 빼도 남는 후보 <b>{n}개 중 {stable}개</b></summary>
<p>같은 질문에서 기준 주와 평가 주 양쪽의 응답을 함께 뺍니다. 과거에만 보였던 기록도 빠지므로 후보가 늘 수 있습니다.</p>
<div class="experiment" hidden><div class="variants">{"".join(controls)}</div>
<div class="outcome" role="status" aria-live="polite" aria-atomic="true"></div></div>
<p>두 실험은 한 번에 한 조건만 바꿉니다. 자동 판정을 재계산한 결과로, 검토자 선택은 적용하지 않습니다. 후보의 생존 확률이나 제품 성능을 나타내지 않습니다.</p>
<button type="button" id="copy-condition" hidden>이 조건과 결과 복사</button>
<button type="button" id="sensitivity-csv" hidden>모든 조건 검산 CSV</button>
<textarea id="copy-output" aria-label="복사할 조건과 결과" readonly hidden></textarea></details>"""


def page(site, blind):
    a = split_audit(site)
    items = sorted(_all(a), key=lambda x: (x["name"], x["id"]))
    # No automatic decisions, counts or hints in the reviewer's HTML or JSON.
    check = split_sensitivity(site)
    run = sha256(_json([a, check]).encode()).hexdigest()[:24]
    data = dict(a, sensitivity=check, ai_names=MODELS) if not blind else {"target": a["target"], "items": [
        {k: v for k, v in x.items() if k not in ("status", "reason")} for x in items]}
    title = "이름을 대조해 직접 판정하기" if blind else "평가 세트에 다시 들어온 기기 찾기"
    desc = ("자동 판정을 가리고 두 기간의 등록 ID와 모델명을 독립적으로 비교합니다. 검토를 마치면 동료와 대조할 판정 파일을 저장할 수 있습니다."
            if blind else "의료 AI 연구자가 새로 발견한 등록명에서 이전 질문에 이미 나온 ID와 같은 모델을 찾아내고, 보류 사유와 평가 후보를 내려받습니다.")
    nav = '<a href="/split">자동 판정과 대조</a>' if blind else '<a href="/split/blind">독립 검토 시작</a>'
    experiment = "" if blind else _sensitivity(check) + history_view(site)
    notices = "".join(f'<p class="warning">{escape(w)}</p>' for w in a["warnings"])
    coverage = "".join(f'<li>{day(w["week"])} 주 · 측정 방식 {escape(", ".join(w["versions"]) or "미확인")} · '
                       f'{w["linked"]}/{w["total"]}회 연결</li>' for w in check["weeks"])
    if not items:
        notices += '<p>비교할 등록명이 없습니다. 기준 기간과 평가 주의 수집 상태를 확인하세요.</p>'
    chips = []
    for x in items:
        tag = '미검토' if blind else STATES[x["status"]]
        chips.append(f'<li><a href="#{_key(x)}"><span>{_name(x)}</span><small>{tag}</small></a></li>')
    cards = "".join(_evidence(x, blind) for x in items)
    count = len(items)
    if blind:
        intro = ('<p>이전 주의 다른 질문에 같은 ID가 있는지 먼저 확인하세요. ID가 다르면 허가번호와 모델을 함께 대조합니다. '
                 '모델이 모호하거나 근거가 부족하면 보류하세요.</p>')
        choices = "".join(f'<button type="button" data-choice="{k}" aria-pressed="false">{v}</button>' for k,v in VOTES.items())
        controls = f"""<section class="decision" hidden><h2>이 등록명을 어떻게 처리할까요?</h2>
<div role="group" aria-label="나의 판정">{choices}</div>
<p id="progress" role="status">검토 0 / {count}</p>
<div class="tools"><button type="button" id="save" class="primary" disabled>검토 파일 저장</button>
<button type="button" id="next">다음 미검토</button></div>
<p>선택은 이 화면에만 남습니다. 창을 닫기 전에 파일을 저장하세요. 자동 판정 화면에서 파일을 열어 비교할 수 있습니다.</p></section>"""
    else:
        c = a["counts"]
        intro = (f'<p>질문별 첫 등장 {count}개 중 다른 질문에 있던 ID {len(a["moved"])}개, 기존 모델 {c["seen"]}개, '
                 f'보류 {c["hold"] + c["duplicate"]}개를 구분했습니다. <b>평가 후보 {c["candidate"]}개</b></p>')
        controls = """<section class="decision" hidden><h2>평가 자료 내보내기</h2>
<p id="split-message" role="status"></p>
<div class="tools"><button type="button" class="primary" id="candidates">후보만 CSV 저장</button>
<button type="button" id="full">전체 근거 CSV</button></div>
<p id="progress" role="status"></p>
<div class="tools"><label class="load" for="load">검토 파일 대조</label>
<input type="file" id="load" accept=".json,application/json"><button type="button" id="reset" hidden>대조 해제</button></div>
<p>독립 검토에서 저장한 JSON을 열면 양쪽이 모두 선택한 후보만 남습니다. 파일은 브라우저 안에서 처리하며 검토자 신원은 확인하지 않습니다.</p>
<a class="review-link" href="/split/blind">검토자에게 전달할 화면</a><button type="button" id="copy-review">검토 링크 복사</button></section>"""
    grid = f"""<div class="ledger"><aside><h2>검토할 등록명 {count}개</h2><ul>{"".join(chips)}</ul></aside>
<div class="papers">{cards}{controls}</div></div>""" if items else ""
    annual = a["target"][:4] if a["target"] else ""
    scope = (f'질문 {len(site["questions"])}개 · 평가 주 정상 답변 {a["responses"]}건 · 전체 등록명 {a["total"]}회 중 '
             f'{a["linked"]}회 연결 · 고유 ID {a["target_ids"]}개. 기준 기간 고유 ID {a["baseline_ids"]}개와 비교했습니다.')
    html = f"""<section id="split" class="hero" data-run="{run}" data-mode="{"blind" if blind else "auto"}">
<div class="context"><span>의료 AI 평가 자료 · {annual}</span>{nav}</div>
<h1>{title}</h1><p class="period">{_period(a)}</p>{intro}{notices}
<p id="replay-status" role="status"></p>{experiment}{grid}
<div class="methods"><h2>비교 범위</h2><p>{scope}</p>
<p>등록명과 허가 자료를 연결한 표본 안에서만 처음인지 판단합니다. 연결되지 않은 이름은 비교할 수 없습니다. 실제 출시 시점이나 AI의 학습 자료를 뜻하지 않습니다. 측정 방법과 질문 구성이 달라질 수 있습니다.</p>
<ul class="coverage">{coverage}</ul>
{_sources(site)}
<p>{'<a href="/split/follow">지난주 후보 추적</a> · ' if not blind else ''}<a href="/genrank-api">GenRank API 검증 기록</a> · <a href="/about">허가 자료 기준</a></p></div></section>
<script type="application/json" id="split-data">{_json(data)}</script>
<script type="module" src="/static/split.mjs"></script>"""
    path = "/split/blind" if blind else "/split"
    return dict(title=f'{title} | {SITE}', description=desc, html=html,
                cover="blind" if blind else "split", kind="WebPage", category="",
                trail=[("/", "처음"), (path, title)],
                sources=[GENRANK + "q/" + quote(s, safe="") for s in site["questions"]])
