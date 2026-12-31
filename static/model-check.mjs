// A counterfactual aggregation, never a change to the source answer or the user's device decisions.
import {HOME, tell, copy, still} from './plate.mjs';
import {summarize, compareWeeks, auditCSV, trialCSV} from './model-counts.mjs';

const $ = id => document.getElementById(id);
const {cases, labels} = JSON.parse($('model-data').textContent);
const picker = $('audit-case'), panel = $('audit-live'), weeks = panel.querySelector('.audit-weeks');
const toggle = $('audit-toggle'), pin = $('audit-pin'), status = $('audit-status');
const name = id => Object.hasOwn(labels, id) ? labels[id] : id;
const day = s => s.slice(5).replace('-', '.');
const savedKey = 'model-check:v1:' + HOME;
const node = (tag, text, cls = '') => {
  const el = document.createElement(tag);
  el.className = cls;
  el.textContent = text;
  return el;
};
let baseline, storageOK = true, compact = false, selected;
const belongs = (a, b) => a?.slug === b.slug && a?.device === b.device;

// Store only the selected question, licence and week. Recompute both sides against the same
// licence list on return, so a correction to a model is not presented as a week-to-week change.
try {
  const data = JSON.parse(localStorage.getItem(savedKey));
  if (data && typeof data.slug === 'string' && typeof data.device === 'string' &&
      /^\d{4}-\d{2}-\d{2}$/.test(data.week)) baseline = data;
} catch {
  status.textContent = '이 브라우저의 기록을 읽을 수 없습니다. CSV로 보관하세요.';
  storageOK = false;
}
const active = () => cases[picker.selectedIndex];
const saved = () => cases.find(c => belongs(baseline, c));

