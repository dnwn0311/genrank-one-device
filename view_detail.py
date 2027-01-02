"""Pages for one licence, for one question, and about the data."""

from datetime import datetime, timedelta, timezone
from html import escape
from itertools import combinations
import json
from pathlib import Path
import re
from urllib.parse import quote

from plates import (DIFFERENT, GENRANK, LIMIT, MFDS, MISSING, SITE, ai, answer_anchor, answer_list, day, device_stage, evidence, fold, latest, link,
                    plate, plate_of, question_link, registry, stage, values)
import view_directory

ISSUES = "https://github.com/dnwn0311/genrank-one-device/issues"
REGISTER = Path(__file__).resolve().parent / "static/registry/index.json"
# A regional office counts its own numbers, so "경인제신 13-280호" is not "제신 13-280호".
NUMBER = re.compile(r"(?:(?:서울|부산|경인|대구|광주|대전) ?|체외 )?D?[제수][허인신] \d\d-\d+호")


def crumbs(text):
    return f'<nav aria-label="현재 위치"><a href="/">처음</a> › {escape(text)}</nav>'


def report(subject):
    """A GitHub issue with the title filled in, so a correction says which page it is about."""
    return link(f"{ISSUES}/new?title={quote('[정정] ' + subject, safe='')}", "틀린 내용 알리기")


def names_of(device):
    return ", ".join(p["name"] for p in device["plates"])


def hits(answers):
    """Answers that name two products of one licence, out of all of these answers."""
    return sum(bool(fold(a)["shared"]) for a in answers), len(answers)


def no_answers(q, week):
    """An empty week is a result. A week that could not be fetched is not, so it must not read like one."""
    return "이 주의 답변은 아직 받지 못했습니다." if week in q.get("missing", ()) else "이 주에는 정상 답변이 없습니다."


def lead(items):
    """What the names of one licence share and what differs, in one or two sentences."""
    if len(items) == 1:
        return "이 사이트가 이 번호로 확인한 이름은 하나입니다. 식약처 기록에는 다른 이름이 더 있을 수 있습니다."
    diff, blank = [], []
    for label, key in (("모델명", "model"), ("파는 곳", "seller")):
        seen = {p[key] for p in items}
        if len(seen - {None}) > 1:
            diff.append(label)
        elif None in seen:
            blank.append(label)
    return (f"이름 {len(items)}개의 식약처 허가번호가 같습니다."
            + (f' {", ".join(diff)}이 다릅니다.' if diff else "") + (f' {", ".join(blank)}을 확인하지 못한 이름이 있습니다.' if blank else "")
            + ("" if diff or blank else " 모델명과 파는 곳도 같습니다."))


def picker(items, chosen):
    """Two lists that decide which plates are overlaid. static/pick.mjs reads the model and the seller from here."""
    def choices(mine, other):
        return "".join(f'<option data-model="{escape(p["model"] or "")}" data-seller="{escape(p["seller"] or "")}"'
                       f'{" selected" if p is mine else " disabled" if p is other else ""}>{escape(p["name"])}</option>' for p in items)
    a, b = chosen
    return (f'<div class="pick" data-pick><label>첫 번째 이름<select autocomplete="off">{choices(a, b)}</select></label>'
            f'<label>두 번째 이름<select autocomplete="off">{choices(b, a)}</select></label></div>')


def linked(note, site, own):
    """A licence number in a note opens our page for it, or the official record when it is not in the list."""
    slugs = {d["licence"]: slug for slug, d in site["devices"].items()}

    def one(found):
        number = found[0]
        if number == own:
            return number
        url = "/licences/" + slugs[number] if number in slugs else MFDS + quote(number.replace(" ", ""))
        return f'<a class="number" href="{escape(url)}">{number}</a>'
    return NUMBER.sub(one, escape(note))


def lookalikes(site, device):
    """Licences that this note names, and licences whose note names this one."""
    named = set(NUMBER.findall(device.get("note", "")))
    return [d for d in site["devices"].values() if d is not device
            and (d["licence"] in named or device["licence"] in NUMBER.findall(d.get("note", "")))]


def device_links(devices):
    return "<ul>" + "".join(f'<li><a href="/licences/{d["slug"]}">{escape(names_of(d))}</a><span>{escape(d["licence"])}{" 취하" if d.get("ended") else ""}</span></li>'
                            for d in devices) + "</ul>"


