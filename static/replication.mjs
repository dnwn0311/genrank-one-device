import {findingFor, labels, questions} from './follow.mjs';

const markdown=source=>({cell_type:'markdown',metadata:{},source});
const code=source=>({cell_type:'code',metadata:{},source,execution_count:null,outputs:[]});
// Data is always a quoted JSON string, never executable Python or notebook markup.
const literal=value=>JSON.stringify(JSON.stringify(value)).replace(/\u2028/g,'\\u2028').replace(/\u2029/g,'\\u2029');
const evidence=({status,version,ids})=>({status,version,ids});
const totals=({before,after})=>[before,after].map(({valid,base,count})=>[valid,base,count]);

export function notebook(p,kind){
  if(!Object.hasOwn(questions,kind))throw Error('검토할 질문을 선택하세요.');
  const data={
    source:'출처: GenRank.com',url:'https://www.genrank.com/ko-kr/q/'+encodeURIComponent(p.slug),
    question:p.question,weeks:[p.from,p.to],decision:p.decision,verdict:labels[p.decision],
    kind,prompt:questions[kind],entities:p.entities.map(({id,name})=>({id,name})),
    rows:p.rows.map(({model,name,before,after})=>({model,name,answers:[evidence(before),evidence(after)]})),
  };
  const models=k=>p.rows.filter(row=>row.kind===k).map(row=>row.model);
  const expected={
    all:totals(p.all),common:totals(p.common),answer:findingFor(p,kind).answer,
    gained:models('gained'),lost:models('lost'),switched:models('switched'),
  };
  const cells=[
    markdown('# 한 기기, 두 이름 · 주간 변화 재현\n\nPython 3에서 전체 셀을 순서대로 실행하세요. 저장한 두 주 중 한 번 이상 유효하게 응답한 모델의 연결 정보로 계산합니다. API 키와 인터넷 연결은 필요 없습니다. 첫 등록명이 기준이며, 동일 기기로 판정할 때만 여러 ID를 합칩니다.'),
    code(`import json

data = json.loads(${literal(data)})
print(data["source"], data["url"])
print(data["question"], *data["weeks"], data["verdict"])
ids = [e["id"] for e in data["entities"]]
for e in data["entities"]:
    print(e["name"], e["id"])

rows = {r["model"]: r["answers"] for r in data["rows"]}
names = {r["model"]: r["name"] for r in data["rows"]}
versions = {a["version"] for pair in rows.values() for a in pair if a["status"] == "ok"}
print("측정 버전", sorted(versions))
if len(versions) != 1 or "" in versions:
    print("측정 방법이 다르거나 버전이 누락되어 변화의 원인을 단정할 수 없습니다.")`),
    markdown('## 1. 유효 답변과 일치한 ID로 다시 집계\n\n각 주의 전체 AI와 두 주 모두 정상 응답한 공통 AI를 구분합니다. 수집 실패, 빈 응답, 미수집은 언급 없음으로 세지 않습니다.'),
    code(`merge = data["decision"] == "same"
selected = set(ids if merge else ids[:1])
valid = [{m for m, pair in rows.items() if pair[t]["status"] == "ok"} for t in (0, 1)]
common = valid[0] & valid[1]

def tally(panels):
    result = []
    for t, panel in enumerate(panels):
        links = [set(rows[m][t]["ids"]) for m in panel]
        result.append([len(panel), sum(ids[0] in s for s in links), sum(bool(selected & s) for s in links)])
    return result

overall = tally(valid)
matched = tally([common, common])
print("각 주 [응답 AI 수, 기준명만, 판정 후]")
print("전체", overall)
print("공통", matched if common else "비교 불가")
for m in sorted(valid[0] ^ valid[1]):
    print("공통 비교 제외", names[m], [a["status"] for a in rows[m]])`),
    markdown('## 2. 같은 모델에서 바뀐 연결 확인\n\n한 답변에 여러 ID가 연결돼도 한 번만 셉니다. 등록 ID가 바뀌어도 실제 답변 표현이 바뀌었다고 단정할 수 없습니다.'),
    code(`before, after = [{m for m in common if selected.intersection(rows[m][t]["ids"])} for t in (0, 1)]
gained = after - before
lost = before - after
both = before & after
switched = {m for m in both if merge and set(rows[m][0]["ids"]) != set(rows[m][1]["ids"])}
for label, group in [("새 언급", gained), ("언급 사라짐", lost), ("등록 ID 변경", switched)]:
    print(label, [names[m] for m in sorted(group)] if common else "비교 불가")

if not common:
    answer = "비교 불가"
elif data["kind"] == "growth":
    answer = "예" if len(after) > len(before) else "아니요"
elif data["kind"] == "alias":
    if not merge or len(ids) < 2:
        answer = "해당 없음"
    elif not both:
        answer = "비교 불가"
    else:
        answer = "예" if switched else "아니요"
elif not before and not after:
    answer = "언급 없음"
else:
    answer = "예" if before == after else "아니요"
print(data["prompt"], answer)`),
    markdown('## 3. 내보낼 때의 앱 결과와 대조\n\n모델 ID로 변화 대상을 확인합니다. 차이가 있으면 해당 항목을 표시하고 중단합니다.'),
    code(`expected = json.loads(${literal(expected)})
actual = dict(all=overall, common=matched, answer=answer, gained=gained, lost=lost, switched=switched)
for key in ("gained", "lost", "switched"):
    expected[key] = set(expected[key])
diff = [key for key in expected if expected[key] != actual[key]]
if diff:
    raise ValueError("앱과 다른 항목 " + ", ".join(diff))
print("집계와 결론이 모두 일치합니다.")`),
    markdown('## 4. 선택 분석 · AI 한 곳에 따라 증감이 달라지는가\n\n공통 AI에서 같은 모델을 두 주 모두 제외합니다. 판정 후 언급 수의 방향이 달라지는 경우만 표시합니다.'),
    code(`def direction(panel):
    a, b = len(before & panel), len(after & panel)
    return "증가" if a < b else "감소" if a > b else "유지"

if len(common) < 2:
    print("한 곳을 빼면 비교할 AI가 남지 않습니다.")
else:
    original = direction(common)
    changes = {m: direction(common - {m}) for m in sorted(common) if direction(common - {m}) != original}
    print("원래 방향", original, "방향을 바꾸는 제외 조건", len(changes))
    for m, trend in changes.items():
        print(names[m], "제외 시", trend, tally([common - {m}] * 2))`),
  ];
  return JSON.stringify({
    nbformat:4,nbformat_minor:5,
    metadata:{kernelspec:{name:'python3',language:'python',display_name:'Python 3'}},
    cells:cells.map((cell,i)=>({id:'weekly-'+i,...cell})),
  },null,2);
}
