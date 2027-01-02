// Overlaying two plates is a real print: CSS multiply blends the two inks where the rows agree.
const $ = id => document.getElementById(id);
const say = $('say'), MISSING = '확인하지 못함';
const journal = $('continuity');
if (journal) {
  const hint = journal.querySelector('[data-delay]');
  const timer = setTimeout(() => {hint.textContent='판정 도구를 불러오고 있습니다. 주별 근거는 바로 확인할 수 있습니다.'}, 2400);
  import('./continuity.mjs').then(m => m.start(journal)).catch(() => {
    hint.textContent='판정 도구를 열지 못했습니다. 근거는 아래에서 확인할 수 있습니다. 새로고침 후 다시 시도하세요.';
  }).finally(() => clearTimeout(timer));
}
function revealAnswer() {
  $('missing-observation')?.remove();
  if (!location.hash.startsWith('#obs-')) return;
  const row = document.getElementById(location.hash.slice(1));
  if (row) {
    const fold = row.closest('details');
    if (fold) fold.open = true;
    row.scrollIntoView({block:'center'});
  } else {
    const note = document.querySelector('#trace h2');
    if (note) {
      const status = document.createElement('p');
      status.id = 'missing-observation';
      status.setAttribute('role','status');
      status.textContent = '현재 자료에서 이 답변을 찾지 못했습니다. 측정 주를 확인하세요.';
      note.after(status);
      note.scrollIntoView();
    }
  }
}
revealAnswer();
window.addEventListener('hashchange', revealAnswer);

// The cohort HTML and original answers stay readable even if the optional
// filtering module stalls or is blocked. Leave its own status messages alone.
const pendingScope = document.querySelector('#scope-check [data-wait]');
const pendingTrial = document.querySelector('#trial [data-notice]');
if (pendingTrial) setTimeout(()=>{
  if ($('t-model').disabled) pendingTrial.textContent='모델 선택을 열지 못했습니다. 새로고침하거나 아래의 전체 결과를 확인하세요.';
},9000);
if (pendingScope) {
  const warn = text => {if (pendingScope.hasAttribute('data-wait')) pendingScope.textContent=text};
  setTimeout(()=>warn('저장한 판정을 읽고 있습니다. 아래는 기본 분석 결과입니다.'),2400);
  setTimeout(()=>warn('개인 판정을 불러오지 못했습니다. 기본 자료를 확인하거나 새로고침하세요.'),10000);
}
const pendingFollow = $('follow-message');
if (pendingFollow?.hasAttribute('data-wait')) {
  const show = message => {
    if (pendingFollow.hasAttribute('data-wait')) pendingFollow.textContent = message;
  };
  setTimeout(()=>show('결과 선택 도구를 불러오고 있습니다. 아래에서 저장된 답변을 먼저 볼 수 있습니다.'),2500);
  setTimeout(()=>show('결과 선택과 CSV 도구를 열지 못했습니다. 저장 자료를 확인하거나 페이지를 다시 열어 주세요.'),10000);
}
export const still = matchMedia('(prefers-reduced-motion: reduce)');
/** The home address without its last slash, also under a base path. */
export const HOME = document.querySelector('.brand').href.replace(/\/$/, '');
let quiet;

export function downloadTable(content, filename, mime) {
  const url = URL.createObjectURL(new Blob([content], {type:mime + ';charset=utf-8'}));
  const link = document.createElement('a');
  link.href = url;
  link.download = filename;
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 30000);
  tell('저장 요청을 보냈습니다. 다운로드 목록을 확인하세요.');
}

export function tell(text) {
  say.textContent = text;
  clearTimeout(quiet);
  quiet = setTimeout(() => { say.textContent = ''; }, 3500);
}

function read(pair) {
  return [...pair.querySelectorAll('.plate')].map(plate => {
    const [model, licence, maker, seller] = [...plate.querySelectorAll('dd')].map(dd => dd.textContent);
    // A tag such as "식약처 목록" can stand before the name.
    return {name: plate.querySelector('h3').lastChild.textContent, model, licence, maker, seller};
  });
}

