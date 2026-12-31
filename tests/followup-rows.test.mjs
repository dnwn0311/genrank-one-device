import test from 'node:test';
import assert from 'node:assert/strict';
import {savedGroup,followCSV} from '../static/followup-rows.mjs';

const week='2026-12-20',after='2026-12-27';
const r={name:'=A',id:'a',licence:'L',code:'X',ai:'n',rank:7,slug:'x/a',week};
const alias={before:r,after:{...r,id:'b',name:'new name',week:after},status:'model'};
const missing={before:{...r,id:'c'},after:null,status:'missing'};
const saved={ids:['a'],week,index:2,models:[['L','X']]};
const rows=[missing,alias];
test('prior saved window survives saving this week and yields only the frozen model',()=>{
  for (const x of [saved,{week:after,last:saved}]) {
    const match=savedGroup(x,week,rows);
    assert.equal(match.length,3);
    assert.deepEqual([...match.ids],['a']);
    assert.ok(!match.legacy);
  }
  assert.equal(savedGroup({...saved,models:undefined},week,rows).legacy,true);
});
test('changed licence, missing ID, malformed or stale saved lists cannot produce a positive match',()=>{
  for (const edit of [{week:after},{ids:[]},{ids:['a','a']},{ids:['b']},{models:[['L','Y']]},{models:[]},{index:3}])
    assert.equal(savedGroup({...saved,...edit},week,rows),null);
});
test('exports only chosen status with both ID sources and safe spreadsheet values',()=>{
  const meta={week,next:after,length:1,versions:['7.2','7.3'],linked:2,total:6};
  const csv=followCSV(meta,rows,{n:'네이버'},'model').trim().split('\r\n');
  assert.equal(csv.length,2);
  const headers=csv[0].split(',');
  assert.equal(new Set(headers).size,headers.length);
  assert.match(csv[1],/"7.2","7.3","2","6"/);
  assert.match(csv[1],/"'=A","a"/);
  assert.match(csv[1],/"new name","b"/);
  assert.equal(csv[1].match(/genrank\.com\/ko-kr\/q\/x%2Fa/g).length,2);
  assert.doesNotMatch(csv[1],/표본 미확인/);
  const all=followCSV(meta,rows,{},'all').trim().split('\r\n');
  assert.equal(all.length,3);
  assert.equal(all[0].split(',').length,all[1].split(',').length);
});