def mentions(site, device):
    """The questions whose answers named this licence in the last four weeks, each with its week and source."""
    target, rows, found = device["slug"], [], False
    for slug, q in site["questions"].items():
        month = [a for a in q["answers"] if a["status"] == "ok"]
        named = [a for a in month if any(n["device"] == target for n in a["names"])]
        if not named and slug not in device["questions"]:
            continue
        found = found or bool(named)
        now = latest(q, site["weeks"])
        said = sorted({n["name"] for a in now for n in a["names"] if n["device"] == target})
        count = sum(a in now for a in named)
        week = day(site["weeks"][-1]) + " 주"
        rows.append(f'<li><a href="/answers/{slug}">{escape(q["text"])}</a><p>'
                    + (f'{week}에는 AI {len(now)}곳 중 {count}곳이 이 허가번호의 제품을 하나 이상 답했습니다. 답에 적힌 이름: {escape(", ".join(said))}.' if said
                       else f"{week}의 답변은 아직 받지 못했습니다." if site["weeks"][-1] in q.get("missing", ())
                       else f"{week} 답변에서는 이 이름을 찾지 못했습니다." + ("" if now else " 정상 답변이 없는 주입니다."))
                    + f'</p><p class="fine">최근 4주 정상 답변 {len(month)}건 중 '
                    + (f"{len(named)}건에 나왔습니다." if named else "이 이름으로 확인한 답은 없습니다.") + f" {question_link(slug)}</p></li>")
    if not rows:
        return ""
    return (f'<section class="band asked"><h2>{"이 허가번호의 제품이 나온 AI 답변" if found else "AI 답변에서는 아직 찾지 못했습니다"}</h2>'
            f'<ul>{"".join(rows)}</ul></section>')


def onward(name, css=""):
    """The comparison form on the home page, with this name already in the first field."""
    return f'<a{css} href="/?a={quote(name, safe="")}#mine">다른 제품과 겹쳐 보기</a>'


def opening_pair(items):
    """The plates shown first: of three or more names, the two that differ most. The share picture shows the same two."""
    def differing(pair):
        a, b = pair
        return sum(a[key] != b[key] and None not in (a[key], b[key]) for key in ("model", "seller"))
    return max(combinations(items, 2), key=differing, default=items)


def name_row(device, item):
    pages = " · ".join(link(s["url"], s["title"]) for s in item["sources"]) or registry(device, "식약처 " + device["licence"])
    return (f'<li><b>{escape(item["name"])}</b><p>모델명 {escape(item["model"] or MISSING)} · 파는 곳 {escape(item["seller"] or MISSING)}</p>'
            f'<p class="fine">확인한 자료: {pages}</p></li>')


