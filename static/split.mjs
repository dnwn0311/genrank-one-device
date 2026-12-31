import { HOME, tell, downloadTable } from './plate.mjs';
import { evidenceCover } from './evidence-cover.mjs';
import { makeReview, parseReview, reconcile, splitCSV, replayCSV, sensitivityCSV, restoreEarlier, witnesses } from './split-review.mjs';

const $ = id => document.getElementById(id);
const study = $('split');
const blind = study.dataset.mode === 'blind';
const bundle = JSON.parse($('split-data').textContent);
const labels = {moved:'같은 ID 있음', seen:'같은 모델 있음', hold:'판정 보류', candidate:'새 모델 후보'};
const sheets = [...study.querySelectorAll('.sheet')];
const tabs = [...study.querySelectorAll('aside li a')];
const choices = [...study.querySelectorAll('[data-choice]')];
const index = new Map([...(bundle.moved || []), ...bundle.items].map(x => [x.id, x]));
const items = sheets.map(el => index.get(decodeURIComponent(el.id.slice(3))));
const votes = Object.create(null);
let current = 0, review = null;

function saveFile(content, filename, mime, target = bundle.target) {
  downloadTable(content, 'genrank-' + target + '-' + filename, mime);
}

// Open supporting material without navigating away from unsaved decisions.
function prepareLink(a) {
  a.target = '_blank';
  a.rel = 'noopener noreferrer';
}
function addEvidence(el, item) {
  el.querySelectorAll('a').forEach(prepareLink);
  const groups = [item.rows.slice(1), item.prior.slice(1), item.peers].filter(rows => rows.length);
  el.querySelectorAll('[data-rows]').forEach((details, i) => {
    details.addEventListener('toggle', () => {
      if (!details.open || details.querySelector('ul')) return;
      const ul = document.createElement('ul');
      for (const row of groups[i]) {
        const li = document.createElement('li');
        const link = document.createElement('a');
        const slash = document.documentElement.hasAttribute('data-static') ? '/' : '';
        link.href = `${HOME}/answers/${encodeURIComponent(row.slug)}${slash}#trace-${row.week}`;
        link.textContent = row.question;
        prepareLink(link);
        const code = document.createElement('code');
        code.textContent = row.id;
        li.append(row.name + ' · ' + (row.code || '모델명 미확인'), code,
          [row.week, row.ai, row.rank == null ? '순위 미확인' : row.rank + '위'].join(' · '), link);
        ul.append(li);
      }
      details.append(ul);
    });
  });
}

function updateChoices() {
  choices.forEach(b => b.setAttribute('aria-pressed', votes[items[current].id] === b.dataset.choice));
  const count = Object.keys(votes).length;
  $('progress').textContent = `검토 ${count} / ${items.length} · ${count === items.length ? '파일을 저장할 수 있습니다.' : '남은 등록명 ' + (items.length - count) + '개'}`;
  $('save').disabled = count !== items.length;
  $('next').disabled = count === items.length;
}
function show(i, focus) {
  current = i;
  sheets.forEach((el,n) => {
    el.hidden = n !== i;
    if (n === i) tabs[n].setAttribute('aria-current','true');
    else tabs[n].removeAttribute('aria-current');
  });
  if (blind) updateChoices();
  if (focus) {
    sheets[i].querySelector('h2').focus({preventScroll:true});
    sheets[i].scrollIntoView({block:'start'});
  }
}
function fromHash() {
  const i = sheets.findIndex(el => '#' + el.id === location.hash);
  show(i < 0 ? 0 : i, i >= 0);
}
function choose(i) {
  history.replaceState(null, '', '#' + sheets[i].id);
  show(i, true);
}

function manual() {
  choices.forEach(b => b.addEventListener('click', () => {
    votes[items[current].id] = b.dataset.choice;
    tabs[current].querySelector('small').textContent = b.textContent;
    updateChoices();
  }));
  $('next').onclick = () => {
    for (let offset = 1; offset <= items.length; offset++) {
      const i = (current + offset) % items.length;
      if (!votes[items[i].id]) return choose(i);
    }
  };
  $('save').onclick = () => saveFile(makeReview(study.dataset.run, items, votes), 'review.json', 'application/json');
}

