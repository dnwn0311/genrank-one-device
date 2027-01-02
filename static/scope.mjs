import {HOME,copy,downloadTable,tell} from './plate.mjs';
import {decode,JOURNAL} from './continuity-data.mjs';
import {split,exportRows,PAIR} from './scope-data.mjs';
import {WATCH,loadList,saveList,combine,compareList,watchCSV,watchSummary,dueWeek} from './watch-data.mjs';

const root=document.getElementById('scope-check');
const el=s=>root.querySelector(s), all=s=>[...root.querySelectorAll(s)];
const panel=JSON.parse(root.dataset.scope);
const last=panel.weeks.at(-1);
const local=path=>HOME+path.replace('#',(document.documentElement.hasAttribute('data-static')?'/':'')+'#');
const message=el('[data-alert]');
const evidence=[...root.querySelectorAll('details[data-key]')].map(row=>{
  const d=row.dataset;
  return {row,key:d.key,mode:d.mode,stable:d.stable==='1',name:d.name,code:d.code,licence:d.licence,
    count:Number(d.count),pairs:Number(d.pairs),question:panel.questions[d.baseSlug],provider:panel.ai[d.baseAi]||d.baseAi,
    evidence:[...row.querySelectorAll('li')].map(li=>{
      const v=li.dataset;
      return {week:li.querySelector('time').dateTime,rank:v.rank,id:v.id,question:panel.questions[v.question],
        provider:panel.ai[v.ai]||v.ai,matched:li.classList.contains('hit'),url:li.querySelector('a').href,
        source:[...row.querySelectorAll('.s-links a')].find(a=>a.href.endsWith('/q/'+v.question))?.href||''};
    })};
});
let groups,fixed=true,watch=[],canSave=true,changes=false,compared=[];
const start=d=>({week:last,key:d.key,code:d.code,slug:d.baseSlug,ai:d.baseAi});
const aiName=id=>Object.hasOwn(panel.ai,id)?panel.ai[id]:id;
const create=(tag,word)=>{const n=document.createElement(tag);n.textContent=word;return n};
const short=week=>week.slice(5).replace('-','/');
const word={waiting:'다음 측정 대기',older:'기준 주보다 이전 자료',unavailable:'질문 또는 AI 미수집',
  empty:'빈 답변 · 비교 보류',unlinked:'등록명 연결 0개 · 비교 보류',skipped:'다음 주 자료를 건너뜀',same:'같은 질문과 AI에서 확인',
  other:'다른 답변에서만 확인',missing:'연결 표본에서 미확인'};
