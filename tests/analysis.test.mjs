import { grade, reviews, reviewedOn, reviewFor, savedReview } from '../static/verification.mjs';
import assert from 'node:assert/strict';
import test from 'node:test';
import demo from '../data/demo.json' with { type: 'json' };
import { makeCSV, modelName, summarize } from '../static/analysis.mjs';

const { weeks, cases: { baro, hfs } } = demo;
const baroIDs = baro.entities.map(entity => entity.id);
const hfsIDs = hfs.entities.map(entity => entity.id);
const source = 'https://www.handok.co.kr/product/detail?idx=244';
const timestamp = '2026-12-21T10:30:00Z';

test('바로잰 두 이름의 4주 통합과 주별 집계가 맞는다', () => {
  const { total, byWeek, rows } = summarize(baro, weeks, baroIDs);
  assert.deepEqual(total, {
    valid: 26, base: 9, merged: 14, extra: 5, duplicates: 0,
    counts: { [baroIDs[0]]: 9, [baroIDs[1]]: 5 },
  });
  assert.deepEqual(byWeek.map(w => w.week), weeks);
  assert.deepEqual(byWeek.map(w => [w.valid, w.base, w.merged]), [
    [8, 2, 4], [6, 0, 3], [6, 3, 3], [6, 4, 4],
  ]);
  assert.equal(rows.filter(row => row.merged && !row.base).length, total.extra);
});

test('공통 AI는 선택한 주마다 유효한 응답이 있는 모델만 센다', () => {
  const { total, rows } = summarize(baro, weeks, baroIDs, true);
  assert.deepEqual(total, {
    valid: 24, base: 9, merged: 13, extra: 4, duplicates: 0,
    counts: { [baroIDs[0]]: 9, [baroIDs[1]]: 4 },
  });
  assert.equal(new Set(rows.map(row => row.model)).size, 6);
  assert.equal(summarize(baro, [weeks[0]], baroIDs, true).total.valid, 8);
});

test('HFS-1000은 세 이름의 언급 4건에서 같은 응답 1건을 빼면 3건이다', () => {
  const { total, rows } = summarize(hfs, weeks, hfsIDs);
  assert.deepEqual(total, {
    valid: 26, base: 2, merged: 3, extra: 1, duplicates: 1,
    counts: { [hfsIDs[0]]: 2, [hfsIDs[1]]: 1, [hfsIDs[2]]: 1 },
  });
  const overlap = rows.filter(row => row.duplicates);
  assert.equal(overlap.length, 1);
  assert.equal(overlap[0].week, '2026-12-20');
  assert.equal(modelName(overlap[0].model), '구글 AI 개요');
  const pair = summarize(hfs, weeks, hfsIDs.slice(0, 2)).total;
  assert.equal(pair.merged, 2);
  assert.equal(pair.extra, 0);
  assert.equal(pair.duplicates, 1);
});

test('기준을 바꾸거나 한 이름만 선택할 수 있다', () => {
  const [a, b] = baroIDs;
  assert.equal(summarize(baro, weeks, [b, a]).total.base, 5);
  assert.equal(summarize(baro, weeks, [b, a]).total.extra, 9);
  assert.equal(summarize(baro, weeks, [a]).total.merged, 9);
  assert.equal(summarize(baro, weeks, [b]).total.duplicates, 0);
});

test('반복된 주, 응답, ID를 한 번만 세며 실패와 빈 응답을 유효 건수에서 뺀다', () => {
  const [a, b, c] = hfsIDs;
  const [first, second] = weeks;
  const item = { ...hfs, responses: [
    { week: first, model: 'A', status: 'ok', ids: [a, a, b] },
    { week: first, model: 'A', status: 'ok', ids: [b, c] },
    { week: first, model: 'B', status: 'ok', ids: [] },
    { week: second, model: 'A', status: 'failed', ids: [a] },
    { week: second, model: 'B', status: 'ok', ids: [b] },
    { week: second, model: 'C', status: 'empty', ids: [] },
  ] };
  const copy = structuredClone(item);
  const result = summarize(item, [first, first, second], [a, b, b, c]);
  assert.equal(result.byWeek.length, 2);
  assert.deepEqual(result.total, {
    valid: 3, base: 1, merged: 2, extra: 1, duplicates: 2,
    counts: { [a]: 1, [b]: 2, [c]: 1 },
  });
  assert.deepEqual(result.rows[0].ids, [a, b, c]);
  assert.deepEqual(summarize(item, [first, second], hfsIDs, true).rows.map(r => r.model), ['B', 'B']);
  assert.deepEqual(item, copy);
  assert.equal(modelName('미등록 모델'), '미등록 모델');
});

