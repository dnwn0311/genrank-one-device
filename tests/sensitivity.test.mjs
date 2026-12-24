import test from 'node:test';
import assert from 'node:assert/strict';
import demo from '../data/demo.json' with {type:'json'};
import {summarize} from '../static/analysis.mjs';
import {sensitivity,checkText} from '../static/sensitivity.mjs';
import {reportText} from '../static/report.mjs';

function analyze(code,common=false,weeks=demo.weeks){
 const item=demo.cases[code];
 return summarize(item,weeks,item.entities.map(e=>e.id),common);
}
test('바로잰의 과반은 한 주와 두 AI 각각의 제외에 민감하다',()=>{
 const s=analyze('baro'), copy=structuredClone(s);
 const c=sensitivity(s);
 assert.deepEqual(c.full,{count:14,valid:26,yes:true});
 assert.deepEqual(c.week.filter(x=>x.flipped).map(x=>[x.id,x.count,x.valid]),[['2026-12-20',10,20]]);
 assert.deepEqual(c.model.filter(x=>x.flipped).map(x=>[x.name,x.count,x.valid]),[['구글 AI 개요',10,22],['네이버 AI 브리핑',11,22]]);
 assert.match(c.reason,/정확히 절반/);
 assert.deepEqual(s,copy);
});
test('공통 AI에서 한 주를 빼도 분석에 새 모델을 넣지 않는다',()=>{
 const c=sensitivity(analyze('baro',true));
 assert.equal(c.full.valid,24);
 assert.equal(c.model.length,6);
 assert.ok(c.week.every(x=>x.valid===18));
 assert.equal(c.week[3].count,9);
 assert.equal(c.week[3].yes,false);
});
test('휴비딕의 중복은 답변 단위로 세고 추가분과 구분한다',()=>{
 const s=analyze('hfs');
 const c=sensitivity(s,'same');
 assert.equal(c.kind,'overlap');
 assert.equal(c.full.count,1);
 assert.equal(c.example.id,'2026-12-20');
 assert.equal(sensitivity(s,'same','extra').example.id,'2026-12-13');
 const row=s.rows.find(r=>r.duplicates);
 row.duplicates=2;
 assert.equal(sensitivity(s).full.count,1);
});
test('보류와 다른 기기 판정 때 통합 수치를 결론에 쓰지 않는다',()=>{
 for(const decision of ['hold','different']){
   const c=sensitivity(analyze('alcon'),decision,'extra');
   assert.equal(c.basis,'기준 ID');
   assert.equal(c.full.count,1);
   assert.equal(c.example.id,'2026-12-06');
   assert.equal(c.kind,'presence');
 }
});
test('남는 답변이 없는 경우 0%나 결론 변경으로 판정하지 않는다',()=>{
 const c=sensitivity(analyze('baro',false,[demo.weeks[0]]));
 assert.equal(c.week[0].yes,null);
 assert.equal(c.week[0].flipped,false);
 assert.match(checkText(c),/비교 불가/);
 const one=sensitivity({rows:[],total:{valid:0,base:0,counts:{a:0}}});
 assert.equal(checkText(one),'');
});
test('보고서에 점검 범위와 버전 차이를 포함하며 비공개 메모는 포함하지 않는다',()=>{
 const data=demo.cases.baro;
 const txt=reportText({data,weeks:demo.weeks,ids:data.entities.map(x=>x.id),decision:'same',note:'개인 메모'});
 assert.match(txt,/측정 방법 버전.*7.0.*7.1/);
 assert.match(txt,/결론 점검 · 통합 후/);
 assert.match(txt,/12\/20 주 제외 시 10\/20건/);
 assert.doesNotMatch(txt,/개인 메모/);
});
