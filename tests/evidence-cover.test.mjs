import test from 'node:test';
import assert from 'node:assert/strict';
import {evidenceCover} from '../static/evidence-cover.mjs';

test('답변과 등록 ID가 없으면 검토 건수도 0건이다', () => {
  assert.deepEqual(evidenceCover([]), {indices:[], exact:true, unique:[]});
  assert.deepEqual(evidenceCover([[], []]), {indices:[], exact:true, unique:[[], []]});
});

test('2026년 12월 혈압계 검산은 13일과 20일의 답변만으로 과거 ID 4개를 모두 확인한다', () => {
  // Witness order: 12/13, 12/20, 12/06. S4 has no earlier ID and is outside this union.
  const cf155f = 'fde408b8-490f-4af2-ab8b-7f7b41cfca2c';
  const omron = 'a56344f1-8a58-4dbc-ae17-02dce2c3b4ed';
  const ld562 = '335050de-acae-469e-9709-6cee73b5e0fe';
  const md2540 = 'cdd53872-3516-4461-b688-323a5c3d1d8e';
  const rows = [[cf155f, omron, ld562], [omron, ld562, md2540], [omron]];
  assert.deepEqual(evidenceCover(rows), {indices:[0,1], exact:true, unique:[[cf155f],[md2540],[]]});
});

test('한 답변 안의 중복은 한 번만 세고 원본 순서와 입력을 보존한다', () => {
  const rows = Object.freeze([
    Object.freeze(['z','__proto__','z','__proto__','A']), Object.freeze(['A']), Object.freeze([])
  ]);
  assert.deepEqual(evidenceCover(rows), {indices:[0], exact:true, unique:[['z','__proto__'],[],[]]});
});

test('가장 큰 답변부터 고르는 것보다 작은 조합을 찾고 동수이면 앞선 조합을 사용한다', () => {
  const rows = [['A','B','C','D'],['A','B','E'],['C','D','F'],['E'],['F'],['A','B','E']];
  assert.deepEqual(evidenceCover(rows), {indices:[1,2], exact:true, unique:rows.map(() => [])});
  assert.deepEqual(evidenceCover([['A','C'],['A','B'],['C','D'],['B','D']]).indices, [0,3]);
});

test('4개 답변과 3개 ID의 모든 분포를 완전 탐색 결과와 대조한다', () => {
  const ids = ['A','B','C'];
  const subsets = Array.from({length:16}, (_, mask) => [0,1,2,3].filter(i => mask & (1 << i)));
  subsets.sort((a,b) => a.length - b.length || (a.join() < b.join() ? -1 : a.join() > b.join() ? 1 : 0));
  for (let mask = 0; mask < 4096; ++mask) {
    const rows = [0,1,2,3].map(i => ids.filter((_,j) => mask & (1 << (i*3+j))));
    const union = new Set(rows.flat());
    const indices = subsets.find(s => new Set(s.flatMap(i => rows[i])).size === union.size);
    const unique = rows.map(row => row.filter(id => rows.filter(r => r.includes(id)).length === 1));
    assert.deepEqual(evidenceCover(rows), {indices, exact:true, unique}, 'mask=' + mask);
  }
});

test('답변 수, ID 수, 탐색 상태 한도를 넘으면 전체를 덮되 최소라고 표시하지 않는다', () => {
  const ids = Array.from({length:40}, (_, i) => String(i));
  const pairs = ids.slice(0,15).map(id => [id]);
  for (const input of [
    Array.from({length:200}, (_, i) => [String(i % 4)]),
    [ids.slice(0,30), ids.slice(10), ids.filter((_,i) => i%2), ids.filter((_,i) => !(i%2))],
    [...pairs, ...pairs]
  ]) {
    const rows = [...input, ['only','only']];
    const answer = evidenceCover(rows);
    assert.equal(answer.exact, false);
    assert.deepEqual(answer.unique.at(-1), ['only']);
    assert.deepEqual(answer.indices, [...new Set(answer.indices)].sort((a,b) => a-b));
    assert.deepEqual(new Set(answer.indices.flatMap(i => rows[i])), new Set(rows.flat()));
    assert.deepEqual(evidenceCover(rows), answer);
  }
});
