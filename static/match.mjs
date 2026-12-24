/*
 * 1. matchPair: the rules of matching.py for registered names. tests/fixtures/matching.json pins both versions.
 * 2. compareTitles: stricter rules for pasted shopping titles. When in doubt the verdict is "unknown".
 * 3. licenceNumber: the licence number of a Korean medical device written in a text.
 * 4. alignCodes: which characters of two model codes differ.
 */

// Python's \w, \b, \d and \s know Hangul and other scripts; JavaScript's do not. Hence these stand-ins.
const WORD = '[\\p{L}\\p{N}_]';
const word = list => `(?<!${WORD})(?:${list})(?!${WORD})`;
const D = '\\p{Nd}';
const SPACES = /[\p{Z}\t-\r\x1c-\x1f\x85]+/gu;
const DASHES = /[\u2010-\u2015\u2212_]/g;

const MODEL = `(?<![a-z0-9])(?:[a-z]{1,10}[ -]*${D}{2,7}|[a-z]{1,3}-?${D})(?:-?[a-z]{1,5}${D}{0,3})?(?![a-z0-9])`;
const FITTING = '(?<![a-z])(?:iic|cic|itc|ite|ric|bte|nw|rite|minirite)(?![a-z])';
const LENS = `난시|토릭|멀티포컬|다초점|원데이|한달용|한 달용|${word('toric|astigmatism|multifocal|daily|monthly')}`;
const FAMILY = `/|라인업|계열|시리즈|${word('line|lineup|series|family|range')}`;
const ACCESSORY_KO = '검사 *(?:지|스트립)|시험지|테스트 *스트립|채혈|탐침|덮개|필터|커프|리필|'
  + '교체용|보호대|거치대|케이스|배터리|충전기|부속품|소모품|부품|앱$|액세서리|설명서|'
  + '세척액|보존액|세정액|습윤액|식염수|보관함';
const ACCESSORY_EN = 'strips?|lancets?|covers?|filters?|cuffs?|refills?|cases?|batter(?:y|ies)|chargers?|apps?';
const ACCESSORY = `${ACCESSORY_KO}|${word(ACCESSORY_EN)}`;
const GENERIC = '가정용|개인용|자동전자|자동|전자|비접촉식?|적외선|연속|스마트|디지털|'
  + '혈당 *측정기|혈당계|혈압 *측정기|혈압계|귀 *체온계|체온계|체성분|체중계|보청기|의료기기|'
  + '팔뚝형|상완형|측정기|제품|모델|브랜드|시리즈|정품|'
  + word('digital|smart|monitor|thermometer|meter|device|series|model|scale|cgm');
const TERMS = {
  핏: 'fit', 에어: 'air', 플러스: 'plus', 프로: 'pro', 미니: 'mini',
  맥스: 'max', 울트라: 'ultra', 프리미어: 'premier', 라이트: 'lite',
  듀얼: 'dual', 인스턴트: 'instant', 가이드: 'guide', 액티브: 'active',
  보이스: 'voice', 다이얼: 'dial', 스탠다드: 'standard', 베이직: 'basic',
};
const VARIANTS = ['plus', 'pro', 'max', 'ultra', 'mini', 'lite', 'premier', 'dual', 'voice'];
const BRANDS = {
  인바디: 'inbody', 브라운: 'braun', 오므론: 'omron', 옴론: 'omron',
  아큐첵: 'accuchek', '아큐-첵': 'accuchek', 덱스콤: 'dexcom', 케어센스: 'caresens',
  샤오미: 'xiaomi', 시티즌: 'citizen', 아이센스: 'isens', 휴비딕: 'hubdic',
  스타키: 'starkey', 오티콘: 'oticon', 포낙: 'phonak', 시그니아: 'signia',
  알콘: 'alcon', 아큐브: 'acuvue', 쿠퍼비전: 'coopervision',
};
const VOCABULARY = Object.entries({ ...TERMS, ...BRANDS });
const QUALIFIERS = new Set(Object.values(TERMS));
const MAKERS = new Set(Object.values(BRANDS));

const re = (source, flags = 'gu') => new RegExp(source, flags);
const all = (text, source) => text.match(re(source)) ?? [];
const has = (text, source) => re(source, 'u').test(text);
const sameSet = (a, b) => a.size === b.size && [...a].every(x => b.has(x));
const overlap = (a, b) => [...a].some(x => b.has(x));
const sameList = (a, b) => a.join('\n') === b.join('\n');

/** NFKC and lower case. ß and ς are where toLowerCase() falls short of Python's casefold(). */
const lower = text => text.normalize('NFKC').toLowerCase().replaceAll('ß', 'ss').replaceAll('ς', 'σ');

const normal = text => lower(text).replace(DASHES, '-').replaceAll('+', ' plus ').replace(SPACES, ' ').replace(/^ | $/g, '');

const terms = text => VOCABULARY.reduce((out, [ko, en]) => out.replaceAll(ko, ` ${en} `), text);

