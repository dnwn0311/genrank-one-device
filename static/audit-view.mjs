import {maxBytes,reconcile,simulate} from './reconcile.mjs';
import {short,labels,questions} from './follow.mjs';

export function auditView(el,p,kind,{esc,icon,preview,exampleURL,sourceLink}){
  const source=preview?(p.decision==='same'?'통합 가정':'기준명만 가정'):labels[p.decision];
  el.innerHTML=`<summary>${icon('Microscope')}노트북 검산 <span>파일을 열거나 연결 오류를 실험하세요</span>${icon('ChevronDown')}</summary>
    <div class="audit-body">
    <p><strong>${esc(p.entities[0].name)} · ${source}</strong> · ${p.from} → ${p.to} · ${esc(questions[kind])} ${sourceLink}</p>
    <p>이 작업대에서 받은 .ipynb와 AI별 연결을 비교합니다. 파일을 전송하거나 코드를 실행하지 않습니다.</p>
    <div class="audit-actions"><button class="btn primary" data-read-book>노트북 열기</button>
      <input type="file" hidden accept=".ipynb" aria-label="재현 노트북 선택">
      <button class="btn" data-simulate>연결 오류 실험</button></div>
    <div class="audit-output" role="status" aria-live="polite" aria-atomic="true"></div></div>`;
  const output=el.querySelector('.audit-output');
  const file=el.querySelector('input');
  let order=0;
  function show(result,example){
    const {reference,file,sameTotals,differences,codeMatches}=result;
    const amounts=counts=>counts.map(([hits,total],i)=>short(i?p.to:p.from)+' '+(total?hits+'/'+total+'건':'비교 불가')).join(' → ');
    const name=example?'실험용 복사본':'선택한 노트북';
    const same=!differences.length&&codeMatches;
    const label=differences.length?`${sameTotals?'합계 일치':'합계 불일치'} · AI별 기록 ${differences.length}건 다름`:
      codeMatches?'AI별 연결과 계산 코드가 일치합니다':'연결은 같지만 계산 코드나 기준값이 다릅니다';
    output.innerHTML=`<div class="audit-result ${same?'match':''}">
       <p>${example?'실험용 복사본에서만 한 건을 다른 AI로 옮겼습니다. 실제 수집 오류가 아닙니다.':'선택한 노트북과 현재 화면을 비교했습니다.'}</p>
       <h3>${label}</h3>
       <p>공통 AI 기준 · ${sameTotals?'양쪽 모두':'작업대'} ${amounts(reference)}${sameTotals?'':`<br>${name} ${amounts(file)}`}</p>
       ${differences.length?`<table><caption>주차와 AI별 차이</caption><thead><tr><th scope="col">측정 주 · AI</th><th scope="col">작업대</th><th scope="col">${name}</th></tr></thead>
       <tbody>${differences.map(d=>`<tr><th scope="row">${short(d.week)} · ${esc(d.model)}</th><td>${esc(d.reference)}</td><td>${esc(d.file)}</td></tr>`).join('')}</tbody></table>`:''}
       ${!codeMatches?'<p>계산 코드나 기준값이 원본과 다릅니다. 다시 내보낸 파일을 사용하세요.</p>':''}
       ${example?'<button class="plain" data-original>원래 AI별 연결로 돌아가기 ↑</button>':`<p>${same?'출력과 메모는 비교하지 않습니다. 파일의 출처와 실행 안전성은 별도로 확인하세요.':'제품 ID와 측정 시점이 같은지 판정 기록에서 확인하세요.'}</p>`}
       <button class="plain" data-clear>검산 결과 지우기</button></div>`;
    output.querySelector('[data-clear]').onclick=()=>{output.replaceChildren();el.querySelector('[data-read-book]').focus();};
    const original=output.querySelector('[data-original]');
    if(original)original.onclick=()=>{
      const start=document.querySelector('.wk-data');
      start.tabIndex=-1;
      start.focus({preventScroll:true});
      start.scrollIntoView({block:'start'});
    };
  }
  el.querySelector('[data-read-book]').onclick=()=>file.click();
  el.querySelector('[data-simulate]').onclick=()=>{
    order++;
    try{show(simulate(p,kind),true);}
    catch(e){output.innerHTML=`<p class="audit-warn">${esc(e.message)} <a href="${exampleURL}">바로잰 실험 열기</a></p>`;}
  };
  file.onchange=async()=>{
    const book=file.files[0];
    file.value='';
    if(!book)return;
    const token=++order;
    if(book.size>maxBytes){output.textContent='1 MB 이하의 파일을 선택하세요. 실행 결과를 지우고 다시 저장해도 됩니다.';return;}
    output.textContent='연결을 비교하고 있습니다.';
    try{
      const text=await book.text();
      if(token===order)show(reconcile(p,kind,text),false);
    }catch(e){if(token===order)output.textContent=e.name==='Error'?e.message:'파일을 읽지 못했습니다. 다시 선택하세요.';}
  };
}
