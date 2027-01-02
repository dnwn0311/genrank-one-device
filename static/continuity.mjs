import {copy, downloadTable} from './plate.mjs';
import {JOURNAL,BASELINE,decode,decision,totals,changed,csv,baseline,compare} from './continuity-data.mjs';

export function start(root) {
  const panel=JSON.parse(root.dataset.continuity);
  const last=panel.weeks.at(-1);
  const current=i=>decision(i, saved, last);
  const byKey=k=>panel.items.find(i=>i.key===k);
  const progress=root.querySelector('[data-progress]');
  const resume=root.querySelector('[data-resume]');
  const check=root.querySelector('[data-scope-link]');
  const summary=root.querySelector('[data-delay]');
  const choices=[...root.querySelectorAll('[data-decide]')];
  let saved={}, offline=false, base=null, baseError=false;
  const note='브라우저 저장을 사용할 수 없습니다. 이번 화면을 닫기 전에 결과를 복사하세요.';
  const announce=s=>{summary.textContent=[s,offline?note:''].filter(Boolean).join(' ')};
  const read=()=>{
    try {base=JSON.parse(localStorage.getItem(BASELINE));if (base) compare(panel,base);baseError=false}
    catch {base=null;baseError=true}
    if (!offline) {
      try { saved=decode(localStorage.getItem(JOURNAL)); }
      catch {offline=true}
    }
  };
  const write=()=>{
    if (!offline) {
      try {localStorage.setItem(JOURNAL,JSON.stringify(Object.values(saved)))}
      catch {offline=true}
    }
  };
  function target(key) {
    const book=resume?new URL(resume.getAttribute('href'),location.href):new URL(location.href);
    book.hash=key?'case-'+key:'records';
    return book.href;
  }
  function reveal(focus=false) {
    if (resume || !location.hash.startsWith('#case-')) return;
    const key=location.hash.slice(6),sheet=document.getElementById('case-'+key);
    if (!sheet || !byKey(key)) {
      announce('지난 기간의 검토 주소입니다. 현재 4주 관찰 목록을 확인하세요.');return;
    }
    for (const row of root.querySelectorAll('.c-row')) row.open=row===sheet;
    if (focus) sheet.querySelector('summary').focus({preventScroll:true});
    sheet.scrollIntoView({block:'start'});
  }
  const evidenceURL=m=>new URL(m.url.slice(1)+(document.documentElement.hasAttribute('data-static')?'/':''),document.querySelector('.brand').href).href;
  function showBaseline(n) {
    const pane=root.querySelector('[data-baseline]'),jump=root.querySelector('[data-baseline-link]');
    const save=pane.querySelector('[data-freeze]'),where=pane.querySelector('[data-diff]');
    const message=pane.querySelector('[data-baseline-note]');
    where.replaceChildren();
    jump.hidden=pane.hidden=false;
    save.disabled=offline || baseError || !n.count;
    save.textContent=(base?'비교 기준 바꾸기 · ':'이번 기준 저장 · ')+n.count+'개';
    pane.querySelector('[data-remove]').hidden=!base&&!baseError;
    if (!base) {
      jump.textContent='다음 주 비교 기준 저장';
      message.textContent=baseError?'저장한 기준을 읽을 수 없습니다. 확인 후 비교 기준을 지워 주세요.':'보류·미검토는 제외하고 이 브라우저에 저장합니다.';
      return;
    }
    const {present,changes}=compare(panel,base), heading=base.week+' 주 기준 '+base.rows.length+'개';
    if (base.week>=last) {
      const same=JSON.stringify(base)===JSON.stringify(baseline(panel,saved));
      message.textContent=heading+(base.week>last?' · 현재 자료보다 최신입니다.':same?' 저장됨 · 새 측정 대기 중':' 저장됨 · 현재 분석과 다릅니다.');
      save.disabled ||= base.week>last || same;
      jump.textContent=heading+' 저장됨';
      return;
    }
    jump.textContent='저장한 '+base.rows.length+'개 중 이번 주 '+present+'개 확인';
    message.textContent=heading+' 중 '+last+' 주에 '+present+'개 확인. '+(changes.length?'아래에서 달라진 기록을 확인하세요.':'관찰된 ID 추가나 누락이 없습니다.');
    for (const {key,name,reason} of changes) {
      const line=document.createElement('li'),model=panel.watch[key];
      if (model) {
        const a=document.createElement('a');
        a.href=byKey(key)?'#case-'+key:evidenceURL(model);a.textContent=name;line.append(a);
      } else line.textContent=name;
      line.append(' · '+reason);where.append(line);
    }
  }
  let revision=0;
  async function restoreBoard() {
    const brief=document.querySelector('[data-brief]'),run=++revision;
    if(!brief)return;
    brief.hidden=true;
    try {
      if(!localStorage.getItem('oneDevice:pairs:v2')&&!localStorage.getItem('oneDevice:pair:v1')) return;
      const {loadList,watchSummary,dueWeek}=await import('./watch-data.mjs');
      const list=loadList();
      if(!list.length||run!==revision)return;
      const label='내 추적 '+list.length+'개';
      brief.hidden=false;
      if(list.every(w=>w.week===last)){
        brief.textContent=label+' · '+dueWeek(list[0]).slice(5).replace('-','/')+' 주 대기';
        return;
      }
      brief.textContent=label+' · 새 기록 확인 중';
      const response=await fetch(new URL('watch-week.json',import.meta.url),{cache:'no-cache',signal:AbortSignal.timeout(6000)});
      const data=await response.json();
      if(data.weeks.at(-1)!==last)throw Error('week');
      const n=watchSummary(data,list);
      if(run===revision) brief.textContent=label+' · 유지 '+n.same+' · 변동 '+n.changed+
        (n.waiting?' · 대기 '+n.waiting:'')+(n.unavailable?' · 비교 불가 '+n.unavailable:'');
    } catch {
      if(run===revision){brief.hidden=false;brief.textContent='추적 요약을 열지 못했습니다. 목록 확인'}
    }
  }
  function refresh() {
    const n=totals(panel,saved);
    const first=panel.items.find(x=>!current(x));
    const previous=Object.values(saved).some(r=>!byKey(r.key)||!current(byKey(r.key)));
    progress.textContent='분석 대상 '+n.count+'개 · 연결 '+n.join+'개 · 보류 '+n.hold+'개 · 미검토 '+n.left+'개';
    if (check) {
      const kept=panel.kept+panel.items.filter(x=>current(x)==='join'&&panel.fixed.includes(x.key)).length;
      check.textContent='같은 질문·AI로 고정하면 '+n.count+'개 중 '+kept+'개';
      restoreBoard();
    }
    if (resume) {
      progress.textContent=n.join || n.hold
        ? '전체 질문 합산 '+n.count+'개 · 직접 연결 '+n.join+'개 · 보류 '+n.hold+'개'
        : '전체 질문 합산 · 같은 ID로 4주 '+panel.stable+'개 · 추가 검토 '+n.left+'개';
      resume.href=target(previous?null:first?.key);
      resume.textContent=previous?'저장한 모델의 변동 확인':n.left?
        (n.join+n.hold?'남은 '+n.left+'개 이어서 검토':'후보 '+n.left+'개와 전체 근거 보기'):'검토 결과와 분석 세트 받기';
      if (base && base.week<last) {resume.hash='compare-next';resume.textContent='지난 기준 '+base.rows.length+'개와 이번 주 비교'}
    }
    for (const group of choices) {
      const k=group.dataset.decide,v=current(byKey(k)),sheet=group.closest('[data-sheet]');
      sheet.dataset.state=v;
      const label=v==='join'?'연결':v==='hold'?'보류':saved[k]?'재검토':'미검토';
      const verdict=sheet.querySelector('[data-verdict]');
      if (verdict) verdict.textContent=label;
      group.querySelector('.c-choices').hidden=!!v;
      group.querySelector('.c-decided').hidden=!v;
      group.querySelector('.c-decided strong').textContent=v==='join'?'4주 기록을 이었습니다':'분석에서 보류했습니다';
      group.hidden=false;
      const onward=sheet.querySelector('[data-next]');
      if (onward) {
        onward.parentElement.hidden=false;
        if (!first) {
          onward.href='#records';onward.textContent='검토 완료 · 분석 세트 받기';
        } else {
          const pos=panel.items.findIndex(i=>i.key===k);
          const next=panel.items.slice(pos+1).find(i=>!current(i))||first;
          onward.href='#case-'+next.key;
          onward.textContent='다음 미검토로';
          if (next.key===k) {onward.textContent='분석 세트 보기';onward.href='#records'}
        }
      }
    }
    if (!panel.watch) return;
    showBaseline(n);
    root.querySelectorAll('.c-output').forEach(x=>x.hidden=false);
    root.querySelector('[data-review]').disabled=!(n.hold+n.left);
    root.querySelector('[data-download]').disabled=!n.count;
    const box=root.querySelector('[data-changes]'),ul=box.querySelector('ul');
    ul.replaceChildren();
    for (const {old,label,extra,recheck} of changed(panel,saved)) {
      const li=document.createElement('li'),line=document.createElement('span');
      line.textContent=old.name+' · '+old.week+' 주 '+(old.choice==='join'?'연결':'보류')+' → '+label+
        (extra?' · 새 ID '+extra+'개':'');
      li.append(line);
      if (recheck) {
        const a=document.createElement('a');a.href='#case-'+old.key;a.textContent='다시 검토';li.append(a);
      }
      const remove=document.createElement('button');remove.type='button';
      remove.dataset.forget=old.key;remove.textContent='지난 판정 지우기';li.append(remove);
      ul.append(li);
    }
    box.hidden=!ul.children.length;
  }
  function sentence() {
    const n=totals(panel,saved);
    return panel.weeks[0]+' ~ '+last+' 시작 주, 전체 질문과 AI를 합쳐 허가 자료에 연결된 의료기기 중 같은 ID로 4주 연속 관찰한 모델 '+
      panel.stable+'개에 허가번호와 모델명으로 연결한 '+n.join+'개를 더해 '+n.count+'개를 분석에 포함했습니다. 보류 '+n.hold+
      '개, 미검토 '+n.left+'개는 제외했습니다. 측정 방법 '+panel.versions+'. 같은 질문·AI에서 매주 나온다는 뜻은 아닙니다. 출처: GenRank.com';
  }
  root.addEventListener('click',e=>{
    const b=e.target.closest('button');
    if (!b) return;
    if(b.hasAttribute('data-freeze')||b.hasAttribute('data-remove')) {
      const remove=b.hasAttribute('data-remove');
      try {
        if(remove) localStorage.removeItem(BASELINE);
        else localStorage.setItem(BASELINE,JSON.stringify(baseline(panel,saved)));
        read();refresh();
      } catch {root.querySelector('[data-baseline-note]').textContent='저장할 수 없습니다. 브라우저 저장 설정을 확인하세요.'}
      return;
    }
    const group=b.closest('[data-decide]');
    if (group || b.dataset.forget) {
      const k=group?.dataset.decide||b.dataset.forget;
      read();
      if (b.value==='undo'||b.dataset.forget) {
        delete saved[k];
      } else {
        saved[k]={...byKey(k),choice:b.value,week:last};
      }
      write();refresh();
      announce(b.dataset.forget?'지난 판정을 지웠습니다.':b.value==='undo'?'판정을 취소했습니다.':
        offline?'현재 화면에만 반영했습니다.':'내 브라우저에 저장했습니다.');
      if (group) group.querySelector(b.value==='undo'?'button[value=join]':'button[value=undo]').focus({preventScroll:true});
      return;
    }
    if (b.hasAttribute('data-report')) return copy(sentence(),'보고서 문장을 복사했습니다.');
    if (b.hasAttribute('data-copy')) {
      const k=b.closest('[data-sheet]').dataset.sheet,item=byKey(k),v=current(item);
      const label=v==='join'?'기록 연결':v==='hold'?'보류':'미검토';
      return copy(item.name+' · '+item.licence+' / '+item.code+' · '+panel.weeks[0]+' ~ '+last+
        ' 시작 주. 한 ID로는 4주를 채우지 못하지만 같은 허가번호와 모델명으로 4주 모두 관찰됨. 내 판정은 '+label+
        '. 출처: GenRank.com · '+target(k),'판정과 근거 주소를 복사했습니다.');
    }
    const review=b.hasAttribute('data-review');
    if (!review && !b.hasAttribute('data-download')) return;
    const text=csv(panel,saved,review,(k,m,item)=>item?target(k):evidenceURL(m));
    if (text) downloadTable(text,'genrank-'+last+(review?'-pending':'-included')+'.csv','text/csv');
    else announce('현재 조건에 맞는 기기가 없습니다.');
  });
  window.addEventListener('storage',e=>{
    if ([JOURNAL,BASELINE,'oneDevice:pairs:v2'].includes(e.key)||!e.key) {read();refresh();announce('다른 탭의 기록을 반영했습니다.')}
  });
  window.addEventListener('pageshow',e=>{if(e.persisted){read();refresh()}});
  window.addEventListener('hashchange',()=>reveal(true));
  read();refresh();announce('');reveal();
}