/** Keeps both alternative spellings in '브랜드 (Brand) 모델'. */
function spellings(text) {
  const forms = [text];
  for (const match of text.matchAll(/([가-힣]+|[a-z]+) *\(([^()]+)\)/gu)) {
    const [whole, first, other] = match;
    if (!/^(?:[가-힣]+|[a-z]+)$/u.test(other) || /^[a-z]/.test(first) === /^[a-z]/.test(other)) continue;
    for (const kept of [first, other]) {
      forms.push(text.slice(0, match.index) + kept + text.slice(match.index + whole.length));
    }
  }
  return forms;
}

function nameKeys(names) {
  const keys = new Set();
  for (const form of names.flatMap(spellings)) {
    const text = terms(form.replace(re(GENERIC), ' '));
    const parts = all(text, `[가-힣]+|[a-z]+|${D}+`);
    // Require a product qualifier in addition to the maker or general device class.
    if (parts.length < 2 || parts.every(p => QUALIFIERS.has(p)) || parts.every(p => MAKERS.has(p))) continue;
    if (!has(text, D) && !parts.some(p => QUALIFIERS.has(p))) continue;
    const key = parts.join('');
    if ([...key].length >= 4) keys.add(key);
  }
  return keys;
}

function profile(entity) {
  const names = [entity.name, ...(entity.aliases ?? [])].filter(s => typeof s === 'string').map(normal).filter(Boolean);
  if (!names.length) return null;
  const title = names[0];
  if (has(title, ACCESSORY) || has(title, FAMILY)) return null;
  const codes = new Set(names.flatMap(name => all(name, MODEL)).map(code => code.replace(/[ -]/g, '').toUpperCase()));
  if (codes.size > 1) return null;
  const text = terms(title);
  const model = re(MODEL, 'u').exec(text);
  const tail = model ? text.slice(model.index + model[0].length) : '';
  if (has(tail, `[,·] *${D}`) || has(tail, `^ +[a-z]${D}?(?!${WORD})`)) return null;
  const variants = `(?<![a-z])(?:${VARIANTS.join('|')})(?![a-z])`;
  return {
    codes,
    makers: new Set(all(text, '[a-z]+').filter(w => MAKERS.has(w))),
    qualifiers: new Set(all(text, variants)),
    suffixes: new Set(all(tail, variants)),
    numbers: all(title, `${D}+`),
    generation: all(title, `${D}+ *세대|gen(?:eration)? *${D}+|(?<= )v${D}+`),
    fittings: new Set(all(title, FITTING)),
    lensFeatures: new Set(all(title, LENS)),
    parenthetical: new Set([...title.matchAll(/\( *([a-z]{1,2}) *\)/gu)].map(m => m[1])),
    keys: codes.size ? new Set() : nameKeys(names),
  };
}

/** Same inputs and results as match_pair() in matching.py: a candidate and a reason, never a merge decision. */
export function matchPair(a, b) {
  if (!a.id || !b.id || a.id === b.id) return null;
  const left = profile(a), right = profile(b);
  if (!left || !right || !sameList(left.generation, right.generation)) return null;
  if (!sameSet(left.fittings, right.fittings) || !sameSet(left.lensFeatures, right.lensFeatures)) return null;
  if (!sameSet(left.parenthetical, right.parenthetical)) return null;
  const sharedMaker = overlap(left.makers, right.makers);
  if (left.makers.size && right.makers.size && !sharedMaker) return null;

  // Never bridge a model conflict via a shared generic alias.
  if (!sameSet(left.codes, right.codes) || !sameSet(left.suffixes, right.suffixes)) return null;
  const sameQualifiers = sameSet(left.qualifiers, right.qualifiers);
  if (left.codes.size) {
    const [code] = left.codes;
    // A hearing aid's grade (such as "AI 24") can be shared by several fittings.
    if (has(code, `^AI${D}+$`)) return null;
    const length = [...code].length;
    if (length < 4) {
      if (!sharedMaker || !sameQualifiers) return null;
      return { level: 'review', reason: `브랜드가 같고 짧은 모델 코드(${code})도 같습니다. 세부 모델을 확인하세요.` };
    }
    if (!sameQualifiers) {
      return { level: 'review', reason: `모델 코드(${code})는 같지만 제품군 수식어가 달라 확인이 필요합니다.` };
    }
    if (length === 4 && !sharedMaker) {
      return { level: 'review', reason: `짧은 모델 코드(${code})가 같습니다. 제조사와 세부 모델을 확인하세요.` };
    }
    return { level: 'strong', reason: `두 등록명 또는 별칭에 같은 모델 코드(${code})가 있습니다.` };
  }

  if (!sameList(left.numbers, right.numbers) || !sameQualifiers) return null;
  if (overlap(left.keys, right.keys)) {
    return { level: 'review', reason: '등록명이나 별칭의 한영 표기와 띄어쓰기를 맞추면 제품명이 일치합니다.' };
  }
  return null;
}

/*
 * ---------- Shopping titles ----------
 * Someone may pay on a "same" verdict, and no list of parts, variants or promotions is ever complete. So the rule is
 * turned round: "same" needs every word of a title to be understood. What is allowed is the registered name with that
 * product's own words, its maker and kind, the plain words in KNOWN, small counts, and extras that are clearly bundled.
 * Before adding a word to KNOWN, ask whether it could tell two models apart: 블루투스, 음성 and 접촉식 can.
 */

