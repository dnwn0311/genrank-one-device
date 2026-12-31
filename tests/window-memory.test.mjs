import test from 'node:test';
import assert from 'node:assert/strict';
import {weeklyDelta, windowCSV} from '../static/window-memory.mjs';
import {replayCSV} from '../static/split-review.mjs';

const sample = {week:'2026-12-27',dates:['2026-12-06','2026-12-13','2026-12-20','2026-12-27'],
  options:[['a','b'],['a'],[]]};
const old = {week:'2026-12-20',index:0,ids:['a','d']};

test('export only the chosen lookback period, with one representative answer per ID', () => {
  const item = {name:'=이름',licence:'제인 1',code:'A',rank:1,ai:'AI',slug:'a/b'};
  const data = {...sample,evidence:{a:item,b:{...item,name:'다른 모델'}}};
  const short = windowCSV(data,0), middle = windowCSV(data,1);
  assert.equal(short.trim().split('\r\n').length,3);
  assert.match(short,/"1","2026-12-20","2","'=이름","a"/);
  assert.match(short,/genrank\.com\/ko-kr\/q\/a%2Fb/);
  assert.match(middle,/"2","2026-12-13 \| 2026-12-20","1"/);
  assert.doesNotMatch(middle,/다른 모델/);
  assert.equal(windowCSV(data,2).trim().split('\r\n').length,1);
});

test('equal size can hide one addition and one removal', () => {
  assert.deepEqual(weeklyDelta(sample,old,0),{state:'later',before:2,after:2,added:1,gone:1});
  assert.equal(weeklyDelta(sample,old,1).state,'other');
  assert.equal(weeklyDelta(sample,{...old,week:sample.week},0).state,'corrected');
  assert.equal(weeklyDelta(sample,{...old,week:sample.week,ids:['b','a']},0).state,'same');
});
test('do not compare stale or malformed data', () => {
  assert.equal(weeklyDelta(sample,{...old,week:'2026-11-29'},0).state,'expired');
  for (const value of [null,{}, {...old,ids:['a','a']},{...old,index:5},{...old,ids:[1]}])
    assert.equal(weeklyDelta(sample,value,0).state,'invalid');
});

test('historical CSV includes the two source IDs and neutralizes spreadsheet formulas', () => {
  const now = {week:'2026-12-20', name:'=untrusted', code:'ABC', licence:'수인 123', id:'different',
    model:'m', rank:3, question:'Q', slug:'medical-study'};
  const prior = {...now, id:'previous',week:'2026-12-06',rank:1};
  const data = {target:now.week,baseline:'2026-12-13',restored:[prior.week],before:2,after:0,
    removed:[{reason:'model', now, past:prior},{reason:'other',now:{...now,id:'hold'},past:null}]};
  const rows = replayCSV(data,{m:'MODEL'}).trimEnd().split('\r\n');
  assert.equal(rows.length,3);
  assert.ok(rows[1].includes("'=untrusted"));
  assert.ok(rows[1].includes('다른 ID · 같은 모델'));
  assert.ok(['different','previous','ABC','수인 123','MODEL','https://www.genrank.com/ko-kr/q/medical-study']
    .every(key=>rows[1].includes(key)));
  assert.ok(rows[2].includes('판정 보류'));
  assert.equal(rows[0].split(',').length,rows[2].split(',').length);
});
