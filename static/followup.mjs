import {downloadTable, copy} from './plate.mjs';
import {savedGroup, followCSV, names} from './followup-rows.mjs';

const $ = id => document.getElementById(id);
const menu = [...document.querySelectorAll('.cohort-menu a')];
const cards = [...document.querySelectorAll('.cohort')];
const labels = JSON.parse($('ai-labels').textContent);
const note = $('follow-message');
const item = el => JSON.parse(el.dataset.item);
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
function display(key,filter='all',write=false) {
  const expired = !known.has(key);
  note.textContent = expired ? (key==='saved'
    ? '지난주에 저장한 후보를 확인할 수 없습니다. 아래는 공개 자료로 다시 고른 후보입니다.'
    : '선택한 주가 최근 자료에 없어 최신 결과를 표시합니다.')
    : key==='saved' ? savedHint : '';
  if (expired) key=fallback;
  const card = $(key), meta = JSON.parse(card.dataset.case);
  for (const p of cards) p.hidden = p !== card;
  for (const a of menu) {
    if (a===known.get(key)) a.setAttribute('aria-current','true');
    else a.removeAttribute('aria-current');
  }
  const rows = [...card.querySelectorAll('.follow-row')];
  const count = k => k==='all'? rows.length : rows.filter(r=>r.dataset.status===k).length;
  if (!Object.hasOwn(names,filter) || count(filter)===0) filter='all';
  if (write) history.replaceState(null,'','#'+key+(filter==='all'?'':'.'+filter));
  card.querySelector('.cohort-filter').hidden=false;
  for (const b of card.querySelectorAll('[data-filter]')) {
    const value = b.dataset.filter, n=count(value);
    b.hidden = !n;
    b.textContent = names[value]+' '+n+'개';
    b.setAttribute('aria-pressed',value===filter);
    b.onclick = () => display(key,value,true);
  }
  let first=true;
  for (const row of rows) {
    row.hidden=filter!=='all' && row.dataset.status!==filter;
    row.open=first && !row.hidden;
    if (row.open) first=false;
  }
  const tools=card.querySelector('.cohort-tools');
  tools.hidden=false;
  tools.querySelector('span').textContent=count(filter)+'개 표시';
  const csv=tools.querySelector('.export-follow');
  csv.hidden=!rows.length;
  csv.textContent=count(filter)+'개 CSV 저장';
  csv.onclick=()=>downloadTable(followCSV(meta,rows.map(item),labels,filter),
    'genrank-follow-'+meta.week+'-'+meta.length+'w-'+filter+'.csv','text/csv');
  const share=tools.querySelector('.share-follow');
  share.hidden=key==='saved';
  share.onclick=()=>copy(location.origin+location.pathname+'#'+key+(filter==='all'?'':'.'+filter),
    '기간과 판정이 담긴 링크를 복사했습니다.');
}

for (const a of menu) a.onclick=e=>{
  if (e.ctrlKey || e.metaKey || e.shiftKey || e.altKey) return;
  e.preventDefault();
  display(a.hash.slice(1),'all',true);
};
function fromURL() {
  const [key,filter] = location.hash.slice(1).split('.');
  display(key||fallback,filter);
}
fromURL();
window.addEventListener('hashchange', fromURL);
