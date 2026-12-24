import {test} from 'node:test';
import assert from 'node:assert/strict';
import {existsSync, readFileSync} from 'node:fs';
import {find, placeOf} from '../static/registry.mjs';

const record = (licence, more = {}) => ({licence, status: '정상', endedOn: null, kind: '자동 전자 혈압계', company: '시험의료기(주)',
  maker: null, names: ['시험 혈압계'], models: ['TB-100'], modelCount: 1, ...more});
const files = {
  index: {checkedOn: '2026-12-24', kinds: ['자동 전자 혈압계'], files: ['si22', 'vsh18', 'si23'], count: 2},
  si22: {checkedOn: '2026-12-24', items: {9999: record('수인 22-9999호'), 9998: record('수인 22-1호')}},
  vsh18: {checkedOn: '2026-12-24', items: {52: record('체외 수허 18-52호')}},
};
const reader = (asked = []) => async name => {
  asked.push(name);
  if (!files[name]) throw new Error('404');
  return structuredClone(files[name]);
};

test('every licence type has its own file name', () => {
  assert.deepEqual(['제허 23-690호', '수허 23-397호', '제인 10-213호', '수인 22-4114호', '제신 12-3호', '수신 12-3호', '체외 수허 18-52호', 'D제인 25-4017호'].map(n => placeOf(n).file),
    ['jh23', 'sh23', 'ji10', 'si22', 'js12', 'ss12', 'vsh18', 'dji25']);
  assert.equal(placeOf('수인 22-4114호').key, '4114');
});

test('one number reads the index and one file', async () => {
  const asked = [], found = await find('수인 22-9999호', reader(asked));
  assert.deepEqual(asked, ['index', 'si22']);
  assert.equal(found.state, 'found');
  assert.equal(found.record.licence, '수인 22-9999호');
  assert.equal(found.checkedOn, '2026-12-24');
});

test('a number we do not keep is not called false, and a broken file is not called missing', async () => {
  const asked = [];
  assert.equal((await find('제허 99-1호', reader(asked))).state, 'outside');
  assert.deepEqual(asked, ['index']);
  assert.equal((await find('수인 22-5호', reader())).state, 'outside');
  assert.equal((await find('서울수신 14-2475호', reader())).state, 'absent');
  assert.equal((await find('수허 18-52호', reader())).state, 'outside'); // not the 체외 number
  assert.equal((await find('수인 23-1호', reader())).state, 'failed'); // listed, but the file is gone
  assert.equal((await find('수인 22-9998호', reader())).state, 'failed'); // the record is another product's
  assert.equal((await find('수인 22-9999호', async () => ({}))).state, 'failed');
  assert.equal((await find('수인 22-9999호', async () => { throw new TypeError('offline'); })).state, 'failed');
});

const folder = new URL('../static/registry/', import.meta.url);
test('the published files hold what the page expects', {skip: !existsSync(new URL('index.json', folder))}, async () => {
  const get = async name => JSON.parse(readFileSync(new URL(`${name}.json`, folder)));
  for (const file of (await get('index')).files) {
    for (const [key, {licence}] of Object.entries((await get(file)).items)) assert.deepEqual(placeOf(licence), {file, key}, licence);
  }
});
