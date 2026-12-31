import {sensitivity,checkText,versions} from './sensitivity.mjs';
import {checkLink,checkView} from './check-view.mjs';
import {finding,reportText} from './report.mjs';
import {mappingCSV} from './mapping.mjs';
import {weeklyTools} from './weekly.mjs';
import {prefix as weeklyPrefix} from './follow.mjs';
import {grade, reviewedOn, reviewFor, savedReview} from './verification.mjs';
import {postDiscovery,searchPage} from './search.mjs';
import {summarize, modelName, makeCSV} from './analysis.mjs';
const $ = id => document.getElementById(id);
const boot = JSON.parse($('bootstrap').textContent);
// build.py marks exported pages. They have no server, so nothing may call /api/*.
const isStatic = document.documentElement.hasAttribute('data-static');
const originalCases=boot.snapshot.cases;
const onDiscovery = location.pathname==='/search';
const pairId = new URLSearchParams(location.search).get('pair');
let found = onDiscovery && pairId && history.state?.candidate?.pair===pairId ? history.state.candidate : null;
let initialError='', refreshList;
if(onDiscovery && pairId && !found){
  $('main').textContent='저장된 후보의 4주 답변을 확인하고 있습니다.';
  try{found=await postDiscovery('compare',{pair:pairId});}
  catch(e){initialError=e.message;}
}
if(onDiscovery) window.addEventListener('popstate',()=>{
  const currentPair=new URLSearchParams(location.search).get('pair');
  if(currentPair!==pairId)location.reload();
});
if(found){
  const name=found.item.entities[0].name;
  boot.code='pair_'+found.pair;
  boot.snapshot={weeks:found.weeks,cases:{[boot.code]:found.item},fetchedAt:found.fetchedAt};
  boot.meta[boot.code]={name,kind:found.kind,category:found.category,categoryName:found.kind,evidence:found.reason};
  boot.hasArchive=false;
  document.title=name+' 대조 | 한 기기, 두 이름';
  const footer=document.querySelector('footer a');
  footer.href='https://www.genrank.com/ko-kr/c/'+encodeURIComponent(found.category);
}
const {weeks,cases,fetchedAt}=boot.snapshot;
const key = boot.code;
const item = cases[key], meta = boot.meta[key];
const isHistory = location.pathname === '/history';
const storeKey='oneDevice:decisions:v1';
let storageWarn='이 브라우저에 저장할 수 없습니다. 화면을 떠나기 전에 CSV를 받으세요.';
const root=$('main'), dialog=$('dialog');
const genrank='https://www.genrank.com/ko-kr/';
const esc = v=>String(v??'').replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;').replaceAll("'","&#39;");
const icon=(name,cls='')=>`<svg aria-hidden="true" class="ico ${cls}"><use href="/static/icons.svg#${name}"/></svg>`;
const ext=(url,text,cls='')=>`<a href="${esc(url)}" target="_blank" rel="noopener noreferrer" class="external ${cls}">${esc(text)}${icon('ArrowUpRight')}</a>`;
const qurl=genrank+'q/'+encodeURIComponent(item.slug);
const answerUrl=qurl+'#model-answers';
const source=()=>ext(qurl,'출처: GenRank.com');
const fmtWeek=w=>w.slice(5).replace('-','.');
const separated=ws=>ws.some((w,i)=>i>0&&Date.parse(w)-Date.parse(ws[i-1])!==604800000);
const range=ws=>separated(ws)?ws.map(fmtWeek).join(' · '):ws[0].replaceAll('-','.')+(ws.length>1?' – '+(ws[0].slice(0,4)===ws.at(-1).slice(0,4)?fmtWeek(ws.at(-1)):ws.at(-1).replaceAll('-','.')):' 주');
const timestamp=t=>new Intl.DateTimeFormat('ko-KR',{timeZone:'Asia/Seoul',year:'numeric',month:'short',day:'numeric',hour:'2-digit',minute:'2-digit',hourCycle:'h23'}).format(new Date(t));
const percent=(n,t)=>t?(100*n/t).toFixed(1)+'%':'—';
const decisionLabels={same:'동일 기기',different:'다른 기기',hold:'판정 보류'};
const demoIcons={baro:'Disc3',hfs:'Thermometer',alcon:'Eye'};
const isPair = code => /^pair_[a-f0-9]{24}$/.test(code);
const caseName = r => isPair(r.key)?r.data.entities[0].name:boot.meta[r.key].name;
const recordLink = r => isPair(r.key)?genrank+'e/'+encodeURIComponent(r.data.entities[0].slug):boot.meta[r.key].link;
const decisionIcons={same:'GitMerge',different:'Split',hold:'Pause'};
const idsAll=item.entities.map(e=>e.id);
const entity=id=>item.entities.find(e=>e.id===id);
const base=idsAll[0];
// Exported pages are folders, so their addresses end with a slash.
const edition=isStatic?'/':'';
const viewPath=(k,frozen)=>(frozen?'/demo/'+k:'/review/'+k)+edition;
if(isStatic&&!boot.frozen&&location.pathname.startsWith('/review/')&&new URLSearchParams(location.search).get('edition')==='demo'){
  location.replace(viewPath(key,true)+location.hash);
}
const deviceRoute=decodeURIComponent(location.pathname.split('/devices/')[1]||'').replace('/','');
const category=meta.category||'products-health-monitors';
const categoryName=meta.categoryName||'가정용 건강 측정기기';
const heading=location.pathname.startsWith('/categories/')?categoryName:location.pathname.startsWith('/questions/')?item.question:deviceRoute?entity(deviceRoute)?.name:'동일 기기 판정';
const routeFor=k=>viewPath(k,boot.frozen);
// Ignore damaged or unrelated browser records before building links, totals or forms.
function validRecord(r){
  try {
    if(r?.v!==1 || !(isPair(r.key)||Object.hasOwn(demoIcons,r.key)) || !Object.hasOwn(decisionLabels,r.decision)
       || !/^[0-9a-f-]{36}$/.test(r.uid) || !Number.isFinite(Date.parse(r.time))
       || typeof r.note!=='string'||typeof r.common!=='boolean'||!/^[a-zA-Z0-9_-]+$/.test(r.data.slug)) return false;
    if(typeof r.key!=='string'||typeof r.decision!=='string'||typeof r.uid!=='string'||
       typeof r.data.question!=='string'||!Array.isArray(r.data.responses)||!Array.isArray(r.data.entities))return false;
    if(isPair(r.key) && (r.data.entities.length!==2||!r.match||r.ids.length!==2
      ||typeof r.match.reason!=='string'||typeof r.match.kind!=='string'))return false;
    if(new Set(r.weeks).size!==r.weeks.length||new Set(r.ids).size!==r.ids.length||
       !r.data.entities.every(e=>typeof e.slug==='string'&&typeof e.id==='string')||
       !r.data.responses.every(a=>typeof a.model==='string'&&typeof a.version==='string'
          &&['ok','empty','failed'].includes(a.status)&&Array.isArray(a.ids)))return false;
    if(!r.weeks.length||!Array.isArray(r.ids)||r.ids[0]!==r.data.entities[0].id
       ||!r.weeks.every(w=>/^\d{4}-\d{2}-\d{2}$/.test(w) && r.data.responses.some(a=>a.week===w))
       ||!r.data.entities.every(e=>/^[\w-]+$/.test(e.id)&&typeof e.name==='string')) return false;
    summarize(r.data,r.weeks,r.ids,r.common);
    return true;
  }catch{return false;}
}
let volatile=false;
function readRecords(){
  let saved;
  try { saved=localStorage.getItem(storeKey); }
  catch {volatile=true;return [];}
  let values;
  try { values=JSON.parse(saved??'[]'); }catch {values=null;}
  const valid=Array.isArray(values)?values.filter(validRecord):[];
  if(!Array.isArray(values)||valid.length!==values.length||new Set(valid.map(r=>r.uid)).size!==valid.length){
    volatile=true;
    storageWarn='일부 판정 기록이 손상되어 원래 저장본을 보호합니다. 새 판정은 화면을 떠나기 전에 CSV로 받으세요.';
  }
  return valid;
}
let records=readRecords();
const digest = data=>JSON.stringify([data.slug,data.question,data.entities.map(e=>[e.id,e.name]),data.responses.map(r=>[r.week,r.model,r.version,r.status,r.ids])]);
const applies = r=>r.key===key && digest(r.data)===digest(item);
const directAudit=location.hash==='#cross-check';
const directReview=directAudit||location.hash==='#weekly-review';
// A shared view starts from the same input for every reader, without deleting saved decisions.
let freshView=boot.frozen||directReview;
const last=freshView?undefined:records.find(applies);
let selected=last?.ids.filter(x=>idsAll.includes(x)) || [...idsAll];
let ws=last?.weeks||[...weeks], common=last?.common||false;
let note=last?.note||'', memoOpen=!!note;
let expanded=new Set(deviceRoute?[deviceRoute]:[]), dataWeek='all', viewRows='mentions', evidenceOpen=false;
let notice=boot.note, alertTimer;
let inspectOpen=false, axis='week', criterion, tracedModel='', fromCheck=false;
function audit(s){return sensitivity(s,current()?.decision,criterion);}
function goTo(el,block='start'){
 if(!el)return;
 if(!el.matches('button'))el.tabIndex=-1;
 el.focus({preventScroll:true});el.scrollIntoView({block});
}
function analysisNote(s){
 const list=versions(s);
 return list.length>1?'측정 방법이 v'+list.join(' → v')+'로 바뀌었습니다. 주별 차이의 원인은 단정할 수 없습니다.':
   list.length?'측정 방법 v'+list[0]:'측정 방법 버전 미확인';
}
function current(){
  if(freshView)return;
  return records.find(r=>applies(r) && r.ids.join()===selected.join() && r.weeks.join()===ws.join() && common===r.common && r.note===note.trim());
}
function persist(added,removed){
  // Read the latest list immediately before a write. Keep other tabs' decisions.
  const latest=volatile ? records : readRecords();
  const before=volatile ? records : latest;
  const next=added ? [added,...before] : before.filter(r=>r.uid!==removed);
  if(volatile){records=next;return;}
  try {localStorage.setItem(storeKey,JSON.stringify(next));records=next;}
  catch{
    if(!added){speak('기록을 변경하지 못했습니다. 저장 공간과 권한을 확인하세요.');return false;}
    records=next;volatile=true;
    storageWarn='저장 공간이나 권한이 부족합니다. 이번 판정은 화면을 떠나기 전에 CSV로 받으세요.';
  }
  if(removed&&!volatile){try{localStorage.removeItem(weeklyPrefix+removed);}catch{speak('이 판정의 주간 기록을 지우지 못했습니다.');}}
  return true;
}
function speak(text){
  clearTimeout(alertTimer);
  $('toast').hidden=false; $('toast').textContent=text;
  alertTimer=setTimeout(()=>$('toast').hidden=true,3600);
}
function modal(title,body,wide=false){
  dialog.className=wide?'wide':'';
  dialog.innerHTML=`<div class="dialog-title"><h2 id="dialogTitle">${esc(title)}</h2><button class="square" data-action="close" aria-label="닫기">${icon('X')}</button></div><div class="dialog-body">${body}</div>`;
  if(!dialog.open)dialog.showModal();
  dialog.scrollTop=0;
}
dialog.addEventListener('click',event=>{if(event.target===dialog){
  const rect=dialog.getBoundingClientRect();if(event.clientX<rect.left||event.clientX>rect.right||event.clientY<rect.top||event.clientY>rect.bottom)dialog.close();
}});
function top(){
  $('navReview').classList.toggle('active',!isHistory&&!onDiscovery);
  $('navSearch')?.classList.toggle('active',onDiscovery);
  $('navHistory').classList.toggle('active',isHistory);
  $(isHistory?'navHistory':onDiscovery?'navSearch':'navReview').setAttribute('aria-current','page');
  $('badge').textContent=records.length; $('badge').hidden=!records.length;
  if(isStatic)return;
  $('syncLabel').textContent=boot.hasKey?'GenRank API':'저장된 데이터';
  $('sync').title='데이터 확인 및 새로고침';
  $('sync').setAttribute('aria-label','GenRank API 데이터 확인 및 새로고침');
  $('sync').classList.toggle('offline',!boot.hasKey||!!notice);
}
function editionSwitch(){
 if(found)return '';
 const rows=item.responses, count=status=>rows.filter(r=>r.status===status).length;
 const stale=!boot.frozen&&Date.now()-Date.parse(weeks.at(-1))>13*86400000;
 const failed=count('failed'),empty=count('empty');
 const state=boot.frozen?'영상 속 자료':stale?'이전 수집본':'최근 수집본';
 return `<div class="edition-switch"><div>
   <strong>${state}</strong> <span>유효 답변 ${count('ok')}건</span>
   <button class="plain" data-action="collection">수집 내역 ${icon('Info')}</button>
   ${failed+empty?`<span class="edition-warn">실패 ${failed}건 · 빈 답변 ${empty}건 제외</span>`:''}
   </div><div>
   <button class="plain" data-action="try-audit">${icon('Microscope')}노트북 검산</button>
   <a href="${viewPath(key,!boot.frozen)}">${boot.frozen?'최근 자료 보기':'영상 속 4주 보기'}${icon('ArrowRight')}</a></div></div>
   ${stale?`<p class="notice">${icon('Info')}마지막 측정 주 이후 자료가 아직 없습니다. ${timestamp(fetchedAt)}에 받은 답변을 표시합니다. <button class="plain" data-action="recheck">다시 확인</button></p>`:''}`;
}
function headingBlock(){
 return `<div class="page-title"><div><h1>${esc(heading)}</h1>
 <p>${found?'검색한 두 등록명의 근거와 실제 답변을 확인한 뒤 판정하세요.':'의료 AI 주간 보고서를 쓰기 전, 기기 이름과 언급한 AI가 어떻게 바뀌었는지 확인하세요.'}</p></div>
 <div class="tools"><button class="btn date-btn" data-action="dates">${icon('CalendarDays')}${range(ws)}${icon('ChevronDown')}</button>
 <button class="btn primary" data-action="export">${icon('Download')}CSV 내보내기</button></div></div>
 ${editionSwitch()}
 ${[notice,volatile?storageWarn:''].filter(Boolean).map(t=>`<div class="notice">${icon('Info')}${esc(t)}</div>`).join('')}`;
}
function tabs(){
  if(found)return `<div class="case-tabs from-search"><button data-action="back-search">${icon('ChevronLeft')}검색 결과</button><span>${esc(found.kind)}</span></div>`;
  return `<div class="case-tabs demo-tabs" role="navigation" aria-label="판정 사례">${Object.entries(boot.meta).map(([k,m])=>
    `<a href="${routeFor(k)}" class="${key===k?'on':''}" ${key===k?'aria-current="page"':''}>${icon(demoIcons[k])}${esc(m.name)}</a>`).join('')}</div>`;
}
const review=reviewFor(item.slug,item.entities);
const holdDemo=review?.status==='hold';
const comparePair=!!found||holdDemo;
const primaryDecision=choice=>holdDemo ? (choice==='hold'?'hold-action':'') : !review&&choice==='same'?'primary':'';
const reviewDate=reviewedOn.replaceAll('-','.');
function reviewDetail(check) {
  if(!check)return '';
  return `<section class="checked-detail" aria-label="제품 자료 대조">
    <div class="check-meta"><span class="tag proof-${check.status}">${grade[check.status]}</span><span>${reviewDate} 검토</span></div>
    <h3>${esc(check.model)}</h3><p>${esc(check.summary)}</p>
    <p class="check-limit"><strong>판정 시 주의점</strong>${esc(check.caution)}</p>
    <h3>근거 자료 <small>새 탭에서 열기</small></h3>
    <ul class="source-list">${check.sources.map(s=>`<li><span>${esc(s.type)}</span>${ext(s.url,s.title)}</li>`).join('')}</ul>
    <h3>GenRank 답변에서 확인한 표기</h3>
    <p>${esc(check.context)}</p>
    <small>2026.11.29 – 12.20 시작 주의 답변을 대조했습니다. 현재 선택한 기간과 다를 수 있습니다. AI 답변은 등록명이 가리키는 제품을 찾는 데만 사용했습니다.</small>
  </section>`;
}
function device(){
  if(found && review){
    const first=review.sources[0];
    return `<section class="match-proof checked-card proof-${review.status}" aria-label="제품 자료 대조">
      <div class="check-meta"><span class="tag proof-${review.status}">${grade[review.status]}</span><span>${reviewDate} 검토</span></div>
      <h2>${esc(review.model)}</h2><p>${esc(review.summary)}</p>
      <div class="check-links"><button class="evidence-link" data-action="match-proof">${icon('BookOpen')}근거와 출처 ${review.sources.length}건${icon('ChevronRight')}</button>
        ${ext(first.url,first.title)}</div>
    </section>`;
  }
  if(found)return `<div class="match-proof"><div>${icon('ScanLine')}<h2>${found.level==='strong'?'모델 코드 일치':found.level==='review'?'표기 유사':'직접 선택한 등록명'}</h2></div>
  <p>${esc(found.reason)}</p>
  <button class="evidence-link" data-action="match-proof">${icon('FileText')}두 등록명 근거 확인${icon('ChevronRight')}</button></div>`;
  return `<div class="product"><div class="product-copy"><h2>${esc(meta.name)}</h2><span>${esc(meta.kind)}</span>
  ${holdDemo?`<button class="evidence-link" data-action="match-proof">${icon('BookOpen')}근거와 출처 ${review.sources.length}건${icon('ChevronRight')}</button>`:
   `<button class="evidence-link" data-action="product">${icon('FileText')}제품 근거 확인${icon('ChevronRight')}</button>`}</div>
  <div class="art"><img src="/static/${meta.picture}.svg" alt="${esc(meta.kind)} 예시 일러스트" width="220" height="180"/><i></i><i></i></div></div>
  ${holdDemo?`<div class="hold-guidance">${icon('Pause')}<div><strong>판정 보류 권장</strong><p>같은 제품군이지만 두 이름만으로는 기본형, 난시용, 다초점용 중 어느 렌즈인지 알 수 없습니다.</p></div></div>`:''}`;
}
function namesBlock(){
  const all=summarize(item,ws,idsAll,common);
  return `<div class="name-list"><div class="name-heading"><h3>비교할 등록명</h3><span>언급된 답변 수</span></div>
   ${item.entities.map((e,i)=>{
     const isOpen=expanded.has(e.id), checked=selected.includes(e.id);
     return `<div class="name-row ${checked?'':'off'}">
       <label class="toggle" title="${i?'비교 대상 선택':'첫 등록명을 기준으로 비교합니다'}"><input type="checkbox" aria-label="${esc(e.name)} 비교" value="${esc(e.id)}" data-select ${checked?'checked':''} ${i===0?'disabled':''}><span>${icon('Check')}</span></label>
       <button data-action="expand" data-val="${esc(e.id)}" class="expand" aria-expanded="${isOpen}"><span class="name-wrap"><span class="name-text">${esc(e.name)}${i===0?'<em>기준</em>':''}</span>
       <span class="eid">ID ${esc(e.id.slice(0,8))}</span></span>
       <span class="num">${all.total.counts[e.id]}<small>건</small></span>${icon(isOpen?'ChevronUp':'ChevronDown')}</button>
     </div>${isOpen?`<div class="aliases"><span>제품 ID</span><button class="copy" data-action="copy" data-val="${esc(e.id)}">${esc(e.id)} ${icon('Copy')}</button>
      <span>등록 별칭</span><div>${esc(e.aliases.join(' · ')||(found?'현재 조회한 별칭이 없습니다':'등록된 별칭 없음'))}</div>
      ${ext(genrank+'e/'+encodeURIComponent(e.slug),'GenRank.com에서 확인')}</div>`:''}`;
   }).join('')}</div>`;
}
function decisions(s){
 const record=current(), can=selected.length>=2 && s.total.valid>0 && !selected.some(id=>s.total.counts[id]===0);
 return `<div class="decisions"><div class="sectionhead">
 <h3>${record?'저장한 판정':'같은 기기인가요?'}</h3>
 <button class="plain memo" data-action="memo">${icon('PencilLine')}${memoOpen?'메모 접기':note?'메모 수정':'메모 추가'}</button></div>
 <div class="note" ${memoOpen?'':'hidden'}><textarea id="memo" rows="2" maxlength="350" aria-label="판정 메모" placeholder="판정 근거를 남기세요. 개인 정보는 입력하지 마세요.">${esc(note)}</textarea></div>
 <div class="decide-actions">${Object.entries(decisionLabels).map(([id,label])=>`<button class="btn ${record?(record.decision===id?'chosen':''):primaryDecision(id)}" data-action="decide" data-val="${id}" aria-pressed="${record?.decision===id}" ${selected.length<2||(comparePair&&selected.length!==2)||(!can&&id!=='hold')?'disabled':''}>${icon(record?.decision===id?'Check':decisionIcons[id])}${label}</button>`).join('')}</div>
 ${record?`<div class="undo"><button class="plain report-action" data-action="report" data-val="${record.uid}">${icon('FileText')}보고서 요약</button>${icon('Check')} ${volatile?'현재 화면에만 보관':'이 브라우저에 저장됨'} <button class="plain" data-action="undo" data-val="${record.uid}">${icon('Undo2')}되돌리기</button></div>`:!can?'<p class="save-hint">두 이름 이상을 선택하고, 각 이름이 한 번 이상 등장하는 기간을 고르세요.</p>':`<p class="save-hint">${volatile?'판정 후 CSV로 보관하세요. 이 화면을 떠나면 새 판정이 사라집니다.':'판정을 누르면 이 브라우저에 저장됩니다. 저장 후 보고서 요약을 복사할 수 있습니다.'}</p>`}</div>`;
}
function findingBlock(s,record){
  const {title,detail}=finding(s,record?.decision,holdDemo);
  const extra=s.total.extra;
  const overlaps=s.rows.filter(row=>row.duplicates>0).length;
  const jump=(val,label)=>`<button class="plain" data-action="trace" data-val="${val}">${label}${icon('ChevronRight')}</button>`;
  return `<div class="finding">
    <div class="finding-copy"><strong>${esc(title)}</strong><p>${esc(detail)}</p></div>
    <div class="trace-links">
      ${extra?jump('extra',`추가되는 답변 ${extra}건`):''}
      ${overlaps?jump('overlap',`중복된 답변 ${overlaps}건`):''}
      ${!extra&&!overlaps&&s.total.merged?jump('mentions',`언급한 답변 ${s.total.merged}건`):''}
    </div>
  </div>`;
}
function routeContext(){
  if(location.pathname.startsWith('/questions/')){
    const {total,rows}=summarize(item,ws,idsAll,common);
    const both=rows.filter(r=>r.base&&r.ids.some(id=>id!==base)).length;
    return `<div class="route-summary"><strong>등록 ID별 답변 집계</strong>
     <span>${range(ws)} · 기준명만 ${total.base-both}건 · 비교명만 ${total.extra}건 · 동시 연결 ${both}건 · 미연결 ${total.valid-total.merged}건</span>
     ${ext(qurl,'GenRank.com 질문 보기')}</div>`;
  }
  if(location.pathname.startsWith('/categories/')){
    return `<div class="route-summary">
      ${ext(genrank+'c/'+encodeURIComponent(category),'GenRank.com 분류 보기')}
      ${Object.entries(boot.meta).filter(([,m])=>m.category===category).map(([code,m])=>
       `<a href="${routeFor(code)}">${esc(m.name)} 판정 ${icon('ArrowRight')}</a>`).join('')}
    </div>`;
  }
  if(deviceRoute){
    const e=entity(deviceRoute);
    if(!e)return '';
    const t=summarize(item,ws,[e.id],common).total;
    return `<div class="route-summary"><strong>이 등록명이 등장한 답변</strong>
      <span>${range(ws)} · ${t.valid}건 중 ${t.base}건</span>
      ${ext(genrank+'e/'+encodeURIComponent(e.slug),'GenRank.com 등록명 보기')}</div>`;
  }
  return '';
}
function chart(s,applied,record){
 let max=Math.max(2,...s.byWeek.map(r=>applied?r.merged:r.base));
 let step=Math.ceil(max/4);max=Math.ceil(max/step)*step;
 const topNum=applied?(!record?'통합 가정':'통합 후'):'판정 후';
 return `<div class="sectionhead chart-head"><h3>주별 언급 수</h3><div class="legend"><span>기준 ID</span><span>${topNum}</span></div></div>
 <div class="chart" role="group" aria-label="주별 언급 수 비교, 막대를 누르면 해당 주의 응답을 볼 수 있습니다">
 ${Array.from({length:1+max/step},(_,i)=>`<div aria-hidden="true" class="guide" style="bottom:${i*step/max*100}%"><span>${i*step}</span></div>`).join('')}
 <div class="groups">${s.byWeek.map(r=>{
   const n=applied?r.merged:r.base;
   return `<button type="button" class="group" title="${r.week} · 유효 응답 ${r.valid}건" data-action="week" data-val="${r.week}" aria-label="${r.week} 기준 ${r.base}건, ${topNum} ${n}건. 응답 보기">
     <span class="bar" style="height:${r.base/max*100}%"><b>${r.base}</b></span><span class="bar after" style="height:${n/max*100}%"><b>${n}</b></span>
     <span class="weekname">${fmtWeek(r.week)}</span></button>`;
 }).join('')}</div></div>`;
}
function comparison(s){
 const record=current(), t=s.total, apply=!record||record.decision==='same', after=apply?t.merged:t.base;
 const delta=after-t.base;
 return `<section class="panel results" aria-labelledby="compare">
 <div class="sectionhead"><h2 id="compare">통합 전후 비교</h2><span class="tag ${record?'done':''}">${record?decisionLabels[record.decision]:'미리보기'}</span></div>
 <div class="total-label"><span>유효 답변 ${t.valid}건 기준</span><button class="plain filter" data-action="scope">${common?'공통 AI만':'전체 AI'}${icon('ChevronDown')}</button></div>
 <div class="numbers"><div><span>통합 전</span><div><b>${t.base}</b>건</div><small>${percent(t.base,t.valid)}</small></div>
 <div class="change">${icon('MoveRight')}<strong>${delta?'+'+delta+'건':'변동 없음'}</strong></div>
 <div class="teal"><span>${apply?(!record?'통합 가정':'통합 후'):'판정 후'}</span><div><b>${after}</b>건</div><small>${percent(after,t.valid)}</small></div></div>
 ${findingBlock(s,record)}${checkLink(audit(s),inspectOpen,icon,esc)}${chart(s,apply,record)}
 <div class="citation"><span>${range(ws)} · ${source()}</span><button class="plain" data-action="sources">${icon('Link2')}원문·출처</button><button class="plain" data-action="method">${icon('Info')}집계 방법</button></div></section>`;
}

