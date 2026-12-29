import {notebook} from './replication.mjs';
import {auditView} from './audit-view.mjs';
import {pairedCSV} from './paired.mjs';
import {labels,short,questions,prefix,updated,compareWeeks,findingFor,sentence,previousAnswer,omitOne,textFor,checkSnapshot,nextPeriod,remember,readWatch,savedResult} from './follow.mjs';

const changed=new Set(['gained','lost','switched','onlyBefore','onlyAfter']);
const fraction=x=>x.valid?x.count+'/'+x.valid:'—';
const getLog=uid=>{try{return readWatch(localStorage,uid);}catch{return null;}};
const version=x=>x.versions.length?'v'+x.versions.join(', v'):'버전 미확인';
const qualified=(p,kind)=>kind!=='alias'||(p.decision==='same'&&p.ids.length>1);
const word=(p,preview)=>preview?(p.decision==='same'&&p.ids.length>1?'통합 가정':'기준명만'):(labels[p.decision]+(p.decision==='same'?' · 통합 후':' · 기준명만'));
function teaser(p){
  const {before,after}=p.common;
  if(!p.comparable)return '두 주에 어떤 AI가 응답했나요?';
  if(before.count===after.count&&p.counts.gained)return '두 주 모두 '+before.count+'건, 언급한 AI도 같을까요?';
  if(p.counts.switched)return p.counts.switched+'곳에서 같은 기기의 등록 ID가 바뀌었습니다';
  if(p.counts.onlyBefore+p.counts.onlyAfter)return '응답한 AI가 달라도 같은 결과일까요?';
  return '공통 AI '+before.valid+'곳 중 언급한 곳이 '+before.count+'곳 → '+after.count+'곳';
}

function selectionReason(p,lastTwo){
  if(p.comparable&&p.common.before.count===p.common.after.count&&p.counts.gained)return '언급 수가 같아도 AI 구성이 바뀐 구간을 골랐습니다.';
  if(p.counts.switched)return '연결 ID가 바뀐 구간을 골랐습니다.';
  if(!p.comparable)return '공통 AI가 없는 구간입니다.';
  return lastTwo?'선택한 기간의 마지막 두 주입니다.':'공통 AI가 있는 가장 최근 구간입니다.';
}

