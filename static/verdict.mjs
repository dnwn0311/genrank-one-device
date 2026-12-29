// What the page may claim about two products. It never goes beyond the matcher's verdict.
import {compareTitles, licenceNumber} from './match.mjs';
import {find} from './registry.mjs';

export const MISSING = '확인하지 못함';
export const known = value => value !== MISSING;
const HEADS = ['모델명', '허가번호', '만든 곳', '파는 곳'];
const plain = text => text.toLowerCase().replace(/[\s-]/g, '');
// "(주)아이센스" and "아이센스" are one company.
const company = text => plain(text).replace(/주식회사|유한회사|\((?:주|유|수입)\)/g, '');
const bare = text => plain(text).replace(/호$/, '');
const alone = (title, devices, number) => compareTitles(title, title, devices, [number, number]);
const deviceOf = (side, devices) => devices.find(d => (side.device && d.slug === side.device)
  // A typed licence number can name a listed device even when no product name was given.
  || (!side.device && side.licence && d.licence === side.licence));
const day = date => date.split('-').map(Number).reduce((out, n, i) => `${out}${n}${'년월일'[i]} `, '').trim();

const ended = (name, device) => (device?.ended ? `${name}의 허가는 ${device.ended}에 취하됐습니다. ` : '');

/** The register's answer for each side whose number is not in the reviewed list, or null. */
export function lookUpNumbers(sides, devices, search = find) {
  return Promise.all(sides.map(({title, number}) => {
    const wanted = licenceNumber(number) ?? licenceNumber(title);
    return wanted && !devices.some(d => d.licence === wanted) ? search(wanted) : null;
  }));
}

/** The register files keep at most 12 names of one number. */
const nameOf = ([first, ...more]) => first + (more.length ? ` 외 ${more.length > 10 ? '여러 ' : more.length}개` : '');

/** A register record in the shape of a reviewed device. No title can find it by name: only its own number leads here. */
function asDevice({number, record}) {
  const {kind, company: holder, maker, names, models, modelCount} = record;
  const imported = /수[허인신]/.test(number);
  return {
    licence: number, kind, maker: maker ?? (imported ? null : holder), record,
    // A list written into one field, such as "A-1, A-2" or "A-1 외 3건", is not one model.
    models: modelCount && modelCount === models.length && !models.some(m => /[,;、]|외 ?\d|등$/.test(m)) ? models : null,
    plates: [{name: names.join(' '), model: null, seller: imported ? `${holder} (수입)` : null, match: []}],
  };
}

function withRegister(devices, found) {
  const records = found.filter(f => f?.state === 'found').map(asDevice);
  return records.length ? [...devices, ...records] : devices;
}

/** What the official register says about one number, in sentences. Kept apart from the facts we reviewed ourselves. */
function noteOf(found) {
  if (found?.state === 'outside') return {number: found.number, text: `${found.number}는 이 사이트가 받아 둔 식약처 목록에 없습니다. 번호를 잘못 옮겼거나, 여기서 다루지 않는 종류의 기기일 수 있습니다.`};
  if (found?.state === 'absent') return {number: found.number, text: `${found.number}는 이 사이트가 확인한 기기 목록에 없습니다. 어떤 제품의 번호인지는 식약처에서 확인하세요.`};
  if (found?.state === 'failed') return {number: found.number, failed: true, text: `${found.number}의 식약처 목록을 불러오지 못했습니다. 번호 말고는 확인한 것이 없습니다.`};
  if (!found) return null;
  const {kind, company: holder, names, modelCount, status, endedOn} = found.record;
  const gone = status === '정상' ? '' : ['취하', '취소', '만료', '양도'].includes(status)
    ? `${found.number}의 허가는 ${endedOn ? `${day(endedOn)}에 ` : ''}${status}됐습니다.` : `${found.number}의 식약처 목록 상태는 ‘${status}’입니다.`;
  return {number: found.number, gone, text: [
    `식약처 목록(${day(found.checkedOn)} 확인)의 ${found.number}: ${kind}, ${holder}.`,
    names.length ? `제품명 ${names.join(', ')}.` : '', modelCount > 1 ? `모델이 ${modelCount}개라 어느 모델인지는 상자에서 확인하세요.` : '',
  ].filter(Boolean).join(' ')};
}