function results() {
  let kept = 0, errors = 0;
  reconcile(items, review).forEach(({item, vote, status}, i) => {
    const result = sheets[i].querySelector('.review-result');
    const mismatch = status === 'disagree';
    if (mismatch) errors++;
    if (bundle.complete && (review ? status === 'candidate' : item.status === 'candidate')) kept++;
    const tag = tabs[i].querySelector('small');
    tag.dataset.original ??= tag.textContent;
    tabs[i].classList.toggle('disagree', mismatch);
    tag.textContent = mismatch ? '불일치' : tag.dataset.original;
    result.textContent = review ? '검토자 선택 · ' + labels[vote] + (mismatch ? ' / 불일치로 후보에서 제외' : ' / 일치') : '';
    result.classList.toggle('disagree', mismatch);
  });
  $('progress').textContent = !bundle.complete ? '측정 자료가 불완전해 후보 저장을 중단했습니다.'
    : review ? `판정 불일치 ${errors}개 · 합의한 평가 후보 ${kept}개` : `자동 판정 후보 ${kept}개 · 독립 검토 전`;
  $('candidates').disabled = !kept;
  $('reset').hidden = !review;
}
function compare() {
  const input = $('load');
  $('copy-review').onclick = async () => {
    const link = study.querySelector('.review-link');
    try {
      await navigator.clipboard.writeText(link.href);
      tell(['localhost','127.0.0.1','[::1]'].includes(location.hostname)
        ? '이 PC에서 열 수 있는 검토 링크를 복사했습니다.' : '판정을 가린 검토 링크를 복사했습니다.');
    } catch {
      link.focus();
      tell('검토 화면 링크를 길게 눌러 주소를 복사하세요.');
    }
  };
  input.onchange = async () => {
    const file = input.files[0];
    if (!file) return;
    input.disabled = $('candidates').disabled = $('full').disabled = $('reset').disabled = true;
    try {
      if (file.size > 1024 * 1024) throw new Error('1MB 이내의 검토 JSON 파일을 선택하세요.');
      const parsed = parseReview(await file.text(), study.dataset.run, items);
      review = parsed;
      $('split-message').textContent = '';
      tell('검토 파일을 대조했습니다.');
    } catch (err) {
      $('split-message').textContent = err.message + (review ? ' 이전 대조 결과를 유지했습니다.' : ' 자동 판정만 표시합니다.');
    } finally {
      input.value = '';
      input.disabled = $('full').disabled = $('reset').disabled = false;
      results();
    }
  };
  $('reset').onclick = () => {
    review = null;
    $('split-message').textContent = '';
    results();
    input.focus();
  };
  for (const id of ['full','candidates']) $(id).onclick = () =>
    saveFile(splitCSV(bundle, review, id === 'candidates'), (review ? 'compared-' : 'auto-') + id + '.csv', 'text/csv');
  results();
}

