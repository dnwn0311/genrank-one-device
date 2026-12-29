import {notebook} from './replication.mjs';
import {questions,labels} from './follow.mjs';

// Import only the quoted JSON literal. Never evaluate Python, HTML, cell outputs or notebook metadata.
export const maxBytes=1024*1024;
const prefix='data = json.loads(';
const invalid='이 작업대에서 받은 재현 노트북(.ipynb)을 선택하세요.';
const pair=x=>Array.isArray(x)&&x.length===2;
const equal=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
function read(text){
  if(typeof text!=='string'||text.length>maxBytes||new TextEncoder().encode(text).length>maxBytes)
    throw Error('1 MB 이하의 파일을 선택하세요. 실행 결과를 지우고 다시 저장해도 됩니다.');
  try{
    const nb=JSON.parse(text);
    if(nb.nbformat!==4||!Array.isArray(nb.cells)||nb.cells.length>100)throw Error();
    const code=nb.cells.filter(c=>c.cell_type==='code').map(({source})=>{
      const s=Array.isArray(source)&&source.every(line=>typeof line==='string')?source.join(''):source;
      return s.replace(/\r\n?/g,'\n').trimEnd();
    });
    const lines=code[0].split('\n');
    const i=lines.findIndex(s=>s.startsWith(prefix)&&s.endsWith(')'));
    const literal=JSON.parse(lines[i].slice(prefix.length,-1));
    if(typeof literal!=='string')throw Error();
    const data=JSON.parse(literal);
    if(!data||!Array.isArray(data.rows)||!pair(data.weeks)||!Array.isArray(data.entities))throw Error();
    lines[i]=prefix+')';
    code[0]=lines.join('\n');
    return {data,code};
  }catch{throw Error(invalid);}
}

function describe(a,products){
  if(a.status!=='ok')return ({empty:'빈 답변',failed:'수집 실패',missing:'미수집'})[a.status];
  return a.ids.map(id=>products.get(id)).join(' + ')||'연결 없음';
}
function tally(data){
  const selected=new Set(data.entities.slice(0,data.decision==='same'?undefined:1).map(e=>e.id));
  const common=data.rows.filter(r=>r.answers.every(a=>a.status==='ok'));
  return [0,1].map(i=>[common.filter(r=>r.answers[i].ids.some(id=>selected.has(id))).length,common.length]);
}
function compare(ref,input){
  const {data:a}=ref,{data:b}=input;
  if(a.source!==b.source||a.url!==b.url||a.question!==b.question||!equal(a.entities,b.entities))
    throw Error('질문이나 제품 ID가 다릅니다. 같은 사례와 등록명을 선택하세요.');
  if(!equal(a.weeks,b.weeks)){
    const when=b.weeks.every(w=>typeof w==='string'&&/^\d{4}-\d{2}-\d{2}$/.test(w))?b.weeks.join(' → '):'원래 두 주';
    throw Error('측정 주가 다릅니다. '+when+'에 맞추거나 판정 기록에서 당시 자료를 여세요.');
  }
  if(a.decision!==b.decision||a.verdict!==b.verdict)
    throw Error('판정이 다릅니다. '+(typeof b.decision==='string'&&Object.hasOwn(labels,b.decision)?'‘'+labels[b.decision]+'’ 판정 기록에서 대조하세요.':'판정 기록을 확인하세요.'));
  if(a.kind!==b.kind||a.prompt!==b.prompt)
    throw Error('보고서 질문이 다릅니다. '+(typeof b.kind==='string'&&Object.hasOwn(questions,b.kind)?'아래에서 ‘'+questions[b.kind]+'’를 선택하세요.':'질문을 확인하세요.'));
  const byModel=new Map(a.rows.map(r=>[r.model,r]));
  const products=new Map(a.entities.map(e=>[e.id,e.name]));
  const differences=[];
  if(b.rows.length!==a.rows.length)throw Error('AI 수가 다릅니다. 같은 시점에 저장한 판정과 비교하세요.');
  for(const row of b.rows){
    const original=byModel.get(row?.model);
    if(!original||original.name!==row.name||!pair(row.answers))throw Error('AI가 빠졌거나 이름 또는 모델 ID가 다릅니다. 원본을 확인하세요.');
    byModel.delete(row.model);
    row.answers.forEach((answer,t)=>{
      const source=original.answers[t];
      if(!['ok','empty','failed','missing'].includes(answer?.status)||typeof answer.version!=='string'||
         !Array.isArray(answer.ids)||answer.ids.length>products.size||!answer.ids.every(id=>products.has(id))||
         new Set(answer.ids).size!==answer.ids.length||answer.status!=='ok'&&answer.ids.length)
        throw Error('알 수 없는 제품 ID 또는 잘못된 응답 상태입니다. 다시 내보낸 원본을 확인하세요.');
      const version=source.version!==answer.version;
      const render=value=>describe(value,products)+(version?' · 버전 '+(value.version.slice(0,32)||'없음'):'');
      if(source.status!==answer.status||version||!equal([...source.ids].sort(),[...answer.ids].sort()))
        differences.push({week:a.weeks[t],model:original.name,reference:render(source),file:render(answer)});
    });
  }
  const reference=tally(a),file=tally(b);
  return {reference,file,sameTotals:equal(reference,file),differences,codeMatches:equal(ref.code,input.code)};
}
export function reconcile(p,kind,text){
  return compare(read(notebook(p,kind)),read(text));
}

// Deliberately misassign one link on a copy. Keep both denominators and the two mention counts fixed.
export function simulate(p,kind){
  const ref=read(notebook(p,kind)),input=structuredClone(ref);
  const common=input.data.rows.filter(r=>r.answers.every(a=>a.status==='ok'));
  for(const t of [0,1]){
    const withLink=common.find(r=>r.answers[t].ids.length===1&&
      (p.decision==='same'||r.answers[t].ids[0]===p.ids[0])&&!r.answers[1-t].ids.length);
    const without=common.find(r=>r.answers.every(a=>!a.ids.length));
    if(!withLink||!without)continue;
    without.answers[t].ids=withLink.answers[t].ids;
    withLink.answers[t].ids=[];
    return compare(ref,input);
  }
  throw Error('이 구간에는 바꿔 볼 연결이 없습니다. 영상 속 바로잰 12월 6일과 13일 주를 선택하세요.');
}