export function weeklyTools({esc,icon,ext,genrank,downloadCSV,downloadFile,postDiscovery,goTo,speak,records,cases,blocked,exampleURL}){
  let state=null,generation=0,pending=null;
  const host=()=>document.getElementById('weekly');
  const link=slug=>ext(genrank+'q/'+encodeURIComponent(slug),'출처: GenRank.com');
  const button=(action,name,symbol,id='',cls='btn')=>`<button type="button" class="${cls}" data-weekly="${action}" data-rec="${esc(id)}">${icon(symbol)}${esc(name)}</button>`;
  const notice=(msg,r)=>`<div class="wk-message" role="status">${esc(msg)} ${r&&getLog(r.uid)?button('archive','저장 자료로 열기','NotebookPen',r.uid,'plain'):''} ${button('close','닫기','X','','plain')}</div>`;
  function starter(ctx){
    if(!ctx.record&&ctx.ids.length<2)return '<div class="wk-empty">주간 변화를 보려면 비교할 등록명을 한 개 더 선택하세요.</div>';
    let sample;
    if(ctx.dates.length<2)return `<div class="wk-empty">두 주의 AI를 대조하려면 상단에서 측정 주를 두 개 이상 선택하세요.</div>`;
    try{sample=compareWeeks(ctx.item,ctx.dates,ctx.ids,ctx.decision);}
    catch{return '<div class="wk-empty">주간 비교 자료를 확인할 수 없습니다. 다른 기간을 선택하세요.</div>';}
    return `<button class="wk-launch" data-weekly="open" aria-controls="weekly">
      ${icon('GitFork')}<span class="wk-name">주간 변화</span>
      <strong>${esc(teaser(sample))}</strong>
      <span class="wk-period">자동 선택 · ${short(sample.from)} → ${short(sample.to)} · ${ctx.record?(sample.decision==='same'?'통합 후':labels[sample.decision]):word(sample,true)}</span>
      <span class="wk-cta">AI별 대조 ${icon('ArrowRight')}</span></button>`;
  }
  function mounts(ctx){
    state=null;generation++;
    return `<div id="weekly">${ctx?starter(ctx):''}</div>`;
  }
  function shortcuts(r){
    const log=getLog(r.uid),last=log?.entries[0];
    if(!last&&r.weeks.length<2)return '';
    const more=last&&cases[r.key]?.responses.some(a=>a.week>last.to);
    return `<div class="wk-return">${button('record',log?'추적 이어보기':'두 주 대조','GitFork',r.uid,'plain')}
      ${last?`<span>저장 ${log.entries.length}회 · ${esc(last.to)} 주까지</span>${button('latest',more?'새 주 확인':'최신 두 주 확인','RefreshCw',r.uid,'plain')}`:''}</div>`;
  }
  function reminder(){
    const all=records().filter(r=>getLog(r.uid));
    if(!all.length)return '';
    const active=all.find(r=>cases[r.key]?.responses.some(a=>a.week>getLog(r.uid)?.entries[0].to))||all[0];
    return `<div class="wk-reminder">${icon('NotebookPen')}<span>주간 추적 ${all.length}건 · ${esc(active.data.entities[0].name)}</span>
     ${button('record','이어서 검토','ArrowRight',active.uid,'plain')}<a href="/history">기록 전체</a></div>`;
  }
  function side(p,v){
    const hit=v.hit;
    if(hit===null)return `<span class="wk-muted">${{failed:'수집 실패',empty:'빈 응답',missing:'자료 없음'}[v.status]||'응답 없음'}</span>`;
    const names=v.ids.map(id=>p.entities.find(e=>e.id===id)?.name);
    if(hit&&p.decision!=='same')return esc(p.entities[0].name)+(names.length>1?' (비교명 제외)':'');
    return hit?esc(names.join(' + ')):`<span class="wk-muted">${names.length?'비교명만 · 제외':'언급 없음'}</span>`;
  }
  function row(p,r){
    const details=v=>`<div>${esc(v.version?'v'+v.version:'버전 미확인')} · ${esc(v.status)}<br>${v.ids.map(id=>esc(id)).join('<br>')||'연결된 선택 ID 없음'}</div>`;
    return `<details data-model="${esc(r.model)}" class="wk-row wk-${r.kind}"><summary><b>${esc(r.name)}</b><span>${side(p,r.before)}</span><span>${side(p,r.after)}</span><strong>${esc(r.label)}${icon('ChevronDown')}</strong></summary>
      <div class="wk-raw"><span>모델 ID<br>${esc(r.model)}</span>${details(r.before)}${details(r.after)}</div></details>`;
  }
  function stress(p){
    const {direction,n,changes}=omitOne(p);
    if(!n)return '<p class="wk-note">공통 AI가 2곳 이상일 때 한 곳씩 제외해 볼 수 있습니다.</p>';
    if(!changes.length)return `<p class="wk-note">공통 AI 한 곳씩 제외해도 언급 건수의 방향(${direction})은 같습니다.</p>`;
    const both=['증가','감소'].every(d=>changes.some(c=>c.d===d));
    const claim=both?'어느 AI를 빼느냐에 따라 증가도, 감소도 가능합니다.':'한 곳을 빼면 ‘'+direction+'’ 결론이 달라지는 경우가 있습니다.';
    return `<div class="wk-stress"><h3>공통 AI 한 곳씩 제외</h3>
      <p>${claim}</p>
      ${changes.map(c=>`<button data-weekly="trace" data-rec="${esc(c.model)}"><span>${esc(c.name)} 제외</span><b>${c.x}/${n} → ${c.y}/${n}</b><strong>${c.d} ${icon('ChevronUp')}</strong></button>`).join('')}
      <small>결론이 달라지는 경우만 표시합니다. 각 행을 누르면 제외한 AI의 근거를 볼 수 있습니다.</small></div>`;
  }
  function draw(focus='',msg=''){
    const {record,dates,p,kind,filter,live}=state;
    const log=record?getLog(record.uid):null;
    const {before,after}=p.common, c=p.counts, v=findingFor(p,kind),preview=!record;
    const hasChanges=p.rows.filter(r=>changed.has(r.kind));
    const rows=filter==='change'?hasChanges:p.rows;
    const picker=(id,label,value)=>`<label>${label}<select id="wk-${id}">${dates.map(w=>`<option ${w===value?'selected':''} value="${w}" ${(id==='from'?w>=p.to:w<=p.from)?'disabled':''}>${w}</option>`).join('')}</select></label>`;
    const next=dates.indexOf(p.to)+1;
    const options=Object.entries(questions).filter(([k])=>qualified(p,k));
    const prevLog=log?.entries||[];
    const already=prevLog.some(e=>savedResult(e,p,kind));
    const previous=previousAnswer(prevLog,p,kind);
    const revised=!already&&prevLog.some(e=>e.kind===kind&&e.from===p.from&&e.to===p.to);
    const merged=qualified(p,'alias');
    host().innerHTML=`<section class="panel wk-panel" aria-labelledby="wk-title">
      <div class="wk-heading"><h2 id="wk-title" tabindex="-1">${icon('GitFork')}주간 변화 대조</h2>${button('close','접기','ChevronUp','','plain')}</div>
      <p class="wk-sub">${esc(p.question)} · ${link(p.slug)}</p>
      <div class="wk-grid"><div class="wk-setup">
       <h3>${esc(p.entities[0].name)} · ${word(p,preview)}</h3>
       <p class="wk-sub">${esc(p.entities.map(e=>e.name).join(' / '))}${live?' · 현재 불러온 자료':record?' · 판정 당시 자료':' · 판정 전 미리보기'}</p>
       <div class="wk-dates">${picker('from','앞 주 시작일',p.from)}${picker('to','뒤 주 시작일',p.to)}</div>
       ${state.auto?`<div class="wk-choice"><span>자동 선택 · ${selectionReason(p,p.from===dates.at(-2)&&p.to===dates.at(-1))}</span>
         ${p.from!==dates.at(-2)||p.to!==dates.at(-1)?button('recent','마지막 두 주 보기','ArrowRight','','plain'):''}</div>`:''}
       <label>보고서에서 확인할 질문<select id="wk-kind">${options.map(([k,t])=>`<option value="${k}" ${k===kind?'selected':''}>${t}</option>`).join('')}</select></label>
       <div class="wk-answer" aria-live="polite"><strong>${esc(v.answer)}</strong> ${esc(v.line)}</div>
       <p class="wk-summary">${p.comparable?`새 언급 ${c.gained}곳 · 언급 사라짐 ${c.lost}곳${qualified(p,'alias')?' · ID 변경 '+c.switched+'곳':''}`:'한쪽만 응답한 AI는 변화로 세지 않습니다.'}</p>
       ${previous?`<p class="wk-last">${esc(previous)}</p>`:''}
       <div class="wk-counts">${merged&&p.comparable?`<span>공통 AI · 기준명만</span><b>${before.base}/${before.valid} → ${after.base}/${after.valid}</b>`:''}
       <span>${merged?'공통 AI · 통합'+(preview?' 가정':' 후'):'두 주 공통 AI'}</span><b>${fraction(before)} → ${fraction(after)}</b><span>각 주 전체 AI</span><b>${fraction(p.all.before)} → ${fraction(p.all.after)}</b></div>
       <p class="wk-note">${c.onlyBefore+c.onlyAfter?'한쪽 주에만 응답한 '+(c.onlyBefore+c.onlyAfter)+'곳은 공통 비교에서 제외했습니다. ':''}두 주 모두 응답한 같은 모델 ID끼리 대조합니다. 작업대의 전체 기간 필터와 별도로 계산합니다.</p>
       <p class="wk-note">${esc(version(p.all.before))} → ${esc(version(p.all.after))}${p.versionChanged||p.versionMissing?' · 측정 방법 차이 또는 누락으로 변화의 원인을 단정할 수 없습니다.':''}${updated(p.from,p.to)?'':' 두 날짜는 연속한 주가 아닙니다.'}</p>
      </div>
      <div class="wk-data">
       <div class="wk-filters" role="group" aria-label="표시할 AI">
         <button data-weekly="all" aria-pressed="${filter==='all'}">전체 ${p.rows.length}곳</button>
         <button data-weekly="change" aria-pressed="${filter==='change'}">변화만 ${hasChanges.length}곳</button>
       </div>
       <div class="wk-columns"><span>AI 서비스</span><span>${short(p.from)}</span><span>${short(p.to)}</span><span>변화</span></div>
       ${rows.map(r=>row(p,r)).join('')||'<p class="wk-sub">이 조건에 해당하는 변화가 없습니다.</p>'}
       <p class="wk-note">행을 열면 연결된 ID와 측정 버전을 확인할 수 있습니다. ID 변경은 등록 방식의 차이이며 답변 표현이 바뀌었다는 뜻은 아닙니다.</p>
       ${stress(p)}
      </div></div>
      <details id="wk-audit"></details>
      <div class="wk-report"><h3>보고서 문장${preview?' · 판정 전':''}</h3><p>${esc(sentence(p,preview))}</p></div>
      ${revised?'<p class="wk-last">저장한 비교와 결과 또는 근거가 다릅니다. 새로 저장해도 이전 기록이 남습니다.</p>':''}
      <div class="wk-actions">
       ${preview?button('decide','판정하고 추적하기','GitMerge','','btn primary'):!already&&p.comparable?button('pin',log?'비교 기록 추가':'비교 저장 · 주간 추적','NotebookPen','','btn primary'):already?'<b>비교 저장됨</b>':''}
       ${record&&next<dates.length?button('next','다음 주 비교','ArrowRight'):''}
       ${button('copy','보고서 문장 복사','Copy') }
       ${record&&p.rows.length?button('csv','AI별 CSV','Download'):''}
       ${record&&p.comparable?button('reproduce','재현 노트북','Download'):''}
      </div>
      <p class="wk-sub">${preview?'지금은 미리보기입니다. 판정하고 추적하기를 누른 뒤 제품 근거를 확인하고 판정을 선택하면 이 비교로 돌아옵니다.':'비교는 이 브라우저에 저장됩니다. 재현 노트북(.ipynb)을 받으면 API 키 없이 Python으로 다시 계산할 수 있습니다.'}</p>
      <div id="wk-status" role="status">${esc(msg)}</div>
      ${log?`<div class="wk-log"><div class="wk-heading"><h3>이 판정의 주간 기록 ${prevLog.length}건</h3>${button('latest','최신 두 주 확인','RefreshCw',record.uid,'plain')}</div>
        ${prevLog.map((e,i)=>`<details><summary>${e.from} → ${e.to} · ${esc(questions[e.kind])}<small>${esc(new Date(e.stamp).toLocaleString('ko-KR'))} 저장</small></summary><p>${esc(e.text)}</p>${button('copy-log','이 문장 복사','Copy',i,'plain')}${Array.isArray(e.rows)?button('log-csv','저장 당시 CSV','Download',i,'plain'):''}</details>`).join('')}
        ${button('stop','추적 기록 지우기','CircleMinus','','plain')}</div>`:''}
     </section>`;
    auditView(host().querySelector('#wk-audit'),p,kind,{esc,icon,preview,exampleURL,sourceLink:link(p.slug)});
    if(focus==='start')goTo(document.getElementById('wk-title'));
    else if(focus)host().querySelector(focus)?.focus({preventScroll:true});
  }
  function start(ctx,mode='',msg=''){
    const r=ctx.record,log=r?getLog(r.uid):null;
    const dates=ctx.dates.slice().sort();
    const period=mode==='resume'?[pending.p.from,pending.p.to]:mode==='latest'?dates.slice(-2):mode!=='sample'&&log?nextPeriod(dates,log):null;
    const p=compareWeeks(ctx.item,dates,ctx.ids,ctx.decision,...(period||[]));
    let kind=(mode==='resume'?pending.kind:mode==='sample'?'stable':log?.entries[0]?.kind)||'stable';
    if(!qualified(p,kind))kind='stable';
    state={...ctx,p,dates,kind,filter:'all',auto:!period,live:mode==='latest'||mode==='forward'};
    draw('start',msg);
  }
  function change(el){
    if(!state||!host()?.contains(el))return;
    if(el.id==='wk-kind')state.kind=el.value;
    else if(el.id==='wk-from'||el.id==='wk-to'){
      try{state.p=compareWeeks(state.item,state.dates,state.ids,state.decision,document.getElementById('wk-from').value,document.getElementById('wk-to').value);state.auto=false;}
      catch(e){draw('#'+el.id,e.message);return;}
    }else return;
    draw('#'+el.id);
  }
  async function click(btn,ctx,rerender){
    const action=btn.dataset.weekly,uid=btn.dataset.rec;
    const r=records().find(v=>v.uid===uid);
    const status=msg=>{const el=document.getElementById('wk-status');if(el)el.textContent=msg;else speak(msg);};
    if(action==='close'){
      const origin=state?.record?.uid;
      pending=null;rerender();
      const previous=origin&&document.getElementById('wk-actions-'+origin);
      (previous?.querySelector('button')||document.querySelector('[data-weekly="open"],[data-weekly="record"]'))?.focus();
      return;
    }
    if(action==='open'||action==='record'||action==='latest'||action==='archive'){
      pending=null;
      const token=++generation;
      try{
        if(action==='open'){start(ctx,'sample');return;}
        if(!r)throw Error('판정을 다시 선택하세요.');
        const settings={ids:r.ids,decision:r.decision,record:r};
        const anchor=getLog(r.uid)?.entries[0]?.to;
        if(action==='archive'||action==='record'&&(!anchor||(!cases[r.key]&&anchor<=r.weeks.at(-1))||
            (anchor<=r.weeks.at(-1)&&!cases[r.key]?.responses.some(a=>a.week>r.weeks.at(-1))))){
          start({...settings,item:r.data,dates:r.weeks},'',
            action==='archive'?'판정 당시 자료입니다. 아래 주간 기록에서 저장한 문장과 CSV를 확인하세요.':'');return;
        }
        if(!cases[r.key]&&!postDiscovery)throw Error('이 사이트에는 해당 기기의 최신 자료가 없습니다.');
        host().innerHTML=notice('저장한 ID로 최신 자료를 대조하고 있습니다.');
        const item=cases[r.key]??(await postDiscovery('compare',{slug:r.data.slug,ids:r.ids})).item;
        if(generation!==token)return;
        const dates=checkSnapshot(r,item);
        if(!dates.length||dates.at(-1)<r.weeks.at(-1)||dates.at(-1)<anchor)throw Error('현재 자료가 저장한 판정 또는 추적 기록보다 이전입니다. 최신 자료를 확인하세요.');
        start({...settings,item,dates},action==='latest'?'latest':'forward',
          (anchor&&!dates.includes(anchor)?'마지막 기록과 이어지는 주가 없습니다. 최근 두 주를 표시합니다. ':'')+
          '현재 보유한 자료에 저장된 판정을 적용했습니다.'+
          (postDiscovery?' 자료를 갱신하려면 판정 작업대의 데이터 메뉴나 기기 검색을 이용하세요.':''));
      }catch(e){if(generation===token){host().innerHTML=notice(e.message+' 저장한 판정은 그대로입니다.',r);goTo(host().firstElementChild);}}
      return;
    }
    if(!state)return;
    const {p,record,kind,dates}=state;
    if(action==='trace'){
      const target=[...host().querySelectorAll('details[data-model]')].find(el=>el.dataset.model===uid);
      if(target){target.open=true;goTo(target.querySelector('summary'),'center');}
      return;
    }
    if(action==='decide'){pending=state;goTo(document.querySelector('.decisions h3'),'center');return;}
    if(action==='all'||action==='change'){state.filter=action;draw('[data-weekly="'+action+'"]');return;}
    if(action==='recent'){
      state.p=compareWeeks(state.item,dates,state.ids,state.decision,...dates.slice(-2));
      state.auto=false;draw('start','선택한 기간에서 마지막 두 주를 비교합니다.');return;
    }
    if(action==='next'){
      const to=dates[dates.indexOf(p.to)+1];
      if(to){state.auto=false;state.p=compareWeeks(state.item,dates,state.ids,state.decision,p.to,to);draw('start','앞 주와 뒤 주를 한 주차씩 옮겼습니다.');}
      return;
    }
    if(action==='copy'||action==='copy-log'){
      const txt=action==='copy'?textFor(p,kind,!record):getLog(record.uid)?.entries[Number(uid)]?.text;
      if(!txt)return;
      try{await navigator.clipboard.writeText(txt);status('복사했습니다. 보고서에 붙여 넣으세요.');}
      catch{
        const el=document.createElement('textarea');el.className='report-text';el.readOnly=true;el.value=txt;el.setAttribute('aria-label','직접 복사할 문장');
        status('선택된 문장을 직접 복사하세요.');document.getElementById('wk-status')?.append(el);el.focus();el.select();
      }
      return;
    }
    if(!record)return;
    if(action==='reproduce'){
      try{
        downloadFile(notebook(p,kind),'주간비교_재현_'+p.from+'_'+p.to+'.ipynb','application/x-ipynb+json','재현 노트북을 만들었습니다.');
      }catch{status('노트북을 만들 수 없습니다. AI별 CSV로 근거를 보관하세요.');}
      return;
    }
    if(action==='log-csv'){
      const entry=getLog(record.uid)?.entries[Number(uid)];
      try{
        if(!entry?.rows?.length)throw Error();
        downloadCSV(pairedCSV({...p,rows:entry.rows,from:entry.from,to:entry.to}),'저장당시_AI별변화_'+entry.from+'_'+entry.to+'.csv');
      }catch{status('저장한 근거를 확인할 수 없습니다. 판정 당시 자료를 확인하세요.');}
      return;
    }
    if(action==='csv'){downloadCSV(pairedCSV(p),'AI별_주간변화_'+p.from+'_'+p.to+'.csv');return;}
    if(action==='stop'){btn.dataset.weekly='clear';btn.textContent='다시 누르면 이 판정의 주간 기록만 삭제됩니다';return;}
    if(blocked()){status('저장할 수 없는 환경입니다. 보고서 문장이나 CSV를 보관하세요.');return;}
    try{
      if(action==='clear')localStorage.removeItem(prefix+record.uid);
      else if(action==='pin')remember(localStorage,record,p,kind);
      else return;
      draw('[data-weekly="copy"]',action==='pin'?'주간 기록을 저장했습니다. 판정 기록에서 이어서 검토하세요.':'주간 기록을 지웠습니다. 판정은 남아 있습니다.');
      const buttons=document.getElementById('wk-actions-'+record.uid);
      if(buttons)buttons.innerHTML=shortcuts(record);
      const resume=document.getElementById('wk-resume');if(resume)resume.innerHTML=reminder();
    }catch{status('저장 권한과 공간을 확인하세요. 기존 기록을 보호하기 위해 덮어쓰지 않았습니다.');}
  }
  function afterDecision(ctx){
    if(!pending)return;
    try{
      if(ctx.record&&ctx.item===pending.item&&ctx.ids.join()===pending.ids.join()&&
          ctx.dates.includes(pending.p.from)&&ctx.dates.includes(pending.p.to)){
        start(ctx,'resume','판정을 적용했습니다. 비교 저장을 눌러 주간 추적을 시작하세요.');
      }
    }finally{pending=null;}
  }
  return {mounts,shortcuts,reminder,click,change,afterDecision};
}
