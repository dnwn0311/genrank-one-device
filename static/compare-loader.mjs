// Defer the product-title matcher until a comparison is near or requested.
// Loading it earlier blocks the small, directly usable within-week experiment.
const form = document.querySelector('[data-compare]');
const wait = document.querySelector('[data-wait]');
let loading, observer;
async function load() {
  if (loading) return loading;
  observer?.disconnect();
  const slow = setTimeout(() => {
    wait.hidden = false;
    wait.textContent = '연결이 느립니다. 제품명과 허가번호를 대조할 자료를 준비하고 있습니다.';
  }, 1800);
  loading = import('./compare.mjs').then(() => {
    form.removeEventListener('submit', start, true);
    form.removeEventListener('focusin', load);
    return true;
  }).catch(() => {
    wait.hidden = false;
    wait.textContent = '비교 기능을 열지 못했습니다. 연결을 확인하고 새로고침하세요. 아래 허가 목록은 바로 볼 수 있습니다.';
    return false;
  }).finally(() => clearTimeout(slow));
  return loading;
}
async function start(e) {
  e.preventDefault();
  e.stopImmediatePropagation();
  const fields = new URLSearchParams(new FormData(form)).toString();
  if (await load() && fields === new URLSearchParams(new FormData(form)).toString()) form.requestSubmit();
}
form.addEventListener('submit', start, true);
form.addEventListener('focusin', load);
let saved = false;
try { saved = !!localStorage.getItem('mine'); } catch { /* Still works without storage. */ }
if (saved || location.search || ['#mine', '#answer'].includes(location.hash) || !('IntersectionObserver' in window)) load();
else {
  observer = new IntersectionObserver(entries => { if (entries.some(e => e.isIntersecting)) load(); }, {rootMargin:'420px'});
  observer.observe(form);
}
