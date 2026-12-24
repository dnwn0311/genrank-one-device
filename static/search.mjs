import {reviewFor, grade, reviewedOn} from './verification.mjs';

// Search state stays in this tab. Only a saved judgement enters the decision log.
export async function postDiscovery(action, data) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 65000);
  try {
    const response = await fetch('/api/' + action, {
      method: 'POST',
      signal: controller.signal,
      headers: {'Content-Type':'application/json', 'X-Local-Review':action},
      body: JSON.stringify(data),
    });
    const out = await response.json();
    if (!response.ok) throw new Error(out.error || '조회할 수 없습니다. 잠시 후 다시 시도하세요.');
    return out;
  } catch (error) {
    if (error.name === 'AbortError') throw new Error('응답이 늦어지고 있습니다. 잠시 후 다시 시도해 주세요.');
    if (error instanceof TypeError || error instanceof SyntaxError) {
      throw new Error('로컬 서버에 연결하지 못했습니다. 실행 상태를 확인해 주세요.');
    }
    throw error;
  } finally {
    clearTimeout(timer);
  }
}

export function searchPage({root, icon, esc, ext, genrank, modal, range, records, decisionLabels, initialError}) {
  let data, map, pending=false, page=1, picked=[];
  let { query='', filter='', tab='pairs', expanded=1 } = history.state?.search || {};
  const pageSize=10;
  const $ = id => document.getElementById(id);
  const label = p => p.level==='strong'?'모델 코드 일치':'표기 유사';
  const href = e => genrank+'e/'+encodeURIComponent(e.slug);
  const info = p => data.questions[p.slug];
  const review = p => reviewFor(p.slug, p.ids.map(id=>map.get(id)));
  const scope = e => e.questions.some(slug => !filter || data.questions[slug].category===filter);
  const sorted = ids => [...ids].sort().join(',');
  const decision = p => records().find(r => r.data.slug===p.slug &&
    sorted(r.ids)===sorted(p.ids) && r.data.responses.at(-1)?.week===data.weeks.at(-1));
  const persist=()=>history.replaceState({search:{query,filter,tab,expanded:page}},'', '/search');
  const chips=['오므론','브라운','혈압계','인바디','보청기','렌즈'];
  root.innerHTML=`
    <div class="page-title find-title"><div><h1>의료기기 검색</h1>
      <p>최근 4주 동안 같은 질문에 서로 다른 ID로 등장한 기기명을 대조합니다.</p></div>
      <button class="plain" data-find="how">${icon('CircleHelp')}후보 선정 기준</button>
    </div>
    <section class="finder panel" aria-label="의료기기 검색">
      <form id="finder" role="search">
        <label for="query">제품명, 브랜드 또는 모델 번호</label>
        <div class="search-line">${icon('Search')}
          <input name="query" id="query" type="search" maxlength="100" autocomplete="off"
            placeholder="오므론, 체온계, IRT6520 등" value="${esc(query)}">
          <button type="submit" class="btn primary">검색</button>
        </div>
      </form>
      <div class="suggestions"><span>빠른 검색</span>${chips.map(term=>`<button data-find="keyword" data-value="${term}">${term}</button>`).join('')}
        <button class="reset-search" data-find="reset">${icon('RotateCcw')}전체 보기</button>
      </div>
      <p class="privacy-note">검색어는 GenRank.com에 전송됩니다. 환자 정보는 입력하지 마세요.</p>
    </section>
    <div id="liveProgress" role="status" aria-live="polite"></div>
    <div id="findNotice" role="alert"></div>
    <div id="findResults"></div>`;

  function intro(){
    modal('후보 선정 기준',`
      <h3>같은 질문에서 두 ID를 찾습니다</h3>
      <p>GenRank.com 한국어 전국 지수의 가정용 건강 측정기기, 보청기, 콘택트렌즈 질문을 확인합니다. 검색하면 API의 이름·별칭 결과를 이 목록과 대조합니다. 관련 앱이나 브랜드도 등록명에 포함될 수 있습니다.</p>
      <h3>모델 번호와 표기를 대조합니다</h3>
      <p>대소문자·공백·붙임표 차이를 정리하고 모델 코드와 한영 표기를 비교합니다. 숫자나 접미사가 다른 모델, 여러 모델을 묶은 이름은 가급적 제외합니다.</p>
      <h3>판정은 직접 내립니다</h3>
      <p>‘자료 대조’에는 두 ID와 등록명이 검토 당시와 같은 후보만 모았습니다. 대조하기를 누르면 제조사·공공기관·판매처별 출처와 확인 범위를 볼 수 있습니다. 자료 검토 결과는 판정 기록과 별개입니다.</p>
      <p>후보는 모델이 같을 가능성을 보여 줍니다. 제조사·모델·세대를 확인한 뒤 판정하세요. ‘등록명’에서 같은 질문에 나온 두 이름을 직접 골라 비교할 수도 있습니다.</p>
      <p>검색어는 GenRank.com으로 전송됩니다. 환자 정보는 입력하지 마세요.</p>
      ${ext('https://www.genrank.com/data/api','GenRank.com API 문서')}`);
  }

  function showError(message, retry=false){
    $('findNotice').innerHTML=message?`<div class="notice">${icon('CircleAlert')}<div>${esc(message)}</div>${retry?'<button data-find="retry">다시 시도</button>':''}</div>`:'';
  }
  function busy(flag, text=''){
    pending=flag;
    root.querySelectorAll('[data-find], #finder button, #finder input, #category').forEach(b=>{
      if(flag){b.dataset.locked=String(b.disabled); b.disabled=true;}
      else if(b.dataset.locked!==undefined){ b.disabled=b.dataset.locked==='true';delete b.dataset.locked; }
    });
    $('liveProgress').innerHTML=flag?`<span class="busy">${icon('RefreshCw')}${esc(text)}</span>`:'';
    $('findResults').setAttribute('aria-busy',String(flag));
  }

  function candidate(p) {
    const [a,b]=p.ids.map(id=>map.get(id)), record=decision(p);
    const checked=review(p);
    const display=e=>`<div><strong>${esc(e.name)}</strong><small>ID ${esc(e.id.slice(0,8))}</small></div>`;
    return `<article class="pair-row">
      <div class="pair-names">${display(a)}<span class="pair-link">${icon('Link2')}</span>${display(b)}</div>
      <div class="pair-why"><div class="pair-signals">
        ${checked?`<span class="tag proof-${checked.status}">${grade[checked.status]}</span>`:''}
        <span class="tag">${label(p)}</span>
        ${record?`<span class="saved-hint">${icon('Check')}${decisionLabels[record.decision]} 기록 있음</span>`:''}</div>
        <p>${esc(checked?checked.sources[0].title:p.reason)}</p>
        ${ext(genrank+'q/'+encodeURIComponent(p.slug),info(p).text)}
      </div>
      <button class="btn" data-find="open" data-value="${p.pair}" aria-label="${esc(a.name)} 및 ${esc(b.name)} 대조하기">대조하기 ${icon('ChevronRight')}</button>
    </article>`;
  }
  function entityRow(e){
    const chosen = picked.indexOf(e.id);
    const rest = e.aliases.filter(a=>a!==e.name);
    return `<article class="entity-line">
      <label><input type="checkbox" data-pick="${e.id}" ${chosen!==-1?'checked':''}
        ${chosen===-1 && picked.length===2?'disabled':''} aria-label="${esc(e.name)} 선택">
        <span><strong>${esc(e.name)}</strong>${chosen===0?'<em>기준</em>':''}<small>ID ${e.id.slice(0,8)}</small>
        ${rest.length?`<small>별칭 · ${esc(rest.slice(0,4).join(' · '))}</small>`:''}</span>
      </label>
      <div class="entity-questions">${e.questions.filter(s=>!filter||data.questions[s].category===filter).map(s=>`<span>${esc(data.questions[s].text)}</span>`).join('')}</div>
      ${ext(href(e),'등록명 확인')}
    </article>`;
  }
  function shared(){
    if(picked.length!==2)return [];
    return map.get(picked[0]).questions.filter(s => map.get(picked[1]).questions.includes(s)
        && (!filter||data.questions[s].category===filter));
  }
  function manualPanel(){
    const options=shared();
    return `<div class="manual-panel">
      <div><strong>직접 대조 · ${picked.length}/2</strong>
      <p>${picked.length===2&&!options.length?'공통 질문이 없습니다. 다른 등록명을 선택하세요.':
           picked.length?picked.map(i=>esc(map.get(i).name)).join(' / '):'같은 질문의 등록명 두 개를 고르세요. 먼저 고른 이름이 기준입니다.'}</p></div>
      ${options.length?`<select id="shared" aria-label="공통 질문">${options.map(s=>`<option value="${s}">${esc(data.questions[s].text)}</option>`).join('')}</select>`:''}
      <button class="btn primary" data-find="pick" ${options.length?'':'disabled'}>선택한 이름 대조</button>
    </div>`;
  }

  function list(){
    if(!data)return;
    const pairs=data.pairs.filter(p=>!filter||info(p).category===filter);
    const entities=data.entities.filter(scope).sort((a,b)=>Number(b.direct)-Number(a.direct)||a.name.localeCompare(b.name,'ko'));
    const reviewed=pairs.filter(review);
    const auto=tab!=='entities';
    const visible=tab==='reviewed'?reviewed:auto?pairs:entities;
    const totals=Object.keys(grade).map(status=>{
      const count=reviewed.filter(p=>review(p).status===status).length;
      return count?`${grade[status]} ${count}쌍`:'';
    }).filter(Boolean).join(' · ');
    const count=page*pageSize;
    const noHit=query?`‘${esc(query)}’ 검색 결과가 없습니다`:'이 분류에는 검색 결과가 없습니다';
    const noPair=entities.length?'자동으로 찾은 후보가 없습니다':noHit;
    $('findResults').innerHTML=`
    <div class="search-info"><span>${query?`<strong>‘${esc(query)}’</strong> · `:''}${range(data.weeks)} · 질문 ${Object.keys(data.questions).length}개 · 등록 ID ${data.size}개</span>
    <span>${ext(genrank+'c/'+(filter||'products-health'),'출처: GenRank.com')}</span></div>
    <section class="results-list panel" aria-label="검색 결과">
      <div class="search-switch">
        <div><button data-find="pairs" aria-pressed="${tab==='pairs'}">동일 기기 후보 <b>${pairs.length}</b></button>
        <button data-find="reviewed" aria-pressed="${tab==='reviewed'}">자료 대조 <b>${reviewed.length}</b></button>
        <button data-find="entities" aria-pressed="${!auto}">등록명 <b>${entities.length}</b></button></div>
        <select id="category" aria-label="의료기기 분류"><option value="">전체 분류</option>
        ${Object.entries(data.categories).map(([k,v])=>`<option value="${k}" ${k===filter?'selected':''}>${esc(v)}</option>`).join('')}</select>
      </div>
      ${tab==='reviewed'?`<div class="review-summary"><strong>${totals||'이 목록에서 자료를 대조한 후보가 없습니다.'}</strong>
        <p>${reviewedOn.replaceAll('-','.')} 검토 · 제조사와 공공기관 등의 자료를 확인한 후보입니다. 대조하기를 눌러 출처와 주의점을 확인하세요.</p></div>`:''}
      ${!auto&&entities.length?manualPanel():''}
      ${visible.length ? visible.slice(0,count).map(auto?candidate:entityRow).join('') :
      tab==='reviewed'?`<div class="more"><button class="btn" data-find="${pairs.length?'pairs':'reset'}">${pairs.length?'검색한 후보 보기':'전체 후보 보기'}</button></div>`:
      `<div class="empty-search">${icon('Search')}<h2>${auto?noPair:noHit}</h2>
      <p>${entities.length?'등록명을 직접 대조하거나 검색어를 바꿔 보세요.':'제품명 일부나 다른 모델 번호로 검색해 보세요.'}</p>
      <button class="btn" data-find="${entities.length?'entities':'reset'}">${entities.length?'등록명 직접 선택':'전체 후보 보기'}</button></div>`}
      ${visible.length>count?`<div class="more"><button class="btn" data-find="more">더 보기 · ${count} / ${visible.length} ${icon('ChevronDown')}</button></div>`:''}
    </section>
    <p class="find-foot">한 쌍이 여러 질문에 나오면 질문마다 따로 검토합니다. 자동 탐지 결과는 동일 제품을 보증하지 않습니다.</p>`;
  }

  async function search(value, restore=false){
    if(pending)return;
    const next=value.trim();
    if(next && (next.length<2||next.length>100)){
      showError('제품명이나 모델 번호를 두 글자 이상 입력해 주세요.');
      $('query').focus();
      return;
    }
    showError('');
    busy(true,'GenRank에서 등록명과 공통 질문을 대조하고 있습니다.');
    try{
      const found=await postDiscovery('search',{q:next});
      query=next;
      $('query').value=query;
      data=found;
      map=new Map(data.entities.map(e=>[e.id,e]));
      picked=[];
      if(!restore){tab='pairs';page=1;}
      else page=expanded;
      persist();
      list();
      showError([initialError,found.warning].filter(Boolean).join(' '));
      initialError='';
    }catch(e){showError(e.message+(data?' 이전 검색 결과를 유지했습니다.':''),true);}
    finally{busy(false);}
  }

  async function open(button, payload){
    if(pending)return;
    const original=button.innerHTML;
    showError('');
    busy(true,'4주간의 실제 답변을 확인하고 있습니다.');
    button.classList.add('busy');
    button.innerHTML=icon('RefreshCw')+'대조 중';
    try{
      const result=await postDiscovery('compare',payload);
      persist();
      history.pushState({candidate:result},'', '/search?pair='+result.pair);
      window.scrollTo(0,0);
      location.reload();
    }catch(e){
      busy(false);
      button.classList.remove('busy');
      button.innerHTML=original;
      showError(e.message);
      $('findNotice').scrollIntoView({block:'center'});
    }
  }
  $('finder').addEventListener('submit',e=>{e.preventDefault();search($('query').value);});
  root.addEventListener('change',e=>{
    if(pending)return;
    const field=e.target;
    if(field.id==='category'){
      filter=field.value;
      page=1;picked=[];
      persist();list();$('category').focus({preventScroll:true});
    }
    if(field.dataset.pick){
      const id=field.dataset.pick;
      picked=field.checked?[...picked,id]:picked.filter(v=>v!==id);
      list();root.querySelector(`[data-pick="${id}"]`)?.focus({preventScroll:true});
    }
  });
  root.addEventListener('click',event=>{
    const btn=event.target.closest('[data-find]');
    if(!btn||btn.disabled||pending)return;
    const {find,value}=btn.dataset;
    if(find==='how')intro();
    else if(find==='retry')search($('query').value);
    else if(find==='keyword'||find==='reset'){
      filter='';
      $('query').value=value||'';
      search($('query').value);
    }else if(find==='pairs'||find==='entities'||find==='reviewed'){
      tab=find;page=1;picked=[];
      persist();list();root.querySelector(`[data-find="${tab}"]`)?.focus({preventScroll:true});
    }else if(find==='more'){page++;persist();list();}
    else if(find==='open')open(btn,{pair:value});
    else if(find==='pick')open(btn,{slug:$('shared').value,ids:picked});
  });
  search(query,true);
  return list;
}

