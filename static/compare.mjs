// The comparison form on the home page. The address always holds the whole comparison, so a link or a reload repeats it.
import {licenceNumber} from './match.mjs';
import {HOME, setUp, still, tell, sellerQuestion} from './plate.mjs';
import {claims, lookUp, lookUpNumbers} from './verdict.mjs';
import {together, weekLine} from './answered-together.mjs';

const $ = id => document.getElementById(id);
const form = document.querySelector('[data-compare]'), keep = form.querySelector('[data-keep]');
const answer = $('answer'), shown = $('shown'), warn = form.querySelector('[data-warn]');
const devices = JSON.parse($('devices').textContent);
const coanswers = JSON.parse($('coanswers')?.textContent || 'null');
const SIDES = ['a', 'b'], field = side => form.elements[side], number = side => form.elements[`n${side}`];
const PLACE = {a: '첫 번째', b: '두 번째'};

// One key holds everything we remember: the first product and its number. An empty value means "do not remember".
function saved() {
  try { return localStorage.getItem('mine'); } catch { return null; }
}
function remember() {
  const value = [form.a.value, form.na.value].filter(Boolean).join('\n');
  try {
    if (!keep.checked) localStorage.setItem('mine', '');
    else if (value) localStorage.setItem('mine', value);
    else if (!saved()) localStorage.removeItem('mine');
  } catch { /* Private mode: only the memory is lost. */ }
}

const element = (tag, text, more = {}) => Object.assign(document.createElement(tag), {textContent: text}, more);
const licenceLink = (slug, text) => element('a', text, {href: `${HOME}/licences/${slug}`});
const officialLink = licence => element('a', '식약처에서 이 번호 찾기', {href: form.dataset.official + encodeURIComponent(licence.replaceAll(' ', ''))});

/** A licence number never breaks over two lines. */
function say(text) {
  answer.replaceChildren(...text.split(/((?:체외 )?D?[제수][허인신] \d\d-\d+호)/).map((part, i) => (i % 2 ? element('span', part) : part)));
}

/** Clear buttons and number fields follow what is in the fields. */
function tidy() {
  for (const side of SIDES) {
    form.querySelector(`[data-clear=${side}]`).hidden = !field(side).value;
    const input = number(side);
    input.setCustomValidity(input.value.trim() && !licenceNumber(input.value) ? '‘제허’나 ‘수인’ 같은 글자까지 적어 주세요. 예: 수인 22-4114호.' : '');
    if (input.value) input.parentElement.hidden = false;
  }
}

function putNumber(side, licence = '') {
  number(side).value = licence;
  number(side).parentElement.hidden = !licence;
}

function put(side, title = '', licence = '') {
  field(side).value = title;
  putNumber(side, licence);
}

// The register files are built separately (docs/registry.md) and can be missing from a release.
const search = 'register' in form.dataset ? undefined : async licence => ({state: 'absent', number: licence});

let turn = 0;
/** Also stops an answer that is still on its way: it would belong to the old words. */
function reset() {
  turn++;
  say('');
  shown.replaceChildren();
}

function tag(plate, side) {
  plate.querySelector('h3').replaceChildren(...(side.record ? [element('small', '식약처 목록')] : []), side.name);
}

function answerEvidence(claim) {
  const {message, questions, period} = together(claim, coanswers);
  if (!questions.length) return element('p', message, {className: 'ask'});
  const source = q => element('a', `GenRank.com · ${q.text}`,
    {href: `https://www.genrank.com/ko-kr/q/${encodeURIComponent(q.slug)}`});
  const block = element('div', '', {className: 'list'});
  const recent = element('p', `${weekLine(questions[0].rows[0])} · `, {className: 'ask'});
  recent.append(source(questions[0]));
  const details = element('details', '');
  const list = element('ul', '');
  for (const q of questions) {
    const row = element('li', ''), content = element('div', '');
    content.append(source(q), element('small', `정상 답변 ${q.total}건 중 ${q.hits}건`),
      ...q.rows.map(r => element('p', weekLine(r), {className: 'fine'})));
    row.append(content);
    list.append(row);
  }
  details.append(element('summary', message), element('p', `${period} 허가번호와 연결한 이름만 셌습니다.`, {className: 'fine'}), list);
  block.append(recent, details);
  return block;
}

