"""Public, read-only summaries of the same four-week snapshot used by the app."""

from collections import Counter
from html import escape
from itertools import pairwise
from urllib.parse import quote

from plates import MODELS


SITE = "한 기기, 두 이름"
GENRANK = "https://www.genrank.com/ko-kr/"


def segment(value):
    return quote(value, safe="")


def link(url, text):
    return f'<a href="{escape(url)}">{escape(text)}</a>'


def observations(item, weeks):
    """Keep one set of selected IDs per valid response, including empty sets for non-mentions."""
    ids = {e["id"] for e in item["entities"]}
    by_week = {w: {} for w in weeks}
    for row in item["responses"]:
        if row["status"] == "ok" and row["week"] in by_week:
            by_week[row["week"]].setdefault(row["model"], set()).update(ids.intersection(row["ids"]))
    return by_week


def counts(item, weeks, *, by_week=None):
    """Count each successful (week, model) response once, including non-mentions."""
    base = item["entities"][0]["id"]
    if by_week is None:
        by_week = observations(item, weeks)

    def summarize(answers):
        matches = list(answers)
        by_id = Counter(eid for group in matches for eid in group)
        union = sum(bool(group) for group in matches)
        return dict(valid=len(matches), base=by_id[base], by_id=by_id,
                    union=union, duplicates=sum(by_id.values()) - union)

    return (summarize(group for week in by_week.values() for group in week.values()),
            {w: summarize(week.values()) for w, week in by_week.items()})


def weekly_changes(by_week):
    """Compare adjacent measurements using only model IDs with two successful responses."""
    for (start, before), (end, after) in pairwise(by_week.items()):
        common = before.keys() & after.keys()
        period = f"{start} → {end}"
        if not common:
            yield f"{period} · 두 주에 모두 정상 응답한 AI가 없어 비교할 수 없습니다."
            continue
        left = {m for m in common if before[m]}
        right = {m for m in common if after[m]}
        changed = sum(before[m] != after[m] for m in left & right)
        yield (f"{period} · 공통 AI {len(common)}곳 중 언급 {len(left)}곳 → {len(right)}곳 "
               f"· 새 언급 {len(right - left)}곳 · 언급 사라짐 {len(left - right)}곳 "
               f"· 두 주 모두 언급했지만 연결 ID가 바뀐 AI {changed}곳")


def connection_summary(by_week, focus, *, by_model):
    """Count links within the selected ID set. A shared answer still counts once."""
    valid, linked = Counter(), Counter()
    shared = others = absent = 0
    for week in by_week.values():
        for model, ids in week.items():
            valid[model] += 1
            if focus in ids:
                linked[model] += 1
                shared += len(ids) > 1
            elif ids:
                others += 1
            else:
                absent += 1
    if not valid:
        return "<p>정상 답변이 없어 등록명별 언급을 확인할 수 없습니다.</p>"
    alone = linked.total() - shared
    if not by_model:
        return (f'<p>기준 ID만 {alone}건 · 비교 ID만 {others}건 · 기준과 비교 ID 모두 {shared}건 '
                f'· 어떤 ID도 연결되지 않은 답변 {absent}건</p>')
    rows = "".join(f'<li>{escape(MODELS.get(model, model))} · 정상 답변 {valid[model]}건 중 {linked[model]}건</li>'
                   for model in sorted(valid))
    return (f'<p>비교한 등록명 중 이 ID만 연결된 답변 {alone}건 · 다른 ID와 함께 연결된 답변 {shared}건</p>'
            f'<ul>{rows}</ul>')