const LIMIT = 300;
// Any letter or digit except Hangul: a Cyrillic look-alike after a code makes it another code, 가정용 does not.
const L = '(?:(?![가-힣])[\\p{L}\\p{N}])';
const latin = list => `(?<![a-z])(?:${list})(?![a-z])`;
const words = text => text.trim().split(/\s+/);
const longestFirst = list => [...list].sort((a, b) => b.length - a.length).join('|');

const EXTRA = `(?:채혈[침기]|${ACCESSORY_KO}|스트립|란셋|(?<![가-힣])[침솜](?![가-힣])|알[콜코]올?솜|[어아][댑답뎁]터|건전지|파우치|커버|패치|케이블|`
  + `${latin(`${ACCESSORY_EN}|adapt[eo]rs?|pouch|patch(?:es)?`)})`;
const ITEM = `(?:(?:전용|정품|방수|aa) ?)?${EXTRA}(?:세트|캡)?(?: ?\\(?(?:총 ?)?\\d{1,4} ?(?:개입|개|매|장|p|ea)\\)?)?`;
// "필터 21개 포함", "어댑터 증정", "+ 시험지 50매". Not "시험지 100매 사은품 증정", where the gift comes with the strips.
// A plus stands between two things only after a space, a device word or a count; "에어+" and "HEM-7121+" may be names.
const DEVICE_WORD = '측정기|혈당계|혈압계|체온계|보청기|렌즈|유축기|온열기|monitor|meter';
const PLUS_ITEM = `(?<= |${DEVICE_WORD}|[매개)])\\+ ?${ITEM}(?: ?증정| ?포함)?`;
const BUNDLED = `${PLUS_ITEM}|${ITEM} ?(?:증정|포함)`;
const WITHOUT = '무채혈|(?:채혈|필터) ?(?:필요 ?)?없(?:는|음|이)';

const UNIT = '(?:개월|개입|개|세트|박스|팩|대|일용|일|년|시간|초|(?:p|ea|pcs)(?![a-z]))';
const NUMBER = `(?<![\\d.,])(?:\\d{1,2} ?\\+ ?\\d{1,2}(?!\\d)|\\d{1,3} ?${UNIT})`;
// Ten or more pieces are strips, needles or filters even when the title never says so. Lenses are the exception.
const BULK = '(?<!\\d)[1-9]\\d{1,2} ?(?:개(?!월)|(?:p|ea|pcs)(?![a-z]))';
const PACK = '\\d ?(?:박스|팩|개(?!월))';

const TITLE_BRANDS = {
  ...BRANDS, 'accu-chek': 'accuchek', 바로잰: 'barozen', 보이러: 'beurer', 바이러: 'beurer', 로즈맥스: 'rossmax',
  마이크로라이프: 'microlife', 파나소닉: 'panasonic', 필립스: 'philips', 테루모: 'terumo', 리사운드: 'resound',
  와이덱스: 'widex', 카스: 'cas', 벨톤: 'beltone', 바슈롬: 'bausch', 애보트: 'abbott', 에이앤디: 'a&d', 한독: 'handok', 로슈: 'roche', 녹십자: 'gc',
};
const KINDS = ['연속 ?혈당|cgm(?! ?m[bs]-)', '혈당|glucose', '(?<![고저])혈압|blood pressure', '체온|thermometer', '보청기|hearing aid', '렌즈|lens', '체중계', '유축|착유|breast pump', '온열'];

const CODE = `(?<!${L}|${L}-)[a-z]{2,3}(?: ?- ?| )?\\d{3,5}(?:-?[a-z]{1,5}\\d{0,3}){0,2}(?!-?${L})`;
// Promotions, batteries, certificates and hearing-aid grades ("AI 2000") that are spelled like a model code.
const NOISE = /^(?:ai|top|new|hot|big|vip|set|box|max|led|usb|cr|lr|sr|iso|ce|fda|ac|dc|sku|no)\d/;

const KNOWN = [...Object.keys(TITLE_BRANDS), ...words(`
    가정용 개인용 자동 전자 디지털 적외선 비접촉식 비접촉 연속 혈당측정기 혈당계 혈당 혈압측정기 혈압계 혈압 체온계 체온 체중계 측정기 측정
    시스템 센서 보청기 콘택트렌즈 컬러렌즈 렌즈 유축기 전동식 전동 척추온열기 온열기 척추 고혈압 당뇨 임신성 다이어트 관리 사용 실시간 아기 신생아 부모님 효도 출산
    정품 본사 공식 국내 인증 판매처 판매점 대리점 의료기기 의료기 약국 허가번호 허가 품목 신고 번호 제조업자 수입업자 제조사 모델명 모델 제품 상품 본품 본체
    무료 배송 당일 발송 출고 빠른 로켓 할인 특가 세일 최저가 행사 이벤트 인기 추천 증정 사은품 선물 세트 무상 보증 가능`)];