def licence(site, target):
    """One licence: its names, what differs, what to do next, and where AI answers named it."""
    device = site["devices"][target]
    items, number, kind = device["plates"], device["licence"], device["kind"]
    pair = opening_pair(items)
    rest = [p["name"] for p in items if p not in pair]
    names = ", ".join(p["name"] for p in pair) + (f" 외 {len(rest)}개" if rest else "")

    hero = [f'<h1>{escape(names)}, 허가번호는 {escape(number)}</h1>']
    if device.get("ended"):
        hero.append(f'<p class="lead">식약처 목록에 이 허가는 {escape(device["ended"])} 취하로 적혀 있습니다.</p>')
    hero.append(f'<p class="lead">{lead(items)}</p><p class="ask">{escape(kind)} · 허가 정보를 {day(site["checkedOn"])}에 확인</p>')
    if rest:
        hero.append(f'<p class="ask">나머지 이름: {escape(", ".join(rest))}</p>')
    if models := view_directory.model_links(device):
        hero.append(f'<div class="model-links"><b>모델별 답변</b>{models}</div>')
    hero.append('<h2 class="unseen">명판</h2>')
    if len(items) == 1:
        hero.append(f'<div class="stage">{plate("black", items[0]["name"], values(device, items[0]))}</div>'
                    + onward(items[0]["name"], ' class="main"') + f'<div class="acts">{registry(device)}</div>'
                    f'<p class="fine">명판은 허가 정보를 라벨 모양으로 옮긴 그림입니다. 확인한 자료: {evidence((device, items[0]))}</p>')
    elif rest:
        hero.append(picker(items, pair) + stage(*((p["name"], values(device, p)) for p in pair), "/licences/" + target,
                                                registry(device, "식약처 " + number), registry(device)))
    else:
        hero.append(device_stage(device, *pair))

    pieces = [view_directory.tools("기기", device["category"]), f'<section class="hero">{"".join(hero)}</section>',
              '<section class="band"><h2>사기 전과 상자를 받은 뒤 확인할 것</h2>'
              + (f'<p>{linked(device["note"], site, number)}</p>' if device.get("note") else "")
              + f'<p>받은 상자에 적힌 허가번호가 <b class="number">{escape(number)}</b>인지 맞춰 보세요. 다르면 이 페이지의 제품이 아닙니다. 같아도 어느 이름의 제품인지는 번호로 알 수 없으니, 상자의 제품 이름과 모델명도 위 명판과 맞춰 보세요.</p>'
              + (f'<p class="alone">{onward(pair[0]["name"])}</p>' if len(items) > 1 else "") + "</section>"]
    if rest:
        pieces.append(f'<section class="band asked"><h2>이 번호로 확인한 이름 {len(items)}개</h2>'
                      f'<ul>{"".join(name_row(device, p) for p in items)}</ul></section>')
    pieces.append(mentions(site, device))
    if near := lookalikes(site, device):
        pieces.append(f'<section class="band links"><h2>헷갈리기 쉬운 다른 허가번호</h2>{device_links(near)}</section>')
    if peers := [d for d in site["devices"].values() if d["kind"] == kind and d is not device]:
        pieces.append(f'<section class="band links"><details><summary><h2>다른 {escape(kind)} {len(peers)}건</h2></summary>{device_links(peers)}</details></section>')
    pieces.append(f'<p class="fine report">이 페이지에 틀린 내용이 있나요? {report(f"{number} {names}")}</p>')
    if rest:
        pieces.append('<script type="module" src="/static/pick.mjs"></script>')

    only = items[0] if len(items) == 1 else {}
    facts = [f"{label} {value}" for label, value in (("만든 곳은", device["maker"]), ("모델명은", only.get("model")),
                                                      ("파는 곳은", only.get("seller"))) if value]
    return dict(title=f"{names} 허가번호 {number} | {SITE}",
                description=f'{kind} {names_of(device)}의 식약처 허가번호는 {number}{"입니다" if only else "로 같습니다"}.'
                            + (f' {", ".join(facts)}입니다.' if facts else "") + (f' 식약처 목록에는 {device["ended"]} 취하로 적혀 있습니다.' if device.get("ended")
                               else " 성능이 같거나 소모품과 앱을 바꿔 써도 된다는 뜻은 아닙니다." if not only
                               else " 다른 제품과 명판을 겹쳐 비교해 보세요."),
                html="".join(pieces), cover=target, kind="WebPage", category=device["category"],
                trail=view_directory.trail(device["category"]) + [("/licences/" + target, names)],
                sources=list(dict.fromkeys(s["url"] for p in items for s in p["sources"])))


def _file_time(value):
    """The snapshot has one write timestamp, not a per-response retrieval time."""
    try:
        stamp = datetime.fromisoformat(value)
        if stamp.tzinfo:
            return stamp.astimezone(timezone(timedelta(hours=9))).strftime("%Y-%m-%d %H:%M KST")
    except (TypeError, ValueError, OverflowError):
        pass
    return "시각 미확인"