function reviewFoot(s){
  const t=s.total, r=current(), after=!r||r.decision==='same'?t.merged:t.base;
  const confirmed=!!r;
  const summary=finding(s,r?.decision,holdDemo);
  return `<div class="review-foot">
    <div class="review-source"><span>분석한 질문</span>${ext(qurl,item.question)}<button class="plain" data-action="sources">${icon('Link2')}원문·출처</button></div>
    <span class="scope-stamp">${range(ws)} · ${selected.length}개 ID 선택</span>
    <button class="mobile-compare" data-action="jump-results">
      <strong>${esc(summary.title)}</strong>
      <span>${confirmed?'판정 결과':'통합 가정'} ${percent(t.base,t.valid)} → ${percent(after,t.valid)} ${icon('ChevronDown')}</span>
    </button>
    <span class="foot-source"><span>${range(ws)}</span>${source()}</span></div>`;
}
const rowFilters={
  mentions:['언급한 답변',r=>r.merged],
  extra:['추가되는 답변',r=>r.merged&&!r.base],
  overlap:['중복된 답변',r=>r.duplicates>0],
  all:['모든 유효 답변',()=>true],
};
function evidence(s){
 const list=s.rows.filter(r=>(!tracedModel||r.model===tracedModel)&&(dataWeek==='all'||r.week===dataWeek)&&rowFilters[viewRows][1](r));
 const label=selected.map(entity);
 const cell=e=>`<a class="entity-ref" href="${found||boot.frozen?genrank+'e/'+encodeURIComponent(e.slug):'/devices/'+encodeURIComponent(e.id)+edition}" target="_blank" rel="noopener noreferrer">${esc(e.name)} <small>${esc(e.id.slice(0,8))}</small>${icon('ArrowUpRight')}</a>`;
 const explain={
   mentions:'선택한 이름이 하나라도 등장한 답변입니다.',
   extra:'기준 이름은 없고 비교 이름만 있는 답변입니다. 동일 기기로 판정할 때만 집계에 추가됩니다.',
   overlap:'한 답변에 두 개 이상의 ID가 연결됐습니다. 통합하면 답변당 한 건으로 셉니다.',
   all:'선택한 범위에서 정상적으로 수집된 답변입니다.'
 };
 return `<section class="panel details" id="details">
 <div class="sectionhead"><h2>AI 답변별 근거</h2><button class="plain" data-action="toggle-evidence" aria-expanded="${evidenceOpen}">${evidenceOpen?'접기':'상세 보기'}${icon(evidenceOpen?'ChevronUp':'ChevronDown')}</button></div>
 <div class="question">${ext(qurl,item.question)}<span>${range(ws)} ${source()}</span></div>
 <div class="origin-tools">${ext(answerUrl,'GenRank AI별 답변')}<button class="plain" data-action="sources">${icon('Link2')}원문이 안 열리나요?</button></div>
 <div ${evidenceOpen?'':'hidden'}>
 <div class="evidence-tools"><label>측정 주 <select id="eweek"><option value="all">전체 기간</option>${ws.map(w=>`<option value="${w}" ${w===dataWeek?'selected':''}>${w}</option>`).join('')}</select></label>
 <label>답변 구분 <select id="matches">${Object.entries(rowFilters).map(([v,[name]])=>`<option value="${v}" ${v===viewRows?'selected':''}>${name}</option>`).join('')}</select></label>
 <label>AI 서비스 <select id="emodel"><option value="">전체 AI</option>${[...new Set(s.rows.map(r=>r.model))].map(id=>`<option value="${esc(id)}" ${tracedModel===id?'selected':''}>${esc(modelName(id))}</option>`).join('')}</select></label>
 <span role="status">${list.length}건</span></div>
 ${fromCheck&&inspectOpen?`<button class="plain check-return" data-action="go-check">${icon('ChevronUp')}제외한 답변 확인 중 · 결론 점검으로</button>`:''}
 <p class="method-note">${esc(analysisNote(s))}</p>
 <p class="filter-explainer">${explain[viewRows]} 기준 ID와 통합 가정의 1은 포함, 0은 제외를 뜻합니다.</p>
 <div class="rawtable"><table><thead><tr><th>측정 주</th><th>AI 서비스</th><th>등록명과 ID</th><th>기준 ID</th><th>통합 가정</th></tr></thead>
 <tbody>${list.map(r=>`<tr><td>${esc(r.week)} <small>v${esc(r.version||'—')}</small></td><td>${esc(modelName(r.model))}</td><td>${label.filter(e=>r.ids.includes(e.id)).map(cell).join(' ')||'언급 없음'}${r.duplicates?` <em>중복 −${r.duplicates}</em>`:''}</td><td><span class="cell-label">기준 ID</span>${+r.base}</td><td><span class="cell-label">통합 가정</span>${+r.merged}</td></tr>`).join('')||'<tr><td colspan="5">이 조건에 해당하는 답변이 없습니다. 측정 주나 답변 구분을 바꿔 보세요.</td></tr>'}</tbody></table></div>
 <div class="evidence-return"><button class="plain" data-action="return-review">${icon('ChevronUp')}판정으로 돌아가기</button>
 ${ext(answerUrl,'GenRank.com 질문과 답변 보기')}</div>
 <div class="related"><a href="${found||boot.frozen?qurl:'/questions/'+encodeURIComponent(item.slug)+edition}">질문별 보기 ${icon('ArrowRight')}</a><a href="${found?'/search':boot.frozen?genrank+'c/'+encodeURIComponent(category):'/categories/'+category+edition}">${found?'다른 기기 검색':esc(categoryName)} ${icon('ArrowRight')}</a></div></div></section>`;
}
const weekly=weeklyTools({esc,icon,ext,genrank,downloadCSV,downloadFile,postDiscovery:isStatic?null:postDiscovery,goTo,speak,records:()=>records,cases:{...originalCases,...cases},blocked:()=>volatile,exampleURL:viewPath('baro',true)+'#cross-check'});
function weeklyContext(){
 const record=current();
 return {item,ids:selected,dates:ws,record,decision:record?.decision||(holdDemo||selected.length<2?'hold':'same')};
}
function historyView(){
return `<div class="page-title"><div><h1>판정 기록</h1><p>이 브라우저에 저장한 판정과 당시의 측정 자료를 다시 확인하세요.</p></div><a class="btn primary" href="/review/baro">판정 작업대${icon('ArrowRight')}</a></div>
${weekly.mounts(null)}
<section class="panel history">${records.some(r=>r.ids.length>1)?`<div class="map-bar"><div><h2>연구용 판정 대조표</h2><p>등록명별 원본 ID와 판정에 따른 집계용 ID를 한 파일로 받으세요.</p></div>
 <button class="btn" data-action="mapping">${icon('Download')}대조표 CSV</button></div>`:''}${records.length?records.map(r=>{
 const t=summarize(r.data,r.weeks,r.ids,r.common).total;
 return `<article><div><span class="tag">${decisionLabels[r.decision]}</span><h2>${esc(caseName(r))}</h2>${r.match?`<p class="second-name">대조 대상 · ${esc(r.data.entities[1].name)}</p>`:''}
 <p>${range(r.weeks)} · ${r.common?'공통 AI':'전체 AI'} · ${t.base}건 → ${r.decision==='same'?t.merged:t.base}건 / ${t.valid}건</p>
 <p class="fine">${timestamp(r.time)} 저장 · ${ext(genrank+'q/'+encodeURIComponent(r.data.slug),'출처: GenRank.com')}</p>
 ${r.note?`<p class="histmemo">${esc(r.note)}</p>`:''}<div id="wk-actions-${r.uid}">${weekly.shortcuts(r)}</div></div>
 <div class="rowtools"><button class="btn" data-action="report" data-val="${r.uid}">${icon('FileText')}보고서 요약</button><button data-action="open-record" data-val="${r.uid}" class="btn">판정 상세</button><button class="btn" data-action="record-csv" data-val="${r.uid}">${icon('Download')}CSV</button></div></article>`;
}).join(''):`<div class="empty">${icon('ClipboardList')}<h2>아직 저장한 판정이 없습니다</h2><p>기기명을 비교하고 판정을 선택하면 기록이 남습니다.</p><a class="btn primary" href="/review/baro">첫 판정 시작</a></div>`}</section>`;
}
function render(target){
 top();
 if(isHistory){root.innerHTML=(volatile?`<div class="notice">${esc(storageWarn)}</div>`:'')+historyView();return;}
 if(onDiscovery&&!found){
   if(refreshList)refreshList();
   else refreshList=searchPage({root,icon,esc,ext,genrank,modal,range,records:()=>records,decisionLabels,initialError});
   return;
 }
 const s=summarize(item,ws,selected,common);
 root.innerHTML=headingBlock()+routeContext()+`<div id="wk-resume">${boot.frozen?'':weekly.reminder()}</div>`+weekly.mounts(weeklyContext())+`<div class="workspace"><section class="panel review" aria-label="이름 대조">${tabs()}${device()}${reviewFoot(s)}${namesBlock()}${decisions(s)}</section>${comparison(s)}</div>
 ${inspectOpen&&s.total.valid?checkView(s,audit(s),axis,range(ws)+' · '+(common?'공통 AI':'전체 AI'),source(),icon,esc):'<div id="check" hidden></div>'}
 ${evidence(s)}
 <div class="mobile-tools" role="group" aria-label="작업대 바로가기">
 <button data-action="go-weekly">${icon('GitFork')}주간 변화</button>
 <button data-action="return-review">${icon('GitMerge')}판정</button>
 <button data-action="jump-results">${icon('ChartNoAxesColumn')}비교</button>
 <button data-action="go-check" ${s.total.valid?'':'disabled'}>${icon('Microscope')}결론 점검</button>
 <button data-action="go-evidence">${icon('Table2')}답변 근거</button></div>`;
 if(target)root.querySelector(target)?.focus({preventScroll:true});
 requestAnimationFrame(highlightSection);
}
function highlightSection(){
 const tools=root.querySelector('.mobile-tools');
 if(!tools||!tools.offsetHeight)return;
 const threshold=window.innerHeight*.34;
 const visible=sel=>{const el=root.querySelector(sel);return el&&el.offsetHeight&&el.getBoundingClientRect().top<=threshold;};
 const here=visible('#details')?'go-evidence':visible('#check')?'go-check':visible('.results')?'jump-results':visible('.review')?'return-review':root.querySelector('.wk-panel')?'go-weekly':'return-review';
 for(const button of tools.querySelectorAll('button')){
   const active=String(button.dataset.action===here);
   if(button.getAttribute('aria-current')!==active)button.setAttribute('aria-current',active);
 }
}
window.addEventListener('scroll',highlightSection,{passive:true});
window.addEventListener('resize',highlightSection);
function method(){
 modal('집계 방법',`<h3>질문 하나에 대한 답변을 셉니다</h3><p>기준 ID를 언급한 답변 수와 선택한 ID 중 하나 이상을 언급한 답변 수를 비교합니다. 같은 주에 같은 AI가 두 ID를 모두 언급해도 한 건으로 셉니다.</p>
 <h3>주마다 참여한 AI가 다를 수 있습니다</h3><p>‘전체 AI’는 각 주의 정상 답변을 모두 포함합니다. ‘공통 AI만’은 선택한 모든 주에 정상 답변을 제공한 서비스만 셉니다. 응답이 비어 있거나 실패한 경우에는 분모에서도 제외합니다.</p>
 <h3>판정은 원자료를 바꾸지 않습니다</h3><p>‘동일 기기’로 판정하면 선택한 이름을 합산합니다. ‘다른 기기’와 ‘판정 보류’는 기준 ID의 집계를 유지합니다. CSV에 통합 가정과 판정 후 수치를 구분했습니다.</p>
 <p>GenRank.com의 가중 순위와 별개로 계산한 연구용 언급 수입니다. 기기 성능을 비교할 수 없습니다.</p>
 <p><a href="/genrank-api">GenRank API 검증 기록 · 혈압계 4주</a></p>${ext('https://www.genrank.com/data/api','GenRank.com API 문서')}`)
}
// Synchronize other tabs and pages restored from the browser's back/forward cache.
function loadChanges(){
  if(volatile)return;
  try{
    const next=readRecords();
    if(volatile){render();return;}
    if(JSON.stringify(records)!==JSON.stringify(next)){
      records=next;
      if(dialog.open)dialog.close();
      render();
    }
  }catch{volatile=true;}
}
window.addEventListener('pageshow',e=>{if(e.persisted)loadChanges();});
window.addEventListener('storage',e=>{if(e.key===storeKey||e.key===null)loadChanges();else if(e.key?.startsWith(weeklyPrefix)&&!volatile)render();});
function save(decision){
 if(!Object.hasOwn(decisionLabels,decision)||selected.length<2||(comparePair&&selected.length!==2))return;
 const r={uid:crypto.randomUUID(),v:1,key,data:item,reviewedOn:holdDemo?reviewedOn:undefined,
   match:found?{reason:found.reason,level:found.level,kind:found.kind,reviewedOn:review?reviewedOn:undefined}:undefined,ids:[...selected],weeks:[...ws],common,note:note.trim(),decision,time:new Date().toISOString(),fetchedAt};
 const restoring=freshView;freshView=false;
 if(current()?.decision===decision){
   if(restoring){render(`[data-val="${decision}"]`);weekly.afterDecision(weeklyContext());}
   speak('같은 내용으로 이미 저장했습니다.');return;
 }
 criterion=undefined;persist(r);render(`[data-val="${decision}"]`);
 weekly.afterDecision(weeklyContext());
 speak(volatile?storageWarn:`‘${decisionLabels[decision]}’ 판정을 저장했습니다.`);
}
function downloadCSV(csv,filename){downloadFile(csv,filename,'text/csv;charset=utf-8','CSV 파일을 만들었습니다.');}
function downloadFile(content,filename,type,message){
 const url=URL.createObjectURL(new Blob([content],{type}));
 const a=document.createElement('a');a.href=url;a.download=filename;
 document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),30000);speak(message);
}
function download(r){
 try{
   const csv=makeCSV(r.data,r.weeks,r.ids,r.common,r.decision,r.note,recordLink(r),r.time,r.match,r.reviewedOn);
   downloadCSV(csv,`${caseName(r).replace(/[^a-z0-9가-힣_-]+/gi,'_').slice(0,52)}_${r.weeks.at(-1)}_${r.decision}.csv`);
 }catch(e){speak(e.message);}
}
function report(r){
 const content=reportText(r,{name:caseName(r),productUrl:recordLink(r),holdDemo:r.key==='alcon'});
 modal('주간 보고서용 요약',`<p>저장한 판정과 측정 범위, 출처를 담았습니다. 개인 메모는 제외했습니다.</p>
   <textarea class="report-text" aria-label="복사할 보고서 내용" id="summaryText" readonly>${esc(content)}</textarea>
   <div class="rowtools"><button class="btn" data-action="record-csv" data-val="${r.uid}">${icon('Download')}답변별 CSV</button>
   <button class="btn primary" data-action="copy-report">${icon('Copy')}요약 복사</button></div>
   <div id="copyStatus" role="status"></div>`,true);
}
function mapping(){
 const count=records.reduce((sum,r)=>sum+Math.max(new Set(r.ids).size-1,0),0);
 modal('판정 대조표 내보내기',`<h3>비교 ID ${count}개 · 기록별로 한 쌍씩</h3>
  <p>질문, 측정 주, AI 범위와 두 등록명의 원래 ID를 함께 저장합니다. ‘동일 기기’로 판정한 쌍에만 같은 집계용 ID를 지정합니다.</p>
  <p>다른 기기와 보류 판정은 각 ID를 유지합니다. 같은 이름에 여러 판정이 있을 수 있으니 분석할 때 기록 UID와 범위를 확인하세요.</p>
  <p>개인 메모와 비교 대상이 없는 판정은 제외합니다.</p>
  <button class="btn primary full" data-action="save-map" ${count?'':'disabled'}>${icon('Download')}대조표 CSV 저장</button>`);
}
function showEvidence(week, filter, model='',viaCheck=false){
 tracedModel=model;fromCheck=viaCheck;
 dataWeek=week;viewRows=filter;evidenceOpen=true;render();
 $('details').scrollIntoView({block:'start'});
 $(model?'emodel':week==='all'?'matches':'eweek').focus({preventScroll:true});
}
function exportCurrent(){
 if(selected.length<2||(comparePair&&selected.length!==2)){speak('비교할 등록명을 하나 더 선택하세요.');return;}
 const r=current();
 if(r){download(r);return;}
 const s=summarize(item,ws,selected,common).total;
 const can=selected.length>=2&&selected.every(id=>s.counts[id]);
 if(!s.valid){speak('내보낼 답변이 없습니다. 기간이나 AI 범위를 바꿔 주세요.');return;}
 modal('판정 후 CSV 내보내기',`<h3>${esc(meta.name)}</h3><p>${range(ws)} · 유효 답변 ${s.valid}건</p><p>판정을 선택하면 기록을 저장하고 CSV를 내보냅니다. 보류한 경우에는 기준 ID 수치를 유지합니다.</p><div class="decide-actions">${Object.keys(decisionLabels).map(d=>`<button class="btn ${primaryDecision(d)}" data-action="export-as" data-val="${d}" ${!can&&d!=='hold'?'disabled':''}>${icon(decisionIcons[d])}${decisionLabels[d]}</button>`).join('')}</div>`)
}
function recordDetail(r){
 const t=summarize(r.data,r.weeks,r.ids,r.common).total;
 modal('판정 상세',`<h3>${esc(caseName(r))} · ${decisionLabels[r.decision]}</h3><p>${range(r.weeks)} · ${r.common?'공통 AI':'전체 AI'} · ${t.valid}건</p>
 ${r.data.entities.filter(e=>r.ids.includes(e.id)).map(e=>`<p><strong>${esc(e.name)}</strong> · ${t.counts[e.id]}건<br><small>${esc(e.id)}</small></p>`).join('')}
 <p>기준 ${t.base}건 · 통합 가정 ${t.merged}건 · 판정 후 ${r.decision==='same'?t.merged:t.base}건</p>
 ${reviewDetail(savedReview(r.data,r.match??r))}
 ${r.match?`<p>${esc(r.match.reason)}</p>${ext(genrank+'e/'+encodeURIComponent(r.data.entities[1].slug),'비교 등록명 확인')}`:''}<p>${esc(r.note||'작성한 메모가 없습니다.')}</p><p>${ext(genrank+'q/'+encodeURIComponent(r.data.slug),'출처: GenRank.com')} · ${ext(recordLink(r),isPair(r.key)?'기준 등록명':'제품 근거')}</p>
 <div class="rowtools"><button class="btn" data-action="delete" data-val="${r.uid}">기록 삭제</button><button class="btn primary" data-action="record-csv" data-val="${r.uid}">${icon('Download')}CSV 내보내기</button></div>`)
}
function dates(){
 modal('측정 주 선택',`<p>GenRank.com의 측정 시작일을 기준으로 비교할 주를 선택하세요.</p>
 <div class="options">${weeks.map(w=>`<label><input type="checkbox" name="date" value="${w}" ${ws.includes(w)?'checked':''}>${w.replaceAll('-','.')} 주<span>정상 답변 ${item.responses.filter(r=>r.week===w&&r.status==='ok').length}건</span></label>`).join('')}</div>
 <div class="rowtools"><button class="btn" data-action="all-dates">전체 선택</button><button class="btn primary" data-action="apply-dates">적용</button></div>
 <p id="dateerr" role="alert"></p>${!found?`<a class="external" href="${viewPath(key,!boot.frozen)}">${boot.frozen?'최근 자료 보기':'영상 속 4주 보기'}${icon('ArrowRight')}</a>`:''}`);
}
function sources(){
 const links=[[qurl,item.question,'질문'],[genrank+'c/'+encodeURIComponent(category),categoryName,'분류'],
   ...item.entities.map(e=>[genrank+'e/'+encodeURIComponent(e.slug),e.name,'등록명'])];
 modal('GenRank 원문과 집계 근거',`<p>403 오류가 나면 주소를 복사해 다른 브라우저에서 열어 보세요. 아래에서 저장된 집계 근거도 볼 수 있습니다.</p>
 <div class="source-rows">${links.map(([url,title,type])=>`<div><div><small>${type}</small>${ext(url,title)}</div>
 <button class="plain" data-action="copy-source" data-val="${esc(url)}" aria-label="${esc(title)} 주소 복사">${icon('Copy')}주소 복사</button></div>`).join('')}</div>
 <div role="status" id="linkStatus"></div>
 <div class="saved-proof"><h3>이 화면의 측정 자료</h3>
 <p>${range(ws)} · ${common?'공통 AI만':'전체 AI'}<br>저장 시각 ${timestamp(fetchedAt)} (한국 시간)</p>
 <p>이 앱은 AI별 유효 답변을 주마다 한 번씩 셉니다. 원문 순위표와 분모가 다를 수 있습니다. 저장 자료에는 등록 ID와 측정 버전만 있고 답변 전문은 없습니다.</p>
 <button data-action="saved-evidence" class="btn primary full">${icon('Table2')}저장된 답변별 근거 보기</button></div>`,true);
}
async function copySource(btn){
 const status=$('linkStatus');
 try{await navigator.clipboard.writeText(btn.dataset.val);status.textContent='원문 주소를 복사했습니다.';}
 catch{status.innerHTML='<label>이 주소를 직접 복사하세요<input aria-label="복사할 원문 주소" readonly></label>';const field=status.querySelector('input');field.value=btn.dataset.val;field.focus();field.select();}
}
function apiInfo(){
 modal('GenRank API 데이터',`<p>${boot.hasKey?'이 컴퓨터의 서버에서만 API 키를 사용합니다.':'저장된 실측 자료를 사용하고 있습니다. 새 자료를 받으려면 서버에 API 키를 설정해 주세요.'}</p>
 <div class="data-lines"><div>조회한 주<span>${range(weeks)}</span></div><div>자료 저장<span>${timestamp(fetchedAt)}</span></div><div>최근 확인<span id="checkedAt">${timestamp(boot.checked)}</span></div></div>
 <p>한국어 전국 지수에서 측정이 끝난 최근 4주를 사용합니다. 새 주가 완료되면 캐시를 갱신합니다. 시간은 한국 기준입니다.</p>
 <p id="syncmsg" role="status">${esc(notice)}</p><button class="btn primary full" id="syncNow" data-action="refresh" ${boot.hasKey?'':'disabled'}>${icon('RefreshCw')}새 데이터 확인</button>`)
}
async function refreshNow(){
 const btn=$('syncNow'), msg=$('syncmsg');btn.disabled=true;btn.classList.add('busy');msg.textContent='새로 측정된 주가 있는지 확인하고 있습니다.';
 const timer=setTimeout(()=>msg.textContent='응답을 기다리고 있습니다. 창을 닫아도 기존 분석은 유지됩니다.',4000);
 try{
 const res=await fetch('/api/refresh',{signal:AbortSignal.timeout(65000),method:'POST',headers:{'X-Local-Review':'refresh'}});
 const body=await res.json();
 if(!res.ok)throw new Error(body.error||'갱신에 실패했습니다.');
 boot.checked=body.checked;
 if($('checkedAt'))$('checkedAt').textContent=timestamp(body.checked);
 notice='';top();
 if(body.updated||body.end!==weeks.at(-1)){
 msg.textContent='새 자료를 받았습니다. 저장하지 않은 메모를 확인한 뒤 최신 자료를 여세요.';
 btn.outerHTML=`<a class="btn primary full" href="${onDiscovery?'/search':'/review/'+key}">최신 자료 열기</a>`;
 if(!dialog.open)speak('새 데이터를 받았습니다. 페이지를 다시 열면 반영됩니다.');
 }else{ msg.textContent='새로 완료된 주가 없습니다. 현재 자료가 최신입니다.'; }
 }catch(e){ notice=(e.name==='TimeoutError'?'시간 내에 응답을 받지 못했습니다. 잠시 후 다시 확인해 주세요.':e instanceof SyntaxError?'응답 형식을 확인할 수 없습니다. 다시 시도해 주세요.':e instanceof TypeError?'서버에 연결할 수 없습니다. 로컬 서버가 실행 중인지 확인해 주세요.':e.message);msg.textContent=notice+' 기존 자료는 유지됩니다.';top(); }
 finally{clearTimeout(timer);btn.disabled=false;btn.classList.remove('busy');}
}

