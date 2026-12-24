import {test} from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {claims, lookUp, lookUpNumbers, MISSING} from '../static/verdict.mjs';

const {devices} = JSON.parse(readFileSync(new URL('../data/licences.json', import.meta.url)));
const licence = claim => claim.sides.map(s => s.row[1]);

test('two brands of one licence merge only the rows that agree', () => {
  const c = claims('케어센스 에어 15일 1개', '한독 바로잰 핏', devices);
  assert.deepEqual(c.merged, [false, true, true, false]);
  assert.equal(c.sides[1].slug, '23-690');
  assert.equal(c.limit, null);
});

test('a doubtful title shows no registered facts and never an equal licence', () => {
  for (const [a, b] of [
    ['오므론 HEM-7121J 수인 14-897호', '오므론 HEM-7121'],
    ['케어센스 에어 수허 23-397호', '프리스타일 리브레 2'],
    ['제허 23-690호 케이스', '바로잰 Fit'],
    ['HEM-7121J 메인보드', '오므론 HEM-7121J'],
  ]) for (const [x, y] of [[a, b], [b, a]]) {
    const c = claims(x, y, devices);
    assert.equal(c.verdict, 'unknown', x);
    assert.deepEqual(c.same, [], x);
    assert.ok(!c.merged.includes(true), x);
    assert.ok(licence(c).includes(MISSING), x);
    assert.ok(c.blank.includes('허가번호'), x);
    assert.ok(c.sides.some(side => !side.slug));
    assert.equal(lookUp(a, devices).slug, undefined, a);
  }
});

test('the same unlisted model is never described as the same licence', () => {
  const c = claims('오므론 HEM-6232T 손목 혈압계', 'OMRON HEM6232T', devices);
  assert.equal(c.verdict, 'same_model');
  assert.match(c.limit, /허가번호는 확인하지 못했/);
  assert.deepEqual(c.same, ['모델명 HEM-6232T']);
  assert.ok(!c.diff.length);
});

test('one letter apart is two licences', () => {
  const c = claims('오므론 HEM-7121', '오므론 HEM-7121J', devices);
  assert.equal(c.verdict, 'different_licence');
  assert.equal(c.merged[1], false);
});

test('a withdrawn licence is said so', () => {
  assert.match(claims('오므론 HEM-7121', '오므론 HEM-7121J', devices).reason, /HEM-7121의 허가는 2023년 6월 20일에 취하/);
  assert.match(lookUp('오므론 HEM-7121', devices).text, /취하/);
});

test('two sizes or colours never look like one identical product', () => {
  const size = claims('세라젬 마스터 V9 (S)', '세라젬 마스터 V9 (L)', devices);
  assert.equal(size.verdict, 'same_licence');
  assert.ok(size.blank.includes('모델명'));
  const colour = claims('오렌즈 비비링 원데이 초코', '오렌즈 비비링 원데이 그레이', devices);
  assert.deepEqual(colour.sides.map(s => s.name), ['오렌즈 비비링 원데이 초코', '오렌즈 비비링 원데이 그레이']);
  assert.ok(colour.blank.includes('제목에 적힌 사용 기간, 색상, 크기'));
  // The registered product has no model name here, and the difference must still be visible.
  const olive = claims('올리브에어 베이직', '올리브 에어 (BK)', devices);
  assert.deepEqual(olive.sides.map(s => s.name), ['올리브에어 베이직', '올리브 에어 (BK)']);
  assert.equal(claims('렌즈타운 247봄 원데이', '렌즈타운 247봄 먼슬리', devices).verdict, 'same_licence');
});

test('a word that was not understood never gives a licence verdict', () => {
  for (const [a, b] of [
    ['쿠퍼비전 마이데이 렌즈 난시용 30p', '쿠퍼비전 마이데이 난시용 30p'], ['스펙트라 S1 유축기 Pro', '스펙트라 S1 Pro'],
    ['바슈롬 ULTRA 1일용 렌즈 30개', '바슈롬 울트라 한달용'], ['유니맘 미뉴엣 유축기 LCD', '유니맘 프리미엄 돌체'],
    ['다비치 문링 브라운 1개월', '다비치 문링 브라운'], ['덱스콤 G7 15일', '덱스콤 G7 10일'], ['Spectra Wearable 전동 유축기', '스펙트라 웨어러블 1세대'],
  ]) assert.equal(claims(a, b, devices).verdict, 'unknown', a);
  assert.equal(claims('스펙트라 S1+', '스펙트라 S1', devices).verdict, 'same_licence');
  assert.equal(lookUp('세라젬 CGM MB-2301', devices).slug, '23-4291');
});