def _trace_record(site, row, *, sample=False):
    """Show the API's retained entries before any aliases are collapsed by fold()."""
    status = row["status"]
    labels = {"ok": "정상", "empty": "빈 응답", "failed": "응답 실패"}
    state = labels.get(status, "상태 미확인")
    if status == "ok":
        state += f' · 등록명 {row["total"]}개 중 {len(row["names"])}개 연결'
    title = f'<b>{ai(row)}</b> <span>{state}</span>'
    # Centre the answer header even when a long product list follows it.
    group = answer_anchor(row["week"], row["model"], "")
    body = [f'<p class="fine" id="{group}" tabindex="-1">{escape(row["week"])} 시작 주 · '
            f'AI 모델 ID <code>{escape(row["model"])}</code> · 상태 <code>{escape(status)}</code></p>']
    if status == "ok" and row["names"]:
        shared = fold(row)["shared"]
        body.append("<ol>")
        for item in sorted(row["names"], key=lambda n: (n["rank"] is None, n["rank"])):
            device = site["devices"][item["device"]]
            model = plate_of(device, item["plate"]).get("model")
            rank = f'{item["rank"]}위' if item["rank"] is not None else "순위 미확인"
            number = escape(device["licence"] or "허가번호 미확인")
            if device.get("ended"):
                number += " 취하"
            match = " · 번호 겹침" if item["device"] in shared else ""
            alias = f' · 대표명 {escape(item["plate"])}' if item["name"] != item["plate"] else ""
            anchor = f' id="{answer_anchor(row["week"],row["model"],item["id"])}"' if item.get("id") else ""
            body.append(f'<li{anchor}><div><span class="trace-match">{escape(row["week"])} · {ai(row)}</span>'
                        f'<b>{escape(rank)} · {escape(item["name"])}</b>{alias}'
                        f'<small>제품 ID <code>{escape(item.get("id") or "미확인")}</code></small></div>'
                        f'<a href="/licences/{quote(item["device"], safe="")}">'
                        f'{escape(model or "모델명 미확인")} · {number}{match}</a></li>')
        body.append("</ol>")
    elif status == "ok":
        body.append("<p>허가 자료에 연결된 등록명이 없습니다.</p>")
    else:
        body.append("<p>정상 답변 집계에서 제외했습니다.</p>")
    if sample:
        return f'<article class="trace-sample"><h4>{title}</h4>{"".join(body)}</article>'
    return f'<details><summary>{title}</summary>{"".join(body)}</details>'


def _trace(site, target):
    from model_reversals import reversals
    from split_sensitivity import QUESTION, OMITTED
    from view_reversals import trace_table
    q = site["questions"][target]
    matches = reversals({**site, "questions": {target: q}})
    weeks = list(reversed(site["weeks"]))
    jumps = "".join(f'<a href="#trace-{escape(w)}">{day(w)}</a>' for w in weeks)
    stamp = _file_time(site.get("fetchedAt"))
    sections = ['<section class="band trace" id="trace"><h2>API 집계 근거</h2>'
                '<p>저장된 등록명과 제품 ID를 허가 자료에 연결했습니다. 전체 답변 원문은 보관하지 않습니다. '
                '순위는 API의 rank 값입니다. 같은 순위는 수집 순서로 표시하고 순위가 없는 이름은 뒤에 놓습니다.</p>'
                f'<nav aria-label="측정 주별 API 근거">{jumps}</nav>']
    for week in weeks:
        rows = [r for r in q["answers"] if r["week"] == week]
        counts = [sum(r["status"] == status for r in rows) for status in ("ok", "empty", "failed")]
        versions = {r.get("version") for r in rows}
        version = next(iter(versions)) if len(versions) == 1 else None
        method = "v" + escape(version) if version else "미확인"
        summary = (f"정상 {counts[0]}건 · 빈 응답 {counts[1]}건 · 실패 {counts[2]}건" if rows
                   else "주간 자료 미수신" if week in q.get("missing", ()) else "저장된 응답 없음")
        sections.append(f'<section id="trace-{escape(week)}" class="trace-week" tabindex="-1">'
                        f'<h3>{escape(week)} 시작 주 · API 집계 근거</h3>'
                        f'<p>{escape(q["text"])}</p><p>{summary} · 측정 방법 {method}</p>'
                        f'<code class="trace-path">GET /api/v2/questions/{quote(target, safe="")}/results?language=ko&amp;week={escape(week)}</code>')
        by_device = {case["device"]: case for case in matches if case["week"] == week}
        sections.extend(trace_table(case) for case in by_device.values())
        # Surface the two sides of the blood-pressure exclusion experiment first.
        # Other questions still start with an example of a shared licence.
        prior = {n["id"] for r in q["answers"] if r["week"] < week and r["model"] == OMITTED
                 for n in r["names"] if n.get("id")} if target == QUESTION else set()
        def source_order(row):
            primary = target == QUESTION and (
                row["model"] == OMITTED if week != weeks[0] else
                row["model"] != OMITTED and any(n.get("id") in prior for n in row["names"]))
            return (row["status"] != "ok", not primary, not fold(row)["shared"] if row["status"] == "ok" else True)
        rows.sort(key=source_order)
        sections.extend(_trace_record(site, row, sample=i == 0) for i, row in enumerate(rows))
        check_link = '<a href="/genrank-api">혈압계 API 검증 기록</a> ' if target == QUESTION else ''
        sections.append(f'<p class="fine">자료 파일 갱신 {stamp} · 각 답변을 조회한 시각과 다를 수 있습니다.</p>'
                        f'<div class="trace-links">{question_link(target, "출처: GenRank.com")} '
                        f'<a href="/genrank-api#send">API 수집 코드</a> {check_link}'
                        '<a href="#trace">다른 주 보기</a></div></section>')
    return "".join(sections) + "</section>"