function sensitivity() {
  const section = $('sensitivity');
  if (!section || !bundle.sensitivity?.complete) {
    if (location.hash.startsWith('#trial-') && !blind) $('replay-status').textContent = '이 실험을 복원할 자료가 부족합니다.';
    return;
  }
  const s = bundle.sensitivity, source = s.windows.at(-1);
  const choices = [...section.querySelectorAll('[data-test]')];
  const outcome = section.querySelector('.outcome');
  const stamp = study.dataset.run;
  const baseline = s.panels.reduce((a,b) =>
    Math.abs(b.candidates-source.candidates) > Math.abs(a.candidates-source.candidates) ? b : a);
  let active, picked, ids, report;
  const describe = r => `${r.week.slice(5).replace('-','/')} ${bundle.ai_names[r.ai] || r.ai}`;
  function trace(r, label) {
    const a = document.createElement('a');
    const slash = document.documentElement.hasAttribute('data-static') ? '/' : '';
    a.href = `${HOME}/answers/${encodeURIComponent(r.slug)}${slash}#trace-${r.week}`;
    a.textContent = label;
    a.title = r.question;
    prepareLink(a);
    return a;
  }
  function render(button, initial = []) {
    for (const b of choices) b.setAttribute('aria-pressed', b === button);
    $('copy-output').hidden = true;
    const row = s[button.dataset.test][Number(button.dataset.index)];
    active = row;
    const title = document.createElement('h3'), note = document.createElement('p');
    const label = button.firstChild.textContent + (row.ai ? ' 제외' : ' 기준');
    title.textContent = `${label} · 후보 ${row.candidates}개`;
    const lost = source.items.filter(x => !row.items.some(y => x.id === y.id));
    const added = row.items.filter(x => !source.items.some(y => x.id === y.id));
    const unchanged = row.candidates - added.length;
    note.textContent = `전체 AI·3주 기준과 비교해 유지 ${unchanged}개, 제외 ${lost.length}개, 추가 ${added.length}개입니다.`;
    outcome.replaceChildren(title,note);
    if (row.ai) {
      const missing = lost.filter(x => index.get(x.id)?.rows.every(r => r.ai === row.ai));
      if (missing.length) {
        const text = document.createElement('p');
        text.textContent = missing.map(x => x.name).join(', ') + '의 평가 주 기록이 이 AI에만 있습니다.';
        outcome.append(text);
      }
    } else {
      note.append(` 전체 질문에서 처음 본 ID는 ${row.fresh}개입니다.`);
    }
    const groups = witnesses(row);
    const toggles = [], results = document.createElement('p');
    let syncAction = () => {};
    results.className = 'after';
    if (groups.length) {
      const restore = document.createElement('div');
      restore.className = 'reintroduce';
      const hint = document.createElement('p');
      const plan = evidenceCover(groups.map(g => [...g.ids]));
      const covered = new Set(groups.flatMap(g => [...g.ids])).size;
      hint.textContent = '후보 중 ' + covered + '개가 과거 답변에 같은 ID로 나왔습니다. 답변을 골라 제외해 보세요.';
      restore.append(hint);
      const apply = document.createElement('button');
      apply.type = 'button';
      apply.className = 'cover-action';
      const action = (plan.exact ? '최소 ' : '추천 ') + plan.indices.length + '건으로 검산하기';
      apply.textContent = action;
      syncAction = selected => {
        apply.textContent = selected.length === plan.indices.length && selected.every((n,i) => n === plan.indices[i])
          ? '선택한 답변 해제' : action;
      };
      apply.onclick = () => {
        const reset = toggles.every((b,i) => (b.getAttribute('aria-pressed') === 'true') === plan.indices.includes(i));
        toggles.forEach((b,i) => b.setAttribute('aria-pressed', !reset && plan.indices.includes(i)));
        recalculate();
      };
      restore.append(apply);
      restore.append(results);
      const scope = document.createElement('p');
      scope.textContent = plan.exact ? '같은 ID를 모두 확인하는 데 필요한 가장 적은 답변 수입니다.'
        : '후보가 많아 모든 조합을 비교하지 못했습니다. 더 적은 답변으로도 확인할 수 있습니다.';
      restore.append(scope);
      const single = new Set(groups.map(g=>g.record.slug)).size === 1;
      if (single) {
        const q = document.createElement('p');
        q.textContent = '“' + groups[0].record.question + '”';
        restore.append(q);
      }
      groups.forEach(({record,ids},i) => {
        const line = document.createElement('div'), b = document.createElement('button');
        b.type = 'button';
        b.setAttribute('aria-pressed',initial.includes(i));
        b.textContent = describe(record) + (single ? '' : ' · ' + record.question) + ' · ' + ids.size + '개 일치';
        if (plan.unique[i].length) {
          const reason = document.createElement('small');
          reason.textContent = '이 답변에만 나온 후보 · ' + plan.unique[i].map(id => row.items.find(x=>x.id===id).name).join(', ');
          b.append(reason);
        }
        b.onclick = () => {
          b.setAttribute('aria-pressed', b.getAttribute('aria-pressed') !== 'true');
          recalculate();
        };
        const proof = trace(record,'근거');
        proof.setAttribute('aria-label', describe(record) + ' ' + record.question + ' 근거');
        line.append(b,proof);
        restore.append(line);
        toggles.push(b);
      });
      outcome.append(restore);
    }
    const list = document.createElement('ul'), rows = new Map();
    for (const [kind,arr] of [['제외',lost],['추가',added],['유지',row.items.filter(x => !added.includes(x))]]) {
      for (const x of arr) {
        const li = document.createElement('li'), name = document.createElement('span');
        rows.set(x.id, {li,name,x,kind});
        li.append(name);
        if (x.source) {
          const small = document.createElement('small');
          small.append(trace(x.source, describe(x.source) + (x.source.rank ? ' ' + x.source.rank + '위' : '')));
          if (x.history) {
            const history = document.createElement('details');
            const summary = document.createElement('summary');
            summary.textContent = '같은 ID의 과거 기록 ' + x.history.length + '건';
            const code = document.createElement('code');
            code.textContent = x.id;
            history.append(summary,code);
            for (const r of x.history) history.append(trace(r,describe(r) + (r.rank ? ' ' + r.rank + '위' : '')));
            small.append(history);
          }
          li.append(small);
        }
        list.append(li);
      }
    }
    outcome.append(list);
    function recalculate() {
      $('copy-output').hidden = true;
      const selected = toggles.flatMap((b,i) => b.getAttribute('aria-pressed') === 'true' ? [i] : []);
      picked = selected.map(i => groups[i]);
      syncAction(selected);
      ids = new Set(picked.flatMap(g => [...g.ids]));
      const {kept} = restoreEarlier(row,ids);
      results.textContent = picked.length ? `답변 ${picked.length}건 대조 · 후보 ${row.candidates}개 → ${kept.length}개` : '';
      if (picked.length && kept.length === 1) {
        const last = document.createElement('span');
        last.textContent = '남은 후보 · ' + kept[0].name;
        results.append(last);
      }
      for (const {li,name,x,kind} of rows.values()) {
        li.classList.toggle('lost', kind === '제외' || ids.has(x.id));
        name.textContent = (ids.has(x.id) ? '같은 ID 확인' : kind) + ' · ' + x.name;
      }
      const fragment = `trial-${stamp}-${choices.indexOf(button)}-${selected.join('.')}`;
      const url = new URL(location.href);
      url.hash = fragment;
      const evidence = picked.map(({record:r})=>describe(r) + ' ' + r.question).join(' / ');
      report = `${bundle.target} 시작 주 · 전체 AI와 이전 3주 기준 후보 ${source.candidates}개. ${title.textContent}. ` +
        (evidence ? `빠진 답변 ${picked.length}건(${evidence})을 대조해 이전에 나온 ID ${ids.size}개를 제외하면 ${kept.length}개가 남습니다. ` : '') +
        `허가 자료 연결 표본에서 자동 판정한 결과입니다. 출처: GenRank.com\n${url.href}`;
    }
    recalculate();
  }
  choices.forEach(b => b.onclick = () => render(b));
  const start = choices[s.panels.indexOf(baseline)];
  render(start);
  section.querySelector('.experiment').hidden = false;
  $('sensitivity-csv').hidden = false;
  $('sensitivity-csv').onclick = () => saveFile(sensitivityCSV(bundle,active,ids,picked), 'sensitivity.csv', 'text/csv');
  $('copy-condition').hidden = false;
  $('copy-condition').onclick = async () => {
    try {
      await navigator.clipboard.writeText(report);
      tell(['localhost','127.0.0.1','[::1]'].includes(location.hostname)
        ? '결과와 이 PC용 실험 링크를 복사했습니다.' : '결과와 실험 링크를 복사했습니다.');
    } catch {
      const field = $('copy-output');
      field.hidden = false;
      field.value = report;
      field.select();
    }
  };
  const reveal = () => {
    $('replay-status').textContent = '';
    if (location.hash === '#sensitivity') render(start);
    if (location.hash.startsWith('#trial-')) {
      const m = /^#trial-([a-f0-9]{24})-(\d+)-(\d+(?:\.\d+)*)?$/.exec(location.hash);
      const button = m?.[1] === stamp ? choices[Number(m[2])] : null;
      const selected = m?.[3]?.split('.').map(Number) || [];
      const n = button ? witnesses(s[button.dataset.test][Number(button.dataset.index)]).length : 0;
      if (!button || new Set(selected).size !== selected.length || selected.some(i => i >= n)) {
        section.open = false;
        $('replay-status').textContent = '측정 자료가 바뀌었거나 링크가 올바르지 않아 저장한 실험을 복원하지 못했습니다. 검산 CSV를 확인하세요.';
        $('replay-status').scrollIntoView();
        return;
      }
      render(button, selected);
    }
    if (location.hash === '#sensitivity' || location.hash.startsWith('#trial-')) {
      section.open = true;
      section.scrollIntoView({block:'start'});
    }
  };
  window.addEventListener('hashchange', reveal);
  reveal();
}

