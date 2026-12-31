import test from 'node:test';
import assert from 'node:assert/strict';
import {savedGroup,followCSV,services,includesRow} from '../static/followup-rows.mjs';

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

test('count distinct services, not the number of IDs or mentions in a response',()=>{
  const one={...alias,sources:[alias.after,{...alias.after,id:'z'}]};
  const two={...alias,sources:[alias.after,{...alias.after,ai:'g'}]};
  assert.deepEqual(services(one),['n']);
  assert.equal(includesRow(one,'single'),true);
  assert.equal(includesRow(two,'multi'),true);
  for (const status of ['hold','missing']) {
    assert.deepEqual(services({...two,status}),[]);
    assert.equal(includesRow({...one,status},'all','n'),false);
  }
  assert.equal(includesRow(two,'all','n'),false);
  assert.equal(includesRow(one,'all','n'),true);
  assert.equal(includesRow(one,'all','g'),false);
});

test('omit one service only on the follow-up week and export only the lost rows',()=>{
  const meta={week,next:after,length:1,versions:['7.2','7.3'],linked:4,total:5};
  const one={...alias,sources:[alias.after]};
  const two={...alias,before:{...r,id:'other'},sources:[alias.after,{...alias.after,ai:'g',rank:3}]};
  const data=[one,two,missing];
  const labels={n:'네이버',g:'Gemini'};
  const cut=followCSV(meta,data,labels,'all','n').trim().split('\r\n');
  assert.equal(cut.length,2);
  assert.match(cut[1],/"네이버","2","1","표본 미확인"/);
  assert.doesNotMatch(cut[1],/other/);
  const kept=followCSV(meta,data,labels,'multi').trim().split('\r\n');
  assert.equal(kept.length,2);
  assert.match(kept[1],/네이버 · 7위 .*Gemini · 3위/);
  assert.equal(followCSV(meta,data,labels,'all','g').trim().split('\r\n').length,1);
});
