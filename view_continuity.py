"""Present candidate model histories, without rewriting any GenRank observations."""
from datetime import date, timedelta
from html import escape
import json
from urllib.parse import quote

from continuity import continuity
import collection_health
from scope_audit import scope_audit
from plates import SITE, MODELS, GENRANK, answer_anchor, day, question_link
from view_directory import model_path


def _text(row):
    return escape(MODELS.get(row["ai"], row["ai"]))


def _trace(row):
    anchor = answer_anchor(row["week"], row["ai"], row["id"])
    return '/answers/' + quote(row["slug"], safe='') + '#' + anchor


def _date(row):
    return row["week"][5:].replace("-", "/")


def _selection(item):
    # Prefer a single question/service/rank that can be read straight across.
    groups = item["rows"]
    def label(r):
        return r["slug"], r["ai"], r["rank"]
    common = set.intersection(*({label(r) for r in g if r.get("rank")} for g in groups))
    for key in sorted(common):
        chosen = [next(r for r in g if label(r) == key) for g in groups]
        if len({r["id"] for r in chosen}) > 1:
            return chosen, True
    return [g[0] for g in groups], False


def _identity(item):
    return (f'<a class="c-model" href="{model_path(item["device"], item["code"])}">'
            f'{escape(item["code"])}</a> <a href="/licences/{item["device"]}">{escape(item["licence"])}</a>')


def _payload(p, home, audit=None, versions=""):
    fields = dict(weeks=p["weeks"], stable=p["stable"],
                  versions=versions,
                  items=[dict({k: i[k] for k in ("key", "stamp", "code", "licence", "name")},
                              ids=p["watch"][i["key"]]["ids"]) for i in p["items"]])
    if audit:
        fields["fixed"] = [k for k,a in audit.items() if a["mode"] == "fixed"]
        fields["kept"] = sum(p["watch"][k]["stable"] for k in fields["fixed"])
    if not home:
        fields["watch"] = {k:dict(m, url=model_path(m["device"], m["code"]))
                           for k,m in p["watch"].items()}
    return escape(json.dumps(fields, ensure_ascii=False, separators=(",", ":")), quote=True)


def _link(p, audit):
    if not audit:
        return ""
    kept = sum(p["watch"][k]["stable"] and a["mode"] == "fixed" for k,a in audit.items())
    return (f'<a class="c-verify" href="/continuity/check" data-scope-link>'
            f'같은 질문·AI로 고정하면 {p["stable"]}개 중 {kept}개</a>')


def _buttons(item):
    return f"""<div data-decide="{item['key']}" class="c-decision" hidden>
<div class="c-choices"><button type="button" value="join">한 모델로 잇기</button>
<button type="button" value="hold">보류</button></div>
<div class="c-decided" hidden><strong></strong><button type="button" value="undo">판정 취소</button></div>
</div>"""


def _tools():
    return ('<p role="status" class="c-status" data-delay></p>'
            '<noscript>저장한 답변을 읽을 수 있습니다. 판정과 내보내기는 자바스크립트를 켜면 사용할 수 있습니다.</noscript>')