function sideOf(side, title, number, devices) {
  const name = side.title.trim().slice(0, 60);
  // A title the matcher doubts on its own shows no registered facts at all.
  if (alone(title, devices, number).verdict === 'unknown') return {name, title: name, row: HEADS.map(() => MISSING)};
  const device = deviceOf(side, devices), plate = device?.plates.find(p => p.name === side.plate), {record} = device ?? {};
  const shown = record ? {model: device.models?.length === 1 ? device.models[0] : side.code, seller: device.plates[0].seller}
    : {model: plate?.model ?? side.code, seller: plate?.seller};
  return {
    slug: device?.slug, plate: plate?.name, title: name, record: !!record, warning: ended(side.plate ?? name, device),
    // A bare number gets the register's own product name.
    name: side.plate ?? (record?.names.length && bare(name) === bare(device.licence) ? nameOf(record.names) : name),
    row: [shown.model, side.licence ?? device?.licence, device?.maker, shown.seller].map(v => v || MISSING),
  };
}

const wants = (side, title) => !known(side.row[1]) && {typed: licenceNumber(title) ?? ''};

/** One product or one number: which names are on the same licence? */
export function lookUp(title, devices, {number, found = null} = {}) {
  const all = withRegister(devices, [found]);
  const {verdict, reason, left} = alone(title, all, number), device = deviceOf(left, all);
  const side = sideOf(left, title, number, all), note = noteOf(found);
  const out = {side, notes: note ? [note] : [], needs: wants(side, title), gone: ended(device?.licence, device).trim() || note?.gone || ''};
  if (verdict === 'unknown') return {...out, text: reason.replace(/^(?:첫 번째|두) 제목/, '넣은 제목')};
  if (note) return {...out, text: found.state === 'found' ? `${found.number}를 식약처 목록에서 찾았습니다. ${out.gone} 비교할 제품을 하나 더 넣으세요.`.replace('  ', ' ') : `${found.number}를 읽었습니다.`};
  if (!device) return {...out, text: '넣은 이름만으로는 어느 허가번호의 기기인지 찾지 못했습니다.'};
  return {...out, slug: device.slug, text: `${device.licence}로 확인한 이름은 ${device.plates.map(p => p.name).join(', ')}입니다. ${ended(device.licence, device)}`};
}

export function claims(a, b, reviewed, {numbers = [], found = []} = {}) {
  const devices = withRegister(reviewed, found);
  const result = compareTitles(a, b, devices, numbers), {verdict} = result;
  const sides = [result.left, result.right].map((side, i) => sideOf(side, [a, b][i], numbers[i], devices));
  const [left, right] = sides.map(s => s.row), same = [], diff = [], blank = [];
  const mixed = sides[0].record !== sides[1].record && sides.some(s => s.record);
  const merged = HEADS.map((head, n) => {
    const key = n > 1 ? company : plain;
    // Without a verdict two known values prove nothing, neither equal nor different.
    if (verdict === 'unknown' || !known(left[n]) || !known(right[n])) blank.push(head);
    else if (key(left[n]) !== key(right[n])) {
      // The register and our own list can spell one company in two ways.
      if (n > 1 && mixed) blank.push(`${head}(두 자료의 표기가 다름)`);
      else diff.push(`${head} ${left[n]} / ${right[n]}`);
    } else {
      right[n] = left[n]; // HEM-6232T and HEM6232T are one code, so print one spelling.
      same.push(`${head} ${left[n]}`);
      return true;
    }
    return false;
  });
  // One registered product can come in several colours, sizes and wear times, and only the pasted titles tell them apart.
  if (verdict === 'same_model' && result.left.plate && result.left.plate === result.right.plate && plain(sides[0].title) !== plain(sides[1].title)) {
    for (const side of sides) side.name = side.title;
    blank.push('제목에 적힌 사용 기간, 색상, 크기');
  }
  const limit = verdict === 'different_licence' ? '허가번호가 다르면 따로 허가받은 기기입니다. 소모품과 앱이 맞는지 제품마다 확인하세요.'
    : merged[1] ? null // The page's own text about an equal licence number applies.
    : verdict === 'same_model' ? '모델명만 같습니다. 허가번호는 확인하지 못했으니 상품정보에서 맞춰 보세요.'
    : '이 결과만으로 같은 제품인지 다른 제품인지 정하지 마세요. 판매처에 허가번호를 물어보세요.';
  const notes = found.map(noteOf).filter((note, i, all) => note && all.findIndex(n => n?.number === note.number) === i);
  const warnings = [...new Set([...sides.map(s => s.warning), ...notes.map(n => n.gone)].filter(Boolean))].join(' ');
  return {verdict, reason: `${result.reason} ${warnings}`.trim(), sides, merged, same, diff, blank, limit, notes, gone: warnings,
    needs: sides.map((side, i) => wants(side, [a, b][i]))};
}