function observation(pool,w) {
  return pool[w.key]?.find(r=>r[0]===w.slug && r[1]===w.ai);
}
function context(w) {
  const a=observation(panel.previous,w),b=observation(panel.recent,w);
  const empty=panel.empty.some(([slug,ai])=>slug===w.slug&&ai===w.ai);
  const unlinked=panel.unlinked.some(([slug,ai])=>slug===w.slug&&ai===w.ai);
  const labels=[a,b].map((r,i)=>{
    const title=short(panel.weeks.at(i-2))+' '+(r?r[2]?r[2]+'위':'확인':i&&empty?'빈 답변':i&&unlinked?'연결 0개':'미확인');
    const id=panel.anchors[panel.weeks.at(i-2)]?.[w.ai];
    const path=r?r[3]:Object.hasOwn(panel.questions,w.slug)&&typeof id==='string'?'/answers/'+w.slug+'#'+id:null;
    const node=create(path?'a':'span',title);
    if(path) node.href=local(path);
    return node;
  });
  return labels;
}
function renderRow(w) {
  const item=create('article','');item.className='w-item';
  const drop=create('button','삭제');drop.dataset.drop=w.key;drop.setAttribute('aria-label',w.code+' 추적 삭제');
  const title=create('h3',w.code);
  const q=create('p',aiName(w.ai)+' · '+(panel.questions[w.slug]||'현재 자료에 없는 질문'));
  const line=create('div','');line.className='w-pair';
  const [before,after]=context(w);
  line.append(before,create('span','→'),after);
  const result=create('p',short(w.week)+' 시작 · '+short(dueWeek(w))+' '+word[w.reason||w.state]);result.className='w-state';
  item.dataset.state=w.state;
  item.append(drop,title,q,line,result);
  if(w.state==='same') after.dataset.current='';
  if(w.state==='other'){
    const a=create('a',aiName(w.row[1])+' '+(w.row[2]?w.row[2]+'위 ':'')+'근거');
    a.href=local(w.row[3]);a.dataset.current='';item.append(a);
  }
  if(!['waiting','older'].includes(w.state)){
    const again=create('button','이번 주부터 다시 추적');again.dataset.renew=w.key;item.append(again);
  }
  return item;
}
function pinState() {
  const box=el('.s-watch'),jump=el('a[href="#watch"]');
  jump.hidden=false;
  box.hidden=!watch.length&&location.hash!=='#watch';
  jump.textContent='추적 '+watch.length;
  const keys=new Set(watch.map(w=>w.key));
  for (const r of evidence) {
    const button=r.row.querySelector('[data-pin]');
    button.disabled=!canSave;
    button.textContent=keys.has(r.key)?'추적 취소':'다음 주 추적';
  }
  for (const b of all('[data-bulk]')){
    const rows=groups[b.closest('section').id];
    const n=rows.filter(r=>!keys.has(r.key)).length;
    b.hidden=false;b.disabled=!n||!canSave;
    b.textContent=n?n+'개 함께 추적':'모두 추적 중';
  }
  if(box.hidden){el('[data-roster]').replaceChildren();return}
  const note=el('[data-instruction]');
  el('[data-size]').textContent=watch.length+'개';
  compared=compareList(panel,watch);
  const {same,changed:delta,waiting,unavailable}=watchSummary(panel,watch);
  el('[data-counts]').textContent=watch.length?'유지 '+same+' · 변동 '+delta+' · 대기 '+waiting+' · 비교 불가 '+unavailable:
    '아래 목록에서 모델을 열거나 한 그룹을 함께 추적하세요.';
  el('.w-tools').hidden=!watch.length;
  note.textContent=watch.length?'최근 관찰 '+short(panel.weeks.at(-2))+' → '+short(last)+' · 같은 질문과 AI의 순위입니다. '+
    (waiting?'다음 판정은 '+dueWeek(compared.find(w=>w.state==='waiting'))+' 주 자료가 필요합니다.':'다른 답변에만 나오거나 표본에 없으면 변동으로 셉니다.'):'저장한 모델은 이 브라우저에서만 보입니다.';
  el('[data-filter]').setAttribute('aria-pressed',String(changes));
  el('[data-filter]').textContent=changes?'전체 보기':'변동만';
  const rows=compared.filter(w=>!changes||['other','missing'].includes(w.state));
  const roster=el('[data-roster]');
  roster.replaceChildren(...rows.map(renderRow));
  if(changes&&!delta) roster.append(create('p',waiting?'아직 변동 판정이 없습니다. 대기 중인 '+waiting+'개는 다음 주 자료가 반영되면 비교합니다.':'비교 가능한 모델에서 변동이 없습니다.'));
  el('[data-watch-csv]').disabled=!rows.length;
  el('[data-watch-csv]').textContent=rows.length+'개 추적 CSV';
}
function saveWatch(transform,feedback) {
  try {
    watch=saveList(transform(loadList()));changes=false;pinState();tell(feedback);
  } catch {message.textContent='저장하지 못했습니다. 저장 권한과 남은 공간을 확인하세요.';tell(message.textContent)}
}
function showWatch(){
  pinState();
  if(location.hash==='#watch') el('#watch').scrollIntoView();
}
function changeScope(pick) {
  fixed=pick;
  root.dataset.scopeMode=fixed?'fixed':'all';
  const k=groups.keep.length,l=groups.lost.length,t=k+l;
  for(const b of all('[data-pick]')) {
    const same=b.dataset.pick==='fixed';
    b.setAttribute('aria-pressed',String(same===fixed));
    b.querySelector('b').textContent=(same?k:t)+'개';
  }
  for(const r of evidence) r.row.querySelector('[data-weeks]').textContent=(fixed?r.count:4)+'/4주';
  el('.s-outcome').textContent=fixed?'분석 대상 '+t+'개 중 '+k+'개 유지 · '+l+'개 제외':
    '전체 답변 합산 '+t+'개 · '+l+'개는 고정 기준에서 제외';
  const primary=el('[data-save=main]'),lost=el('[data-save=lost]');
  primary.disabled=!(fixed?k:t);
  primary.textContent=(fixed?'고정 ':'전체 ')+(fixed?k:t)+'개 CSV';
  lost.disabled=!l;lost.textContent='제외 '+l+'개 CSV';
  el('[data-unresolved]').textContent='별도 후보 '+groups.wait.length+'개 중 고정 기준 충족 '+
    groups.wait.filter(r=>r.mode==='fixed').length+'개';
}

function refresh() {
  let saved={};
  const notes=[];
  try {saved=decode(localStorage.getItem(JOURNAL));}
  catch {notes.push('판정을 불러오지 못해 같은 ID로 확인된 모델만 분석합니다.')}
  try {watch=loadList();canSave=true;}
  catch {watch=[];canSave=false;notes.push('추적 목록을 읽지 못해 기존 기록을 보호하고 있습니다.')}
  try {void localStorage.length;} catch {canSave=false;notes.push('브라우저 저장이 차단되어 이번 화면에서는 CSV로 저장하세요.')}
  message.textContent=notes.join(' ');
  groups=split(evidence,panel,saved);
  for(const key of ['lost','keep','wait']) {
    const rows=groups[key],block=el('#'+key);
    block.hidden=rows.length===0;
    const jump=el('a[href="#'+key+'"]');
    jump.hidden=block.hidden;
    jump.textContent=({keep:'유지 ',lost:'제외 ',wait:'후보 '})[key]+rows.length+'개';
    block.querySelector('h2 span').textContent=rows.length+'개';
    for (const r of rows) {
      const state=r.row.querySelector('[data-state]');
      state.textContent=({stable:'같은 ID',join:'직접 연결',hold:'보류'})[r.choice]||'미검토';
      r.row.querySelector('.s-actions').hidden=false;
      block.querySelector('[data-rows]').append(r.row);
    }
  }
  el('.s-choice').hidden=el('.s-files').hidden=el('a[href="#s-results"]').hidden=false;
  pinState();changeScope(fixed);
}