def preview(site):
    p = continuity(site)
    if not p or not p["items"]:
        return ""
    item = p["items"][0]
    chosen, common = _selection(item)
    first, last = chosen[0], chosen[-1]
    product = escape(item["name"])
    title = '이름이 바뀐 기기, <span>4주 기록 잇기</span>'
    note = f'네 주 모두 관찰된 {product}의 등록 ID가 바뀌었습니다. 한 모델의 기록으로 묶을지 검토하세요.'
    if common:
        n = sum(r["id"] == last["id"] for r in chosen)
        title = f'매주 {first["rank"]}위인데, <span>왜 {n}주만 보일까요?</span>'
        note = (f'‘{escape(last["name"])}’의 ID로는 {n}주만 찾을 수 있습니다. '
                '다른 ID로 나온 기록까지 한 모델로 묶을지 정하세요.')
    scope = (f'<a href="/answers/{first["slug"]}">{escape(site["questions"][first["slug"]]["text"])}</a>'
             f'<span>{_text(first)}</span>' if common else '매주 대표 답변 한 건씩')
    timeline = []
    for i, r in enumerate(chosen):
        rank = str(r["rank"]) + "위" if r.get("rank") else "순위 없음"
        cls = ' class="c-diff"' if r["id"] != last["id"] else ''
        timeline.append(f'<li{cls}><a href="{_trace(r)}" aria-label="{day(r["week"])} {escape(r["name"])} {rank} 답변">'
                        f'<time datetime="{r["week"]}">{_date(r)}</time><b>{rank}</b>'
                        f'<span>{escape(r["name"])}</span></a></li>')
    sources = ' · '.join(question_link(s, "출처: GenRank.com" if j == 0 else f"질문 {j+1}")
                         for j,s in enumerate(dict.fromkeys(r["slug"] for r in chosen)))
    audit = scope_audit(site, p)
    return f"""<section id="continuity" class="c-preview" data-continuity="{_payload(p, True, audit)}">
<div class="c-intro"><h1>{title}</h1><p>{note}</p>
<p class="c-context">의료 AI 연구용 평가 세트 · {day(p['weeks'][0])}~{day(p['weeks'][-1])} 시작 주</p></div>
<div class="c-specimen" data-sheet="{item["key"]}">
<div class="c-question">{scope}</div>
<ol class="c-strip">{"".join(timeline)}</ol>
<div class="c-proof">{_identity(item)}</div>
{_buttons(item)}
<div class="c-source">{sources}<a href="/continuity#case-{item['key']}">제품 ID와 근거 보기</a></div></div>
<div class="c-jump"><p data-progress aria-live="polite">질문 {len(site["questions"])}개 합산 · 같은 ID {p["stable"]}개 · 추가 검토 {len(p["items"])}개</p>
<a href="/continuity" data-resume>4주 기록 전체 검토하기</a>{_link(p,audit)}</div>
{_tools()}</section>"""


def _observation(r):
    rank = f'{r["rank"]}위' if r["rank"] else "순위 없음"
    return (f'<li><div><a href="{_trace(r)}">{_text(r)} · {rank} · {escape(r["name"])}</a>'
            f'{question_link(r["slug"], "출처: GenRank.com")}</div><code>{escape(r["id"])}</code></li>')


def _sheet(site, item, i):
    rows, common = _selection(item)
    weeks = []
    for row, group in zip(rows, item["rows"]):
        names = list(dict.fromkeys(r["name"] for r in [row] + group))
        details = "".join(_observation(r) for r in group)
        weeks.append(f"""<li><time datetime="{row["week"]}">{_date(row)}</time>
<details><summary><span>{' · '.join(map(escape, names))}</span><small>근거 {len(group)}건</small></summary>
<ul>{details}</ul></details></li>""")
    questions = []
    for slug in dict.fromkeys(r["slug"] for group in item["rows"] for r in group):
        questions.append(f'<li><a href="/answers/{slug}">{escape(site["questions"][slug]["text"])}</a>'
                         f'{question_link(slug, "출처: GenRank.com")}</li>')
    caution = ('<p class="c-caution">TOTAL30은 제품 사양을 더 확인해야 합니다. 같은 모델명으로 관찰 기록을 묶어도 세부 제품의 동일성은 보류됩니다.</p>'
               if item["code"].upper() == "TOTAL30" else "")
    return f"""<details class="c-row" id="case-{item['key']}" data-sheet="{item['key']}"{" open" if i == 0 else ""}>
<summary><span>{escape(item["name"])}<small>{escape(item["code"])}</small></span><b data-verdict>미검토</b></summary>
<div class="c-inside"><div class="c-proof">{_identity(item)}</div>
<ol class="c-weeks">{''.join(weeks)}</ol>{caution}
{_buttons(item)}
<p class="c-after" hidden><a data-next href="#records">다음 미검토로</a>
<button type="button" data-copy>근거 문장 복사</button></p>
<ul class="c-questions">{''.join(questions)}</ul></div></details>"""