const known = value => value !== MISSING;
const label = p => p.name + (known(p.model) && !p.name.includes(p.model) ? `(${p.model})` : '');

function question([a, b], unsure) {
  if (unsure) return `${label(a)}, ${label(b)} 두 제품이 같은 기기인지 확인하려고 합니다. 이 상품의 식약처 허가번호와 모델명을 알려 주세요.`;
  if (known(a.licence) && a.licence === b.licence && known(a.model) && known(b.model) && a.model !== b.model)
    return `${label(a)}와 ${label(b)}의 허가번호는 ${a.licence}로 같습니다. 지금 배송되는 모델은 어느 쪽인가요? 사용하는 앱과 소모품도 알려 주세요.`;
  if (known(a.licence) && a.licence === b.licence)
    return `${label(a)}, ${label(b)} 두 제품의 허가번호가 ${a.licence}로 같습니다. 무엇이 다른가요? 함께 쓰는 소모품이나 앱이 있다면 서로 바꿔 쓸 수 있나요? 교환과 사용 문의는 어디로 하면 되나요?`;
  if (known(a.licence) && known(b.licence))
    return `${label(a)}, ${label(b)} 두 제품의 허가번호가 ${a.licence}와 ${b.licence}로 다릅니다. 기능과 소모품은 무엇이 다른가요? 지금 파는 상품에는 어느 번호가 적혀 있나요?`;
  return question([a, b], true);
}

export function sellerQuestion(pair) {
  return question(read(pair), 'unsure' in pair.dataset);
}

function message([a, b], unsure, gone = '') {
  const line = p => `${p.name === p.licence ? '' : `${p.name}: `}${known(p.licence) ? p.licence : '허가번호 확인 필요'}${known(p.model) ? `, 모델명 ${p.model}` : ''}`;
  const result = !known(a.licence) || !known(b.licence) ? '허가번호를 확인하지 못한 제품이 있습니다.'
    : unsure ? '같은 제품인지 확인하지 못했습니다.'
    : a.licence === b.licence ? '허가번호가 같습니다. 성능이나 소모품까지 같다는 뜻은 아닙니다.' : '허가번호가 다릅니다. 따로 허가받은 기기입니다.';
  return `${line(a)}\n${line(b)}\n${result} ${gone}`.trim();
}

export async function copy(text, done) {
  try {
    await navigator.clipboard.writeText(text);
    tell(done);
  } catch {
    prompt('아래 문장을 복사하세요.', text);
  }
}

async function send(pair) {
  const [a, b] = read(pair), text = message([a, b], 'unsure' in pair.dataset, pair.dataset.gone);
  const url = HOME + (pair.dataset.path || `/?${new URLSearchParams({a: a.name, b: b.name})}#answer`);
  if (!navigator.share) return copy(`${text}\n${url}`, '보낼 내용과 주소를 복사했습니다.');
  try { await navigator.share({text, url}); } catch { /* The share sheet was closed. */ }
}