const KNOWN_LATIN = `${NUMBER}|a ?/ ?s|${latin(longestFirst([...Object.values(TITLE_BRANDS), ...words(`blood pressure monitor glucose meter system sensor digital automatic thermometer hearing aid contact lens cgm free shipping official`)]))}`;
// Where a device is worn or used can tell two models apart, so it is neutral only beside a full model code.
const PLACE = '(?:팔뚝|손목|상완|귓속|귀|이마|병원|휴대|여행)[형식용]?';

const quote = text => `‘${text.replace(/\s+/g, ' ')}’`;
const both = (a, b) => (a === b ? quote(a) : `${quote(a)}, ${quote(b)}`);
const squash = text => lower(text).replace(DASHES, '-').replace(SPACES, '').replaceAll('-', '');
const blank = text => '|'.repeat(text.length);
const span = match => ({ start: match.index, end: match.index + match[0].length });
const without = (text, spans) => spans.reduce((out, { start, end }) => out.slice(0, start) + blank(out.slice(start, end)) + out.slice(end), text);
const find = (text, source) => {
  const match = re(source, 'u').exec(text);
  return match && span(match);
};
/** Finds every pattern that occurs: a map from its key to the place in the text. */
const present = (text, patterns) => new Map(patterns.map(([key, source]) => [key, find(text, source)]).filter(([, at]) => at));
const makersIn = text => present(text, Object.entries(TITLE_BRANDS).map(([ko, en]) => [en, `${ko}|${latin(en)}`]));
const kindsIn = text => present(text, KINDS.map(kind => [kind, kind]));

/** The first word that is not made only of known words and the given extra ones. */
function unknownWord(text, more) {
  const left = find(text.replace(re(`${KNOWN_LATIN}|${longestFirst([...more, ...KNOWN])}`), blank), '[\\p{L}\\p{N}]');
  if (!left) return null;
  const start = left.start - /[\p{L}\p{N}]*$/u.exec(text.slice(0, left.start))[0].length;
  return { start, end: start + /^[\p{L}\p{N}]+/u.exec(text.slice(start))[0].length };
}

/** Lower-case NFKC text in which every character remembers its place in the title. */
function fold(title) {
  let text = '';
  const from = [], to = [];
  for (const { 0: raw, index } of title.matchAll(/\P{M}[\p{M}\u1160-\u11ff]*|\p{M}+/gu)) {
    // Zero-width characters and trademark signs would hide or fake the end of a model code.
    const plain = lower(raw.replace(SPACES, ' ').replace(/[\p{Cc}\p{Cf}™℠]/gu, '')).replace(DASHES, '-');
    if (plain === ' ' && text.endsWith(' ')) continue;
    text += plain;
    for (let i = 0; i < plain.length; i++) {
      from.push(index);
      to.push(index + raw.length);
    }
  }
  return { text, raw: ({ start, end }) => title.slice(from[start], to[end - 1]) };
}

/** The first 300 characters of an input. The cap can cut a code in half, so the last word of a cut title is not read. */
function clip(input) {
  const whole = typeof input === 'string' ? input.trim() : '';
  const cut = whole.length > LIMIT;
  const title = whole.slice(0, LIMIT).replace(/[\ud800-\udbff]$/, '');
  return { title, cut, folded: fold(cut ? title.replace(/\S+$/, '') : title) };
}

// 제허 23-690호, 체외 수허 18-52호 and D제인 25-4017호 (digital devices). "호" may be missing, but not the "호" of 호환.
// Regional offices each count from 1, so the region is part of the number: 경인제신 13-280호.
const REGION = '서울|부산|경인|대구|광주|대전';
const LICENCE = `(?:(?<![a-z0-9가-힣])|(?<=번호|기기|허가|인증|신고))(?:(${REGION}) ?)?(체외 ?)?(d ?)?([제수][허인신]) ?(\\d{2}) ?- ?([1-9]\\d{0,4})(?!\\d| ?-|${L})(?: ?호(?!환))?`;

function licencesIn(text) {
  return [...text.matchAll(re(LICENCE))].map(match => {
    const [, region, vitro, digital, type, year, number] = match;
    // "체외진단의료기기 수허 18-52호" leaves open which of the two numbers is meant.
    const before = text.slice(0, match.index);
    // "부산식약청 수신 14-2475호" names a region in another way, so the number alone could be another product's.
    const vague = (!vitro && /체외 ?진단[^\d]*$/.test(before)) || (!region && re(`(?:${REGION}|인천|경기)\\S{0,12} ?$`, 'u').test(before));
    return { ...span(match), number: vague ? null : `${region ?? ''}${vitro ? '체외 ' : ''}${digital ? 'D' : ''}${type} ${year}-${number}호` };
  });
}

/** The licence number in a text in one form, such as "체외 수허 18-52호", or null when there is none or more than one. */
export function licenceNumber(text) {
  const { folded } = clip(text);
  const numbers = new Set(licencesIn(folded.text).map(({ number }) => number));
  return numbers.size === 1 ? [...numbers][0] : null;
}