def answers(site, target):
    """One question: what the newest week shows, then every answer of four weeks, counted again by licence."""
    q, newest = site["questions"][target], site["weeks"][-1]
    now = latest(q, site["weeks"])
    hit, total = hits(now)
    line = ("이 주의 답변은 아직 받지 못했습니다." if newest in q.get("missing", ()) else "정상 답변이 없었습니다." if not total
            else f"AI {total}곳 중 {hit}곳이 허가번호가 같은 제품을 둘 이상 답했습니다." if hit
            else "허가번호를 확인한 이름 중에는 번호가 겹치는 제품이 없었습니다.")
    named, known = sum(a["total"] for a in now), sum(len(a["names"]) for a in now)
    shared = {}
    for a in now:
        f = fold(a)
        for slug in f["shared"]:
            shared.setdefault(slug, {}).update(f["rows"][slug])

    def week_answers(week, rows):
        return "".join(answer_list(site, a) for a in rows) or f"<p>{no_answers(q, week)}</p>"

    pieces = [view_directory.tools("질문", q["category"]), f'<section class="hero"><h1>{escape(q["text"])}</h1><p class="lead">{line}</p><p class="ask">{day(newest)} 주 측정. '
              + (f"AI마다 적은 이름을 더하면 {named}개이고, 그중 허가번호를 확인한 {known}개만 셌습니다. " if named else "")
              + ("나머지에도 겹치는 제품이 있을 수 있습니다. " if known < named else "") + f'출처: {question_link(target, "GenRank.com")}</p>']
    pieces.append('<a class="trace-jump" href="#trace">API 집계 근거 보기</a>')
    if shared:
        pieces.append('<ul class="pairs">' + "".join(
            f'<li><a href="/licences/{slug}"><b>{escape(", ".join(group.values()))}</b><span>{escape(site["devices"][slug]["licence"])} · 명판 보기</span></a></li>'
            for slug, group in shared.items()) + "</ul>")
    pieces.append(f'</section><section class="band"><h2>{day(newest)} 주의 답</h2>{week_answers(newest, now)}'
                  f'<p class="fine">{day(newest)} 주 측정 · {question_link(target)}</p></section>'
                  f'<section class="band links"><h2>이전 {len(site["weeks"]) - 1}주의 답</h2><p class="fine">오른쪽은 허가번호가 같은 제품을 둘 이상 답한 AI의 수입니다.</p>')
    for week in reversed(site["weeks"][:-1]):
        rows = [a for a in q["answers"] if a["week"] == week and a["status"] == "ok"]
        some, every = hits(rows)
        state = f"AI {every}곳 중 {some}곳" if some else "겹침 없음" if every else "받지 못함" if week in q.get("missing", ()) else "정상 답변 없음"
        pieces.append(f'<details><summary><h3>{day(week)} 주</h3><span>{state}</span></summary>{week_answers(week, rows)}'
                      f'<p class="fine">{day(week)} 주 측정 · {question_link(target)}</p></details>')
    pieces.append('</section>' + _trace(site, target))
    pieces.append(f'<section class="band"><h2>살 제품을 정했다면</h2><p>쇼핑몰의 상품 두 개를 넣으면 허가번호가 같은지 보여 줍니다.</p>'
                  '<a class="main" href="/#mine">두 제품 겹쳐 보기</a></section>'
                  f'<p class="fine report">이 페이지에 틀린 내용이 있나요? {report(q["text"])}</p>')
    return dict(title=f'{q["text"]} AI가 답한 제품과 허가번호 | {SITE}',
                description=f'“{q["text"]}” 이 질문에 AI가 {day(newest)} 주에 답한 이름을 식약처 허가번호로 다시 셌습니다. {line}'
                            + (f" 이름 {named}개 중 {known}개를 확인했습니다." if named else ""),
                html="".join(pieces), cover="q-" + target, kind="WebPage", category=q["category"],
                trail=view_directory.trail(q["category"]) + [("/answers/" + target, q["text"])], sources=[GENRANK + "q/" + quote(target, safe="")])


