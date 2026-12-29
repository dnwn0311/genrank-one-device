import {test} from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {claims} from '../static/verdict.mjs';
import {together, weekLine} from '../static/answered-together.mjs';

const {devices} = JSON.parse(readFileSync(new URL('../data/licences.json', import.meta.url)));
const weeks = ['2026-12-27', '2027-01-03'];
const data = {
  products: [['23-690', '케어센스 에어'], ['23-690', '바로잰 Fit'], ['23-325', 'Dexcom G7']],
  weeks,
  questions: [
    {slug: 'q1', text: '질문 하나', total: 5, samples: [
      {week: weeks[0], ai: 'Claude', ids: [0, 1]},
      {week: weeks[1], ai: 'Gemini', ids: [0, 2]},
      {week: weeks[1], ai: 'ChatGPT', ids: [0, 1]},
      {week: weeks[1], ai: 'Claude', ids: [0, 1]},
    ]},
    {slug: 'q2', text: '질문 둘', total: 3, samples: [
      {week: weeks[0], ai: 'Gemini', ids: [1, 0]},
    ]},
  ],
};
const check = (a, b, index = data) => together(claims(a, b, devices), index);

test('the same pair in either order yields one hit per answer and the latest week first', () => {
  const result = check('케어센스 에어 15일 1개', '한독 바로잰 핏');
  assert.deepEqual(result, check('바로잰 Fit', '케어센스 에어'));
  assert.match(result.message, /4건/);
  assert.deepEqual(result.questions.map(q => [q.slug, q.hits, q.total]), [['q1', 3, 5], ['q2', 1, 3]]);
  assert.deepEqual(result.questions[0].rows.map(weekLine),
    ['2027년 1월 3일 주 · ChatGPT, Claude', '2026년 12월 27일 주 · Claude']);
});

test('different licences can occur together but a shared licence cannot stand in for an absent name', () => {
  assert.equal(check('Dexcom G7', '케어센스 에어').questions[0].hits, 1);
  const absent = check('Dexcom G7', '바로잰 Fit');
  assert.deepEqual(absent.questions, []);
  assert.match(absent.message, /기록을 찾지 못했습니다/);
});

test('a bare number, contradictory title, aliases, insufficient coverage and unavailable data stay distinct', () => {
  for (const [a, b, message, index] of [
    ['제허 23-690호', '바로잰 Fit', /제품명을 모두 확인/],
    ['케어센스 에어 수허 23-397호', '바로잰 Fit', /제품명을 모두 확인/],
    ['바로잰 핏', '바로잰 Fit', /이름 하나/],
    ['오므론 HEM-7121', '오므론 HEM-7121J', /자료가 부족/],
    ['케어센스 에어', '바로잰 Fit', /받지 못했습니다/, null],
  ]) {
    const result = check(a, b, index);
    assert.deepEqual(result.questions, []);
    assert.match(result.message, message);
  }
});
