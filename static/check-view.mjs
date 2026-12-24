import {versions} from './sensitivity.mjs';

export function checkLink(check,open,icon,esc) {
  if(!check.full.valid)return '';
  return `<button class="check-link" data-action="inspect" aria-controls="check" aria-expanded="${open}">
    ${icon('Microscope')}<span><b>결론 점검</b><span>${esc(check.label)}</span>
    <strong>${esc(check.reason)}</strong></span>${icon(open?'ChevronUp':'ChevronRight')}</button>`;
}

export function checkView(s,check,axis,stamp,source,icon,esc) {
  const {basis,choices,kind,week,model,full}=check;
  const versionsUsed=versions(s);
  const flipCount=rows=>rows.filter(r=>r.flipped).length;
  const panel=axis==='week'?'측정 주':'AI 서비스';
  const value=r=>r.valid ? `<b>${r.count}/${r.valid}</b><span>${(100*r.count/r.valid).toFixed(1)}%</span>`:'—';
  const what={majority:'언급한 답변',presence:'언급한 답변',overlap:'선택한 ID가 두 개 이상 함께 나온 답변',extra:'비교 ID만 나온 답변'}[kind];
  return `<section id="check" class="panel check-view" aria-labelledby="check-title">
    <div class="sectionhead"><h2 id="check-title" tabindex="-1">결론 점검</h2><button class="plain" data-action="fold-check">접기 ${icon('ChevronUp')}</button></div>
    <div class="check-columns"><div class="check-note">
      <label for="criterion">${esc(basis)} · ${esc(stamp)}</label>
      <select id="criterion">${choices.map(opt=>`<option value="${opt.id}" ${opt.id===kind?'selected':''}>${opt.label}</option>`).join('')}</select>
      <p class="check-answer" role="status"><strong>${full.yes?'예.':'아니요.'}</strong> ${what}은 ${full.valid}건 중 ${full.count}건입니다.</p>
      <p>선택한 답변에서 한 주 또는 AI 한 곳씩 빼고 다시 셉니다. 각 행을 누르면 제외한 답변을 확인할 수 있습니다.</p>
      <p class="observed">기존 판정은 그대로 유지됩니다. ${versionsUsed.length>1?'측정 방법이 주마다 달라 원인을 단정할 수 없습니다. ':''}제외한 답변을 다른 답변으로 채우지 않습니다.</p>
      <div class="check-actions">${source}<button class="plain" data-action="copy-check">${icon('Copy')}점검 결과 복사</button></div>
    </div><div>
      <div class="check-switch" role="group" aria-label="제외할 단위">
        ${[['week','한 주씩 제외',week],['model','AI 한 곳씩 제외',model]].map(([id,label,rows])=>
        `<button data-action="split" data-val="${id}" aria-pressed="${axis===id}">${label}${flipCount(rows)?`<small>변경 ${flipCount(rows)}</small>`:''}</button>`).join('')}
      </div>
      <div class="test-row test-head"><span>제외한 ${panel}</span><span>해당 / 유효 답변</span><span>결론</span></div>
      <div class="test-row original"><span>제외 전</span><span>${value(full)}</span><strong>${full.yes?'예':'아니요'}</strong></div>
      ${check[axis].map(r=>`<button class="test-row ${r.flipped?'changed':''}" data-action="omit-trace" data-val="${esc(r.id)}" title="제외한 답변 확인">
        <span>${esc(r.name)}</span><span>${value(r)}</span>
        <strong>${r.yes===null?'비교 불가':(r.flipped?'변경':'유지')}${icon('ChevronRight')}</strong></button>`).join('')}
      ${check[axis].some(r=>!r.valid)?'<p class="fine">제외 후 남는 답변이 없으면 비교할 수 없습니다.</p>':''}
    </div></div></section>`;
}