def page(site):
    p = continuity(site)
    head = '<a class="c-back" href="/">처음으로</a><h1>의료기기 4주 기록 잇기</h1>'
    intro = ('네 주 연속 등장한 모델을 추립니다. 허가번호와 모델명이 같아도 판매 단위와 세부 사양은 다를 수 있습니다.')
    if not p:
        html = (head + collection_health.summary(site, False) + '<p>같은 AI와 질문으로 측정한 연속 4주 자료가 부족합니다. '
                '확인되지 않은 주를 빼고 계산하지 않습니다. <a href="/directory">기기와 질문별 자료 보기</a></p>')
    else:
        weeks, pool = p["weeks"], p["items"]
        versions = [sorted({str(r.get("version", "")) for q in site["questions"].values()
                            for r in q["answers"] if r["week"] == w}) for w in weeks]
        version = " → ".join(escape(", ".join(v)) for v in versions)
        span = f'{weeks[0]} ~ {weeks[-1]} 시작 주'
        following = (date.fromisoformat(weeks[-1]) + timedelta(days=7)).isoformat()
        entries = ''.join(_sheet(site, item, i) for i, item in enumerate(pool))
        if not entries:
            entries = '<p>이번 4주에는 추가로 연결할 모델이 없습니다.</p>'
        audit = scope_audit(site,p)
        html = f"""<div id="continuity" class="c-book" data-continuity="{_payload(p, False, audit, collection_health.versions(site))}">
{head}<p class="c-period">{span} · 질문 {len(site["questions"])}개</p>
<p class="c-lead">모든 질문과 AI를 합치면 같은 ID가 네 주 모두 나온 모델은 {p["stable"]}개입니다. ID가 달라진 {len(pool)}개는 직접 검토하세요.</p>
{_link(p,audit)}
<div class="c-tally" id="records" tabindex="-1"><p data-progress aria-live="polite">4주 분석 대상 {p["stable"]}개 · 미검토 {len(pool)}개</p>
<div class="c-output" hidden><button type="button" data-download>분석 세트 CSV</button><button type="button" data-report>보고서 문장 복사</button></div></div>
{_tools()}
<section data-changes hidden><h2>저장한 모델의 새 기록</h2><ul></ul></section>
<a data-baseline-link hidden href="#compare-next">다음 주 비교 기준 저장</a>
<p class="c-help">‘한 모델로 잇기’는 내 분석에만 반영합니다. 보류한 기기는 분석에서 빠집니다. 판정은 이 브라우저에 저장됩니다.</p>
<div class="c-list">{entries}</div>
<div class="c-output" hidden><button type="button" data-review>보류·미검토 CSV</button><a href="#records">분석 세트로 돌아가기</a></div>
<div class="c-return" id="compare-next"><h2>다음 주에 비교할 모델 정하기</h2>
<p>{following} 주 자료가 반영되면 이 화면을 다시 여세요. 저장한 모델의 새 ID와 관찰 주 수를 대조하고, 근거가 바뀐 판정은 다시 확인합니다.</p>
<div data-baseline hidden><button type="button" data-freeze></button><p role="status" data-baseline-note></p>
<ul data-diff></ul><button type="button" data-remove hidden>비교 기준 지우기</button></div>
<a href="/split/follow">지난주 후보 재등장 확인</a></div>
{collection_health.summary(site,True)}
<details class="c-method"><summary>계산 기준과 관찰 범위</summary><p>{intro}</p>
<p>등록명 {p["total"]}회 중 허가 연결 {p["linked"]}회, 모델 비교 가능 {p["valid"]}회입니다. 질문과 AI를 합쳐 허가번호와 모델명이 일치하는 기록을 한 모델로 셉니다. 중복·충돌이나 모델 미확인은 확정에 쓰지 않습니다.</p>
<p>측정 버전 {version}. 관찰 누락은 판매 중단을 의미하지 않습니다. 제품 성능·호환성을 판단하는 자료로 쓸 수 없습니다.</p>
<a href="/directory">기기별 자료와 질문 원문</a></details></div>"""
    return dict(html=html,title=f"4주 관찰 기록 잇기와 분석 세트 저장 | {SITE}",
                description="의료 AI 평가 자료에서 제품 ID가 달라져 끊긴 4주 관찰 기록을 허가번호와 모델명으로 대조하고 보류한 항목과 분석 세트를 저장하세요.",
                cover="continuity", category="",kind="WebPage",trail=[("/", "처음"), ("/continuity","4주 기록 잇기")],
                sources=[GENRANK+"q/"+quote(s, safe="") for s in site["questions"]])