/** Devices with their names and codes in comparable form. A code inside a name counts too: "브라운 IRT6525" covers "브라운 귀체온계 IRT6525". */
function register(devices) {
  return devices.flatMap(device => (device.plates ?? []).map(plate => {
    const strings = list => list.filter(s => typeof s === 'string').map(s => fold(s).text);
    const names = strings(plate.match ?? []);
    // A model without a digit, such as ULTRA or 미뉴엣, is a family word that other products share.
    const codes = [...strings([plate.model]).filter(code => /\d/.test(code)), ...names.flatMap(name => codesIn(name).map(({ start, end }) => name.slice(start, end)))];
    const spellings = [...codes.map(code => [squash(code), true]), ...names.map(name => [squash(name), false])]
      .filter(([key]) => key.length > 1 && /[a-z가-힣]/.test(key));
    const companies = strings([device.maker, plate.seller]);
    const own = [...strings([plate.name]), ...codes, ...names, ...companies].join(' | ');
    return {
      device, plate, spellings, companies, makers: makersIn(own), licence: licenceNumber(device.licence) ?? device.licence ?? null,
      words: own.split(/[^\p{L}\p{N}]+/u).filter(w => /[가-힣]|[a-z]{2}/.test(w)).map(w => (/^[a-z]/.test(w) ? latin(w) : w)),
    };
  }));
}

/** The place in a title that names another kind of device or another maker than the registered one. */
function misfit(text, { device, makers }) {
  const kind = [...kindsIn(text)].find(([source]) => !has(String(device.kind ?? ''), source));
  // 브라운 is a colour on a lens and a maker elsewhere.
  const maker = [...makersIn(text)].find(([name]) => !makers.has(name) && !(name === 'braun' && /렌즈/.test(device.kind)));
  return (kind ?? maker)?.[1];
}

/** True when the next word is not understood, so a name may go on: "HEM-7156 T", "인스턴트 S", "에어 2", "N 음성안내". */
function goesOn(tail, more) {
  const odd = unknownWord(tail, more);
  return odd !== null && !/[\p{L}\p{N}]/u.test(tail.slice(0, odd.start));
}

function platesIn(text, registry) {
  // Spaces and hyphens are left out of the search; at[] leads back to the text.
  const at = Array.from({ length: text.length }, (_, i) => i).filter(i => !/[ -]/.test(text[i]));
  const flat = at.map(i => text[i]).join('');
  const hits = [];
  for (const entry of registry) {
    for (const [key, byModel] of entry.spellings) {
      // A model as short as "G7" also names phones, so it needs its maker or seller beside it.
      if (byModel && key.length < 4 && !entry.companies.some(who => flat.includes(squash(who)))) continue;
      for (let i = flat.indexOf(key); i >= 0; i = flat.indexOf(key, i + 1)) {
        const start = at[i], end = at[i + key.length - 1] + 1;
        // Never inside a longer Latin word or code: HEM-7121 is not in HEM-7121J.
        if (/^[a-z0-9]/.test(key) && has(text.slice(Math.max(0, start - 2), start), `${L}-?$`)) continue;
        if (/[a-z0-9]$/.test(key) && has(text.slice(end, end + 2), `^-?${L}`)) continue;
        hits.push({ ...entry, byModel, start, end });
      }
    }
  }
  // The name that reaches furthest wins: "케어센스 N 프리미어 블루투스" over "아이센스 케어센스 N 프리미어".
  const longest = hits.filter(h => !hits.some(o => o.start < h.end && h.start < o.end && (o.end > h.end || (o.end === h.end && o.start < h.start))));
  const rest = without(text, longest);
  const longer = longest.filter(hit => {
    const name = text.slice(hit.start, hit.end), tail = rest.slice(hit.end);
    // "리브레 2 세트" and "리브레 2+1" may be two of the 리브레, not the 리브레 2.
    return (/(?<![\d-])\d{1,2}$/.test(name) && has(tail, `^ ?(?:${UNIT}|\\+ ?\\d)`)) || goesOn(tail, has(name, CODE) ? [PLACE, ...hit.words] : hit.words);
  });
  return { hits: longest.filter(hit => !longer.some(o => o.plate === hit.plate)), longer };
}

const codesIn = text => [...text.matchAll(re(CODE))].filter(([code]) => !NOISE.test(code.replace(/[ -]/g, '')))
  .map(match => ({ ...span(match), spaced: match[0].includes(' ') }));

