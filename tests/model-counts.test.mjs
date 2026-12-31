import assert from 'node:assert/strict';
import test from 'node:test';
import { summarize, compareWeeks, auditCSV, trialCSV } from '../static/model-counts.mjs';

const hit = (ai, ...codes) => ({
  ai, models: codes.map(code => ({code, names: [code + ' 제품']})), unknown: [],
});
const week = (ok, ...hits) => ({week: '2026-12-06', ok, hits});
const item = {
  slug: 'health-monitors-best-glucose-2', question: '연속혈당측정기 어떤 제품이 좋아?',
  kind: '연속혈당측정기', licence: '제허 23-690호',
};

test('검산 CSV는 단독 언급과 연결 없는 응답을 포함하며 선택한 AI와 모델 한 건만 복원한다', () => {
  const rows = [
    {ai:'X',models:[{side:1, code:'B', id:'id-B', spelling:'베타',rank:1},
      {side:0,code:'A',id:'id-A',spelling:'알파',rank:3}]},
    {ai:'Y',models:[{side:0,code:'A',id:'id-A',spelling:'알파',rank:4}]},
    {ai:'Z',models:[]},
  ];
  const get = restore => trialCSV(item,week(['X','Y','Z']),rows,['알파','베타'],restore,{X:'=1+1'}).split('\r\n');
  const lines = get([{ai:'X',side:0}]);
  assert.ok(lines[0].startsWith('\uFEFF'));
  assert.equal(lines.length,5);
  assert.ok(lines[1].includes('"\u0027=1+1"'));
  assert.match(lines[1],/id-B \| id-A.*"1","1","0","1","1","1"/);
  assert.match(lines[2],/"1","0","1","0","1","0"/);
  assert.match(lines[3],/"0","0","0","0","0","0"/);
  assert.match(get([])[1],/"1","1","0","1","0","1"/);
});

test('정상 답변 수, 겹친 답변 수, 가정상 빠지는 모델 수를 따로 센다', () => {
  const row = hit('a', 'A', 'B', 'C');
  row.models[1].names.push('다른 이름');
  row.unknown.push('미확인 제품');
  const data = week(['a', 'b', 'c'], row, hit('b', 'A', 'C'));
  const copy = structuredClone(data);
  assert.deepEqual(summarize(data), {
    responses: 3, hits: 2, models: 5, lost: 3,
    byCode: [{code: 'C', count: 2}, {code: 'B', count: 1}],
  });
  assert.deepEqual(data, copy);
  assert.deepEqual(summarize(week([])), {responses: 0, hits: 0, models: 0, lost: 0, byCode: []});
});

test('한 주만 응답한 AI를 분리하고 공통 합계가 같아도 진입과 이탈을 찾는다', () => {
  const a = week(['one', 'both', 'two', 'first', 'none'],
    hit('one', 'A', 'B'), hit('both', 'B', 'C'), hit('first', 'C', 'A'));
  const b = week(['one', 'both', 'two', 'last', 'none'],
    hit('two', 'A', 'B'), hit('both', 'B', 'C'), hit('last', 'A', 'C'));
  assert.deepEqual(compareWeeks(a, b), {
    common: ['both', 'none', 'one', 'two'], before: 2, after: 2,
    entered: ['two'], left: ['one'], changed: [], excluded: ['first', 'last'],
  });
  assert.deepEqual(compareWeeks(a, week([])), {
    common: [], before: 0, after: 0, entered: [], left: [], changed: [],
    excluded: ['both', 'first', 'none', 'one', 'two'],
  });
});

test('첫 모델이나 빠진 모델 집합의 변화만 감지하고 다른 표기와 제외 순서는 무시한다', () => {
  const ok = ['swap', 'drop', 'replace', 'order'];
  const a = week(ok, ...ok.map(ai => hit(ai, '1', '2', '3')));
  const b = week(ok, hit('swap', '2', '1', '3'), hit('drop', '1', '2'),
    hit('replace', '1', '3', '4'), hit('order', '1', '3', '2'));
  b.hits[3].models[0].names = ['별칭'];
  assert.deepEqual(compareWeeks(a, b).changed, ['drop', 'replace', 'swap']);
});

test('CSV에 정상 응답 한 건당 한 행을 남기고 보존·제외·미확인 제품을 구분한다', () => {
  const row = hit('g', 'CGM-ST-002', 'CGM-ST-003');
  row.models[0].names = ['케어센스 에어'];
  row.models[0].spellings = ['케어센스 에어'];
  row.models[1].spellings = ['바로잰 핏'];
  row.models[1].names = ['바로잰 Fit', '바로잰 핏'];
  row.unknown.push('확인 전');
  const weeks = [week(['g', 'other'], row), {...week(['g']), week: '2026-12-13'}];
  weeks[0].version = '7.0';
  const csv = auditCSV({...item, weeks}, {g:'Gemini'});
  assert.ok(csv.startsWith('\uFEFF'));
  const [header, first, second, third, end] = csv.split('\r\n');
  assert.match(header, /첫 모델만 남길 경우 제외할 모델/);
  assert.match(first, /"케어센스 에어","바로잰 핏","7.0"/);
  assert.match(third, /"미확인","https:/);
  assert.match(first, /"Gemini","g".*"제허 23-690호","예","CGM-ST-002","케어센스 에어","CGM-ST-003","바로잰 Fit \/ 바로잰 핏","1","확인 전"/);
  assert.match(second, /"other","other".*"미확인","","","","","0"/);
  assert.match(third, /"2026-12-13","Gemini","g"/);
  assert.equal(end, '');
  for (const line of [first, second, third]) {
    assert.ok(line.endsWith('"https://www.genrank.com/ko-kr/q/' + item.slug + '","출처: GenRank.com"'));
  }
});

test('CSV가 외부 텍스트를 수식으로 해석하지 않게 보호하고 따옴표와 줄바꿈을 이스케이프한다', () => {
  const csv = auditCSV({...item, question: '=1+1', weeks: [
    week(['a'], hit('a', ' ＋1', '@참조', '-2')),
  ]}, {a: '테스트, "AI"\n이름'});
  assert.ok(csv.includes('"테스트, ""AI""\r\n이름"'));
  for (const text of ['=1+1', ' ＋1', '@참조 | -2']) assert.ok(csv.includes('"\'' + text + '"'));
});
