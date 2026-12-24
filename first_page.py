"""Public, read-only summaries of the same four-week snapshot used by the app."""

from collections import Counter
from html import escape
from urllib.parse import quote


SITE = "한 기기, 두 이름"
GENRANK = "https://www.genrank.com/ko-kr/"


def segment(value):
    return quote(value, safe="")


def link(url, text):
    return f'<a href="{escape(url)}">{escape(text)}</a>'


def counts(item, weeks):
    """Count each successful (week, model) response once, including non-mentions."""
    ids = [e["id"] for e in item["entities"]]
    by_week = {w: {} for w in weeks}
    for row in item["responses"]:
        if row["status"] == "ok" and row["week"] in by_week:
            by_week[row["week"]].setdefault(row["model"], set()).update(row["ids"])

    def summarize(answers):
        matches = [answer.intersection(ids) for answer in answers]
        by_id = Counter(eid for group in matches for eid in group)
        union = sum(bool(group) for group in matches)
        return dict(valid=len(matches), base=by_id[ids[0]], by_id=by_id,
                    union=union, duplicates=sum(by_id.values()) - union)

    return (summarize(group for week in by_week.values() for group in week.values()),
            {w: summarize(week.values()) for w, week in by_week.items()})


def first_page(path, code, snapshot, content, frozen):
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
    edition = "?edition=demo" if frozen else ""
    is_category = path.startswith("/categories/")
    is_question = path.startswith("/questions/")
    is_device = path.startswith("/devices/")
    is_review = path.startswith("/review/")
    trail = []

    def reference(url, text="출처: GenRank.com"):
        if url not in sources:
            sources.append(url)
        return link(url, text)

    def overview(key):
        model, case = content[key], snapshot["cases"][key]
        totals, weekly = counts(case, weeks)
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
        if not is_question:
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
            label = link("/devices/" + segment(eid) + edition, entity["name"])
            rows.append(f'<li>{label} · {totals["by_id"][eid]}건 · {reference(target, "GenRank.com 등록명")}</li>')
        rows.append("</ul>")
        related = []
        if not is_review and path != "/" and not is_category:
            related.append(link("/review/" + key + edition, model["name"] + " 판정 열기"))
        if not is_category:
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
            heading = meta["categoryName"] + " 등록명 비교"
            desc = f'{period} 측정 자료로 {meta["categoryName"]} 분류의 {names} 언급을 질문별로 검토합니다.'
        else:
            heading = "의료기기 이름에 따른 AI 답변 집계"
            desc = f"{names}의 등록 ID를 대조하고 한 주나 AI 한 곳을 빼도 결론이 같은지 확인하세요. 판정과 근거를 CSV로 남길 수 있습니다."
        for key in keys:
            overview(key)
    else:
        case = snapshot["cases"][code]
        totals, summary, focus = overview(code)
        if is_device:
            heading = f'{focus["name"]} · 등록 ID {focus["id"][:8]}'
            desc = (f'{period} · “{case["question"]}”에 대한 정상 답변 {totals["valid"]}건 중 '
                    f'{focus["name"]}에 연결된 답변은 {totals["by_id"][focus["id"]]}건입니다. '
                    f'등록 ID {focus["id"][:8]}의 주별 근거를 확인하세요.')
        elif is_question:
            heading = case["question"]
            desc = f'{period} · {meta["name"]}의 주별 집계입니다. {summary}.'
        else:
            heading = meta["name"] + " 명칭 판정"
            desc = f'{period} · {meta["kind"]} {meta["name"]}의 등록명 {len(case["entities"])}개를 대조합니다. {summary}.'
    if path not in ("/history", "/search"):
        sections.append("<p>통합 가정은 나열한 ID를 하나로 묶었을 때의 결과입니다. 같은 질문·측정 주·AI 모델의 "
                        "답변에 여러 ID가 연결돼도 한 번만 셉니다. 빈 답변과 실패한 답변은 제외합니다.</p>")
    title = heading + " | " + SITE
    intro = "" if is_device or is_review or is_question else "<p>" + escape(desc) + "</p>"
    navigation = ""
    if is_category or is_review or is_question or is_device:
        trail.append(("/", SITE))
        if not is_category:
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
                cover=cover, schema_type=schema_type, sources=sources, trail=trail)
