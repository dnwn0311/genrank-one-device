import {downloadTable, copy} from './plate.mjs';
import {savedGroup, followCSV, names, includesRow} from './followup-rows.mjs';

const $ = id => document.getElementById(id);
const menu = [...document.querySelectorAll('.cohort-menu a')];
const cards = [...document.querySelectorAll('.cohort')];
const labels = JSON.parse($('ai-labels').textContent);
const note = $('follow-message');
const item = el => ({...JSON.parse(el.dataset.item),sources:JSON.parse(el.dataset.sources)});
let savedHint = '';

function restore() {
  const pool = $('saved-pool');
  if (!pool) return;
  let saved;
  try { saved = JSON.parse(localStorage.getItem('oneDevice:weekly-candidates:v1')); }
  catch { return; }
  const card = $('saved'), meta = JSON.parse(card.dataset.case);
  const rows = [...pool.content.children];
  const found = savedGroup(saved,meta.week,rows.map(item));
  if (!found) return;
  meta.length = found.length;
  card.dataset.case = JSON.stringify(meta);
  card.querySelector('.history-size').textContent = '내가 저장한 이전 ' + found.length + '주 기준';
  const selected = rows.filter(r=>found.ids.has(item(r).before.id));
  const count = k => selected.filter(r=>r.dataset.status===k).length;
  card.querySelector('.base-count').textContent = selected.length;
  card.querySelector('em').textContent = (count('model')+count('id'))+'개';
  card.querySelector('.tally').textContent = '같은 ID '+count('id')+'개 · 다른 ID로 나온 같은 모델 '+count('model')+
    '개 · 판정 보류 '+count('hold')+'개 · 표본 미확인 '+count('missing')+'개';
  pool.replaceWith(...selected);
  menu.find(a=>a.hash==='#saved').hidden = false;
  if (found.legacy) savedHint = '이전에 저장한 ID를 현재 허가 자료로 다시 대조했습니다.';
}

restore();
const known = new Map(menu.filter(a=>!a.hidden).map(a=>[a.hash.slice(1),a]));
const fallback = cards[0].id;
function display(key,filter='all',write=false,omit='') {
  const expired = !known.has(key);
  note.textContent = expired ? (key==='saved'
    ? '지난주에 저장한 후보를 확인할 수 없습니다. 공개 자료를 보려면 위에서 기간을 선택하세요.'
    : '선택한 주가 최근 자료에 없습니다. 위에서 최신 기간을 선택하세요.')
    : key==='saved' ? savedHint : '';
  const card = expired ? null : $(key);
  for (const p of cards) p.hidden = p !== card;
  for (const a of menu) {
    if (a===known.get(key)) a.setAttribute('aria-current','true');
    else a.removeAttribute('aria-current');
  }
  if (expired) return;
  const meta = JSON.parse(card.dataset.case);
  const rows = [...card.querySelectorAll('.follow-row')];
  const data = rows.map(item);
  const count = k => data.filter(x=>includesRow(x,k)).length;
  const group = card.querySelector('.ai-check');
  const select = group?.querySelector('select');
  const single = count('single'), multi = count('multi'), matched = single+multi;
  const invalid = !Object.hasOwn(names,filter) || (filter!=='all' && !count(filter)) ||
    (omit && (!matched || !select || ![...select.options].some(o=>o.value===omit)));
  if (invalid) {
    note.textContent='이 조건의 결과가 없습니다. 기간이나 표시할 범위를 다시 선택하세요.';
    omit='';
  }
  const suffix = omit ? '.omit-'+encodeURIComponent(omit) : filter==='all'?'':'.'+filter;
  if (write) history.replaceState(null,'','#'+key+suffix);
  const visible = data.map(x=>!invalid && includesRow(x,filter,omit));
  const shown = visible.filter(Boolean).length;
  if (group) {
    group.hidden = !matched;
    group.querySelector('.ai-options').hidden=false;
    group.querySelector('.ai-finding').textContent='재확인한 '+matched+'개 중 '+single+'개는 AI 한 곳에서만 나왔습니다.';
    select.value = omit;
    select.onchange = () => display(key,'all',true,select.value);
    group.querySelector('.ai-delta').textContent = omit ?
      (labels[omit]||omit)+' 제외 시 '+matched+'개 → '+(matched-shown)+'개. '+
      (shown?'아래 '+shown+'개가 이 AI에서만 나왔습니다.':'빠지는 후보가 없습니다.') : '';
  }
  card.querySelector('.cohort-filter').hidden=false;
  for (const b of card.querySelectorAll('[data-filter]')) {
    const value = b.dataset.filter, n=count(value);
    const service = value==='single'||value==='multi';
    b.hidden = !n && !service;
    b.disabled = !n;
    b.textContent = names[value]+' '+n+'개';
    b.setAttribute('aria-pressed',!invalid && !omit && value===filter);
    b.onclick = () => display(key,value,true);
  }
  let first=true;
  for (const [i,row] of rows.entries()) {
    row.hidden=!visible[i];
    row.open=first && !row.hidden;
    if (row.open) first=false;
  }
  const tools=card.querySelector('.cohort-tools');
  tools.hidden=!!invalid;
  tools.querySelector('span').textContent=shown+'개 표시';
  const csv=tools.querySelector('.export-follow');
  csv.hidden=!shown;
  csv.textContent=shown+'개 CSV 저장';
  const exportName = omit?'omit-'+omit.replace(/[^a-z0-9.-]+/gi,'-'):filter;
  csv.onclick=()=>downloadTable(followCSV(meta,data,labels,filter,omit),
    'genrank-follow-'+meta.week+'-'+meta.length+'w-'+exportName+'.csv','text/csv');
  const share=tools.querySelector('.share-follow');
  share.hidden=key==='saved';
  share.onclick=()=>copy(location.origin+location.pathname+'#'+key+suffix,
    '기간과 판정이 담긴 링크를 복사했습니다.');
}

for (const a of menu) a.onclick=e=>{
  if (e.ctrlKey || e.metaKey || e.shiftKey || e.altKey) return;
  e.preventDefault();
  display(a.hash.slice(1),'all',true);
};
function fromURL() {
  const [key,...parts] = location.hash.slice(1).split('.');
  const filter=parts.length ? parts.join('.') : 'all';
  if (key && filter.startsWith('omit-') && filter.length>5) {
    let ai;
    try { ai=decodeURIComponent(filter.slice(5)); } catch { ai=null; }
    if (ai) return display(key,'all',false,ai);
  }
  display(key || (parts.length ? '' : fallback),filter);
}
fromURL();
note.removeAttribute('data-wait');
window.addEventListener('hashchange', fromURL);