/** A number the person read off the box (given) decides which licence it is. The title can then only contradict it. */
function readTitle(input, registry, box) {
  const given = licenceNumber(box);
  const { title, cut, folded: { text: folded, raw } } = clip(input);
  const main = folded
    .replace(/\S+/g, w => (/:\/\/|^www\.|\.(?:com|net|kr|me|shop)(?:\/|$)/.test(w) ? blank(w) : w))
    .replace(/(?<![a-z0-9])([a-z]{2,5})\/([a-z]{2,3})\/(?=\d{2,5}(?![a-z0-9]))/g, '$1-$2-') // CGM/ST/003
    .replace(re(WITHOUT), blank);
  const unbundled = main.replace(re(BUNDLED), blank);
  const numbers = licencesIn(unbundled);
  const typed = given ?? numbers[0]?.number ?? null, text = without(unbundled, numbers);
  const found = { title, code: null, device: null, plate: null, licence: typed };
  const doubt = why => ({ found, doubt: why });
  if (!typed && !/[\p{L}\p{N}]/u.test(text)) return doubt('에 상품 이름으로 읽을 글자가 없습니다.');

  const { hits, longer } = platesIn(text, registry);
  const modelHits = hits.filter(hit => hit.byModel && /\d/.test(text.slice(hit.start, hit.end)));
  const tokens = codesIn(text).filter(({ start, end }) => !modelHits.some(hit => hit.start < end && start < hit.end));
  const codes = [...modelHits, ...tokens].map(code => ({ ...code, raw: raw(code), key: squash(text.slice(code.start, code.end)) }));
  const [code] = codes;
  found.code = code?.raw ?? null;

  const extra = find(text, EXTRA);
  if (extra) return doubt(`에 ${quote(raw(extra))} 표기가 있어 기기 본품인지 확실하지 않습니다.`);
  if (cut) return doubt(`이 ${LIMIT}자를 넘어 끝까지 확인하지 못했습니다.`);
  // Lenses and glucose sensors are themselves sold by the piece.
  const device = has(text, DEVICE_WORD), sold = kind => [...hits, ...longer].some(hit => kind.test(hit.device.kind));
  const amount = given || sold(/렌즈/) ? null : find(text, BULK) ?? (device || sold(/연속/) ? null : find(text, PACK));
  if (amount) return doubt(`에 ${quote(raw(amount))} 표기가 있어 기기 본품인지 소모품인지 확실하지 않습니다.`);
  if (unbundled !== main && !device) return doubt('에 함께 주는 물건만 적혀 있고 기기 종류가 없어 본품인지 확실하지 않습니다.');
  // In "혈압계 + 커프 HEM-7121J" the code may belong to the cuff.
  const bonus = find(main, PLUS_ITEM);
  if (bonus && [...hits, ...codes].some(({ start }) => start > bonus.start)) return doubt(`에서 ${quote(raw(bonus))} 뒤에 제품 이름이 있어 어느 물건의 이름인지 확실하지 않습니다.`);
  const plus = find(without(text, hits), '(?<!\\d ?)\\+|\\+(?! ?\\d)');
  if (plus && !given) return doubt('의 ‘+’ 표기가 모델명인지 함께 파는 물건인지 확실하지 않습니다.');
  const second = numbers.find(({ number }) => number !== typed);
  if (second) {
    found.licence = null;
    return doubt(given ? `에 적힌 허가번호 ${quote(raw(second))} 표기가 따로 넣은 허가번호 ${given}와 다릅니다.` : `에 허가번호가 ${both(raw(numbers[0]), raw(second))} 두 가지로 적혀 있습니다.`);
  }
  const other = codes.find(({ key }) => key !== code.key);
  if (other && !given) return doubt(`에 모델 코드가 ${both(code.raw, other.raw)} 두 가지로 적혀 있습니다.`);

  const rest = without(text, [...hits, ...tokens]);
  const loose = longer[0] ?? tokens.find(({ end }) => goesOn(rest.slice(end), [PLACE]));
  if (loose && !given) {
    const next = /^[^\p{L}\p{N}]*[^\s|]*/u.exec(text.slice(loose.end))[0].length;
    return doubt(`의 ${quote(raw({ start: loose.start, end: loose.end + next }))} 부분에서 제품 이름이 어디까지인지 확실하지 않습니다.`);
  }
  const stranger = tokens.find(({ start, end }) => !hits.some(hit => hit.start <= start && end <= hit.end));
  if (stranger && hits.length && !given) return doubt(`에 ${both(raw(hits[0]), raw(stranger))} 표기가 함께 있어 어느 제품인지 확실하지 않습니다.`);

  // A number or a name is worth nothing on a title about another kind of device: "그린닥터 혈압계", "오므론 BP170".
  const claimed = registry.filter(({ licence }) => typed && licence === typed);
  for (const group of [hits, claimed]) {
    const off = group.map(entry => misfit(text, entry));
    if (off.length && off.every(Boolean)) return doubt(`의 ${quote(raw(off[0]))} 표기가 목록에 있는 ${quote(group === hits ? raw(hits[0]) : typed)} 기기와 맞지 않습니다.`);
  }
  // A complete list of models from the register. A code that is not in it contradicts the number.
  const models = claimed[0]?.device.models;
  if (code && models && !codes.some(({ key }) => models.some(model => [model, ...model.split(/[\s()[\]/]+/)].some(part => squash(part) === key)))) return doubt(`에 적힌 모델 ${quote(code.raw)} 표기가 식약처 목록에 있는 ${typed}의 모델과 다릅니다.`);
  const sure = hits.filter(hit => !misfit(text, hit));
  const contrary = typed && sure.find(({ licence }) => licence && licence !== typed);
  if (contrary) return doubt(`에 적힌 허가번호 ${typed}가 ${quote(raw(contrary))} 표기로 찾은 허가번호 ${contrary.licence}와 다릅니다.`);
  // Several plates can share a model code; the name in the title then decides.
  const named = sure.filter(hit => !hit.byModel);
  const plates = [...new Set((named.length ? named : sure).map(hit => hit.plate))];
  const elsewhere = sure.find(hit => hit.start !== sure[0].start && !sure.some(o => o.plate === hit.plate && o.start === sure[0].start));
  if (elsewhere && !given) return doubt(`에 ${both(raw(sure[0]), raw(elsewhere))} 이름이 함께 있어 어느 제품인지 확실하지 않습니다.`);
  if (new Set(sure.map(hit => hit.device)).size === 1) {
    found.device = sure[0].device.slug;
    found.licence = typed ?? sure[0].licence;
  }
  if (plates.length === 1) found.plate = plates[0].name;

  // Words of the typed number's own record are understood too.
  const odd = given ? null : unknownWord(rest, [...(code ? [PLACE] : []), ...[...sure, ...claimed].flatMap(entry => entry.words)]);
  const wear = given ? null : find(rest, '(?<!\\d)\\d{1,3} ?(?:개월|일|days?(?![a-z]))');
  const hit = plates.length === 1 ? sure.find(({ plate }) => plate === plates[0]) : null;
  if (other) found.code = null;
  return { found, code: other ? null : code, only: models?.length === 1 ? models[0] : null, hit, name: sure.length ? raw(named[0] ?? sure[0]) : '', makers: makersIn(text), kinds: kindsIn(text), odd: odd && raw(odd), wear: wear && raw(wear), lens: sold(/렌즈/) };
}

