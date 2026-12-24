import assert from 'node:assert/strict';
import test from 'node:test';
import { mappingCSV } from '../static/mapping.mjs';

const saved = {
  uid: 'aaaaaaaa-1234-4444-aaaa-123456789012', time: '2026-12-21T10:30:00.000Z',
  decision: 'same', ids: ['a', 'b'], weeks: ['2026-11-29', '2026-12-20'],
  common: false, note: '개인 메모는 내보내지 않음',
  data: {
    slug: 'some-question', question: '어떤 기기를 쓸까?',
    entities: [
      {id: 'a', name: '기기 A', slug: '기기-a'},
      {id: 'b', name: '기기 B', slug: '기기-b'},
      {id: 'c', name: '기기 C', slug: '기기-c'},
    ],
  },
};

function read(csv) {
  const lines = csv.slice(1, -2).split('\r\n');
  const [keys, ...rows] = lines.map(line => line.slice(1, -1).split('","'));
  return rows.map(values => {
    assert.equal(values.length, keys.length);
    return Object.fromEntries(keys.map((key, i) => [key, values[i]]));
  });
}

test('선택한 비교 ID마다 한 행을 만들고 측정 범위와 원본 링크를 보존한다', () => {
  const input = [{...saved, ids: ['a', 'c', 'b', 'c', 'a'], common: true}];
  const original = structuredClone(input);
  const csv = mappingCSV(input);
  assert.deepEqual(input, original);
  assert.equal(mappingCSV(input), csv);
  assert.deepEqual([...Buffer.from(csv).slice(0, 3)], [239, 187, 191]);
  assert.ok(csv.endsWith('\r\n'));
  assert.ok(!csv.includes('메모'));
  const rows = read(csv);
  assert.deepEqual(rows.map(r => r['비교 ID']), ['c', 'b']);
  for (const row of rows) {
    assert.equal(row['기록 UID'], saved.uid);
    assert.equal(row['판정 시각'], saved.time);
    assert.equal(row['기준 ID'], 'a');
    assert.equal(row['기준 등록명'], '기기 A');
    assert.equal(row['기준 집계용 ID'], 'a');
    assert.equal(row['비교 집계용 ID'], 'a');
    assert.equal(row['질문'], saved.data.question);
    assert.equal(row['선택한 측정 주'], '2026-11-29 | 2026-12-20');
    assert.equal(row['AI 서비스 범위'], '모든 선택 주에 응답한 서비스');
    assert.equal(row['출처 표기'], '출처: GenRank.com');
    assert.equal(row['질문 URL'], 'https://www.genrank.com/ko-kr/q/some-question');
    assert.equal(decodeURIComponent(row['기준 등록명 URL']), 'https://www.genrank.com/ko-kr/e/기기-a');
  }
  assert.equal(rows[0]['비교 등록명'], '기기 C');
  assert.equal(decodeURIComponent(rows[0]['비교 등록명 URL']), 'https://www.genrank.com/ko-kr/e/기기-c');
});

test('같은 쌍의 상충 판정도 기록별로 남기고 다른 기록의 통합을 이어받지 않는다', () => {
  const records = [
    saved, {...saved, decision: 'different'}, {...saved, decision: 'hold'},
    {...saved, ids: ['b', 'c'], data: {...saved.data, entities: saved.data.entities.slice(1)}},
    {...saved, weeks: ['2026-11-29']},
  ].map((r, i) => ({...r, uid: saved.uid.slice(0, -1) + i}));
  const rows = read(mappingCSV(records));
  assert.deepEqual(rows.map(r => r['기록 UID']), records.map(r => r.uid));
  assert.deepEqual(rows.map(r => [r['판정'], r['기준 집계용 ID'], r['비교 집계용 ID']]), [
    ['동일 기기', 'a', 'a'], ['다른 기기', 'a', 'b'], ['판정 보류', 'a', 'b'],
    ['동일 기기', 'b', 'b'], ['동일 기기', 'a', 'a'],
  ]);
  assert.equal(rows[4]['선택한 측정 주'], '2026-11-29');
  assert.equal(rows[0]['AI 서비스 범위'], '모든 유효 응답');
});

test('기준만 남은 기록은 건너뛰며 비교할 쌍이 전혀 없으면 안내한다', () => {
  const one = {...saved, ids: ['a'], decision: 'hold'};
  assert.equal(mappingCSV([one, saved]), mappingCSV([saved]));
  for (const records of [[], [one], [{...one, ids: ['a', 'a']}]]) {
    assert.throws(() => mappingCSV(records), /등록명 두 개 이상/);
  }
});

test('수식, 따옴표와 줄바꿈을 안전하게 처리하고 미선택 이름을 제외한다', () => {
  const record = structuredClone(saved);
  record.data.question = '=1+2';
  record.data.entities[0].name = '  @이름';
  record.data.entities[1].name = 'A, "B"\nC';
  const csv = mappingCSV([record]);
  assert.ok(csv.includes('"' + "'=1+2" + '"'));
  assert.ok(csv.includes('"' + "'  @이름" + '"'));
  assert.ok(csv.includes('"A, ""B""\r\nC"'));
  assert.ok(!csv.includes('기기 C'));
});
