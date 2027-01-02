import {test} from 'node:test';
import assert from 'node:assert/strict';
import {PAIR} from '../static/scope-data.mjs';
import {WATCH,loadList,saveList,combine,compareList,watchCSV,watchSummary,dueWeek} from '../static/watch-data.mjs';

const a={key:'25-4759-578b6b170d84',code:'HEM-7180',week:'2026-12-27',slug:'q',ai:'alpha/one'};
const b={...a,key:'16-8765-57d66b770d84',code:'HBP-1500',slug:'r',ai:'beta/two'};
const c={...a,key:'17-4123-8211cfa221a1',code:'CGM-ST-003'};
const row=['q',a.ai,3,'/answers/q#obs-1'], other=['q',b.ai,4,'/answers/q#obs-2'];
const panel={weeks:[a.week,'2027-01-03'],versions:'7.2 → 7.3',questions:{q:'질문 1',r:'질문 2'},
  ai:{[a.ai]:'알파',[b.ai]:'베타'},services:[a.ai,b.ai],recent:{[a.key]:[other,row],[b.key]:[other]}};

function storage() {
  const map=new Map();
  return {
    getItem:key=>map.get(key)??null,
    setItem:(key,value)=>map.set(key,value),
    removeItem:key=>map.delete(key)
  };
}

test('zero linked registrations defers the fixed-pair verdict even with a result elsewhere',()=>{
  const partial={...panel,unlinked:[[a.slug,a.ai]],recent:{[a.key]:[other]}};
  const [deferred]=compareList(partial,[a]);
  assert.equal(deferred.state,'unavailable');
  assert.equal(deferred.reason,'unlinked');
  assert.equal(watchSummary(partial,[a]).changed,0);
  assert.match(watchCSV(partial,[deferred],String),/등록명 연결 0개로 비교 불가/);
});

test('legacy choice is inherited, survives a failed write, then yields to v2 including an empty list',()=>{
  const store=storage();
  assert.deepEqual(loadList(store),[]);
  store.setItem(PAIR,JSON.stringify(a));
  assert.deepEqual(loadList(store),[a]);
  assert.throws(()=>saveList([a,b],{...store,setItem(){throw Error('quota');}}),/quota/);
  assert.deepEqual(loadList(store),[a]);
  saveList([a,b],store);
  assert.deepEqual(loadList(store),[a,b]);
  assert.equal(store.getItem(PAIR),null);
  saveList([],store);
  store.setItem(PAIR,JSON.stringify(a));
  assert.deepEqual(loadList(store),[]);
  assert.equal(store.getItem(WATCH),'[]');
});

test('blocked and malformed storage cannot silently clear or overwrite selections',()=>{
  assert.throws(()=>loadList({getItem(){throw Error('blocked');}}),/blocked/);
  const store=storage();
  store.setItem(PAIR,'null');
  assert.throws(()=>loadList(store));
  store.setItem(PAIR,JSON.stringify(a));
  for(const raw of ['','[','{}','null','[null]',JSON.stringify([a,a])]) {
    store.setItem(WATCH,raw);
    assert.throws(()=>loadList(store));
    assert.equal(store.getItem(WATCH),raw);
  }
  saveList([a,b],store);
  for(const patch of [{week:'2026-02-30'},{week:'2026-5-2'},{key:'__proto__'},{ai:' '},
    {slug:'../unsafe'},{code:'x'.repeat(200)},{code:23}]) {
    const invalid={...a,...patch};
    assert.throws(()=>saveList([invalid],store));
    assert.throws(()=>combine([a],[c,invalid]));
    assert.throws(()=>compareList(panel,[invalid]));
    assert.deepEqual(loadList(store),[a,b]);
  }
});

test('bulk addition preserves existing baseline and the first selection per model',()=>{
  const current=Object.freeze([Object.freeze({...a})]);
  const later={...a,week:panel.weeks.at(-1),slug:'r',ai:b.ai};
  const added=combine(current,[{...b,unused:'drop'},later,{...b,slug:'q'},c]);
  assert.deepEqual(added,[a,b,c]);
  assert.notEqual(added[0],current[0]);
  assert.deepEqual(current,[a]);
  assert.deepEqual(combine(added.filter(w=>w.key!==a.key),[later]),[b,c,later]);
});

test('compare each saved question and AI separately, including waiting, old and unavailable panels',()=>{
  assert.deepEqual(compareList(panel,[a,b,c]),[
    {...a,state:'same',row},{...b,state:'other',row:other},{...c,state:'missing'}
  ]);
  assert.deepEqual(compareList(panel,[{...a,week:'2027-01-03'},{...b,week:'2027-01-10'},
    {...c,ai:'retired'}]).map(x=>x.state),['waiting','older','unavailable']);
  const empty={...panel,empty:[['r',b.ai],['q',a.ai]]};
  assert.deepEqual(compareList(empty,[b,c]),[b,c].map(w=>({...w,state:'unavailable',reason:'empty'})));
  assert.equal(compareList({...empty,weeks:[a.week]},[c])[0].state,'waiting');
});