def about(site):
    """Where the data comes from, how to report a mistake, and what is stored in the browser."""
    weeks, questions = site["weeks"], site["questions"].values()
    counted = [a for q in questions for a in q["answers"] if a["status"] == "ok"]
    named, known = sum(a["total"] for a in counted), sum(len(a["names"]) for a in counted)
    plates = sum(len(d["plates"]) for d in site["devices"].values())
    checked = f'{site["checkedOn"][:4]}년 {day(site["checkedOn"])}'
    period = (f"지금은 {day(weeks[0])} 주부터 {day(weeks[-1])} 주까지 {len(weeks)}주, 질문 {len(questions)}개의 정상 답변 {len(counted):,}건을 씁니다."
              if weeks else "아직 받은 답변이 없습니다.")
    # The register is optional: without it the form only knows the reviewed licences.
    index = json.loads(REGISTER.read_text(encoding="utf-8")) if REGISTER.exists() else None
    register = (f'<p>상자 번호를 찾는 목록: 식품의약품안전처 의료기기 품목허가 정보와 형명정보(공공데이터포털)에서 받은 {index["count"]:,}건이고, '
                f'{index["checkedOn"][:4]}년 {day(index["checkedOn"])}에 받았습니다.</p>' if index else "")
    lookup = " 목록에서 번호를 찾을 때는 번호의 종류와 연도에 맞는 파일만 이 사이트에서 받습니다." if index else ""
    sections = [
        ("어디서 가져왔나", f"""<p>AI 답변: {link(GENRANK, "GenRank.com")}이 매주 여러 AI에 같은 질문을 하고 모은 자료입니다. {period} 측정한 주, AI 이름, 답변에서 찾은 제품 이름과 순서만 저장합니다. 답변 전문과 점수, 순위는 저장하지 않습니다.</p>
<p>허가 정보: AI 도구로 자료를 찾은 뒤 {link("https://emedi.mfds.go.kr", "식약처 의료기기 전자민원창구")}의 목록과 맞춰 봤습니다. 판매사와 제조사 페이지도 함께 봤습니다. 허가 {len(site["devices"])}건과 이름 {plates}개이고, 마지막으로 확인한 날은 {checked}입니다.</p>{register}"""),
        ("이름을 어떻게 맞추나", """<p>답변에 나온 이름 전체가 목록의 이름과 같을 때만 같은 이름으로 봅니다. 띄어쓰기, 붙임표, 괄호, 대소문자 차이는 넘어가고, 일부만 겹치면 맞추지 않습니다. 한 제품을 두 가지로 적은 이름은 하나로 셉니다.</p>
<p>다시 센 숫자는 이 사이트의 계산입니다. GenRank.com의 순위가 아니고, AI 서비스의 우열을 따진 것도 아닙니다.</p>"""),
        ("허가번호가 같다는 뜻", f"""<p>의료기기 허가 한 건에는 모델과 제품명이 여러 개 들어갈 수 있습니다. 번호가 같으면 한 허가에 함께 든 기기입니다.</p>
<p>{LIMIT.partition(". ")[2]}</p><p>{DIFFERENT}</p>
<p>번호 앞 글자에서 ‘제’는 국내 제조, ‘수’는 수입이고 ‘허’, ‘인’, ‘신’은 허가, 인증, 신고입니다. 신고번호에는 ‘경인’ 같은 지역 이름이 앞에 붙기도 하고, 지역이 다르면 다른 번호입니다. 이 사이트는 셋을 모두 허가번호라고 부릅니다.</p>"""),
        ("아직 확인하지 못한 것", f"""<p>{len(weeks)}주 답변에 나온 이름을 모두 더하면 {named:,}개이고, 허가번호를 확인한 것은 {known:,}개입니다. 나머지 {named - known:,}개에도 번호가 같은 제품이 있을 수 있습니다.</p>
<p>찾지 못한 모델명이나 파는 곳은 ‘확인하지 못함’으로 적습니다. 취하되거나 바뀐 허가는 마지막으로 확인한 날 뒤에 달라졌을 수 있으니, 사기 전에 식약처 기록을 다시 여세요.</p>"""),
        ("얼마나 자주 바뀌나", """<p>AI 답변은 새 측정 주가 나왔는지 날마다 확인해서, 나왔으면 바꿉니다. 받지 못한 날에는 저장된 자료를 그대로 두고, 오래되면 어느 주의 자료인지 화면에 알립니다.</p>
<p>허가 정보는 자동으로 바뀌지 않습니다. 사람이 식약처 목록과 다시 맞춰 보고 고치므로, 마지막으로 확인한 날짜를 함께 적습니다.</p>"""),
        ("틀린 내용을 알리려면", f"""<p>{report("페이지 주소나 허가번호")}를 누르면 GitHub 글쓰기 화면이 열립니다. GitHub 계정이 필요하고, 쓴 글은 누구나 볼 수 있으니 전화번호 같은 개인정보는 적지 마세요.</p>
<ul class="plain"><li>산 사람이나 살 사람: 상자나 상품정보에 적힌 허가번호와 모델명</li><li>제조사나 판매사: 제품 이름, 허가번호, 그 내용이 적힌 공식 페이지 주소</li></ul>
<p>먼저 올라온 글은 {link(ISSUES, "정정 요청 목록")}에서 볼 수 있습니다.</p>"""),
        ("브라우저에 남는 것", f"""<p>비교 칸 첫 번째에 넣은 제품과 허가번호만 이 브라우저에 저장해 다음에 다시 채웁니다. 칸 아래 ‘기억하기’의 체크를 풀면 지웁니다. 연구용 판정 작업대에서 적은 판정도 그 브라우저에만 저장합니다. 브라우저 설정에서 사이트 데이터를 지우면 없어집니다.</p>
<p>비교는 브라우저 안에서 합니다.{lookup} 방문 통계나 광고 도구가 없고, 넣은 내용을 모으지 않습니다. 다만 비교한 두 제품은 주소에 들어갑니다. 그 주소를 열거나 보내면, 주소를 받은 사람과 사이트를 올려 둔 곳(GitHub Pages)이 제품 이름을 볼 수 있습니다.</p>"""),
        ("누가 만들었나", f"""<p>GenRank.com, 식품의약품안전처, 화면에 나오는 브랜드가 만들거나 보증한 사이트가 아닙니다. 제품을 팔거나 권하지 않습니다. 브랜드와 제품 이름은 각 회사의 것입니다.</p>
<p>코드와 자료는 {link(ISSUES.removesuffix("/issues"), "GitHub")}에 있습니다. 글꼴은 {link("/licenses/pretendard.txt", "Pretendard")}(SIL OFL 1.1)에서 글자를 골라 만들었고, 작업대의 아이콘은 {link("/licenses/lucide.txt", "Lucide")}(ISC, MIT)입니다.</p>"""),
    ]
    return dict(title=f"자료와 정정 안내 | {SITE}",
                description=f"AI 답변과 식약처 허가번호를 어디서 가져와 어떻게 맞췄는지, 확인하지 못한 이름이 얼마나 되는지, 틀린 내용은 어떻게 알리는지 적었습니다. 허가 정보 확인일 {checked}.",
                html=crumbs("자료와 정정 안내") + '<section class="hero"><h1>자료와 정정 안내</h1>'
                     '<p class="lead">AI 답변에 나온 의료기기 이름을 식약처 허가번호로 다시 셉니다.</p></section>'
                     + "".join(f'<section class="band"><h2>{head}</h2>{text}</section>' for head, text in sections)
                     + '<section class="band"><a class="main" href="/#mine">두 제품 겹쳐 보기</a></section>',
                cover=None, kind="AboutPage", category="", trail=[("/", "처음"), ("/about", "자료와 정정 안내")], sources=[])
