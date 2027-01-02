import {HOME,copy,downloadTable,tell} from './plate.mjs';
import {csvCell} from './csv-cell.mjs';
import {combine,loadList,saveList,WATCH} from './watch-data.mjs';

const root=document.getElementById('trial');
const el=s=>root.querySelector(s);
const {cases,weeks,stamp,ai,questions}=JSON.parse(root.dataset.trial);
const last=weeks.at(-1), picker=el('#t-model'), notice=el('[data-notice]');
const local=path=>HOME+path.replace('#',(document.documentElement.hasAttribute('data-static')?'/':'')+'#');
const page=location.href.split(/[?#]/)[0];
const link=(c,pick)=>page+'#'+[stamp,c.key,pick].join('.');
const provider=id=>ai[id]||id;
const rank=r=>r[0]?r[0]+'위':'순위 없음';
const seen=c=>['same','alias'].includes(c.result);
// The descriptive denominator is frozen, but a guess cannot be judged without coverage.
const defer=c=>c.result==='hold'||c.coverage[0]===0;
const outcome={same:'직전 주 ID 유지',alias:'등록 ID 변경',other:'다른 답변에서만 확인',missing:'연결된 표본에서 미확인',hold:'비교 보류'};
const exceptions=cases.filter(c=>c.result==='other');
let current,choice;
const addLink=(box,url,label)=>{
  const a=document.createElement('a');a.href=url;a.textContent=label;box.append(a);return a;
};
function updatePins() {
  const pin=el('[data-trial-pin]'),jump=el('[data-board]');
  try {
    const list=loadList();
    const entry=list.find(w=>w.key===current.key);
    jump.textContent=list.length?'내 추적 '+list.length+'개 보기':'여러 모델 추적';
    pin.disabled=false;
    if (el('[data-group-pin]')) el('[data-group-pin]').disabled=false;
    el('[data-pin-selected]').disabled=!el('[data-peers] input:checked');
    pin.textContent=entry?'추적 목록 보기':'다음 주 추적';
    if(entry&&(entry.slug!==current.slug||entry.ai!==current.ai))
      notice.textContent='이 모델은 다른 질문 또는 AI로 추적 중입니다. 목록에서 기존 기준을 확인하세요.';
  } catch {
    pin.disabled=true;
    if (el('[data-group-pin]')) el('[data-group-pin]').disabled=true;
    el('[data-pin-selected]').disabled=true;
    notice.textContent='추적 목록을 읽지 못했습니다. 저장 권한을 확인하거나 CSV를 이용하세요.';
  }
}
function peers(c,show) {
  const cohort=cases.filter(x=>x.ai===c.ai&&x.slug===c.slug);
  const box=el('[data-peers]');
  box.replaceChildren();
  el('.t-peers').hidden=!show||cohort.length<2;
  if(!show||cohort.length<2)return;
  el('[data-peer-title]').textContent=provider(c.ai)+' · '+questions[c.slug]+' / 3주차 → 4주차';
  for(const x of cohort) {
    const label=document.createElement('label'),check=document.createElement('input');
    check.type='checkbox';check.value=x.key;check.checked=true;
    const code=document.createElement('b'),ranks=document.createElement('span');
    code.textContent=x.code;
    ranks.textContent=rank(x.rows[2])+' → '+(seen(x)?rank(x.found):defer(x)?'보류':'미확인');
    label.append(check,code,ranks);
    box.append(label);
  }
  el('[data-stored]').textContent='';
  selection();
}
function selection() {
  const selected=[...root.querySelectorAll('[data-peers] input:checked')].map(x=>x.value);
  const button=el('[data-pin-selected]');
  button.disabled=el('[data-trial-pin]').disabled||!selected.length;
  button.textContent=selected.length?'선택한 '+selected.length+'개 함께 추적':'추적할 모델을 선택하세요';
  return cases.filter(c=>selected.includes(c.key));
}
el('[data-peers]').addEventListener('change',selection);
el('[data-pin-selected]').addEventListener('click',()=>track(selection()));
function render(c,guess) {
  current=c;choice=guess;picker.value=c.key;
  const show=guess!=='hide';
  el('[data-prompt]').textContent=questions[c.slug]+' · '+provider(c.ai);
  el('[data-source]').href='https://www.genrank.com/ko-kr/q/'+encodeURIComponent(c.slug);
  const tiles=el('.t-weeks').children;
  c.rows.forEach((r,i)=>tiles[i].querySelector('b').textContent=rank(r));
  tiles[3].querySelector('b').textContent=!show?'?':seen(c)?rank(c.found):defer(c)?'보류':'미확인';
  el('.t-weeks').dataset.state=!show?'masked':seen(c)?'seen':'gap';
  el('[data-covered]').hidden=show;
  el('[data-outcome]').hidden=el('[data-reset]').hidden=el('.t-result').hidden=!show;
  el('.t-audit').hidden=!show;
  el('.t-audit').open=false;
  el('.t-switch').hidden=false;
  notice.textContent='';
  peers(c,show);
  updatePins();
  if (!show) return;
  const f=c.found, name=provider(c.ai);
  el('[data-pred]').textContent=guess==='show'?'4주차 실제 관찰':
    '‘'+(guess==='yes'?'다시 확인':'미확인')+'’ 선택 · '+(defer(c)?'판정 보류':
    seen(c)===(guess==='yes')?'일치':'예상과 다름');
  el('[data-outcome] h2').textContent=defer(c)?'비교를 보류합니다':
    seen(c)?name+'에서 다시 확인 · '+rank(f):name+'에서는 미확인';
  let reason=c.result==='hold'?'답변이 비었거나 등록 ID를 한 모델로 확정할 수 없습니다.':
    seen(c)?outcome[c.result]+' · '+f[5]+'.':'허가 자료와 연결된 표본에서 찾지 못했습니다.';
  if(c.result==='other') reason=(c.slug===f[4]?'같은 질문에 ':'다른 질문에 ')+provider(f[3])+'는 이 기기를 '+(f[0]?rank(f)+'로 ':'')+
    '답했습니다. '+(c.slug===f[4]?'AI를 합치면 4주 연속으로 보입니다.':'질문까지 합치면 4주 연속으로 보입니다.');
  if(!c.coverage[0]&&c.coverage[1])reason='허가 자료와 연결된 등록명이 없어 예상이 맞았는지 확인할 수 없습니다.';
  el('[data-coverage]').textContent='고정 답변의 등록명 '+c.coverage[1]+'개 중 '+c.coverage[0]+'개 연결'+
    (!seen(c)&&!defer(c)?' · 미확인은 연결된 표본 기준':'');
  el('[data-why]').textContent=reason;
  const refs=el('.t-ref');refs.replaceChildren();
  addLink(refs,local(c.control),name+' 기록').dataset.control='';
  if (f && c.result!=='hold') addLink(refs,local(f[1]),(seen(c)?'제품':provider(f[3]))+' '+rank(f)+' 근거').dataset.evidence='';
  const source='https://www.genrank.com/ko-kr/q/'+encodeURIComponent(c.slug);
  if(!f||c.result==='hold') addLink(refs,source,'GenRank 원문');
  const audit=el('.t-audit div');audit.replaceChildren();
  const desc=document.createElement('p');
  desc.textContent=c.licence+' · '+c.code+' / 마지막 주 '+name+'의 등록명 '+c.coverage[1]+'개 중 허가 자료에 '+c.coverage[0]+'개 연결';
  audit.append(desc);
  c.rows.forEach((r,i)=>addLink(audit,local(r[1]),weeks[i].slice(5)+' · '+rank(r)+' · '+r[5]));
  addLink(audit,local(c.control),last.slice(5)+' · '+name+' 연결 근거 '+c.coverage[0]+'/'+c.coverage[1]+'개');
  if(c.result==='other')addLink(audit,local(f[1]),last.slice(5)+' · '+questions[f[4]]+' · '+provider(f[3])+' '+rank(f));
  addLink(audit,source,'고정 질문 출처: GenRank.com');
  if(c.result==='other'&&f[4]!==c.slug)addLink(audit,'https://www.genrank.com/ko-kr/q/'+encodeURIComponent(f[4]),'다른 질문 출처: GenRank.com');
}
function readHash() {
  const [id,k,pick,...extra]=location.hash.slice(1).split('.');
  const c=cases.find(x=>x.key===k);
  if(id===stamp && c && !extra.length && ['yes','no','hide','show'].includes(pick)) render(c,pick);
  else {
    render(cases[0],'hide');
    if(location.hash) notice.textContent='주소의 측정 주나 자료가 달라졌습니다. 이전 결과를 적용하지 않고 현재 사례를 표시합니다.';
  }
}
function go(c,guess) {
  history.replaceState(null,'',link(c,guess));
  render(c,guess);
  (guess==='hide'?picker:el('[data-outcome] h2')).focus({preventScroll:true});
  if(guess==='hide') root.scrollIntoView({block:'start'});
  else el('.t-paper').scrollIntoView({block:'nearest'});
}
function exportAll() {
  const table=[['허가번호','모델명','등록명','고정 질문','고정 AI',...weeks.flatMap(w=>[w+' 순위',w+' 등록 ID',w+' 근거']),
    '4주차 표본 분류','4주차 관찰 질문','4주차 관찰 AI','실측 링크','출처: GenRank.com','4주차 고정 답변','연결 수','등록명 수','예상 대조']];
  for(const c of cases){
    const f=c.result==='hold'?null:c.found;
    table.push([c.licence,c.code,c.name,questions[c.slug],provider(c.ai),...[...c.rows,f].flatMap(r=>r?[r[0],r[2],local(r[1])]:['','','']),
      outcome[c.result],f?questions[f[4]]:'',f?provider(f[3]):'',link(c,'show'),'https://www.genrank.com/ko-kr/q/'+c.slug,local(c.control),...c.coverage,defer(c)?'판정 보류':'대조 가능']);
  }
  downloadTable('\uFEFF'+table.map(r=>r.map(csvCell).join(',')).join('\r\n')+'\r\n','genrank-replay-'+last+'.csv','text/csv');
}
function track(entries) {
  try {
    const list=loadList();
    const rows=entries.map(({key,code,ai,slug})=>({week:last,key,code,ai,slug}));
    const next=combine(list,rows);
    if(list.length===next.length){location.href=el('[data-board]').href;return}
    saveList(next);
    updatePins();
    const feedback=(next.length-list.length)+'개 추가 · 기존 기준 유지 · 총 '+next.length+'개 추적';
    tell(feedback);
    const dest=el('[data-stored]');dest.textContent=feedback+' ';
    addLink(dest,el('[data-board]').href,'추적 목록 비교');
    if(entries.length>1) location.href=el('[data-board]').href;
  } catch {notice.textContent='추적을 저장하지 못했습니다. 브라우저 저장 공간을 확인하세요.'}
}
if(exceptions.length) {
  const box=el('[data-exceptions]');
  const title=document.createElement('h3');title.textContent='범위를 넓혀야 보이는 '+exceptions.length+'개';box.append(title);
  for (const c of exceptions) {
    const b=document.createElement('button');b.textContent=c.code+' · '+provider(c.ai)+' → '+provider(c.found[3]);
    b.addEventListener('click',()=>{go(c,'show');root.scrollIntoView()});box.append(b);
  }
  const save=document.createElement('button');save.textContent='이 '+exceptions.length+'개 함께 추적';save.dataset.groupPin='';
  save.addEventListener('click',()=>track(exceptions));box.append(save);
}
picker.disabled=false;
picker.addEventListener('change',()=>go(cases.find(c=>c.key===picker.value),'hide'));
for(const b of root.querySelectorAll('[data-guess]')) b.addEventListener('click',()=>go(current,b.dataset.guess));
el('[data-reset]').addEventListener('click',()=>go(current,'hide'));
el('[data-next-case]').addEventListener('click',()=>go(cases[(picker.selectedIndex+1)%cases.length],'hide'));
el('[data-replay]').addEventListener('click',()=>copy(link(current,choice),'측정 자료와 선택을 담은 주소를 복사했습니다. 추적 목록은 공유하지 않습니다.'));
el('[data-export]').addEventListener('click',exportAll);
el('[data-trial-pin]').addEventListener('click',()=>track([current]));
window.addEventListener('hashchange',readHash);
window.addEventListener('storage',e=>{if(!e.key||e.key===WATCH)updatePins()});
window.addEventListener('pageshow',e=>{if(e.persisted)readHash()});
readHash();