function showBaseline() {
  $('audit-return')?.remove();
  const current = saved();
  if (!baseline) return;
  const bar = node('div', '', 'audit-return');
  bar.id = 'audit-return';
  const resume = node('a', '저장한 질문 다시 확인');
  if (current) {
    const from = current.weeks.find(w => w.week === baseline.week), last = current.weeks.at(-1);
    let note = '기준 주가 최근 4주 범위를 벗어났습니다';
    if (from === last) note = `${day(last.week)} 주 저장됨 · 다음 측정 대기 중`;
    else if (from) {
      const cmp = compareWeeks(from, last);
      note = `${day(from.week)} → ${day(last.week)} · ` + (cmp.common.length
        ? `공통 AI ${cmp.common.length}곳 중 모델 겹침 ${cmp.before}곳 → ${cmp.after}곳` : '공통 응답 없음');
    }
    resume.textContent = `${current.question} · ${current.licence} / ${note}`;
    const priorTrial = trials.find(t => t.dataset.question === current.slug &&
      t.dataset.device === current.device && t.dataset.period === baseline.week);
    if (priorTrial && from && from !== last && last.ok.length) {
      const sameCoverage = from.ok.length === last.ok.length && from.ok.every(ai => last.ok.includes(ai));
      const codes = [...priorTrial.querySelectorAll('tr[data-model]')].map(t=>t.dataset.model).sort().join('|');
      const again = trials.some(t => t.dataset.question === current.slug && t.dataset.device === current.device &&
        t.dataset.period === last.week && [...t.querySelectorAll('tr[data-model]')].map(r=>r.dataset.model).sort().join('|') === codes);
      if (sameCoverage) resume.textContent += again ? ' · 최근 주에도 두 모델의 순서 역전' : ' · 최근 주에는 두 모델의 순서 역전 미확인';
    }
  }
  resume.href = '#model-check';
  resume.addEventListener('click', () => {
    if (current) {
      picker.selectedIndex = cases.indexOf(current);
      if (storageOK) status.textContent = '';
      openCase(true);
    } else status.textContent = '이번 자료에는 저장한 질문과 허가번호의 겹침이 없습니다. 아래에서 기록을 지울 수 있습니다.';
  });
  bar.append(resume);
  document.querySelector('main').prepend(bar);
}
function showChange(item) {
  const out = $('audit-change');
  out.replaceChildren();
  const prior = item.weeks[selected - 1], chosen = item.weeks[selected];
  const stored = belongs(baseline, item);
  const anchor = stored && item.weeks.find(w => w.week === baseline.week);
  const reverse = anchor && anchor.week > chosen.week;
  const now = reverse ? anchor : chosen;
  const from = reverse ? chosen : anchor && anchor !== chosen ? anchor : prior;
  if (stored && !anchor) {
    out.append(node('p', '저장한 기준 주가 최근 4주 범위를 벗어났습니다. 기준을 다시 저장하세요.'));
  } else if (anchor === chosen) {
    const next = chosen === item.weeks.at(-1) ? '다음 측정을 기다리고 있습니다.' : '다른 주를 골라 기준 주와 비교하세요.';
    out.append(node('p', '선택한 주가 저장한 기준입니다. ' + next + (prior ? ' 아래는 직전 주와의 비교입니다.' : '')));
  }
  if (from) {
    const cmp = compareWeeks(from, now);
    out.append(node('h3', `${from === anchor ? '저장한 ' : ''}${day(from.week)} 주와 ${now === anchor && reverse ? '저장한 ' : ''}${day(now.week)} 주 비교`));
    if (!cmp.common.length) {
      out.append(node('p', '두 주 모두 정상 응답한 AI가 없어 변화를 계산하지 않았습니다.'));
    } else {
      out.append(node('p', `공통 AI ${cmp.common.length}곳 중 두 모델 이상을 함께 언급한 곳은 ${cmp.before}곳 → ${cmp.after}곳입니다.`));
      for (const [label, ids] of [['새로 겹침', cmp.entered], ['겹침 사라짐', cmp.left], ['남는 모델 또는 빠지는 모델 변경', cmp.changed]]) {
        if (ids.length) out.append(node('p', label + ' · ' + ids.map(name).join(', '), 'audit-diff'));
      }
      if (!(cmp.entered.length + cmp.left.length + cmp.changed.length))
        out.append(node('p', cmp.before ? '겹친 AI와 첫 모델, 제외되는 모델이 모두 같습니다.' : '두 주 모두 모델 겹침을 확인하지 못했습니다.'));
      if (!from.version || !now.version) out.append(node('p', '측정 방법 버전을 확인할 수 없어 변화의 원인을 판단하기 어렵습니다.'));
      else if (from.version !== now.version)
        out.append(node('p', `측정 방법도 v${from.version}에서 v${now.version}로 바뀌었습니다. AI 자체의 변화로 단정할 수 없습니다.`));
    }
    if (cmp.excluded.length) out.append(node('p', '한 주만 응답해 제외한 곳 · ' + cmp.excluded.map(name).join(', ')));
  } else if (anchor !== chosen) out.append(node('p', '가장 이른 측정 주입니다. 뒤의 주를 고르면 전주와 비교합니다.'));
  if (baseline) {
    const savedItem = saved();
    const info = node('div', '', 'audit-stored');
    info.append(node('span', savedItem ? `저장한 기준 · ${savedItem.question} · ${savedItem.licence} / ${day(baseline.week)} 주` : '기존 기준은 현재 목록에 없습니다.'));
    const clear = node('button', '기준 삭제');
    clear.type = 'button';
    clear.addEventListener('click', () => setBaseline(null));
    info.append(clear);
    out.append(info);
  }
}
function render() {
  const item = active(), row = item.weeks[selected];
  $('audit-question').textContent = item.question;
  const stat = summarize(row);
  for (const [i,b] of [...weeks.children].entries()) b.setAttribute('aria-pressed', String(i === selected));
  toggle.disabled = !stat.hits;
  if (!stat.hits) compact = false;
  toggle.textContent = compact ? '빠진 모델 되살리기' : '첫 모델만 남기기';
  toggle.setAttribute('aria-pressed', String(compact));
  const lead = $('audit-summary'), list = $('audit-rows');
  list.replaceChildren();
  lead.replaceChildren(node('p', row.week + ' 시작 주 · ' + item.licence, 'audit-meta'));
  if (!stat.responses) lead.append(node('h3', '정상 답변이 없어 집계할 수 없습니다.'));
  else if (!stat.hits) lead.append(node('h3', `정상 답변 ${stat.responses}건에서 모델 겹침을 확인하지 못했습니다.`));
  else {
    lead.append(node('h3', compact
      ? `겹친 답변 ${stat.hits}건에서 모델 언급 ${stat.models}개 중 ${stat.lost}개가 빠집니다.`
      : `정상 답변 ${stat.responses}건 중 ${stat.hits}건에 서로 다른 모델이 있습니다.`));
    const products = new Map(row.hits.flatMap(h => h.models.map(m => [m.code, m.names[0]])));
    const summary = compact ? stat.byCode.map(c => `${products.get(c.code)} ${c.count}회`).join(' · ')
      : '한 답변에서 이 번호로 처음 나온 모델만 남겨 보세요.';
    lead.append(node('p', compact ? '제외되는 모델(대표명) · ' + summary : summary));
  }
  for (const hit of row.hits) {
    const group = node('div', '', 'audit-line');
    group.append(node('strong', name(hit.ai)));
    const cells = node('div', '', 'audit-models');
    for (const [i, model] of hit.models.entries()) {
      const removed = compact && i > 0;
      const cell = node('div', '', removed ? 'audit-skip' : '');
      cell.append(node('span', compact ? (removed ? '제외' : '유지') : `${i+1}번째`));
      cell.append(node(removed ? 's' : 'b', model.spellings.join(' / ')));
      cell.append(node('small', model.code));
      cells.append(cell);
    }
    group.append(cells);
    if (hit.unknown.length) group.append(node('p', '모델명 미확인으로 별도 제외 · ' + hit.unknown.join(', ')));
    list.append(group);
  }
  showChange(item);
  const matching = belongs(baseline, item) && baseline.week === row.week;
  pin.disabled = !storageOK || matching || !stat.responses;
  pin.textContent = matching ? '기준 주 저장됨' : baseline ? '비교 기준 바꾸기' : '이 주를 기준으로 저장';
  $('audit-source').href = 'https://www.genrank.com/ko-kr/q/' + encodeURIComponent(item.slug);
  const suffix = document.documentElement.hasAttribute('data-static') ? '/' : '';
  $('audit-licence').href = `${HOME}/licences/${encodeURIComponent(item.device)}${suffix}`;
  $('audit-trace').href = `${HOME}/answers/${encodeURIComponent(item.slug)}${suffix}#trace-${row.week}`;
  updateFollow();
}
function openCase(latest = false) {
  const item = active();
  selected = latest ? item.weeks.length - 1 : item.weeks.findLastIndex(w => w.hits.length);
  compact = false;
  weeks.replaceChildren();
  item.weeks.forEach((w,i) => {
    const b = node('button', day(w.week));
    b.type = 'button';
    b.append(node('small', w.ok.length ? `${w.hits.length}/${w.ok.length}건` : '자료 없음'));
    b.setAttribute('aria-label', `${w.week} 주, 정상 응답 ${w.ok.length}건 중 겹침 ${w.hits.length}건`);
    b.addEventListener('click', () => { selected = i; if (storageOK) status.textContent = ''; render(); });
    weeks.append(b);
  });
  render();
}
function setBaseline(next) {
  try {
    if (next) localStorage.setItem(savedKey, JSON.stringify(next));
    else localStorage.removeItem(savedKey);
    baseline = next;
    for (const trial of trials) trial.querySelector('.trial-note').textContent = '';
    showBaseline();
    render();
    status.textContent = next ? '이 브라우저에 질문과 허가번호, 기준 주를 저장했습니다. 다음 방문 때 첫 화면에서 이어 보세요.' : '저장한 비교 기준을 지웠습니다.';
    if (!next) pin.focus();
  } catch {
    status.textContent = '기록을 변경하지 못했습니다. 브라우저 저장 설정을 확인하거나 CSV로 보관하세요.';
  }
}
picker.replaceChildren(...cases.map((c,i) => new Option(`${c.licence} · ${c.question}`, String(i))));
picker.addEventListener('change', () => { if (storageOK) status.textContent = ''; openCase(); });
toggle.addEventListener('click', () => { compact = !compact; render(); });
pin.addEventListener('click', () => {
  const {slug, device, weeks:rows} = active();
  setBaseline({slug, device, week:rows[selected].week});
});
function downloadCSV(data, filename) {
  const a = document.createElement('a');
  a.href = URL.createObjectURL(new Blob([data], {type:'text/csv;charset=utf-8'}));
  a.download = filename;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 15000);
}
$('audit-csv').addEventListener('click', () => {
  const item = active();
  downloadCSV(auditCSV(item, labels), `모델별_집계_실험_${item.slug}_${item.device}_${item.weeks[0].week}_${item.weeks.at(-1).week}.csv`);
  tell('선택한 질문의 전체 기간을 CSV로 내보냈습니다.');
});
// The lead experiment uses the same single saved comparison as the weekly view.
// Read the server-rendered counters so opening the page without JS still shows the finding.
const lead = $('recheck'), trials = [...document.querySelectorAll('.trial')];
function updateFollow() {
  for (const el of trials) {
    const {question, device, period} = el.dataset;
    const same = baseline?.slug === question && baseline.device === device && baseline.week === period;
    const save = el.querySelector('[data-follow]');
    save.disabled = !storageOK || same;
    save.textContent = same ? '기준 주 저장됨' : baseline ? '저장한 기준 바꾸기' : '이 주를 기준으로 저장';
  }
}
function prepareTrial(el) {
  const {question, device, period, licence, total} = el.dataset;
  const item = cases.find(c => c.slug === question && c.device === device);
  if (!item) return;
  const periodIndex = item.weeks.findIndex(w => w.week === period);
  if (periodIndex < 0) return;
  const note = el.querySelector('.trial-note'), announcement = el.querySelector('.finding');
  const inputs = [...el.querySelectorAll('input[data-side]')];
  const result = [...el.querySelectorAll('[data-count]')];
  const products = result.map(cell => cell.parentElement.querySelector('th').firstChild.textContent);
  const before = result.map(cell => cell.previousElementSibling.textContent);
  const shortened = result.map(cell => Number(cell.dataset.count));
  const original = shortened.map((n,i) => n + inputs.filter(box => Number(box.dataset.side) === i).length);
  if (!original.every((n,i) => n + '곳' === before[i])) return;
  const lines = result.map(cell => cell.parentElement);
  function recount(animate = false) {
    const counts = shortened.slice();
    const checked = inputs.filter(box => box.checked);
    for (const box of checked) counts[Number(box.dataset.side)]++;
    result.forEach((cell,i) => {cell.textContent = counts[i] + '곳';});
    const diff = counts[1] - counts[0];
    const first = diff > 0 ? lines[1] : lines[0];
    const body = first.parentElement;
    if (diff && first !== body.firstElementChild) {
      const tops = lines.map(line => line.getBoundingClientRect().top);
      body.prepend(first);
      if (animate && !still.matches) lines.forEach((line,i) => {
        const offset = tops[i] - line.getBoundingClientRect().top;
        line.animate([{transform:`translateY(${offset}px)`},{transform:'translateY(0)'}],
          {duration:330,easing:'cubic-bezier(.18,.75,.25,1)'});
      });
    }
    el.querySelector('[data-rule]').textContent = checked.length ? '복원 후' : '첫 모델만';
    announcement.dataset.state = diff > 0 ? 'flipped' : diff ? 'normal' : 'tie';
    announcement.querySelector('b').textContent = diff > 0 ? '순서 역전' : diff ? '원래 순서' : '동률';
    announcement.querySelector('span').textContent = diff
      ? `${products[diff > 0 ? 1 : 0]} 언급이 ${Math.abs(diff)}곳 더 많습니다.`
      : `두 모델 모두 ${counts[0]}곳에서 언급됐습니다.`;
    return {counts, checked};
  }
  for (const box of inputs) box.addEventListener('change', () => {
    note.textContent = '';
    recount(true);
  });
  el.querySelector('[data-trial-csv]').addEventListener('click', () => {
    const rows = JSON.parse(el.querySelector('.trial-evidence').textContent);
    const restored = inputs.filter(b => b.checked).map(b=>({ai:b.dataset.ai,side:Number(b.dataset.side)}));
    const csv = trialCSV(item, item.weeks[periodIndex], rows, products, restored, labels);
    downloadCSV(csv, `언급_검산_${question}_${device}_${period}_${products.join('_')}.csv`);
    tell(`정상 답변 ${total}건과 현재 복원 상태를 CSV에 담았습니다.`);
  });
  el.querySelector('[data-report]').addEventListener('click', () => {
    const {counts, checked} = recount();
    const pair = nums => products.map((p,i) => `${p} ${nums[i]}곳`).join(', ');
    const changes = checked.map(box => `${box.dataset.who}의 ${products[Number(box.dataset.side)]}`);
    const text = [
      `${period} 시작 주 ‘${item.question}’ 정상 답변 ${total}건에서 ${licence}의 모델별 언급은 ${pair(original)}이었다.`,
      `같은 답변에서 이 허가번호의 첫 모델만 남기면 ${pair(shortened)}으로 순서가 뒤집힌다.`,
      ...(changes.length ? [`${changes.join(', ')} 언급을 복원한 실험 결과는 ${pair(counts)}이다.`] : []),
      '집계 기준에 따른 차이로, 기기 성능이나 시간에 따른 변화를 뜻하지 않는다.',
      '출처: GenRank.com ' + el.querySelector('.trial-foot a').href,
      '검산 링크' + (/^(localhost|127\.0\.0\.1|\[::1\])$/.test(location.hostname) ? ' (이 PC 전용)' : '') +
        ' ' + HOME + '/#proof=' + el.dataset.run + '.' + inputs.map(box => Number(box.checked)).join('')
    ].join(' ');
    copy(text, '측정 주와 출처를 포함한 보고서 문장을 복사했습니다.');
  });
  el.querySelector('[data-follow]').addEventListener('click', () => {
    setBaseline({slug:question, device, week:period});
    note.textContent = status.textContent + (el.querySelector('[data-follow]').disabled
      ? ' 비교할 때는 이 허가번호에 다른 모델이 함께 나온 AI 수를 봅니다.' : '');
  });
  el.querySelector('[data-continue]').addEventListener('click', () => {
    picker.selectedIndex = cases.indexOf(item);
    openCase();
    selected = periodIndex;
    render();
  });
  el.querySelector('fieldset').hidden = false;
  el.querySelector('.trial-tools').hidden = false;
  if (!storageOK) note.textContent = '이 브라우저에서 저장이 차단됐습니다. 보고서 문장 복사를 이용하세요.';
  recount();
}
if (lead) {
  const links = [...lead.querySelectorAll('nav a')];
  const activate = index => {
    lead.querySelector('.replay-note').hidden = true;
    trials.forEach((t,i) => {
      t.hidden = index !== i;
      if (index === i) links[i].setAttribute('aria-current','true');
      else links[i].removeAttribute('aria-current');
    });
  };
  trials.forEach(prepareTrial);
  links.forEach((a,i) => a.addEventListener('click', e => {
    if (e.ctrlKey || e.metaKey || e.altKey || e.shiftKey) return;
    e.preventDefault();
    activate(i);
  }));
  const jump = () => {
    if (location.hash.startsWith('#proof=')) {
      const note = lead.querySelector('.replay-note');
      const run = /^#proof=([a-f0-9]{20})\.([01]+)$/.exec(location.hash);
      const index = run ? trials.findIndex(t => t.dataset.run === run[1]) : -1;
      const boxes = index < 0 ? [] : [...trials[index].querySelectorAll('input[data-side]')];
      if (index < 0 || !boxes.length || boxes.length !== run[2].length) {
        note.textContent = '이 링크의 검산 자료가 바뀌었거나 기간을 벗어났습니다. 아래는 현재 사례입니다. 원래 보고서는 저장한 CSV와 대조하세요.';
      } else {
        activate(index);
        boxes.forEach((box,i) => { box.checked = run[2][i] === '1'; });
        boxes[0].dispatchEvent(new Event('change'));
        note.textContent = '보고서에 담긴 실험을 불러왔습니다. 복원할 언급을 바꿔 직접 검산하세요.';
      }
      note.hidden = false;
      lead.scrollIntoView({block:'start'});
      return;
    }
    const index = links.findIndex(a => a.hash === location.hash);
    if (index >= 0) {activate(index);trials[index].scrollIntoView({block:'nearest'});}
  };
  activate(0);
  jump();
  window.addEventListener('hashchange',jump);
}
showBaseline();
openCase();
$('audit-fallback').hidden = true;
panel.hidden = false;
