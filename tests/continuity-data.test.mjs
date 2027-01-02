import {test} from 'node:test';
import assert from 'node:assert/strict';
import {decode,decision,totals,changed,csv,baseline,compare} from '../static/continuity-data.mjs';

const weeks=['2026-12-06','2026-12-13','2026-12-20','2026-12-27'];
const key='23-690-123456789abc';
const item={name:'=Formula',key,code:'Model-A',licence:'L',stamp:'a'.repeat(20),ids:['a','b']};
const panel={weeks,stable:1,items:[item],watch:{
  [key]:{...item,weeks,stable:false},
  '17-20-aaaaaaaaaaaa':{name:'Device',ids:['x'],code:'B',licence:'K',weeks,stable:true}
}};
const saved=decode(JSON.stringify([{...item,week:weeks[3],choice:'join'}]));

test('only explicit verified matches count, hold or new data requires review',()=>{
  assert.deepEqual(totals(panel, saved),{join:1,left:0,hold:0,count:2});
  assert.deepEqual(totals(panel,{[key]:{...saved[key],choice:'hold'}}),{join:0,left:0,hold:1,count:1});
  for (const altered of [{code:'X'},{licence:'Q'},{ids:['b']},{stamp:'2'.repeat(20)}]) {
    assert.equal(decision({...item,...altered},saved,weeks[3]),'');
  }
  assert.equal(decision(item,saved,'2027-01-03'),'');
  assert.equal(changed(panel,saved).length,0);
});
test('no duplicate or corrupt stored judgment can add a model',()=>{
  for(const val of [false,[null],[{...saved[key],choice:'no'}],[saved[key],saved[key]],{}])
    assert.throws(()=>decode(JSON.stringify(val)));
  assert.throws(()=>compare(panel,{week:weeks[3],rows:[{key:'__proto__'}]}));
});
test('new week flags absent model and new ID without making a decision',()=>{
  const base=baseline(panel,saved);
  assert.equal(base.rows.length,2);
  const next={...panel,weeks:[...weeks.slice(1),'2027-01-03'],watch:{
    [key]:{...item,weeks:[...weeks.slice(1),'2027-01-03'],ids:['a','b','c'],stable:false}
  }};
  assert.equal(changed(next,saved)[0].extra,1);
  assert.equal(changed(next,saved)[0].recheck,true);
  const diff=compare(next,base);
  assert.equal(diff.present,1);
  assert.match(diff.changes[0].reason,/새 ID 1개/);
  assert.match(diff.changes[1].reason,/표본 미확인/);
  assert.equal(base.rows[0].ids.length,2);
});
test('included and pending exports are disjoint and spreadsheet-safe',()=>{
  assert.equal(csv(panel,saved,true,()=>''),'');
  const open=csv(panel,{},true,()=> 'local');
  assert.ok(open.includes("'=Formula"));
  assert.ok(!open.includes('Device'));
  assert.ok(!csv(panel,{},false,()=> '').includes('Formula'));
  assert.equal(csv(panel,saved,false,()=> '').trim().split('\r\n').length,3);
});