test('a number alone finds every name on it', () => {
  assert.match(lookUp('제허23-690 호', devices).text, /케어센스 에어, 바로잰 Fit/);
  assert.equal(lookUp('제허 99-999호', devices).slug, undefined);
});

// Register records. The numbers are invented.
const found = (number, more = {}) => ({state: 'found', number, checkedOn: '2026-12-24', record: {licence: number, status: '정상', endedOn: null,
  kind: '자동 전자 혈압계', company: '(주)시험의료기', maker: null, names: ['시험 혈압계'], models: ['TB-100'], modelCount: 1, ...more}});
const many = {models: ['TB-100', 'TB-200'], modelCount: 2};

test('two typed numbers from the register follow the same rules', () => {
  const [a, b] = ['제인 22-9001호', '제인 22-9002호'];
  const other = claims(a, b, devices, {found: [found(a), found(b)]});
  assert.equal(other.verdict, 'different_licence');
  assert.deepEqual(other.merged, [true, false, true, false]);
  assert.deepEqual(other.sides.map(s => s.name), ['시험 혈압계', '시험 혈압계']);
  assert.ok(other.sides.every(s => s.record && !s.slug));

  const same = claims(a, a, devices, {found: [found(a, many), found(a, many)]});
  assert.equal(same.verdict, 'same_licence');
  assert.deepEqual(same.sides.map(s => s.row[0]), [MISSING, MISSING]); // two models in the list prove neither
  assert.ok(same.blank.includes('모델명'));
  assert.match(same.reason, /모델명까지 같은지는 확인하지 못했/);
  assert.equal(same.notes.length, 1);
  assert.match(claims(a, a, devices, {found: [found(a), found(a)]}).reason, /이 번호의 모델은 ‘TB-100’ 하나/);
});

test('a register record never finds a product by its name or model', () => {
  const a = '제인 22-9001호', c = claims(a, '시험 혈압계 TB-100', devices, {found: [found(a), null]});
  assert.equal(c.verdict, 'unknown');
  assert.equal(c.sides[1].row[1], MISSING);
  assert.ok(c.needs[1] && !c.needs[0]);
});

test('an importer is not called the maker, and two spellings of a company are not a difference', () => {
  const a = '수인 22-9003호', c = claims(a, '오므론 HEM-7121J', devices, {found: [found(a, {company: '한국오므론헬스케어(주)'}), null]});
  assert.equal(c.sides[0].row[2], MISSING);
  assert.equal(c.sides[0].row[3], '한국오므론헬스케어(주) (수입)');
  assert.ok(!c.diff.some(text => /^(?:만든|파는)/.test(text)));
});

test('a withdrawn, a missing and an unread number are each said', () => {
  const a = '제인 22-9001호', gone = found(a, {status: '취하', endedOn: '2024-03-05'});
  assert.match(claims(a, '케어센스 에어', devices, {found: [gone, null]}).reason, /제인 22-9001호의 허가는 2024년 3월 5일에 취하됐습니다/);
  assert.match(lookUp(a, devices, {found: gone}).gone, /취하/);
  const outside = claims(a, '케어센스 에어', devices, {found: [{state: 'outside', number: a}, null]});
  assert.equal(outside.verdict, 'different_licence');
  assert.match(outside.notes[0].text, /목록에 없습니다/);
  assert.ok(claims(a, a, devices, {found: [{state: 'failed', number: a}, null]}).notes[0].failed);
});

test('only numbers outside our list are looked up', async () => {
  const asked = [];
  const search = async number => { asked.push(number); return found(number); };
  const out = await lookUpNumbers([{title: '제허 23-690호', number: ''}, {title: '모르는 혈압계', number: '제인 22-9001'}], devices, search);
  assert.deepEqual(asked, ['제인 22-9001호']);
  assert.equal(out[0], null);
});