def first_page(path, code, snapshot, content, frozen, *, answers=()):
    """Return page-specific metadata and escaped HTML. No API access or personal state."""
    weeks = snapshot["weeks"]
    period = f"{weeks[0]} ~ {weeks[-1]}"
    meta = content[code]
    category = "products-health" if path == "/search" else meta["category"]
    cover = "home" if path in ("/", "/history", "/search") else code
    if path == "/categories/products-health-monitors":
        cover = "monitors"
    schema_type = "WebPage"
    sources = []
    sections = []
    is_demo = path.startswith("/demo/")
    edition = "?edition=demo" if frozen and not is_demo else ""
    is_category = path.startswith("/categories/")
    is_question = path.startswith("/questions/")
    is_device = path.startswith("/devices/")
    is_review = is_demo or path.startswith("/review/")
    trail = []
    about = None

    def reference(url, text="출처: GenRank.com"):
        if url not in sources:
            sources.append(url)
        return link(url, text)

    def overview(key):
        model, case = content[key], snapshot["cases"][key]
        panel = observations(case, weeks)
        totals, weekly = counts(case, weeks, by_week=panel)
        question = GENRANK + "q/" + segment(case["slug"])
        classification = GENRANK + "c/" + model["category"]
        active = next((e for e in case["entities"] if path == "/devices/" + e["id"]), None)
        focus = active or case["entities"][0]
        summary = (f'정상 AI 답변 {totals["valid"]}건 중 기준 ID {totals["base"]}건, '
                   f'통합 가정 {totals["union"]}건 · 중복 차감 {totals["duplicates"]}건')
        rows = []
        if path == "/" or is_category:
            rows.append('<h2>' + link("/review/" + key + edition, model["name"]) + '</h2>')
        if active:
            aliases = " · ".join(active["aliases"]) or "저장된 별칭 없음"
            rows.append(f'<p>등록 ID <code>{escape(active["id"])}</code> · 별칭 {escape(aliases)}</p>')
            rows.append(f'<p>{period} · 이 ID가 연결된 정상 답변 {totals["by_id"][active["id"]]}건 / '
                        f'{totals["valid"]}건 · {reference(GENRANK + "e/" + segment(active["slug"]))}</p>')
            rows.append(f'<h2>{escape(active["name"])}의 AI별 언급</h2>')
            rows.append(connection_summary(panel, active["id"], by_model=True))
        if is_question:
            rows.append(f'<p>GenRank.com API에 기록된 {escape(model["name"])}의 등록명 '
                        f'{len(case["entities"])}개를 기준으로 답변을 한 번씩 분류했습니다.</p>')
            rows.append(connection_summary(panel, focus["id"], by_model=False))
            if case["slug"] in answers and not frozen:
                consumer = link("/answers/" + segment(case["slug"]), "같은 질문의 제품과 식약처 허가번호 보기")
                rows.append(f'<p>{consumer} · 허가번호별 목록과 이 집계는 측정 기간이 다를 수 있습니다.</p>')
        if is_demo:
            # Static sites cannot replay query-string editions of entity and question pages.
            rows.append("<p>" + escape(case["question"]) + "</p>")
        elif not is_question:
            rows.append("<p>" + link("/questions/" + segment(case["slug"]) + edition, case["question"]) + "</p>")
        baseline = escape(case["entities"][0]["name"])
        rows.append(f'<p>측정 주 {period} · 기준 등록명 {baseline} · {summary} · {reference(question)}</p>')
        # Same unweighted response cohort and strict majority as sensitivity.mjs.
        # Never infer a real product match from a hypothetical combined count.
        if totals["valid"] and totals["union"] * 2 > totals["valid"]:
            for week, group in weekly.items():
                left = totals["valid"] - group["valid"]
                hits = totals["union"] - group["union"]
                if left and hits * 2 <= left:
                    rows.append(f'<p>결론 점검 · 통합을 가정하면 유효 답변 중 과반이 언급했습니다. '
                                f'{week} 시작 주를 빼면 {hits}/{left}건으로 과반에 미치지 않습니다. '
                                f'· {reference(question)}</p>')
        excluded = Counter(row["status"] for row in case["responses"] if row["week"] in weekly)
        if excluded["empty"] or excluded["failed"]:
            rows.append(f'<p>집계에서 제외한 빈 답변 {excluded["empty"]}건 · 실패한 답변 {excluded["failed"]}건 '
                        f'· {reference(question)}</p>')
        if is_review:
            rows.append('<h2>두 주 모두 응답한 AI의 언급 변화</h2>'
                        '<p>GenRank.com API에서 같은 질문에 정상 응답한 모델 ID를 두 주씩 짝지었습니다. '
                        '아래 값은 모든 등록명을 한 기기로 가정한 결과입니다. '
                        '측정 방법이 달라질 수 있어 변화의 원인은 알 수 없습니다.</p><ul>')
            rows.extend(f'<li>{escape(change)}</li>' for change in weekly_changes(panel))
            rows.append(f'</ul><p>{reference(question)}</p>')
            rows.append(f'<h2>제품 확인 근거</h2><p>{escape(model["evidence"])} '
                        f'{reference(model["link"], model["vendor"] + " 제품 정보")}</p>')
        if is_question or active or is_review:
            rows.append(f'<h2>{escape(focus["name"])}의 주별 언급</h2><ul>')
            for week, values in weekly.items():
                if not values["valid"]:
                    rows.append(f'<li><time datetime="{week}">{week}</time> · 정상 답변이 없어 언급 여부를 '
                                f'확인할 수 없습니다. · {reference(question)}</li>')
                    continue
                rows.append(f'<li><time datetime="{week}">{week}</time> · 정상 답변 {values["valid"]}건 중 '
                            f'해당 ID {values["by_id"][focus["id"]]}건 · 통합 가정 {values["union"]}건 '
                            f'· 중복 차감 {values["duplicates"]}건 · {reference(question)}</li>')
            rows.append("</ul>")
            rows.append("<h2>이 질문에서 비교한 등록명</h2>")
        rows.append("<ul>")
        for entity in case["entities"]:
            eid = entity["id"]
            target = GENRANK + "e/" + segment(entity["slug"])
            label = escape(entity["name"]) if is_demo else link("/devices/" + segment(eid) + edition, entity["name"])
            rows.append(f'<li>{label} · {totals["by_id"][eid]}건 · {reference(target, "GenRank.com 등록명")}</li>')
        rows.append("</ul>")
        related = []
        if not is_review and path != "/" and not is_category:
            related.append(link("/review/" + key + edition, model["name"] + " 판정 열기"))
        if is_review:
            if frozen:
                related.append(link("/review/" + key, "현재 자료로 비교"))
            else:
                related.append(link("/demo/" + key, "영상과 같은 고정 자료로 비교"))
        if not is_category and not is_demo:
            related.append(link("/categories/" + model["category"] + edition, model["categoryName"]))
        related.append(reference(classification, "GenRank.com 분류"))
        rows.append("<p>" + " · ".join(related) + "</p>")
        sections.append("<section>" + "".join(rows) + "</section>")
        return totals, summary, focus

    if path == "/history":
        heading = "판정 기록"
        desc = "이 브라우저에 저장한 판정, 선택한 측정 주와 근거를 확인하고 CSV로 내보냅니다."
        sections.append("<p>다른 기기나 브라우저의 기록은 표시되지 않습니다. " + link("/review/baro", "판정 작업대") + "</p>")
    elif path == "/search":
        heading = "의료기기 검색"
        desc = "제품명이나 모델 번호로 GenRank.com에 등록된 의료기기를 찾고, 같은 질문에 나온 두 이름을 비교하세요."
        sections.append(f'<p>측정 주 {period} · {reference(GENRANK + "c/" + category)}</p>')
        sections.append("<p>가정용 건강 측정기기, 보청기, 콘택트렌즈에서 모델 코드와 한영 표기를 대조합니다. "
                        "검색어에는 개인 정보를 넣지 마세요.</p>")
        sections.append("<p>" + " · ".join(link("/review/" + k, m["name"]) for k, m in content.items()) + "</p>")
    elif path == "/" or is_category:
        schema_type = "CollectionPage"
        keys = [k for k, m in content.items() if not is_category or m["category"] == category]
        names = " · ".join(content[k]["name"] for k in keys)
        if is_category:
            size = sum(len(snapshot["cases"][k]["entities"]) for k in keys)
            heading = meta["categoryName"] + " AI 답변의 등록명 비교"
            desc = (f'{period} · {meta["categoryName"]} 분류의 질문 {len(keys)}개에서 {names}의 '
                    f'등록명 {size}개를 비교합니다. 질문별로 언급 수와 중복 차감 건수를 확인하세요.')
        else:
            heading = "의료기기 이름에 따른 AI 답변 집계"
            desc = f"{names}의 등록 ID를 대조하고 한 주나 AI 한 곳을 빼도 결론이 같은지 확인하세요. 판정과 근거를 CSV로 남길 수 있습니다."
        for key in keys:
            overview(key)
    else:
        case = snapshot["cases"][code]
        totals, summary, focus = overview(code)
        if is_device:
            heading = f'{focus["name"]} 주별 AI 언급 · 등록 ID {focus["id"][:8]}'
            desc = (f'{period} · “{case["question"]}”에 대한 정상 답변 {totals["valid"]}건 중 '
                    f'{focus["name"]}에 연결된 답변은 {totals["by_id"][focus["id"]]}건입니다. '
                    f'등록 ID {focus["id"][:8]}의 AI별·주별 언급을 확인하세요.')
            about = {"@type": "Thing", "identifier": focus["id"], "name": focus["name"],
                     "url": GENRANK + "e/" + segment(focus["slug"])}
            aliases = [alias for alias in focus["aliases"] if alias != focus["name"]]
            if aliases:
                about["alternateName"] = aliases
        elif is_question:
            heading = case["question"] + " · " + meta["name"] + " 등록 ID별 답변 집계"
            desc = f'{period} · {meta["name"]}의 기준 ID와 비교 ID가 따로 또는 함께 연결된 답변을 셉니다. {summary}.'
            about = {"@type": "CreativeWork", "name": case["question"], "url": GENRANK + "q/" + segment(case["slug"])}
        else:
            heading = meta["name"] + " AI 언급 주간 비교" + (" · 고정 시연" if frozen else "")
            desc = (("영상용 고정 자료 · " if frozen else "") + f'{period} · GenRank.com API로 '
                    f'{meta["name"]} 등록명 {len(case["entities"])}개의 주간 언급 변화를 비교합니다. {summary}.')
            if is_demo:
                sections.append("<p>다른 고정 시연 · " + " · ".join(
                    link("/demo/" + k, m["name"]) for k, m in content.items() if k != code) + "</p>")
    if path not in ("/history", "/search"):
        sections.append("<p>통합 가정은 나열한 ID를 하나로 묶었을 때의 결과입니다. 같은 질문·측정 주·AI 모델의 "
                        "답변에 여러 ID가 연결돼도 한 번만 셉니다. 빈 답변과 실패한 답변은 제외합니다.</p>")
    title = heading + " | " + SITE
    intro = "" if is_device or is_review or is_question else "<p>" + escape(desc) + "</p>"
    navigation = ""
    if is_category or is_review or is_question or is_device:
        trail.append(("/", SITE))
        if not is_category and not is_demo:
            trail.append(("/categories/" + category, meta["categoryName"]))
        if is_device:
            trail.append(("/questions/" + segment(case["slug"]), case["question"]))
        trail.append((path, heading))
        # The visible links keep the selected edition. Structured data uses canonical paths.
        links = [link(route + edition, label) for route, label in trail[:-1]]
        links.append('<span aria-current="page">' + escape(heading) + '</span>')
        navigation = '<nav aria-label="현재 위치">' + " › ".join(links) + '</nav>'
    body = navigation + "<h1>" + escape(heading) + "</h1>" + intro + "".join(sections)
    return dict(title=title, description=desc, body=body, category_slug=category,
                cover=cover, schema_type=schema_type, sources=sources, trail=trail, about=about)