function draw(claim, path) {
  const pair = $('pair').content.firstElementChild.cloneNode(true);
  pair.querySelectorAll('.plate').forEach((plate, i) => {
    tag(plate, claim.sides[i]);
    plate.querySelectorAll('dl div').forEach((div, n) => {
      div.querySelector('dd').textContent = claim.sides[i].row[n];
      div.classList.toggle('diff', !claim.merged[n]);
    });
  });
  for (const key of ['same', 'diff']) pair.querySelector(`[data-${key}]`).textContent = claim[key].join(', ') || '확인된 것이 없습니다';
  const blank = pair.querySelector('[data-blank]');
  blank.parentElement.hidden = !claim.blank.length;
  blank.textContent = `${claim.blank.join(', ')}. 상자나 상품정보에서 확인하세요.`;
  if (claim.limit) pair.querySelector('[data-limit]').textContent = claim.limit;
  const source = pair.querySelector('[data-sources]');
  const reviewed = claim.sides.filter((side, i, all) => side.slug && all.findIndex(s => s.slug === side.slug) === i);
  source.textContent = reviewed.length ? '제조사와 판매사 자료까지 확인한 기기: ' : '';
  reviewed.forEach((side, i) => source.append(i ? ' · ' : '', licenceLink(side.slug, side.row[1])));
  if (claim.sides.some(side => !side.slug && !side.record)) source.append(reviewed.length ? '. ' : '', '찾지 못한 제품은 넣은 글자만 비교했습니다.');
  pair.dataset.path = path;
  pair.toggleAttribute('data-unsure', claim.verdict === 'unknown');
  pair.dataset.gone = claim.gone;
  const preview = element('p', sellerQuestion(pair), {className: 'seller-preview'});
  pair.prepend(preview, pair.querySelector('.acts'), answerEvidence(claim));
  return pair;
}

/** One register record on its own, before a second product is given. */
function drawOne(side) {
  const plate = $('pair').content.querySelector('.plate').cloneNode(true);
  tag(plate, side);
  plate.querySelectorAll('dd').forEach((dd, n) => { dd.textContent = side.row[n]; });
  return plate;
}

function noteLine(note) {
  const line = element('p', `${note.failed && !navigator.onLine ? '인터넷 연결이 끊겨 있습니다. ' : ''}${note.text} `, {className: 'note'});
  line.append(note.failed ? element('button', '다시 불러오기', {type: 'button', onclick: () => compare()}) : officialLink(note.number));
  return line;
}

async function compare({byHand = true} = {}) {
  reset();
  const mine = turn, sides = SIDES.map(side => ({side, title: field(side).value.trim(), number: number(side).value.trim()}));
  const given = sides.filter(s => s.title);
  if (!given.length) {
    say('제품명, 상품 제목, 허가번호 중 아는 것을 넣어 주세요.');
    if (byHand) form.a.focus();
    return;
  }
  say('찾고 있습니다.');
  const slow = setTimeout(() => { if (mine === turn) say('식약처 목록을 받고 있습니다. 연결이 느려 조금 걸립니다.'); }, 2500);
  try {
    const found = await lookUpNumbers(given, devices, search);
    if (mine !== turn) return;
    const options = {numbers: given.map(s => s.number), found};
    const claim = given.length > 1 && claims(given[0].title, given[1].title, devices, options);
    const one = !claim && lookUp(given[0].title, devices, {number: given[0].number, found: found[0]});
    const {notes} = claim || one, needs = claim ? claim.needs : [one.needs];
    const missing = given.filter((s, i) => needs[i]);
    // A number read from the title is only shown as a hint. Filling it in would change the shared link and the answer.
    given.forEach((s, i) => {
      if (!needs[i]) return;
      putNumber(s.side, s.number);
      if (needs[i].typed) number(s.side).placeholder = needs[i].typed;
    });
    for (const s of missing) number(s.side).parentElement.hidden = false;
    const places = list => list.map(s => PLACE[s.side]).join(', '), unread = missing.filter(s => !s.number), doubted = missing.filter(s => s.number);
    say([claim ? claim.reason : one.text,
      unread.length ? `${places(unread)} 제품의 허가번호를 위 칸에 넣으면 비교를 이어 갑니다.` : '',
      doubted.length ? `${places(doubted)} 제품의 번호를 다시 확인하세요. 번호끼리만 비교하려면 제품 칸에 번호만 넣으세요.` : ''].filter(Boolean).join(' '));
    if (claim) shown.append(draw(claim, address()));
    else if (one.side.record) shown.append(drawOne(one.side));
    else if (one.slug) shown.append(licenceLink(one.slug, '이 허가번호의 명판 보기'));
    shown.append(...notes.map(noteLine));
    shown.querySelectorAll('.pair').forEach(setUp);
    tidy();
    // When only the number is missing the cursor waits there. Otherwise the answer comes into view.
    if (byHand && missing.length && (one || claim.verdict === 'unknown')) number(missing[0].side).focus();
    else if (byHand) show();
  } catch (error) {
    if (mine !== turn) return;
    console.error(error);
    shown.replaceChildren();
    say('비교하지 못했습니다. 넣은 내용은 주소에 남아 있으니 새로고침해 주세요.');
  } finally {
    clearTimeout(slow);
  }
}