test('a number read off the box finishes a comparison that the title could not', () => {
  const a = '제인 22-9001호';
  for (const title of ['듣보잡 혈압계 플러스', '오므론 HEM-7156 블루투스 혈압계 LCD', '듣보잡 컬러렌즈 30개입']) {
    assert.equal(claims(title, '케어센스 에어', devices).verdict, 'unknown', title);
    assert.ok(claims(title, '케어센스 에어', devices).needs[0], title);
    const c = claims(title, '케어센스 에어', devices, {numbers: ['제허 23-690호']});
    assert.equal(c.verdict, /혈압계|렌즈/.test(title) ? 'unknown' : 'same_licence', title); // another kind of device
  }
  const c = claims('듣보잡 혈압계 TB-100 플러스', '오므론 HEM-7121J', devices, {numbers: [a], found: [found(a), null]});
  assert.equal(c.verdict, 'different_licence');
  assert.equal(c.sides[0].name, '듣보잡 혈압계 TB-100 플러스');
  assert.deepEqual(c.needs, [false, false]);
  assert.equal(claims('듣보잡 측정기', '바로잰 Fit', devices, {numbers: ['제허 23-690']}).verdict, 'same_licence');
});

test('a title that contradicts the number from the box stays unknown', () => {
  const a = '제인 22-9001호';
  for (const [title, number, list] of [
    ['오므론 HEM-7121J', '제허 23-690호', []],
    ['그린닥터 혈압계', '제허 23-690호', []],
    ['케어센스 에어', '수허 23-397호', []],
    ['듣보잡 측정기 수허 23-397호', '제허 23-690호', []],
    ['케어센스 에어 방수패치 30매', '제허 23-690호', []],
    ['듣보잡 혈압계 TB-300', a, [found(a, many)]],
    ['듣보잡 체온계', a, [found(a)]],
  ]) {
    const c = claims(title, number, devices, {numbers: [number], found: [...list, ...list]});
    assert.equal(c.verdict, 'unknown', title);
    assert.ok(!c.merged.includes(true), title);
    assert.ok(c.needs[0], title);
  }
});

test('every name we suggest leads to its own licence', () => {
  for (const device of devices) for (const {name} of device.plates) assert.equal(lookUp(name, devices).slug, device.slug, name);
});

test('the region is part of a number, and a number without it is not taken for either', () => {
  const [seoul, busan, bare] = ['서울 수신 14-2475호', '부산 수신 14-2475호', '수신 14-2475호'];
  assert.equal(claims(seoul, busan, devices).verdict, 'different_licence');
  assert.equal(claims(seoul, '서울수신14-2475', devices).verdict, 'same_licence');
  for (const [a, b, numbers] of [[seoul, bare, []], [bare, seoul, []], ['듣보잡 유축기', '듣보잡 착유기', [seoul, bare]], ['스펙트라 와이드 수동유축기', '제신 13-280호', []]]) {
    const c = claims(a, b, devices, {numbers});
    assert.equal(c.verdict, 'unknown', a);
    assert.ok(c.blank.includes('허가번호') && !c.diff.length && !c.same.length, a);
  }
  assert.equal(lookUp('경인 제신13-280', devices).slug, '13-280');
});

test('two known values are not called different while the verdict is unknown', () => {
  const c = claims('덱스콤 G7 15일', '덱스콤 G7 10일', devices);
  assert.equal(c.verdict, 'unknown');
  assert.deepEqual([c.same, c.diff], [[], []]);
});

test('one field that lists several models is not one model, and names can be missing', () => {
  const a = '제인 22-9001호';
  for (const text of ['TB-100, TB-200', 'TB-100외 3건', 'TB-100 등']) assert.equal(lookUp(a, devices, {found: found(a, {models: [text]})}).side.row[0], MISSING, text);
  const one = lookUp(a, devices, {found: found(a, {names: []})});
  assert.equal(one.side.name, a);
  assert.doesNotMatch(one.notes[0].text, /제품명/);
  assert.equal(claims('듣보잡 혈압계 TB-100', a, devices, {numbers: [a], found: [found(a, {models: ['TB-100(국내용)']}), found(a, {models: ['TB-100(국내용)']})]}).verdict, 'same_licence');
  assert.match(claims(a, a, devices, {found: [{state: 'absent', number: a}, null]}).notes[0].text, /목록에 없습니다/);
});

test('a grade, a colour and a bare number are read for what they are', () => {
  assert.equal(claims('스타키 이볼브 AI 2000 귓속형 보청기', '스타키 이볼브 AI 2000 RIC R', devices).verdict, 'unknown');
  assert.equal(lookUp('스타키 AI 2000 RIC', devices).slug, undefined);
  assert.equal(lookUp('스타키 이볼브 AI 2000 RIC R', devices).slug, '22-4098');
  assert.equal(lookUp('CGM MS-2301', devices).slug, '23-4588');
  assert.equal(lookUp('렌즈타운 로맨티링 브라운', devices).slug, '23-27');
  assert.match(lookUp('23-690', devices).text, /앞의 글자가 빠졌습니다/);
});
