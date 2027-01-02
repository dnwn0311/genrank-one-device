import test from 'node:test';
import assert from 'node:assert/strict';
import {spawnSync} from 'node:child_process';
import demo from '../data/demo.json' with {type:'json'};
import {paired} from '../static/paired.mjs';
import {notebook} from '../static/replication.mjs';

const {weeks,cases:{baro,alcon}}=demo;
const [first,from,to,last]=weeks;
const run=(item=baro,decision='same',a=from,b=to)=>paired(item,a,b,item.entities.map(e=>e.id),decision);
function python(p,kind){
  const nb=JSON.parse(notebook(p,kind));
  assert.equal(nb.nbformat,4);
  const cells=nb.cells.filter(c=>c.cell_type==='code');
  assert.ok(cells.every(c=>c.outputs.length===0&&c.execution_count===null));
  return cells.map(c=>c.source).join('\n\n');
}
function execute(code){
  const interpreter=process.env.PYTHON||(process.platform==='win32'?'python':'python3');
  return spawnSync(interpreter,['-B','-X','utf8','-'],{input:code,encoding:'utf8',windowsHide:true});
}
function output(code){
  const result=execute(code);
  assert.equal(result.status,0,result.error?.message??result.stderr);
  return result.stdout;
}

test('Python에서 바로잰의 두 주를 재계산하고 한 AI씩 뺀 결과까지 확인한다',()=>{
  const out=output(python(run(),'stable'));
  assert.match(out,/GenRank\.com https:\/\/www\.genrank\.com/);
  assert.match(out,/공통 \[\[6, 0, 3\], \[6, 3, 3\]\]/);
  assert.match(out,/새 언급 .*ChatGPT/);
  assert.match(out,/언급 사라짐 .*Gemini/);
  assert.match(out,/등록 ID 변경 .*구글 AI 개요.*네이버 AI 브리핑/);
  assert.match(out,/같았나요\? 아니요/);
  assert.match(out,/Gemini 제외 시 증가/);
  assert.match(out,/ChatGPT 제외 시 감소/);
});
test('세 기기와 각 판정, 검토 질문, 한쪽만 응답한 AI, 공통 AI가 없는 경우도 앱과 일치한다',()=>{
  const programs=[];
  for(const item of Object.values(demo.cases))for(const decision of ['same','hold','different']){
    for(const kind of ['stable','growth','alias'])programs.push(python(run(item,decision,first,from),kind));
  }
  const missing=structuredClone(baro);
  for(const r of missing.responses)if(r.week===to)r.status='failed';
  programs.push(python(run(missing),'growth'),python(run(alcon,'same',to,last),'alias'));
  const out=output(programs.join('\n'));
  assert.equal(out.match(/집계와 결론이 모두 일치합니다/g)?.length,programs.length);
  assert.match(out,/비교 불가/);
  assert.match(out,/해당 없음/);
  assert.match(out,/공통 비교 제외/);
});
test('메모, 행별 계산값, 임의 속성은 제외하고 외부 문자열은 데이터로만 처리한다',()=>{
  const item=structuredClone(baro);
  item.question='")\nraise RuntimeError("실행 금지")\n# \\ \u2028';
  const p=run(item);
  p.note=p.entities[0].note=p.rows[0].before.extra='PRIVATE_TEST';
  const code=python(p,'stable');
  assert.doesNotMatch(code,/PRIVATE_TEST|\\?"hit\\?"|\\?"base\\?"/);
  assert.match(output(code),/집계와 결론이 모두 일치합니다/);
  assert.throws(()=>notebook(p,'unknown'));
});
test('앱 수치를 의도적으로 틀리게 주면 재계산이 차이를 잡아낸다',()=>{
  const p=run();
  p.common.before.count++;
  const result=execute(python(p,'stable'));
  assert.notEqual(result.status,0);
  assert.match(result.stderr,/앱과 다른 항목 common/);
});

test('합계와 증가 여부가 같아도 언급이 사라진 AI가 다르면 검산을 중단한다',()=>{
  const p=run();
  // Keep the app's expected labels but move one link in the exported evidence.
  const gemini=p.rows.find(r=>r.name==='Gemini').before;
  const claude=p.rows.find(r=>r.name==='Claude').before;
  assert.deepEqual(gemini.ids,[p.entities[1].id]);
  assert.deepEqual(claude.ids,[]);
  [gemini.ids,claude.ids]=[claude.ids,gemini.ids];
  const result=execute(python(p,'growth'));
  assert.notEqual(result.status,0);
  assert.match(result.stdout,/공통 \[\[6, 0, 3\], \[6, 3, 3\]\]/);
  assert.match(result.stdout,/늘었나요\? 아니요/);
  assert.match(result.stdout,/언급 사라짐 .*Claude/);
  assert.match(result.stderr,/ValueError: 앱과 다른 항목 lost\s*$/);
});