test('CSV preserves fixed and observed pairs, links, Unicode and safe spreadsheet fields',()=>{
  const pending={...c,week:panel.weeks.at(-1),code:'=A',slug:'retired-q',ai:'retired-ai'};
  const p={...panel,questions:{...panel.questions,q:'질문 "1", 측정'}};
  const csv=watchCSV(p,compareList(p,[a,b,pending]),trace=>'https://local.example'+trace);
  assert.equal(csv[0],'\uFEFF');
  const lines=csv.trimEnd().split('\r\n');
  assert.equal(lines.length,4);
  assert.match(lines[1],/같은 질문·AI에서 확인/);
  assert.match(lines[2],/"질문 2","베타","beta\/two","2027-01-03","7.3","다른 답변에서만 확인","질문 ""1"", 측정"/);
  assert.ok(lines[2].includes('"4","https://local.example/answers/q#obs-2","https://www.genrank.com/ko-kr/q/r","https://www.genrank.com/ko-kr/q/q"'));
  assert.ok(lines[3].includes("'=A"));
  assert.match(lines[3],/retired-q.*retired-ai.*다음 측정 대기/);
  assert.ok(!lines[3].includes('/answers/'));
  assert.equal(watchCSV(p,[],String),'');
  const empty={...p,empty:[[b.slug,b.ai]]};
  assert.match(watchCSV(empty,compareList(empty,[b]),String),/빈 답변으로 비교 불가/);
});

test('only the exact seventh day resolves a watch, even if a later panel has a matching answer',()=>{
  const early={...panel,weeks:['2027-01-02']};
  assert.deepEqual(compareList(early,[a]),[{...a,state:'waiting'}]);
  assert.deepEqual(compareList(panel,[a]),[{...a,state:'same',row}]);
  for(const week of ['2027-01-04','2027-01-10']) {
    const late={...panel,weeks:[a.week,week],empty:[[b.slug,b.ai]]};
    const watches=compareList(late,[a,b,c]);
    assert.deepEqual(watches,[a,b,c].map(w=>({...w,state:'unavailable',reason:'skipped'})));
    assert.match(watchCSV(late,watches,String),/최신 자료가 추적 시작 7일 뒤를 지나 비교 불가/);
  }
});

test('waiting CSV shows independent two-week evidence for the exact saved pair only',()=>{
  const pending=[a,b,c].map(w=>({...w,week:panel.weeks.at(-1)}));
  const previous={[a.key]:[other,['q',a.ai,8,'/answers/q#prev']],
    [b.key]:[['r',b.ai,null,'/answers/r#prev']],[c.key]:[['r',a.ai,1,'/answers/r#wrong']]};
  const p={...panel,previous};
  const csv=panel=>watchCSV(panel,compareList(panel,pending),path=>'https://local.example'+path).trimEnd().split('\r\n');
  const [header,first,second,third]=csv(p);
  assert.ok(header.endsWith('"전주 고정 질문·AI 순위","전주 고정 질문·AI 근거 URL","이번 주 고정 질문·AI 순위","이번 주 고정 질문·AI 근거 URL","다음 판정 대상 주"'));
  assert.match(first,/다음 측정 대기/);
  assert.ok(first.endsWith('"8","https://local.example/answers/q#prev","3","https://local.example/answers/q#obs-1","2027-01-10"'));
  assert.ok(second.endsWith('"","https://local.example/answers/r#prev","","","2027-01-10"'));
  assert.ok(third.endsWith('"","","","","2027-01-10"'));
  assert.ok(csv({...p,weeks:['2026-12-20','2027-01-03']})[1].endsWith('"","","3","https://local.example/answers/q#obs-1","2027-01-10"'));
});

test('CSV distinguishes a missing service, an empty answer and a model absent from linked observations',()=>{
  const p={...panel,empty:[[b.slug,b.ai]]};
  const compared=compareList(p,[{...a,ai:'retired'},b,c]);
  const [,retired,empty,missing]=watchCSV(p,compared,String).trimEnd().split('\r\n');
  assert.match(retired,/질문 또는 AI 미수집/);
  assert.match(empty,/빈 답변으로 비교 불가/);
  assert.match(missing,/연결된 표본에서 미확인/);
});

test('watch summary counts only other and missing as changes',()=>{
  assert.deepEqual(watchSummary(panel,[]),{same:0,changed:0,waiting:0,unavailable:0});
  assert.deepEqual(watchSummary(panel,[a,b,c]),{same:1,changed:2,waiting:0,unavailable:0});
  const p={...panel,empty:[[b.slug,b.ai]]};
  assert.deepEqual(watchSummary(p,[a,b,{...c,week:'2027-01-03'}]),{same:1,changed:0,waiting:1,unavailable:1});
  const unavailable=[{...a,week:'2027-01-10'},{...b,week:'2026-12-20'},{...c,ai:'retired'}];
  assert.deepEqual(watchSummary(panel,unavailable),{same:0,changed:0,waiting:0,unavailable:3});
});

test('due week is exactly seven UTC days from each baseline, including leap dates and skipped checks',()=>{
  assert.equal(dueWeek(a),'2027-01-03');
  assert.equal(dueWeek({week:'2028-02-22'}),'2028-02-29');
  assert.equal(dueWeek({week:'2028-02-29'}),'2028-03-07');
  assert.throws(()=>dueWeek({week:'2027-02-29'}));
  const rows=[a,{...b,week:'2027-01-03'},{...c,week:'2026-12-20'}];
  const lines=watchCSV(panel,compareList(panel,rows),String).trimEnd().split('\r\n');
  const columns=lines.map(line=>line.split('","'));
  assert.ok(columns.every(line=>line.length===21));
  assert.deepEqual(columns.map(line=>line.at(-1).slice(0,-1)),['다음 판정 대상 주','2027-01-03','2027-01-10','2026-12-27']);
});