export function setUp(pair) {
  const stage = pair.querySelector('.stage'), button = pair.querySelector('[data-overlay]');
  const top = stage.lastElementChild, handle = top.querySelector('h3');
  pair.dataset.ready = '';
  function overlay(on, from = top.getBoundingClientRect()) {
    stage.classList.toggle('over', on);
    top.style.translate = '';
    button.textContent = on ? '명판 떼어 보기' : '명판 겹쳐 보기';
    if (pair.closest('.hero') && pair.querySelector('.plate-tools')) {
      const result = pair.querySelector('.result');
      result.setAttribute('aria-live','polite');
      button.setAttribute('aria-expanded',String(on));
      result.hidden = !on;
    }
    const to = top.getBoundingClientRect();
    if (!still.matches) top.animate([{translate: `${from.left - to.left}px ${from.top - to.top}px`}, {translate: '0 0'}],
      {duration: 420, easing: 'cubic-bezier(.2,.8,.2,1)'});
    if (on && navigator.userActivation?.hasBeenActive) navigator.vibrate?.(18);
  }
  for (const b of pair.querySelectorAll('button')) b.hidden = false;
  if (pair.querySelector('.plate-tools')) {
    pair.querySelector('.result').hidden = true;
    button.setAttribute('aria-expanded','false');
  }
  button.removeAttribute('aria-pressed'); // The words already change with the state.
  button.addEventListener('click', () => overlay(!stage.classList.contains('over')));
  pair.querySelector('[data-ask]').addEventListener('click', () =>
    copy(sellerQuestion(pair), '복사했습니다. 판매처 문의 칸에 붙여 넣으세요.'));
  pair.querySelector('[data-send]').addEventListener('click', () => send(pair));

  // Dragging is an extra. The button does the same with a keyboard or a screen reader.
  let start = null;
  handle.addEventListener('pointerdown', e => {
    if (stage.classList.contains('over') || e.button) return;
    start = {x: e.clientX, y: e.clientY};
    handle.setPointerCapture(e.pointerId);
  });
  handle.addEventListener('pointermove', e => {
    if (!start) return;
    const x = Math.max(-top.offsetLeft, Math.min(0, e.clientX - start.x)), y = Math.max(-top.offsetTop, Math.min(0, e.clientY - start.y));
    top.style.translate = `${x}px ${y}px`;
  });
  const drop = e => {
    if (!start) return;
    const moved = start.x - e.clientX + start.y - e.clientY;
    start = null;
    overlay(e.type === 'pointerup' && moved > (top.offsetLeft + top.offsetTop) * .4);
  };
  handle.addEventListener('pointerup', drop);
  handle.addEventListener('pointercancel', drop);
}

const {week} = document.body.dataset;
if (location.hash.startsWith('#proof=') && !document.getElementById('recheck') && document.getElementById('mine')) {
  const note = document.createElement('p');
  note.className = 'replay-note';
  note.textContent = '이 보고서의 검산 자료가 현재 기간에 없습니다. 저장한 CSV로 확인하세요.';
  document.querySelector('main').prepend(note);
}
// Exported pages cannot refresh themselves, so they say when the weekly job has fallen behind.
if (document.documentElement.hasAttribute('data-static') && week && Date.now() - Date.parse(week) > 13 * 864e5) {
  const note = document.createElement('p');
  note.className = 'ask';
  note.textContent = `새 측정을 아직 받지 못했습니다. ${week.slice(5).split('-').map(Number).join('월 ')}일 주의 답변입니다.`;
  (document.querySelector('#continuity') || document.querySelector('main'))?.prepend(note);
}
document.querySelectorAll('[data-pair]').forEach(setUp);

// Keep below-the-fold experiments out of a first visit to the four-week review.
// A saved comparison or a shared experiment still opens immediately.
if ($('model-data')) {
  const fallback = $('audit-fallback');
  const experimentLink = () => /^#(proof=|trial-|model-check|recheck)/.test(location.hash);
  let observer, started = false;
  const activate = () => {
    if (started) return;
    started = true;
    observer?.disconnect();
    window.removeEventListener('hashchange', navigate);
    fallback.textContent = '주별 비교를 불러오는 중입니다.';
    import('./model-check.mjs').catch(() => {
      fallback.textContent = '주별 비교를 열지 못했습니다. 연결 상태를 확인하고 새로고침하세요.';
    });
  };
  const navigate = () => { if (experimentLink()) activate(); };
  let returning = false;
  try { returning = !!localStorage.getItem('model-check:v1:' + HOME); } catch {}
  if (!journal || returning || experimentLink() || !('IntersectionObserver' in window)) activate();
  else {
    window.addEventListener('hashchange', navigate);
    observer = new IntersectionObserver(entries => {
      if (entries.some(entry => entry.isIntersecting)) activate();
    }, {rootMargin:'240px 0px'});
    for (const id of ['recheck','model-check']) if ($(id)) observer.observe($(id));
  }
}
