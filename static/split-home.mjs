import { weeklyDelta, windowCSV } from './window-memory.mjs';
import { downloadTable } from './plate.mjs';
const group = document.querySelector('#split-steps');
const buttons = [...group.querySelectorAll('button')];
const summary = document.querySelector('#split-summary');
const explanations = [
  '해당 질문에서 처음 본 ID를 모두 남깁니다. 다른 질문에 이미 나온 기기도 섞일 수 있습니다.',
  '다른 질문에서 찾은 ID를 뺐습니다. 한 모델에 ID가 여러 개면 여전히 중복됩니다.',
  summary.textContent,
];
const rows = [...document.querySelectorAll('#new-model [data-outcome]')].map(row => ({
  row, label: row.querySelector('small'), text: row.querySelector('small').textContent,
}));
function step(n) {
  buttons.forEach((b,i) => b.setAttribute('aria-pressed', i === n));
  summary.textContent = explanations[n];
  for (const {row,label,text} of rows) {
    const kind = row.dataset.outcome;
    const keep = n === 0 || (n === 1 ? kind !== 'moved' : kind === 'candidate');
    row.classList.toggle('selected', keep);
    row.classList.toggle('excluded', !keep && (kind === 'moved' || kind === 'seen'));
    label.textContent = n === 2 || !keep ? text : n === 1 ? '전체 질문에서 처음' : '해당 질문에서 처음';
  }
}
buttons.forEach((b,i) => b.addEventListener('click', () => step(i)));
step(2);
group.hidden = false;

const sources = document.getElementById('split-sources');
function sourceList() {
  if (sources && location.hash === '#split-sources') sources.open = true;
}
sourceList();
window.addEventListener('hashchange',sourceList);

function weekly(root) {
  const data = JSON.parse(document.getElementById('window-data').textContent);
  const options = [...root.querySelectorAll('.window-tabs button')];
  const save = document.getElementById('remember-window'), clear = document.getElementById('forget-window');
  const note = document.getElementById('window-status');
  const csv = document.getElementById('window-csv');
  const key = 'oneDevice:weekly-candidates:v1';
  const savedLink = document.getElementById('saved-follow');
  let selected = 2, saved = null, unreadable = false;
  try {
    const raw = localStorage.getItem(key);
    if (raw) {
      saved = JSON.parse(raw);
      const state = weeklyDelta(data, saved, saved?.index).state;
      if (state === 'invalid') unreadable = true;
      else if (state !== 'expired') selected = saved.index;
    }
  } catch { unreadable = true; }
  function select(i) {
    selected = i;
    csv.hidden = data.options[i].length === 0;
    save.disabled = csv.hidden;
    csv.textContent = (i+1) + '주 기준 후보 ' + data.options[i].length + '개 CSV';
    options.forEach((button,n) => {
      document.getElementById(button.getAttribute('aria-controls')).hidden = n !== i;
      button.setAttribute('aria-pressed', n === i);
    });
    const prior = !unreadable && [saved, saved?.last].some(x=>
      x?.week === data.dates.at(-2) && Array.isArray(x?.ids) && x.ids.length);
    savedLink.hidden = !prior;
    save.textContent = saved || unreadable ? '이번 주 후보 저장' : '이 기준 저장';
    clear.hidden = !saved && !unreadable;
    if (save.disabled) { note.textContent = '이 기간에는 저장할 후보가 없습니다. 다른 기간을 선택하세요.'; return; }
    if (unreadable) { note.textContent = '저장한 기준을 읽지 못했습니다. 기간을 다시 선택하세요.'; return; }
    if (!saved) { note.textContent = '이 브라우저에 후보를 저장하면 다음 주에 다시 나온 모델을 확인할 수 있습니다.'; return; }
    const diff = weeklyDelta(data,saved,i);
    const prefix = saved.week + ' · 이전 ' + (saved.index+1) + '주 기준';
    const messages = {
      same:prefix + '을 저장했습니다.',
      other:prefix + '을 저장했습니다. 같은 기간을 골라 비교하세요.',
      expired:'저장한 주가 최근 4주를 벗어났습니다. 현재 기준을 새로 저장하세요.',
      corrected:'같은 주의 후보 목록이 바뀌었습니다. 최신 근거를 확인하세요.',
      later:prior ? prefix + '으로 고른 후보 ' + diff.before + '개를 이번 주 전체 답변과 대조하세요.'
        : '후보 추적은 바로 다음 주에만 가능합니다. 이번 주 후보를 새로 저장하세요.',
    };
    note.textContent = messages[diff.state];
  }
  options.forEach((button,i) => button.onclick = () => select(i));
  csv.onclick = () => downloadTable(windowCSV(data,selected),
    'genrank-' + data.week + '-prior-' + (selected+1) + 'w.csv', 'text/csv');
  save.onclick = () => {
    const ids = data.options[selected];
    if (!ids.length) return;
    const next = {index:selected, week:data.week, ids, models:ids.map(id => {
      const {licence,code} = data.evidence[id];
      return [licence,code];
    })};
    if (saved && !unreadable && saved.week === data.dates.at(-2))
      next.last = {index:saved.index, week:saved.week, ids:saved.ids, models:saved.models};
    else if (saved?.last?.week === data.dates.at(-2)) next.last = saved.last;
    try { localStorage.setItem(key,JSON.stringify(next)); }
    catch { note.textContent = '이 브라우저에서는 저장할 수 없습니다. 근거 CSV를 받아 두세요.'; return; }
    saved = next; unreadable = false; select(selected);
  };
  clear.onclick = () => {
    try { localStorage.removeItem(key); }
    catch { note.textContent = '저장한 기준을 지우지 못했습니다. 브라우저 설정을 확인하세요.'; return; }
    saved = null; unreadable = false; select(selected); save.focus();
  };
  root.querySelector('.window-tabs').hidden = false;
  root.querySelector('.window-save').hidden = false;
  select(selected);
}
const picker = document.getElementById('window-check');
if (picker) weekly(picker);
