import test from 'node:test';
import assert from 'node:assert/strict';
import {sort} from '../static/pick.mjs';

test('two names of one licence are sorted into same, different and unknown', () => {
  assert.deepEqual(sort({model: 'A1', seller: '가'}, {model: 'A2', seller: '가'}),
    {same: ['파는 곳 가'], diff: ['모델명 A1 / A2'], blank: []});
});

test('a missing value is unknown, never a match', () => {
  assert.deepEqual(sort({model: '', seller: '가'}, {model: '', seller: '나'}),
    {same: [], diff: ['파는 곳 가 / 나'], blank: ['모델명']});
});
