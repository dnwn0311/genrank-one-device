// Licences with three or more names: choose which two plates are compared. plate.mjs reads the page when a button is pressed.
const MISSING = '확인하지 못함', NONE = '확인된 것이 없습니다';
const FIELDS = [['모델명', 'model'], ['파는 곳', 'seller']];

/** What two names of one licence share. The licence number and the maker are always the same, so they stay as printed. */
export function sort(a, b) {
  const out = {same: [], diff: [], blank: []};
  for (const [label, key] of FIELDS) {
    if (!a[key] || !b[key]) out.blank.push(label);
    else if (a[key] === b[key]) out.same.push(`${label} ${a[key]}`);
    else out.diff.push(`${label} ${a[key]} / ${b[key]}`);
  }
  return out;
}

function setUp(box) {
  const pair = document.querySelector('[data-pair]'), plates = [...pair.querySelectorAll('.plate')];
  const selects = [...box.querySelectorAll('select')], part = name => pair.querySelector(`[data-${name}]`);
  const fixed = [...plates[0].querySelectorAll('dl div')].slice(1, 3)
    .map(row => `${row.querySelector('dt').textContent} ${row.querySelector('dd').textContent}`);
  box.addEventListener('change', () => {
    const items = selects.map(s => ({name: s.selectedOptions[0].textContent, ...s.selectedOptions[0].dataset}));
    const {same, diff, blank} = sort(...items);
    plates.forEach((plate, i) => {
      plate.querySelector('h3').textContent = items[i].name;
      const rows = plate.querySelectorAll('dl div');
      for (const [n, key] of [[0, 'model'], [3, 'seller']]) {
        rows[n].querySelector('dd').textContent = items[i][key] || MISSING;
        rows[n].classList.toggle('diff', !items[i][key] || items[0][key] !== items[1][key]);
      }
      // The same name on both plates would look like a match.
      for (const option of selects[i].options) option.disabled = option.textContent === items[1 - i].name;
    });
    part('same').textContent = [...fixed, ...same].join(', ');
    part('diff').textContent = diff.join(', ') || NONE;
    part('blank').textContent = `${blank.join(', ')}. 상자나 상품정보에서 확인하세요.`;
    part('blank').parentElement.hidden = !blank.length;
    // The page address opens the first two names, so the shared link must name these two.
    delete pair.dataset.path;
  });
}

const box = globalThis.document?.querySelector('[data-pick]');
if (box) setUp(box);
