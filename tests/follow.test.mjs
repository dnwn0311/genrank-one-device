import test from 'node:test';
import assert from 'node:assert/strict';
import demo from '../data/demo.json' with {type:'json'};
import {pairedCSV} from '../static/paired.mjs';
import {omitOne,stressText,checkSnapshot,compareWeeks,findingFor,nextPeriod,previousAnswer,prefix,readWatch,remember,savedResult,sentence,textFor,updated} from '../static/follow.mjs';

const {weeks,cases:{baro,alcon}}=demo;
const [first,from,to,last]=weeks;
const ids=baro.entities.map(e=>e.id);
const r={data:baro,decision:'same',id:'a',uid:'baro-test',ids,weeks,note:'공개하면 안 되는 메모'};
const run=(a,b,item=baro)=>compareWeeks(item,weeks,ids,'same',a,b);
const p=run(from,to);
const store=()=>{
 const map=new Map();
 return {getItem:key=>map.get(key)??null,setItem:(key,value)=>map.set(key,value)};
};
test('자동 비교는 최신 주를 고정하지 않고 같은 수에서 구성이 달라진 두 주를 찾는다',()=>{
 const initial=compareWeeks(baro,[last,to,first,first,from,'2026-02-31'],ids,'same');
 assert.deepEqual(initial,p);
 assert.throws(()=>compareWeeks(baro,[first,first],ids,'same'),/두 개/);
 assert.throws(()=>run(to,from),/앞선 주/);
 assert.throws(()=>run(first,'2027-12-01'),/앞선 주/);
 assert.equal(updated(from,to),true);
 assert.equal(updated(first,last),false);
});
test('보고서 문장과 근거는 같은 분모를 사용하고 합계와 구성, 가정을 구분한다',()=>{
 assert.match(sentence(p,true),/6곳.*0→3건.*가정하면 3→3건.*1곳.*1곳.*원인/);
 assert.match(sentence(p),/묶으면 3→3건/);
 assert.equal(findingFor(p,'stable').answer,'아니요');
 assert.equal(findingFor(p,'growth').answer,'아니요');
 assert.equal(findingFor(p,'alias').answer,'예');
 assert.match(textFor(p,'stable',true),/통합 가정/);
 assert.doesNotMatch(textFor(p,'stable',true),/동일 기기/);
 assert.match(textFor(p,'stable'),/GenRank\.com.*https:/);
 assert.match(sentence(run(first,from)),/6곳.*3→3건/);
});
test('바로잰의 공통 AI 한 곳을 제외하면 같은 건수에서 감소와 증가가 모두 가능하다',()=>{
 const result=omitOne(p);
 assert.equal(result.direction,'유지');
 assert.equal(result.n,5);
 assert.deepEqual(result.changes.map(({name,x,y,d})=>[name,x,y,d]),[['ChatGPT',3,2,'감소'],['Gemini',2,3,'증가']]);
 assert.match(stressText(p),/ChatGPT 제외 시 감소.*Gemini 제외 시 증가/);
 const one=run(from,to,{...baro,responses:baro.responses.filter(a=>a.model===p.rows[0].model)});
 assert.equal(omitOne(one).n,0);
 assert.match(stressText(one),/2곳 미만/);
});
test('보류한 등록명은 합치지 않으며 두 주에 모두 언급한 AI가 없으면 ID 변경은 비교 불가다',()=>{
 const names=alcon.entities.map(e=>e.id);
 const hold=compareWeeks(alcon,weeks,names,'hold',to,last);
 assert.equal(findingFor(hold,'alias').answer,'해당 없음');
 assert.doesNotMatch(sentence(hold),/묶으면|가정하면/);
 const same=compareWeeks(alcon,weeks,names,'same',to,last);
 assert.equal(findingFor(same,'alias').answer,'비교 불가');
 assert.throws(()=>remember(store(),{...r,data:alcon,decision:'hold',ids:names},hold,'alias'));
});
test('새 자료의 동일 질문과 등록명을 검증하고 ID 교체나 이름 변경은 중단한다',()=>{
 assert.deepEqual(checkSnapshot(r,structuredClone(baro)),weeks);
 for(const field of ['slug','question'])assert.throws(()=>checkSnapshot(r,{...baro,[field]:'변경'}),/질문/);
 for(const field of ['name','id']){
   const x=structuredClone(baro);x.entities[1][field]='수정';
   assert.throws(()=>checkSnapshot(r,x),/등록명/);
 }
 assert.throws(()=>remember(store(),r,{...p,question:'변경'},'stable'));
 assert.throws(()=>remember(store(),r,{...p,ids:ids.slice().reverse()},'stable'));
});
test('다음 비교는 마지막 기록에서 한 번에 한 구간만 이동하고 누락된 주를 임의 생성하지 않는다',()=>{
 const log={entries:[{from,to}]};
 assert.deepEqual(nextPeriod([...weeks,'2026-12-27'],log),[to,last]);
 assert.deepEqual(nextPeriod(weeks.slice(0,3),log),[from,to]);
 assert.deepEqual(nextPeriod([last,'2026-12-27'],log),[last,'2026-12-27']);
 assert.deepEqual(nextPeriod(weeks,null),[to,last]);
 assert.equal(nextPeriod([first],log),null);
});
test('저장과 복원은 원래 판정과 메모를 분리하며 동일한 저장은 건너뛴다',()=>{
 const s=store(),original=structuredClone(r);
 assert.equal(readWatch(s,r.uid),null);
 assert.equal(remember(s,r,p,'growth'),true);
 assert.equal(remember(s,r,p,'growth'),false);
 assert.equal(remember(s,r,p,'stable'),true);
 const log=readWatch(s,r.uid);
 assert.equal(log.entries.length,2);
 assert.equal(savedResult(log.entries[0],p,'stable'),true);
 assert.equal(savedResult(log.entries[0],p,'growth'),false);
 assert.doesNotMatch(JSON.stringify(log),/공개하면 안 되는/);
 assert.deepEqual(r,original);
 assert.equal(pairedCSV({...p,rows:log.entries[0].rows}),pairedCSV(p));
});
test('합계와 문장이 같아도 원자료가 수정되면 별도 근거를 보관한다',()=>{
 const s=store(),x=structuredClone(baro);
 const missing=p.rows.find(e=>e.kind==='absent');
 for(const a of x.responses)if(a.model===missing.model)a.model='replacement';
 const revised=run(from,to,x);
 assert.equal(textFor(p,'stable'),textFor(revised,'stable'));
 assert.equal(remember(s,r,p,'stable'),true);
 assert.equal(remember(s,r,revised,'stable'),true);
 const data=readWatch(s,r.uid);
 assert.equal(data.entries.length,2);
 assert.deepEqual(data.entries[1].rows,p.rows);
 assert.deepEqual(data.entries[0].rows,revised.rows);
});
test('같은 판정과 질문을 다음 구간에 적용해 답이 바뀐 경우만 연결한다',()=>{
 const s=store();remember(s,r,p,'growth');
 const next=run(to,last);
 const {entries}=readWatch(s,r.uid);
 assert.match(previousAnswer(entries,next,'growth'),/아니요.*예.*바뀌었/);
 assert.equal(previousAnswer(entries,next,'stable'),'');
 assert.equal(previousAnswer(entries,run(first,to),'growth'),'');
 remember(s,r,next,'growth');
 remember(s,r,run(first,from),'growth');
 assert.equal(readWatch(s,r.uid).entries[0].to,last);
});
test('공통 AI가 없는 주는 비교를 보류하고 저장하지 않는다',()=>{
 const x=structuredClone(baro);
 for(const a of x.responses)if(a.week===to)a.model='other/'+a.model;
 const none=run(from,to,x);
 assert.equal(findingFor(none,'growth').answer,'비교 불가');
 assert.match(sentence(none),/판단할 수 없다/);
 assert.throws(()=>remember(store(),r,none,'growth'));
});
test('기존 자료 손상과 용량 부족에 쓰기를 중단한다',()=>{
 const s=store(),key=prefix+r.uid;
 for(const bad of ['[','null','{}',JSON.stringify({uid:r.uid,entries:[{from:'bad',to}]})]){
   s.setItem(key,bad);
   assert.throws(()=>remember(s,r,p,'growth'));
   assert.equal(s.getItem(key),bad);
 }
 const full=store();
 remember(full,r,p,'stable');
 full.setItem=()=>{throw Error('quota');};
 assert.throws(()=>remember(full,r,p,'growth'),/quota/);
 assert.equal(readWatch(full,r.uid).entries.length,1);
});
