import test from 'node:test';
import assert from 'node:assert/strict';
import {makeReview, parseReview, reconcile, splitCSV, sensitivityCSV, restoreEarlier, witnesses} from '../static/split-review.mjs';

const run = 'sample-1';
test('과거 두 답변에 모두 있는 ID는 두 번 빼지 않는다', () => {
  const week1 = '2026-12-13', week2 = '2026-12-20';
  const items = ['a','b','c','d','e'].map((id,i) => {
    const history = (i===4 ? [] : i===0 ? [week1] : i===3 ? [week2] : [week1,week2])
      .map(week => ({...older,week,id}));
    return {id,source:{...row,id},history,previous:history.at(-1)};
  });
  const trial = {items};
  const groups = witnesses(trial);
  assert.deepEqual(groups.map(g=>g.ids.size),[3,3]);
  assert.equal(restoreEarlier(trial,groups[0].ids).kept.length,2);
  assert.equal(restoreEarlier(trial,new Set(groups.flatMap(g=>[...g.ids]))).kept.length,1);
});
test('같은 ID의 과거 관측을 한 건 복원하면 정확히 한 후보만 제외된다', () => {
  const prior = {...older, id:row.id};
  const trial = {ai:'b', candidates:2, items:[candidate, {id:row.id,source:row,previous:prior,history:[prior]}]};
  const restored = new Set([row.id]);
  assert.equal(restoreEarlier(trial,new Set()).kept.length,2);
  assert.deepEqual(restoreEarlier(trial,restored).kept,[candidate]);
  assert.throws(()=>restoreEarlier(trial,new Set([candidate.id])),/과거/);
  for (const previous of [row,older,{...prior,week:'2027-01-03'}]) {
    assert.throws(()=>restoreEarlier({items:[{id:row.id,source:row,previous}]},restored),/과거/);
  }
  const sensitivity = {complete:true,weeks:[],windows:[],panels:[trial],stable:[]};
  assert.match(sensitivityCSV({...bundle,sensitivity},trial,restored),/2026-12-20.*복원하여 제외","1"/);
});
test('재계산 CSV는 후보가 0개인 조건과 표본 범위도 남긴다', () => {
  const sensitivity = {complete:true, weeks:[{week:row.week,versions:['7.3'],linked:1,total:4}],
    windows:[{length:1,candidates:1,items:[candidate]}],panels:[{ai:'@test',candidates:0,items:[]}],stable:[]};
  const sample = {...bundle,sensitivity};
  const lines = sensitivityCSV(sample).trim().split('\r\n');
  assert.equal(lines.length,3);
  assert.match(lines[1],/2026-12-20.*마스터 S4.*아니요.*7.3.*1\/4/);
  assert.match(lines[2],/2026-12-06.*'@test","0","",""/);
  assert.match(splitCSV(sample,null,true),/7.3.*1\/4.*아니요/);
  assert.throws(()=>sensitivityCSV(bundle),/4주/);
});
const row = {week:'2026-12-27', question:'아기 체온계', slug:'thermometer', ai:'a', rank:4,
  id:'second', name:'IRT6030', licence:'수인 14-2460호', code:'IRT6030'};
const older = {...row, week:'2026-12-20', id:'old', name:'브라운 IRT-6030', rank:2};
const moved = {id:'first',status:'moved',reason:'다른 질문의 기존 ID',rows:[{...row,id:'first'}],
  prior:[{...older,id:'first',slug:'another'}]};
const seen = {...row,status:'seen',reason:'같은 허가와 모델',rows:[row,{...row,ai:'b',rank:2}],prior:[older]};
const hold = {id:'third',name:'=2+2',status:'hold',reason:'+주의',code:null};
const candidate = {id:'fourth',name:'마스터 S4',status:'candidate',reason:'이전 기록 없음'};
const duplicate = {id:'fifth',status:'duplicate',peers:[{...row,id:'peer',rank:null}]};
const items = [moved,seen,hold,candidate,duplicate];
const bundle = {weeks:['2026-12-06','2026-12-13','2026-12-20'],target:row.week,complete:true,
  moved:[moved],items:items.slice(1),warnings:[]};
const votes = {first:'moved',second:'seen',third:'hold',fourth:'candidate',fifth:'hold'};
const exportLines = (...args) => splitCSV(...args).slice(1,-2).split('\r\n');

test('독립 판정 파일에는 버전·자료 키·ID와 검토자 선택만 포함한다', () => {
  const manual = {...votes,second:'candidate'};
  const raw = makeReview(run,items,manual);
  assert.deepEqual(JSON.parse(raw),['one-device-review/v1',run,Object.entries(manual)]);
  assert.doesNotMatch(raw,/IRT6030|허가|자동|seen|duplicate|마스터|질문/);
  assert.deepEqual(parseReview('\uFEFF' + raw,run,items.toReversed()),manual);
  assert.deepEqual(parseReview(raw,run,items),manual);
});

test('미완료·임의 입력·중복 ID·표본 변경을 내보내거나 읽어 들이지 않는다', () => {
  const doc = JSON.parse(makeReview(run,items,votes));
  const bad = entries => JSON.stringify([doc[0],run,entries]);
  const read = raw => parseReview(raw,run,items);
  assert.throws(()=>makeReview(run,items,{first:'seen'}),/모든/);
  assert.throws(()=>makeReview(run,items,{...votes,first:'duplicate'}),/판정/);
  assert.throws(()=>makeReview(run,items,{...votes,extra:'hold'}),/등록 ID/);
  assert.throws(()=>makeReview(run,[...items,hold],votes),/중복/);
  assert.throws(()=>makeReview(run,[],{}),/자료/);
  assert.throws(()=>parseReview(JSON.stringify(doc),'other',items),/근거 자료/);
  assert.throws(()=>read(bad(doc[2].slice(1))),/모든/);
  assert.throws(()=>read(bad([doc[2][1],...doc[2].slice(1)])),/두 번/);
  assert.throws(()=>read(bad([['unknown','hold'],...doc[2].slice(1)])),/등록 ID/);
  for (const data of ['no json','{}','null','[]',JSON.stringify([...doc,'note']),
    bad([['first','x']]),bad([['first',{}]]),bad([['first','hold','hidden']]),bad([null]),
    ' '.repeat(1024*1024+1)]) assert.throws(()=>read(data),/[가-힣]/);
});

test('중복 ID 자동 검토는 보류로 대조하며, 미판정이나 양쪽 불일치를 후보로 올리지 않는다', () => {
  const statuses = v => reconcile(items,v).map(r=>r.status);
  assert.deepEqual(statuses(votes),['agreed','agreed','agreed','candidate','agreed']);
  assert.deepEqual(statuses({third:'candidate',fourth:'seen',fifth:'candidate'}),
    ['unreviewed','unreviewed','disagree','disagree','disagree']);
  assert.deepEqual(statuses(null),Array(5).fill('unreviewed'));
  assert.equal(reconcile([{id:'x'}],{x:'candidate'})[0].status,'unreviewed');
  assert.equal(reconcile([{id:'toString',status:'seen'}],{})[0].vote,null);
});

test('각 ID가 한 행이며 이전·대상·동시 등장 자료를 함께 보존하고 스프레드시트 수식을 막는다', () => {
  const csv = splitCSV(bundle,votes);
  assert.equal(csv[0],'\uFEFF');
  const [header,first,second,third,fourth,fifth] = exportLines(bundle,votes);
  assert.equal(exportLines(bundle,votes).length,6);
  assert.match(header,/등록 ID.*자동 판정 이유.*검토자 판정.*대조 결과/);
  assert.match(first,/2026-12-06.*2026-12-20.*2026-12-27.*\/q\/another/);
  assert.match(second,/수인 14-2460호.*같은 허가와 모델.*일치.*a · 4위.*b · 2위.*브라운 IRT-6030.*old/);
  assert.match(third,/"'=2\+2".*"미확인".*"'\+주의"/);
  assert.match(fourth,/양쪽 모두 후보/);
  assert.match(fifth,/순위 미확인.*peer.*출처: GenRank.com/);
  for (const line of [first,second,third,fourth,fifth]) assert.equal(line.split('","').length,header.split('","').length);
});

test('자동 후보와 합의 후보를 분리하고 빈 후보 집합에는 열 제목만 남긴다', () => {
  assert.equal(exportLines(bundle,null,true).length,2);
  assert.match(exportLines(bundle,null,true)[1],/fourth.*미검토/);
  assert.equal(exportLines(bundle,votes,true).length,2);
  assert.match(exportLines(bundle,votes,true)[1],/fourth.*양쪽 모두 후보/);
  assert.equal(exportLines(bundle,{},true).length,1);
  assert.equal(exportLines(bundle,{...votes,fourth:'hold',second:'candidate'},true).length,1);
  assert.equal(exportLines({...bundle,complete:false},null,true).length,1);
  assert.equal(exportLines({...bundle,items:[],moved:[]}).length,1);
});