const unknown = reason => ['unknown', reason];

function judgeCodes(left, right) {
  const { code: a } = left, { code: b } = right;
  const codes = both(a.raw, b.raw);
  if (a.key !== b.key) {
    // "LUCKY 777" is spelled like a code, so a spaced one counts only beside a code of the same family.
    const family = key => /^[a-z]*/.exec(key)[0];
    if ((a.spaced || b.spaced) && family(a.key) !== family(b.key)) return unknown(`${codes} 표기가 모델 코드인지 확실하지 않습니다.`);
    return ['different_model', `모델 코드 ${codes} 표기가 서로 다릅니다.`];
  }
  if (a.spaced && b.spaced) return unknown(`${codes} 표기가 모델 코드인지 확실하지 않습니다.`);
  for (const [what, x, y] of [['제조사', left.makers, right.makers], ['기기 종류', left.kinds, right.kinds]]) {
    if (x.size && y.size && !overlap(x.keys(), y)) return unknown(`모델 코드 ${codes} 표기는 같지만 ${what} 표기가 다릅니다.`);
  }
  return ['same_model', `두 제목의 모델 코드 ${codes} 표기가 같습니다.`];
}

/** same_model, different_model or unknown, from model codes and registered names alone. */
function judgeModels(left, right) {
  const { hit: p, code: a } = left, { hit: q, code: b } = right;
  const names = both(left.name, right.name);
  if (p && q && p.plate === q.plate) return ['same_model', `두 제목의 ${names} 표기는 등록된 제품명 ${quote(p.plate.name)}에 해당합니다.`];
  const oneCode = a && b && a.key === b.key;
  if (!oneCode && left.found.device && left.found.device === right.found.device) return unknown(`${names} 표기는 목록에서 한 기기로 묶여 있지만 허가번호를 확인하지 못했습니다.`);
  if (p && q) {
    const [x, y] = [p.plate.model, q.plate.model];
    if (!x || !y || squash(x) === squash(y)) return unknown(`${names} 표기는 이름이 다르지만 허가번호와 모델명을 모두 확인하지 못했습니다.`);
    return ['different_model', `${names} 표기로 찾은 모델명이 ${pairOf(x, y)} 다릅니다.`];
  }
  if (a && b) return judgeCodes(left, right);
  const some = side => side.code || side.hit || side.found.licence;
  if (some(left) && some(right)) return unknown('두 제목에 함께 있는 허가번호나 모델 코드가 없어 비교하지 못했습니다.');
  const digits = [left, right].find(side => /^\s*\d{2} ?- ?\d{1,5} ?호?\s*$/.test(side.found.title));
  if (digits) return unknown(`${quote(digits.found.title.trim())} 앞의 글자가 빠졌습니다. 제허, 수인처럼 앞 글자가 다르면 숫자가 같아도 다른 번호입니다. 앞 글자까지 넣어야 찾을 수 있습니다.`);
  const where = some(left) ? '두 번째 제목' : some(right) ? '첫 번째 제목' : '두 제목';
  return unknown(`${where}에서 확인할 수 있는 허가번호, 모델 코드나 등록된 이름을 찾지 못했습니다.`);
}

/** "A와 B로" with the particles that fit how the last character is read: 002와, 003으로, 7121과, 7121J와. */
function pairOf(a, b) {
  const final = text => {
    const last = lower(text).match(/[가-힣a-z0-9](?=[^가-힣a-z0-9]*$)/)?.[0] ?? '';
    if (/[가-힣]/.test(last)) return (last.charCodeAt(0) - 0xac00) % 28;
    return /[178lr]/.test(last) ? 8 : Number(/[036mn]/.test(last)); // 8 is ㄹ, which takes 로
  };
  return `${a}${final(a) ? '과' : '와'} ${b}${[0, 8].includes(final(b)) ? '로' : '으로'}`;
}

