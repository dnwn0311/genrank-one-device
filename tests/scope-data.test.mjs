import {test} from 'node:test';
import assert from 'node:assert/strict';
import {split,revisit,exportRows} from '../static/scope-data.mjs';

const key='25-4759-578b6b170d84',week='2026-12-27';
const w={key,week,code:'HEM-7180',slug:'q',ai:'Alpha'};
const x={...w,ids:['m1','m2'],stamp:'1'.repeat(20),licence:'A'};
const p={weeks:[week],questions:{q:'Question'},services:['Alpha','Beta'],items:[x],recent:{}};
const rows=[{key,mode:'fixed',stable:false},{key:'other',mode:'mixed',stable:true},
  {key:'same',mode:'fixed',stable:true},{key:'hold',mode:'review',stable:true}];
test('same decision applies to a model exactly once and only on current evidence',()=>{
  const sizes=s=>Object.values(split(rows,p,s)).map(a=>a.length);
  assert.deepEqual(sizes({}),[1,2,1]);
  assert.deepEqual(sizes({[key]:{...x,choice:'hold'}}),[1,2,1]);
  assert.deepEqual(sizes({[key]:{...x,choice:'join'}}),[2,2,0]);
  assert.deepEqual(sizes({[key]:{...x,choice:'join',ids:['m1']}}),[1,2,1]);
  assert.deepEqual(sizes({[key]:{...x,choice:'join',week:'2026-12-20'}}),[1,2,1]);
});
test('do not confuse a new question, a different AI, or a missing sample with the watched pair',()=>{
  assert.equal(revisit(p,w).state,'waiting');
  const next={...p,weeks:['2027-01-03']};
  assert.equal(revisit(next,w).state,'missing');
  assert.equal(revisit({...next,services:['Beta']},w).state,'unavailable');
  assert.equal(revisit({...next,questions:{}},w).state,'unavailable');
  next.recent[key]=[['other','Alpha',2],['q','Beta',5]];
  assert.equal(revisit(next,w).state,'other');
  next.recent[key].push(['q','Alpha',7]);
  assert.equal(revisit(next,w).state,'same');
  assert.equal(revisit(next,w).row[2],7);
  assert.throws(()=>revisit(next,{...w,key:'__proto__'}));
});
test('each model export contains one example per week with its method and the observed pair',()=>{
  const evidence=[1,2,3,4].map((i)=>({week:'w'+i,id:'x'+i,matched:i!==4,provider:'AI',question:'Q',rank:i,source:'S',url:'url'}));
  const csv=exportRows([{...x,name:'=A',choice:'join',evidence}], '7.0 → 7.1 → 7.2 → 7.3','제외');
  assert.equal(csv.trim().split('\r\n').length,5);
  assert.match(csv, /'=A/);
  assert.match(csv, /"w4","7.3","Q","AI","x4","4","다른 답변"/);
  assert.equal(exportRows([],'',''),'');
});
