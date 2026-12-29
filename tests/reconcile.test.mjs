import assert from 'node:assert/strict';
import test from 'node:test';
import demo from '../data/demo.json' with {type:'json'};
import {paired} from '../static/paired.mjs';
import {notebook} from '../static/replication.mjs';
import {maxBytes,reconcile,simulate} from '../static/reconcile.mjs';

const {weeks:[first,from,to,last],cases:{baro,hfs}}=demo;
const run=(item=baro,decision='same',a=from,b=to)=>paired(item,a,b,item.entities.map(e=>e.id),decision);
const read=(p,text)=>reconcile(p,'stable',text);
const code=nb=>nb.cells.filter(c=>c.cell_type==='code');
const tie=[[3,6],[3,6]];

// Edit the real export's quoted evidence, keeping every Python instruction unchanged.
function edit(p,change){
  const nb=JSON.parse(notebook(p,'stable')),cell=code(nb)[0];
  const line=/^data = json\.loads\((.+)\)$/m;
  const data=JSON.parse(JSON.parse(cell.source.match(line)[1]));
  change(data);
  cell.source=cell.source.replace(line,()=>'data = json.loads('+JSON.stringify(JSON.stringify(data))+')');
  return JSON.stringify(nb);
}

test('바로잰 연결 하나를 Gemini에서 Claude로 옮겨도 두 주 모두 3/6이다. 원본은 바뀌지 않는다',()=>{
  const p=run(),original=structuredClone(p),file=notebook(p,'stable');
  const result=simulate(p,'stable');
  assert.deepEqual(result.reference,tie);
  assert.deepEqual(result.file,tie);
  assert.equal(result.sameTotals,true);
  assert.equal(result.codeMatches,true);
  assert.deepEqual(result.differences,[
    {week:from,model:'Gemini',reference:'바로잰 핏',file:'연결 없음'},
    {week:from,model:'Claude',reference:'연결 없음',file:'바로잰 핏'},
  ]);
  const moved=edit(p,data=>{
    const answer=name=>data.rows.find(r=>r.name===name).answers[0];
    [answer('Claude').ids,answer('Gemini').ids]=[answer('Gemini').ids,answer('Claude').ids];
  });
  assert.deepEqual(read(p,moved),result);
  assert.deepEqual(p,original);
  assert.equal(notebook(p,'stable'),file);
  assert.deepEqual(read(p,file).differences,[]);
});

test('원본 노트북의 세 사례와 판정별 분자·분모가 앱과 일치한다',()=>{
  for(const item of Object.values(demo.cases))for(const decision of ['same','hold','different']){
    for(const [a,b] of [[first,from],[from,to],[to,last]]){
      const p=run(item,decision,a,b);
      const expected=[p.common.before,p.common.after].map(s=>[s.count,s.valid]);
      for(const kind of ['stable','growth','alias']){
        const result=reconcile(p,kind,notebook(p,kind));
        assert.deepEqual(result.reference,expected);
        assert.deepEqual(result.file,expected);
        assert.ok(result.codeMatches&&result.sameTotals);
        assert.deepEqual(result.differences,[]);
      }
    }
  }
});

test('Jupyter가 코드 줄 배열과 CRLF로 저장해도 출력·마크다운·실행 번호는 비교에서 제외한다',()=>{
  const p=run(),file=notebook(p,'stable'),nb=JSON.parse(file);
  for(const cell of code(nb)){
    cell.source=cell.source.split('\n').map(line=>line+'\r\n');
    cell.execution_count=12;
    cell.outputs=[{output_type:'display_data',data:{'text/html':'<script>PRIVATE_OUTPUT</script>'}}];
  }
  nb.cells[0].source=['# PRIVATE_MARKDOWN'];
  nb.metadata.extra='PRIVATE_METADATA';
  const result=read(p,JSON.stringify(nb));
  assert.deepEqual(result,read(p,file));
  assert.doesNotMatch(JSON.stringify(result),/PRIVATE_/);
});

test('코드 수정과 셀 추가·삭제를 자료 차이와 구분하고 가져온 코드를 실행하지 않는다',()=>{
  const p=run();
  for(const modify of [
    nb=>{code(nb)[0].source+='\nglobalThis.__reconcileProbe = true';},
    nb=>{code(nb)[1].source='raise RuntimeError("PRIVATE_CODE")';},
    nb=>nb.cells.push({cell_type:'code',source:'print("PRIVATE_CODE")'}),
    nb=>nb.cells.pop(),
  ]){
    const nb=JSON.parse(notebook(p,'stable'));
    modify(nb);
    const result=read(p,JSON.stringify(nb));
    assert.equal(result.codeMatches,false);
    assert.equal(result.sameTotals,true);
    assert.deepEqual(result.differences,[]);
    assert.equal(globalThis.__reconcileProbe,undefined);
    assert.doesNotMatch(JSON.stringify(result),/PRIVATE_CODE/);
  }
});

test('질문·출처·등록 ID·측정 주·판정·보고서 질문이 다른 파일은 별도 안내한다',()=>{
  const p=run();
  for(const [change,message] of [
    [d=>d.question='다른 질문',/질문이나 제품 ID/],
    [d=>d.source='다른 출처',/질문이나 제품 ID/],
    [d=>d.url+='other',/질문이나 제품 ID/],
    [d=>d.entities[0].id='unknown',/제품 ID/],
    [d=>d.entities.reverse(),/제품 ID/],
    [d=>d.weeks=[first,from],/측정 주.*2026-11-29 → 2026-12-06/],
    [d=>d.weeks.reverse(),/측정 주/],
    [d=>d.decision='hold',/판정이 다릅니다.*판정 보류/],
    [d=>d.verdict='다른 판정',/판정이 다릅니다/],
    [d=>d.kind='growth',/보고서 질문.*늘었나요/],
    [d=>d.prompt='다른 기준',/보고서 질문/],
  ])assert.throws(()=>read(p,edit(p,change)),message);
});