test('데이터가 없는 주와 잘못된 입력을 구별한다', () => {
  const missing = summarize(baro, ['2026-11-01'], baroIDs);
  assert.equal(missing.total.valid, 0);
  assert.equal(missing.byWeek[0].merged, 0);
  assert.throws(() => summarize(baro, [], baroIDs), /측정 주/);
  assert.throws(() => summarize(baro, weeks, []), /기준 제품/);
  assert.throws(() => summarize(baro, weeks, hfsIDs), /제품 ID/);
  assert.throws(() => makeCSV(baro, weeks, baroIDs, false, 'other'), /판단 보류/);
  assert.throws(() => makeCSV(baro, ['2026-11-01'], baroIDs, false, 'same'), /유효 응답/);
});

// These fixtures contain one CSV record per line. The multiline case is checked separately.
function readRecords(csv) {
  assert.ok(csv.startsWith('\uFEFF'));
  assert.ok(csv.endsWith('\r\n'));
  const [header, ...rows] = csv.slice(1, -2).split('\r\n').map(line =>
    Array.from(line.matchAll(/"((?:""|[^"])*)"(?:,|$)/g), match => match[1].replaceAll('""', '"')));
  return rows.map(row => {
    assert.equal(row.length, header.length);
    return Object.fromEntries(header.map((key, i) => [key, row[i]]));
  });
}

for (const decision of ['same', 'different', 'hold']) {
  test('CSV에서 판단 후 수치와 통합 가정을 구분한다 — ' + decision, () => {
    const csv = makeCSV(baro, weeks, baroIDs, true, decision, '이름, "확인"', source, timestamp);
    const records = readRecords(csv);
    assert.equal(records.length, 24);
    const sum = key => records.reduce((acc, row) => acc + Number(row[key]), 0);
    const final = decision === 'same' ? 13 : 9;
    assert.equal(sum('판단 전 포함'), 9);
    assert.equal(sum('통합 가정 시 포함'), 13);
    assert.equal(sum('판단 후 포함'), final);
    assert.ok(records.every(row => Number(row['전체 판단 후 건수']) === final));
    const row = records[0];
    assert.equal(row['판단 시각'], timestamp);
    assert.equal(row['판단 코드'], decision);
    assert.equal(row['메모'], '이름, "확인"');
    assert.equal(row['제품 근거 URL'], source);
    assert.equal(row['질문 URL'], 'https://www.genrank.com/ko-kr/q/' + baro.slug);
    assert.equal(row['선택한 ID'], baroIDs.join(' | '));
    assert.equal(row['선택한 이름'], '바로잰 Fit | 바로잰 핏');
  });
}

test('CSV의 중복 차감은 실제 겹친 응답 한 행에서만 발생한다', () => {
  const records = readRecords(makeCSV(hfs, weeks, hfsIDs, false, 'hold', '', '', timestamp));
  const overlaps = records.filter(r => Number(r['통합 가정 시 중복 차감']));
  assert.equal(records.length, 26);
  assert.equal(overlaps.length, 1);
  assert.equal(overlaps[0]['일치한 ID'], hfsIDs.slice(0, 2).join(' | '));
  assert.equal(overlaps[0]['전체 판단 후 건수'], '2');
  assert.equal(overlaps[0]['전체 통합 가정 건수'], '3');
});

test('CSV 메모의 수식 시작 문자, 따옴표, 줄바꿈을 안전하게 저장한다', () => {
  for (const memo of ['=1+1', '  +5', '-2', '@SUM(A1)', '\t=1', '＝1']) {
    const csv = makeCSV(baro, weeks, baroIDs, false, 'hold', memo, source, timestamp);
    assert.equal(readRecords(csv)[0]['메모'], "'" + memo);
  }
  const csv = makeCSV(baro, weeks, baroIDs, false, 'same', '첫 줄\n"다음", 줄', source, timestamp);
  assert.ok(csv.includes('"첫 줄\r\n""다음"", 줄"'));
});

test('검색 후보의 판정 CSV는 두 등록명 링크와 추천 근거를 별도로 기록한다', () => {
  const url = 'https://www.genrank.com/ko-kr/e/';
  const proof = {kind:'가정용 건강 측정기기', level:'review', reason:'표기 대조'};
  const rows = readRecords(makeCSV(baro, weeks, baroIDs, false, 'different', '',
    url + encodeURIComponent(baro.entities[0].slug), timestamp, proof));
  assert.equal(rows.length, 26);
  for (const row of rows) {
    assert.equal(row['기준 등록명 URL'], url + encodeURIComponent(baro.entities[0].slug));
    assert.equal(row['비교 등록명 URL'], url + encodeURIComponent(baro.entities[1].slug));
    assert.equal(row['후보 선정 방식'], '표기 유사');
    assert.equal(row['후보 선정 근거'], proof.reason);
    assert.equal(row['기기 분류'], proof.kind);
    assert.equal(row['전체 판단 후 건수'], '9');
    assert.equal(row['전체 통합 가정 건수'], '14');
  }
});