function reveal() {
  if(location.hash==='#watch') return showWatch();
  if (!location.hash.startsWith('#m-')) return;
  const row=evidence.find(x=>x.row.id===location.hash.slice(1))?.row;
  if (!row) {message.textContent='이 모델은 현재 4주 목록에 없습니다. 저장한 파일에서 측정 주를 확인하세요.';return;}
  row.open=true;
  row.scrollIntoView({block:'start'});
}

root.addEventListener('click',e=>{
  const b=e.target.closest('button');
  if (!b) return;
  const d=b.closest('[data-key]')?.dataset;
  if (b.dataset.pick) changeScope(b.dataset.pick==='fixed');
  if (b.hasAttribute('data-share')) {
    const url=new URL(location.href);url.search='';url.hash='m-'+d.key;
    copy(url.href,'개인 판정을 제외한 모델 근거 링크를 복사했습니다.');
  }
  if(b.hasAttribute('data-pin')) {
    const remove=watch.some(w=>w.key===d.key);
    saveWatch(list=>remove?list.filter(w=>w.key!==d.key):combine(list,[start(d)]),
      d.code+(remove?' 추적을 취소했습니다.':' 추적을 추가했습니다. 위의 추적 탭에서 비교하세요.'));
  }
  if(b.hasAttribute('data-bulk')) {
    const rows=groups[b.closest('section').id].map(r=>start(r.row.dataset));
    saveWatch(list=>combine(list,rows),'이 그룹을 추적에 추가했습니다. 기존 기준은 유지합니다.');
    if(location.hash!=='#watch')location.hash='watch';
    else showWatch();
    el('#watch h2').focus({preventScroll:true});
  }
  if(b.dataset.drop){
    const index=all('[data-drop]').indexOf(b);
    saveWatch(list=>list.filter(w=>w.key!==b.dataset.drop),'이 모델의 추적을 취소했습니다.');
    (all('[data-drop]')[index]||all('[data-drop]').at(-1)||el('a[href="#watch"]')).focus();
  }
  if(b.dataset.renew){
    saveWatch(list=>list.map(w=>w.key===b.dataset.renew?{...w,week:last}:w),'선택한 모델만 현재 주를 기준으로 변경했습니다.');
    el('#watch h2').focus();
  }
  if(b.hasAttribute('data-filter')){changes=!changes;pinState()}
  if(b.hasAttribute('data-watch-csv')){
    const rows=compared.filter(w=>!changes||['other','missing'].includes(w.state));
    downloadTable(watchCSV(panel,rows,local),'genrank-watch-'+last+'.csv','text/csv');
  }
  if(b.dataset.save) {
    const lost=b.dataset.save==='lost';
    const rows=lost?groups.lost:fixed?groups.keep:[...groups.keep,...groups.lost];
    const tag=lost?'고정 시 제외':fixed?'같은 질문·AI':'전체 답변';
    const csv=exportRows(rows,panel.versions,tag);
    if(csv) downloadTable(csv,'genrank-'+last+'-'+(lost?'excluded':fixed?'matched':'pooled')+'.csv','text/csv');
  }
  if(b.hasAttribute('data-sentence')) {
    const k=groups.keep.length,l=groups.lost.length;
    const url=new URL(location.href);url.search='';url.hash='';
    copy(panel.weeks[0]+' ~ '+last+' 시작 주, 전체 질문과 AI에서 4주 관찰한 분석 대상 '+(k+l)+
      '개 중 질문과 AI를 모델별로 고정하면 '+k+'개가 남고 '+l+'개가 제외됐습니다. 직접 연결 '+
      [...groups.keep,...groups.lost].filter(r=>r.choice==='join').length+'개, 보류·미검토 '+groups.wait.length+
      '개. 측정 방법 '+panel.versions+'. 표본 미확인은 실제 미언급을 뜻하지 않습니다. 출처: GenRank.com · '+url.href,
      '개인 판정은 링크에 포함되지 않습니다. 같은 결과를 전달하려면 CSV도 보내세요.');
  }
});
window.addEventListener('hashchange',reveal);
window.addEventListener('storage',e=>{if(!e.key||[JOURNAL,PAIR,WATCH].includes(e.key)) refresh();});
window.addEventListener('pageshow',e=>{if(e.persisted)refresh();});
refresh();reveal();message.removeAttribute('data-wait');