test('측정 버전이나 유효한 등록 ID만 바뀌면 합계가 같아도 바뀐 주와 AI를 찾는다',()=>{
  const p=run();
  const changed=read(p,edit(p,d=>{
    d.rows.find(r=>r.name==='ChatGPT').answers[1].version='8.2';
    d.rows.find(r=>r.name==='Gemini').answers[0].ids=[d.entities[0].id];
  }));
  assert.ok(changed.sameTotals&&changed.codeMatches);
  assert.deepEqual(changed.differences,[
    {week:to,model:'ChatGPT',reference:'바로잰 Fit · 버전 7.1',file:'바로잰 Fit · 버전 8.2'},
    {week:from,model:'Gemini',reference:'바로잰 핏',file:'바로잰 Fit'},
  ]);
});

test('AI 행 순서와 한 답변의 여러 등록 ID 순서는 결과에 영향을 주지 않는다',()=>{
  const p=run(hfs,'same',to,last);
  const result=read(p,edit(p,d=>{
    d.rows.reverse();
    d.rows.find(r=>r.answers[1].ids.length===2).answers[1].ids.reverse();
  }));
  assert.deepEqual(result.differences,[]);
  assert.deepEqual(result.file,[[1,6],[1,6]]);
});

test('빈 답변·실패·미수집은 두 주 모두 분모에서 빼고 정상 미언급은 남긴다',()=>{
  const p=run();
  for(const [status,label] of [['empty','빈 답변'],['failed','수집 실패'],['missing','미수집'],['ok','연결 없음']]){
    const result=read(p,edit(p,d=>{
      const a=d.rows.find(r=>r.name==='Gemini').answers[0];
      a.status=status;
      a.ids=[];
    }));
    assert.deepEqual(result.reference,tie);
    assert.deepEqual(result.file,status==='ok'?[[2,6],[3,6]]:[[2,5],[3,5]]);
    assert.equal(result.sameTotals,false);
    assert.deepEqual(result.differences,[{week:from,model:'Gemini',reference:'바로잰 핏',file:label}]);
  }
});

test('공통 응답이 없으면 연결 이동을 꾸며내지 않는다',()=>{
  const item=structuredClone(baro);
  for(const row of item.responses)if(row.week===to)Object.assign(row,{status:'failed',ids:[]});
  const p=run(item);
  assert.deepEqual(read(p,notebook(p,'stable')).file,[[0,0],[0,0]]);
  assert.throws(()=>simulate(p,'stable'),/바꿔 볼 연결이 없습니다/);
});

test('AI 누락·중복·위조와 주별 답변 누락을 거부한다',()=>{
  const p=run();
  for(const change of [
    d=>d.rows.pop(),
    d=>d.rows.push(d.rows[0]),
    d=>d.rows[1]=d.rows[0],
    d=>d.rows[1].model='unlisted',
    d=>d.rows[1].name='다른 모델',
    d=>d.rows[1].answers.pop(),
    d=>d.rows[1]=null,
  ])assert.throws(()=>read(p,edit(p,change)),/AI 수|모델 ID/);
});

test('등록 ID 중복·누락·오류, 유효하지 않은 상태와 잘못된 버전은 집계하지 않는다',()=>{
  const p=run();
  for(const change of [
    (a,id)=>a.ids=[id,id],
    a=>a.ids=['unknown'],
    a=>delete a.ids,
    a=>a.ids='not-an-array',
    a=>delete a.version,
    a=>a.version=7,
    a=>a.status='unknown',
    a=>delete a.status,
    (a,id)=>Object.assign(a,{status:'failed',ids:[id]}),
  ])assert.throws(()=>read(p,edit(p,d=>change(d.rows[0].answers[1],d.entities[0].id))),/등록 ID|제품 ID|응답 상태/);
});

test('잘못된 파일·과도한 셀·JSON이 아닌 데이터 표현식은 실행하지 않고 거부한다',()=>{
  const p=run();
  for(const text of ['',null,'<html>PRIVATE_INPUT</html>','{}','null','{"nbformat":4,"cells":[]}']){
    assert.throws(()=>read(p,text),/노트북|1 MB/);
  }
  for(const change of [
    nb=>nb.nbformat=3,
    nb=>nb.cells=Array(101).fill(nb.cells[1]),
    nb=>code(nb)[0].source=['import json',{}],
    nb=>code(nb)[0].source='data = json.loads(globalThis.__reconcileProbe = true)',
    nb=>code(nb)[0].source='data = json.loads({})',
    nb=>code(nb)[0].source='data = json.loads("null")',
  ]){
    const nb=JSON.parse(notebook(p,'stable'));
    change(nb);
    assert.throws(()=>read(p,JSON.stringify(nb)),/노트북/);
    assert.equal(globalThis.__reconcileProbe,undefined);
  }
});

test('파일 용량은 글자 수와 UTF-8 바이트 수를 모두 제한한다',()=>{
  const p=run(),file=notebook(p,'stable');
  const limit=file.padEnd(maxBytes-Buffer.byteLength(file)+file.length,' ');
  assert.equal(Buffer.byteLength(limit),1024*1024);
  assert.deepEqual(read(p,limit).differences,[]);
  assert.ok(limit.length+1<maxBytes);
  for(const text of [limit+' ','가'.repeat(Math.ceil(maxBytes/3)),' '.repeat(maxBytes+1)]){
    assert.throws(()=>read(p,text),/1 MB/);
  }
});