test('대조 자료는 검토한 10쌍에만 연결되고 각 출처의 종류를 구분한다', () => {
  assert.equal(reviews.length, 10);
  assert.equal(new Set(reviews.flatMap(row=>row.entities.map(e=>e.id))).size, 20);
  assert.deepEqual(Object.keys(grade).map(status=>reviews.filter(r=>r.status===status).length), [7,2,1]);
  for (const row of reviews) {
    assert.equal(row.entities.length, 2);
    assert.ok(row.context && row.caution && row.summary && row.sources.length>=2);
    assert.equal(new Set(row.sources.map(s=>s.url)).size,row.sources.length);
    for (const s of row.sources) {
      assert.ok(s.type && s.title);
      assert.equal(new URL(s.url).protocol,'https:');
    }
    assert.ok(row.sources.some(s=>s.type==='제조사·브랜드'||s.type==='공공기관'));
    assert.equal(reviewFor(row.slug,[...row.entities].reverse()),row);
    assert.equal(savedReview(row,{reviewedOn}),row);
    assert.equal(savedReview(row,{}),undefined);
    assert.equal(savedReview(row,{reviewedOn:'2025-01-01'}),undefined);
  }
});

test('한쪽 ID·등록명·질문이 다르면 과거 검토를 붙이지 않는다', () => {
  const {slug,entities:[a,b]}=reviews[0];
  for(const entities of [[a],[a,a],[a,b,b],[a,{...b,id:a.id}],[a,{...b,name:'BNT400A'}],
                         [a,reviews[1].entities[1]],[b,undefined],baro.entities,hfs.entities]) {
    assert.equal(reviewFor(slug,entities),undefined);
  }
  assert.equal(reviewFor(slug+'-new',[a,b]),undefined);
});

test('검토 결과와 사용자가 내린 판정은 CSV에서 독립적이다', () => {
  for (const row of reviews) {
    const entities = row.entities.map((e,i)=>({...e,slug:'entity-'+i}));
    const ids=entities.map(e=>e.id);
    const responses=ids.map((id,i)=>({week:weeks[0],status:'ok',version:1,model:'m'+i,ids:[id]}));
    const item={entities,slug:row.slug,question:'test',responses};
    const make=(decision,version)=>readRecords(makeCSV(item,[weeks[0]],ids,false,decision,'','',timestamp,
      {kind:'테스트',level:'manual',reason:'직접 선택',reviewedOn:version}))[0];
    for (const decision of ['same','hold','different']) {
      const out=make(decision,reviewedOn);
      assert.equal(out['판단 코드'],decision);
      assert.equal(out['전체 판단 후 건수'],decision==='same'?'2':'1');
      assert.equal(out['자료 검토일'],reviewedOn);
      assert.equal(out['자료 대조 결과'],grade[row.status]);
      assert.equal(out['검토 근거'],row.summary);
      assert.equal(out['판정 시 주의점'],row.caution);
      assert.deepEqual(out['근거 자료 URL'].split(' | '),row.sources.map(s=>s.url));
    }
    assert.equal(make('same',undefined)['자료 검토일'],undefined);
  }
});
test('알콘 시연에서 통합 가정은 2건이고 판정 보류 시 기준 1건과 제조사 자료를 유지한다', () => {
  const { alcon } = demo.cases;
  const ids = alcon.entities.map(e=>e.id);
  const review = reviewFor(alcon.slug, alcon.entities);
  assert.equal(review.status, 'hold');
  assert.equal(ids.length, 2);
  const {total, byWeek} = summarize(alcon, weeks, ids, false);
  assert.deepEqual([total.valid,total.base,total.merged,total.duplicates], [26,1,2,0]);
  assert.deepEqual(byWeek.map(w=>[w.base,w.merged]), [[0,0],[1,1],[0,0],[0,1]]);
  const url = review.sources[0].url;
  const rows = readRecords(makeCSV(alcon,weeks,ids,false,'hold','교정 유형 미확인',url,timestamp,null,reviewedOn));
  assert.equal(rows.length,26);
  assert.equal(rows.filter(row=>row['판단 후 포함']==='1').length,1);
  for(const row of rows){
    assert.equal(row['판단 코드'],'hold');
    assert.equal(row['전체 판단 후 건수'],'1');
    assert.equal(row['전체 통합 가정 건수'],'2');
    assert.equal(row['제품 근거 URL'],url);
    assert.equal(row['자료 대조 결과'],grade.hold);
    assert.equal(row['후보 선정 방식'],undefined);
    assert.deepEqual(row['근거 자료 URL'].split(' | '),review.sources.map(s=>s.url));
  }
});