/** What a shared licence number leaves open. It never proves one product: names, apps and sellers can differ. */
function stillOpen(left, right) {
  if (left.only && right.only) return `식약처 목록에서 이 번호의 모델은 ${quote(left.only)} 하나입니다.`;
  const [x, y] = [left, right].map(side => side.hit?.plate.model ?? side.code?.raw);
  if (x && y && squash(x) !== squash(y)) return `모델명은 ${pairOf(x, y)} 다릅니다.`;
  const [n, m] = [left, right].map(side => side.hit?.plate.name);
  return n && m && n !== m ? `제품명은 ${pairOf(n, m)} 다릅니다.` : '모델명까지 같은지는 확인하지 못했습니다.';
}

function judge(left, right) {
  const [a, b] = [left.found.licence, right.found.licence];
  // Someone may have left the region out, so "제신 13-280호" is neither the same as 경인제신 13-280호 nor surely another number.
  const [x, y] = [a, b].map(licence => licence?.replace(re(`^(?:${REGION})`, 'u'), ''));
  if (a !== b && x === y && [a, b].includes(x)) return unknown(`허가번호 ${both(a, b)} 표기는 한쪽에만 지역 이름이 있어 같은 번호인지 확실하지 않습니다. 상자에 지역 이름이 있으면 함께 넣어 주세요.`);
  let [verdict, reason] = a && b && a !== b ? ['different_licence', `허가번호가 ${pairOf(a, b)} 다릅니다.`] : judgeModels(left, right);
  if (a && a === b && verdict !== 'same_model') [verdict, reason] = ['same_licence', `허가번호 ${a}가 같습니다. ${stillOpen(left, right)}`];
  if (!verdict.startsWith('same') && verdict !== 'different_licence') return [verdict, reason];
  // A word that was not understood may name another product, so the licence found without it proves nothing.
  // Daily and monthly lenses share names: a wear time beside a lens name is such a word too.
  const word = side => side.odd ?? (side.lens ? side.wear : null);
  const odd = [left, right].findIndex(word);
  if (odd >= 0) return unknown(`${['첫 번째', '두 번째'][odd]} 제목의 ${quote(word([left, right][odd]))} 표기가 무엇을 뜻하는지 몰라 비교를 확정하지 못했습니다.`);
  const days = side => side.wear && squash(side.wear).replace(/days?/, '일');
  if (verdict.startsWith('same') && left.wear && right.wear && days(left) !== days(right)) return unknown(`두 제목의 사용 기간 표기 ${both(left.wear, right.wear)} 부분이 서로 다릅니다.`);
  return [verdict, reason];
}

// Reading the device list takes most of a comparison, so each list is read once. A list must not be changed after that.
const registered = new WeakMap();

/**
 * Compares two pasted product titles or licence numbers. Plain data only; the page must escape it.
 * verdict: same_licence | same_model | different_licence | different_model | unknown.
 * A title compared with itself gives "unknown" when it is doubtful or contradicts its own licence number.
 * numbers: for each title the licence number its owner read off the box, when there is one.
 */
export function compareTitles(left, right, devices = [], numbers = []) {
  devices ??= [];
  if (!registered.has(devices)) registered.set(devices, register(devices));
  const registry = registered.get(devices);
  const sides = [left, right].map((title, i) => readTitle(title, registry, numbers[i]));
  const doubtful = sides.findIndex(side => side.doubt);
  const [verdict, reason] = doubtful < 0 ? judge(...sides) : unknown(`${['첫 번째', '두 번째'][doubtful]} 제목${sides[doubtful].doubt}`);
  return { verdict, left: sides[0].found, right: sides[1].found, reason };
}

/** Lines up two model codes. A character missing on one side is null: HEM-7121 and HEM-7121J end in {a: null, b: 'J', same: false}. */
export function alignCodes(a, b) {
  const [x, y] = [a, b].map(code => (typeof code === 'string' ? [...code.slice(0, LIMIT).normalize('NFKC').replace(DASHES, '-').replace(/[\s/\p{Cf}-]/gu, '')] : []));
  const same = (i, j) => lower(x[i]) === lower(y[j]);
  // cost[i][j]: fewest changes between the rest of x from i and the rest of y from j.
  const cost = Array.from({ length: x.length + 1 }, (_, i) => Array.from({ length: y.length + 1 }, (_, j) => x.length - i + y.length - j));
  for (let i = x.length - 1; i >= 0; i--) {
    for (let j = y.length - 1; j >= 0; j--) {
      cost[i][j] = Math.min(cost[i + 1][j + 1] + (same(i, j) ? 0 : 1), cost[i + 1][j] + 1, cost[i][j + 1] + 1);
    }
  }
  const out = [];
  let i = 0, j = 0;
  while (i < x.length || j < y.length) {
    const paired = i < x.length && j < y.length && cost[i][j] === cost[i + 1][j + 1] + (same(i, j) ? 0 : 1);
    const onlyX = !paired && i < x.length && cost[i][j] === cost[i + 1][j] + 1;
    out.push({ a: paired || onlyX ? x[i] : null, b: paired || !onlyX ? y[j] : null, same: paired && same(i, j) });
    if (paired || onlyX) i++;
    if (paired || !onlyX) j++;
  }
  return out;
}
