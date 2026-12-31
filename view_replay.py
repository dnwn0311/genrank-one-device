"""Weekly selection and historical counterexamples, including a no-script reading path."""
from html import escape
import json
from urllib.parse import quote

from plates import MODELS, answer_anchor, day, question_link
from split_replay import replay


def _json(data):
    return json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("<", r"\u003c")


def week_picker(site, check):
    if not check["complete"]:
        return ""
    weeks = site["weeks"][-4:]
    target = weeks[-1]
    windows = check["windows"]
    controls, outcomes, snapshots, evidence = [], [], [], {}
    for window in windows:
        n, items = window["length"], window["items"]
        count = len(items)
        start, end = weeks[-n - 1], weeks[-2]
        period = day(start) if n == 1 else f'{day(start)}~{day(end)}'
        controls.append(f'<button type="button" aria-pressed="{str(n == 3).lower()}" aria-controls="window-{n}">'
                        f'이전 {n}주 <b>{count}개</b></button>')
        entries = []
        for item in items:
            row = item["source"]
            evidence[item["id"]] = dict(name=item["name"], licence=row["licence"], code=row["code"],
                                        ai=MODELS.get(row["ai"], row["ai"]), rank=row["rank"], slug=row["slug"])
            anchor = answer_anchor(row["week"], row["ai"], item["id"])
            entries.append(f'<a href="/answers/{quote(row["slug"], safe="")}#{anchor}">'
                           f'{escape(item["name"])}</a>')
        examples = " · ".join(entries[:3]) if entries else "이 기준에서 처음 본 모델이 없습니다."
        other = (f'<details><summary>나머지 {count-3}개 보기</summary><ul>'
                 + "".join(f'<li>{item}</li>' for item in entries[3:]) + '</ul></details>') if count > 3 else ""
        outcomes.append(f'<div id="window-{n}"{"" if n == 3 else " hidden"}>'
                        f'<p>{period} 시작 주와 비교한 후보 <b>{count}개</b></p>'
                        f'<div class="window-names">{examples}</div>{other}</div>')
        snapshots.append([x["id"] for x in items])
    history = replay(site)
    counter = next(((case, x) for case in history for x in case["removed"] if x["reason"] == "model"), None)
    prior_link = ""
    if counter:
        case, removal = counter
        prior_link = (f'<a href="/split#past-{case["target"]}">{day(case["target"])} 주 · '
                      f'ID가 달라도 같은 모델인 {escape(removal["now"]["code"])} 확인</a>')
    main_link = (f'<a href="/split#past-{target}">1주와 3주 차이 보기</a>'
                 if any(c["target"] == target for c in history) else "")
    return f"""<section id="window-check" aria-labelledby="window-title">
<div class="window-pick"><h2 id="window-title">대조할 기간을 선택하세요</h2>
<div class="window-tabs" role="group" aria-label="비교할 이전 기간" hidden>{"".join(controls)}</div>
<div class="window-save" hidden><button type="button" id="window-csv"></button>
<button type="button" id="remember-window">이 기준 저장</button>
<button type="button" id="forget-window" hidden>지우기</button></div>
<p id="window-status" role="status"></p>
<a id="saved-follow" href="/split/follow#saved" hidden>저장한 후보의 이번 주 답변 확인</a></div>
<div id="window-result" aria-live="polite">{"".join(outcomes)}
<div class="window-links">{main_link}{prior_link}</div></div>
<script type="application/json" id="window-data">{_json(dict(week=target, options=snapshots, dates=weeks, evidence=evidence))}</script>
</section>"""


def _observation(item):
    if not item:
        return "<p>같은 ID나 모델을 확인할 수 없어 보류했습니다.</p>"
    ai = escape(MODELS.get(item["model"], item["model"]))
    anchor = answer_anchor(item["week"], item["model"], item["id"])
    url = f'/answers/{quote(item["slug"], safe="")}#{anchor}'
    rank = str(item["rank"]) + "위" if item["rank"] else "순위 없음"
    return (f'<div><a href="{url}">{day(item["week"])} · {ai} {rank}</a>'
            f'<p>{escape(item["name"])}</p><code>{escape(item["id"])}</code>'
            f'<p>{question_link(item["slug"], "출처: GenRank.com")} · {escape(item["question"])}</p></div>')


def _case(row):
    now = row["now"]
    reason = {"id": "같은 ID", "model": "다른 ID · 같은 모델", "other": "판정 보류"}[row["reason"]]
    licence = (f'<a href="/licences/{quote(now["device"], safe="")}">{escape(now["licence"])} · '
               f'{escape(now["code"])}</a>')
    return (f'<details class="past-item"{" open" if row["reason"] == "model" else ""}>'
            f'<summary>{escape(now["name"])} <b>{reason}</b></summary>'
            f'<div class="past-pair">{_observation(now)}{_observation(row["past"])}</div>'
            f'<p>평가 주 허가 근거 · {licence}</p></details>')


def history_view(site):
    data = replay(site)
    if not data:
        return ""
    body = []
    for i, case in enumerate(data):
        removed = case["removed"]
        same_id = sum(x["reason"] == "id" for x in removed)
        same_model = sum(x["reason"] == "model" for x in removed)
        other = len(removed) - same_id - same_model
        extra = " · ".join(day(w) for w in case["restored"])
        kept = ", ".join(escape(name) for name in case["remaining"]) or "없음"
        kept_html = (f'<details class="past-kept"><summary>남은 후보 {case["after"]}개 보기</summary>'
                     f'<p>{kept}</p></details>' if case["after"] > 3 else f'<p>남은 후보 · {kept}</p>')
        target = case["target"]
        export = (f'<button type="button" data-history="{i}" hidden>제외 근거 {len(removed)}건 CSV</button>'
                  if removed else "")
        body.append(f"""<details class="past-week" id="past-{target}">
<summary>{day(target)} 평가 주 <strong>후보 {case["before"]}개 → {case["after"]}개</strong></summary>
<p>{day(case["baseline"])} 주만 대조한 뒤 {extra} 주 답변을 추가했습니다.</p>
<p class="past-count">같은 ID {same_id}개 · 다른 ID로 나온 같은 모델 {same_model}개 · 보류 {other}개</p>
{kept_html}{export}
{"".join(_case(row) for row in removed)}</details>""")
    return f"""<section id="past-results" aria-labelledby="past-heading">
<h2 id="past-heading">지난주만 보면 놓치는 중복</h2>
<p>평가 주 이후 답변은 제외하고, 현재 허가 자료로 다시 계산했습니다. 주를 눌러 두 답변을 대조하세요.</p>
{"".join(body)}<script type="application/json" id="history-data">{_json(data)}</script></section>"""