$('method').onclick=method;
if(isStatic){
  $('sync')?.remove();
}else $('sync').onclick=apiInfo;
$('help').onclick=()=>modal('판정 작업대 이용 안내',`<h3>1. 제품 이름을 대조하세요</h3><p>${isStatic?'':'‘기기 검색’에서 이름이나 모델 번호를 입력해 후보를 찾습니다. '}의료기기 언급을 집계할 때 같은 모델의 표기가 달라 생기는 차이를 검토하는 도구입니다. 판정 작업대에서 바로잰, 휴비딕, 알콘 중 하나를 고르세요. 제품 근거와 등록명 옆 화살표를 눌러 ID와 별칭을 확인하세요.</p><h3>2. 결론을 점검하세요</h3><p>‘결론 점검’에서 한 주 또는 AI 한 곳을 뺐을 때 과반이나 중복 여부가 달라지는지 확인하세요. ‘변경’ 행을 누르면 제외한 답변을 볼 수 있습니다.</p><p>기준 ID는 고정입니다. 비교할 이름을 선택하거나 그래프의 주차를 눌러 어떤 답변이 달라지는지 살펴보세요.</p><h3>3. 판정을 선택하고 내보내세요</h3><p>버튼을 누르는 즉시 이 브라우저에 판정이 저장됩니다. 메모를 추가하거나 범위를 바꾼 뒤에는 판정을 다시 선택하세요. 저장 후 ‘보고서 요약’으로 결론과 출처를 복사하세요. ‘판정 기록’에서는 분석에 쓸 ID 대조표도 받을 수 있습니다.</p><h3>4. 다음 주에도 같은 질문을 확인하세요</h3><p>‘AI별 대조’에서 두 주와 질문을 정하세요. ‘판정하고 추적하기’로 제품 근거를 확인하고 판정한 뒤 비교를 저장하세요. ‘판정 기록’에서 ‘추적 이어보기’를 누르면 같은 질문으로 다음 주를 검토할 수 있습니다. 새 데이터는 직접 확인해야 합니다.</p><p>개인 정보는 입력하지 마세요. 브라우저 데이터를 지우면 기록도 삭제됩니다.</p><button class="btn full" data-action="method">집계 방법 보기</button>`);
root.addEventListener('input',e=>{
 if(e.target.id!=='memo')return;
 note=e.target.value;
 if((current()?.uid || '')!==(root.querySelector('.undo button')?.dataset.val || '')){
 const area=root.querySelector('.decisions');
 const s=summarize(item,ws,selected,common);
 const box=document.createElement('div');box.innerHTML=decisions(s);
 $('weekly').outerHTML=weekly.mounts(weeklyContext());
 root.querySelector('.results').outerHTML=comparison(s);
 root.querySelector('.review-foot').outerHTML=reviewFoot(s);
 if(inspectOpen&&s.total.valid)$('check').outerHTML=checkView(s,audit(s),axis,range(ws)+' · '+(common?'공통 AI':'전체 AI'),source(),icon,esc);
 area.querySelector('.sectionhead h3').textContent=box.querySelector('h3').textContent;
 area.querySelector('.decide-actions').replaceWith(box.querySelector('.decide-actions'));
 area.querySelector('.undo,.save-hint')?.remove();
 const feedback=box.querySelector('.undo,.save-hint');
 if(feedback)area.append(feedback);
 }
});
document.addEventListener('change',e=>{
 const el=e.target;
 if(el.id?.startsWith('wk-')){weekly.change(el);return;}
 if(el.id==='criterion'){criterion=el.value;render('#criterion');return;}
 if(el.id==='emodel'){tracedModel=el.value;fromCheck=false;render('#emodel');return;}
 if(el.hasAttribute('data-select')){
 criterion=undefined;tracedModel='';fromCheck=false;
 viewRows='mentions';selected=idsAll.filter(id=>id===base||root.querySelector(`input[value="${id}"]`).checked);
 render(`input[value="${el.value}"]`);
 }else if(el.id==='eweek'){dataWeek=el.value;fromCheck=false;render('#eweek');}
 else if(el.id==='matches'){viewRows=el.value;fromCheck=false;render('#matches');}
});
function hasWatch(uid){
 try{return localStorage.getItem(weeklyPrefix+uid)!==null;}catch{return true;}
}
function confirmRemoval(r){
 const what=hasWatch(r.uid)?'판정과 메모, 연결된 주간 기록이 모두':'판정과 메모가';
 modal('이 판정 기록을 삭제할까요?',`<p>${what} 이 브라우저에서 삭제됩니다.</p><div class="rowtools"><button class="btn" data-action="close">취소</button><button class="btn danger" data-action="remove" data-val="${r.uid}">기록 삭제</button></div>`);
}
document.addEventListener('click',async e=>{
 const wp=e.target.closest('[data-weekly]');
 if(wp){await weekly.click(wp,isHistory?null:weeklyContext(),render);return;}
 const btn=e.target.closest('[data-action]');if(!btn||btn.disabled)return;
 const {action,val}=btn.dataset;
 const r=records.find(row=>row.uid===val);
 switch(action){
 case 'collection':{
   const history=weeks.map(week=>{
     const rows=item.responses.filter(r=>r.week===week),n=status=>rows.filter(r=>r.status===status).length;
     return `<div>${week}<span>정상 ${n('ok')} · 실패 ${n('failed')} · 빈 답변 ${n('empty')}</span></div>`;
   }).join('');
   modal('GenRank.com 수집 내역',`<p>${ext(qurl,item.question)}</p>
      <div class="data-lines">${history}</div><p>실패와 빈 답변은 언급률 계산에서 뺐습니다.</p>
      <p>자료 저장 · ${timestamp(fetchedAt)}<br>${boot.frozen?'영상 속 4주는 고정해 두었습니다.':'마지막 확인 · '+timestamp(boot.checked)+(isStatic?'<br>매일 오전 5시 17분(한국 시간)에 새 측정 주를 확인하도록 예약돼 있습니다.':'')}</p>
      ${notice?`<p role="status">${esc(notice)}</p>`:''}
      <a class="external" href="${viewPath(key,!boot.frozen)}">${boot.frozen?'최근 자료 보기':'영상 속 4주 보기'}${icon('ArrowRight')}</a>`);
   break;}
 case 'recheck':location.reload();break;
 case 'try-audit':openAudit();break;
 case 'dates':dates();break;
 case 'all-dates':dialog.querySelectorAll('[name="date"]').forEach(n=>n.checked=true);break;
 case 'apply-dates':{
   const chosen=[...dialog.querySelectorAll('[name="date"]:checked')].map(n=>n.value);
   if(!chosen.length){$('dateerr').textContent='측정 주를 한 개 이상 선택해 주세요.';return;}
   ws=chosen;criterion=undefined;tracedModel='';fromCheck=false;dialog.close();dataWeek='all';viewRows='mentions';render('.date-btn');break;}
 case 'scope':
  modal('비교할 AI 서비스',`<div class="scopes">${[false,true].map(c=>`<button data-action="set-scope" data-val="${+c}" class="${c===common?'active':''}"><strong>${c?'공통 AI만':'전체 AI'}</strong><span>${c?'선택한 모든 주에 응답한 AI만 포함':'각 주에 응답한 모든 AI 포함'} · ${summarize(item,ws,selected,c).total.valid}건</span></button>`).join('')}</div>`);break;
 case 'set-scope':common=val==='1';criterion=undefined;tracedModel='';fromCheck=false;viewRows='mentions';dialog.close();render('.filter');break;
 case 'expand':expanded.has(val)?expanded.delete(val):expanded.add(val);render(`button[data-val="${val}"]`);break;
 case 'copy':try{await navigator.clipboard.writeText(val);speak('제품 ID를 복사했습니다.')}catch{speak('복사할 수 없습니다. ID를 직접 선택해 주세요.')}break;
 case 'back-search': if(history.state?.candidate)history.back();else location.assign('/search');break;
 case 'jump-results':goTo($('compare'));break;
 case 'go-check':
 case 'inspect':
 case 'fold-check':{
   inspectOpen=action==='go-check'||(action==='inspect'&&!inspectOpen);
   render();goTo(inspectOpen?$('check-title'):root.querySelector('.check-link'),inspectOpen?'start':'center');break;
 }
 case 'go-evidence':showEvidence('all','all');break;
 case 'split':axis=val;render('[data-action="split"][data-val="'+val+'"]');break;
 case 'omit-trace':showEvidence(axis==='week'?val:'all','all',axis==='model'?val:'',true);break;
 case 'sources':sources();break;
 case 'copy-source':await copySource(btn);break;
 case 'saved-evidence':dialog.close();showEvidence('all','all');break;
 case 'copy-check':{
   const s=summarize(item,ws,selected,common);
   const text=[item.question,selected.map(id=>entity(id).name).join(' / '),
    ws.join(', ')+' · '+(common?'공통 AI':'전체 AI'),checkText(audit(s)),analysisNote(s),'출처: GenRank.com · '+qurl].join('\n');
   try{await navigator.clipboard.writeText(text);speak('측정 주와 출처를 포함한 점검 결과를 복사했습니다.');}
   catch{modal('점검 결과 복사',`<p>자동 복사가 차단됐습니다. 아래 내용을 직접 복사하세요.</p><textarea class="report-text" id="manualCopy" aria-label="점검 결과" readonly>${esc(text)}</textarea>`);$('manualCopy').select();}
   break;
 }
 case 'match-proof':
  modal(review?'모델 검토 근거와 출처':'등록명 대조 근거',`${reviewDetail(review)}
  ${review?'<h3>등록명 대조 근거</h3>':''}${found?`<p>${esc(found.reason)}</p>`:''}
  ${item.entities.map((e,i)=>`<div class="proof-entity"><h3>${esc(e.name)}</h3><small>${esc(e.id)}</small>
  <p>${e.aliases.length?'조회된 별칭 · '+esc(e.aliases.join(' · ')):'현재 검색에서 별칭을 확인하지 못했습니다.'}</p>
  ${ext(genrank+'e/'+encodeURIComponent(e.slug),i?'비교 등록명 열기':'기준 등록명 열기')}</div>`).join('')}
  <p>${holdDemo?'두 등록명에 같은 교정 유형이 명시돼 있는지 확인하세요.':'같은 모델 코드도 국가별 사양이나 구성에 따라 달라질 수 있습니다. 제조사와 세부 모델을 확인하기 어려우면 판정을 보류하세요.'}</p>${source()}`,!!review);break;
 case 'product':modal('제품 근거 확인',`<div class="proof"><img src="/static/${meta.picture}.svg" alt="기기 예시 그림"><h3>${esc(meta.name)}</h3><p>${esc(meta.evidence)}</p>${ext(meta.link,meta.vendor+' 제품 페이지 열기')}</div><p>등록명과 별칭을 실제 모델 번호에 맞춰 검토하세요. 그림은 기기 종류를 설명하는 예시입니다.</p>${source()}`);break;
 case 'memo':memoOpen=!memoOpen;render(memoOpen?'#memo':'.memo');break;
 case 'decide':save(val);break;
 case 'undo':if(r&&hasWatch(r.uid)){confirmRemoval(r);break;}if(r&&persist(null,r.uid)!==false){render();speak(volatile?'이 화면에서만 되돌렸습니다.':'방금 저장한 판정을 되돌렸습니다.');}break;
 case 'method':method();break;
 case 'trace':showEvidence('all',val);break;
 case 'go-weekly':{
   const title=$('wk-title');
   if(title)goTo(title);
   else if(root.querySelector('[data-weekly="open"]'))root.querySelector('[data-weekly="open"]').click();
   else goTo($('weekly'));
   break;}
 case 'return-review':{
   const el=root.querySelector('.decisions h3');el.tabIndex=-1;el.focus({preventScroll:true});
   el.scrollIntoView({block:'center'});break;}
 case 'report':if(r)report(r);break;
 case 'copy-report':{
   const field=$('summaryText'),status=$('copyStatus');
   try{await navigator.clipboard.writeText(field.value);status.textContent='요약을 복사했습니다. 보고서에 붙여 넣으세요.';}
   catch{field.focus();field.select();status.textContent='자동 복사가 차단됐습니다. 선택한 문장을 복사해 주세요.';}
   break;}
 case 'mapping':mapping();break;
 case 'save-map':{
   dialog.close();
   try{downloadCSV(mappingCSV(records),'의료기기_판정_대조표.csv');}catch(e){speak(e.message);}
   break;}
 case 'week':showEvidence(val,'all');break;
 case 'toggle-evidence':evidenceOpen=!evidenceOpen;render('[data-action="toggle-evidence"]');break;
 case 'export':exportCurrent();break;
 case 'export-as':dialog.close();save(val);if(current())download(current());break;
 case 'record-csv':if(r)download(r);break;
 case 'open-record':if(r)recordDetail(r);break;
 case 'delete':if(r)confirmRemoval(r);break;
 case 'remove':dialog.close();if(r&&persist(null,val)!==false){render();speak(volatile?'현재 화면에서만 지웠습니다. 원래 저장본은 유지됩니다.':'기록을 삭제했습니다.');}break;
 case 'refresh':await refreshNow();break;
 case 'close':dialog.close();break;
 }
});
function openAudit(example=false){
 if(!$('wk-audit'))root.querySelector('[data-weekly="open"]')?.click();
 if(example&&$('wk-kind')){
   $('wk-kind').value='growth';
   weekly.change($('wk-kind'));
 }
 const audit=$('wk-audit');
 if(!audit){goTo($('weekly'));return;}
 audit.open=true;
 if(example)audit.querySelector('[data-simulate]')?.click();
 goTo(audit);
}
window.addEventListener('hashchange',()=>{if(location.hash==='#cross-check')openAudit(true);});
try {
 render();
 if(directAudit)openAudit(true);
 else if(directReview)root.querySelector('[data-weekly="open"]')?.click();
}
catch { root.insertAdjacentHTML('afterbegin','<div class="notice">분석 화면을 불러오지 못했습니다. 저장된 데이터를 확인하거나 페이지를 다시 열어 주세요.</div>'); }