if (items.length) {
  tabs.forEach((a,i) => {
    addEvidence(sheets[i], items[i]);
    a.addEventListener('click', e => {
      if (e.ctrlKey || e.shiftKey || e.metaKey || e.altKey) return;
      e.preventDefault();
      choose(i);
    });
  });
  if (blind) manual(); else compare();
  study.querySelector('.decision').hidden = false;
  fromHash();
  window.addEventListener('hashchange', fromHash);
}
sensitivity();

if (!blind && $('history-data')) {
  const past = JSON.parse($('history-data').textContent);
  for (const button of study.querySelectorAll('[data-history]')) {
    const entry = past[Number(button.dataset.history)];
    button.hidden = false;
    button.onclick = () => saveFile(replayCSV(entry, bundle.ai_names), 'earlier.csv', 'text/csv', entry.target);
  }
  const showHistory = () => {
    if (!location.hash.startsWith('#past-')) return;
    const entry = past.find(x => '#past-' + x.target === location.hash);
    if (!entry) {
      $('replay-status').textContent = '선택한 평가 주가 현재 비교 범위에 없습니다. 최신 주를 골라 주세요.';
      $('replay-status').scrollIntoView();
      return;
    }
    const section = $('past-' + entry.target);
    section.open = true;
    section.scrollIntoView({block:'start'});
  };
  window.addEventListener('hashchange', showHistory);
  showHistory();
}