function show() {
  // Leaving the field closes the phone keyboard that would cover the answer.
  if (document.activeElement?.matches('input')) document.activeElement.blur();
  answer.scrollIntoView({behavior: still.matches ? 'auto' : 'smooth', block: 'start'});
}

function address() {
  const query = new URLSearchParams(SIDES.map(side => [side, field(side).value]));
  for (const side of SIDES) if (number(side).value.trim()) query.set(`n${side}`, number(side).value);
  // The browser itself brings the answer into view when the link is opened.
  return `/?${query}#${form.a.value.trim() && form.b.value.trim() ? 'answer' : 'mine'}`;
}

function submit() {
  remember();
  history.replaceState(null, '', HOME + address());
  compare();
}

form.addEventListener('submit', e => {
  e.preventDefault();
  submit();
});
form.addEventListener('input', e => {
  if (e.target === keep) {
    remember();
    tell(keep.checked ? '첫 번째 제품을 이 브라우저에 기억합니다.' : '기억한 제품을 지웠습니다.');
    return;
  }
  // A number belongs to the title it was entered for.
  if (SIDES.includes(e.target.name)) putNumber(e.target.name);
  if (e.target === form.a) warn.hidden = true;
  reset();
  tidy();
});
form.a.addEventListener('keydown', e => {
  if (e.key !== 'Enter' || e.isComposing || !form.a.value.trim() || form.b.value.trim()) return;
  e.preventDefault();
  form.b.focus();
});
form.addEventListener('click', e => {
  const {clear, swap} = e.target.dataset;
  if (clear) {
    put(clear);
    field(clear).focus();
  } else if (swap !== undefined) {
    const [a, b] = SIDES.map(side => [field(side).value, number(side).value]);
    put('a', ...b);
    put('b', ...a);
  } else return;
  warn.hidden = true;
  const again = swap !== undefined && shown.querySelector('.pair');
  reset();
  tidy();
  if (again) submit();
});

/** A remembered product is checked again at every visit: its licence may be gone by now. */
async function remind() {
  const [title, licence] = [form.a.value, form.na.value];
  const [found] = await lookUpNumbers([{title, number: licence}], devices, search);
  const {gone} = lookUp(title, devices, {number: licence, found});
  if (!gone || form.a.value !== title) return;
  warn.textContent = `지난번에 넣은 제품입니다. ${gone}`;
  warn.hidden = false;
}

const asked = new URLSearchParams(location.search), last = saved();
keep.checked = last !== '';
if (SIDES.some(side => asked.get(side))) {
  const all = [...SIDES, 'na', 'nb'].map(key => asked.get(key) ?? '');
  SIDES.forEach((side, i) => put(side, ...[all[i], all[i + 2]].map(text => text.replaceAll('\ufffd', ''))));
  tidy();
  // Messengers cut long links. Ours always end in # and a word, and a letter cut in half arrives as U+FFFD.
  if (all.some(text => text.includes('\ufffd')) || SIDES.some(side => !number(side).validity.valid))
    say('링크가 중간에 잘려 제품 이름이나 번호를 다 읽지 못했습니다. 빠진 글자를 채우고 버튼을 눌러 주세요.');
  else compare({byHand: false}).then(() => {
    if (!location.hash) shown.prepend(element('p', '링크의 끝이 잘렸을 수 있습니다. 두 제품의 이름이 맞는지 확인하세요.', {className: 'note'}));
  });
} else if (last) {
  put('a', ...last.split('\n'));
  remind();
}
tidy();
document.querySelector('[data-wait]').remove();
form.querySelectorAll('[data-script]').forEach(part => { part.hidden = false; });
