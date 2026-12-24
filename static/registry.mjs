// The official register, split into one small file per licence type and year (docs/registry.md). One number needs one file.
import {licenceNumber} from './match.mjs';

const CODES = {제허: 'jh', 수허: 'sh', 제인: 'ji', 수인: 'si', 제신: 'js', 수신: 'ss'};

async function load(name) {
  const response = await fetch(new URL(`./registry/${name}.json`, import.meta.url), {signal: AbortSignal.timeout(10_000)});
  if (!response.ok) throw new Error(`${name} ${response.status}`);
  return response.json();
}

/** Where "체외 수허 18-52호" is kept: {file: 'vsh18', key: '52'}. */
export function placeOf(number) {
  const [, vitro, digital, type, year, key] = /^(체외 )?(D)?(..) (\d\d)-(\d+)호$/.exec(number);
  return {file: `${vitro ? 'v' : ''}${digital ? 'd' : ''}${CODES[type]}${year}`, key};
}

/** state is "found", "absent" (never kept here), "outside" (not in the kinds we keep, which does not mean the number is false) or "failed". */
export async function find(number, get = load) {
  // Numbers with a region, such as "경인제신 13-280호", are not in these files.
  if (!/^(?:체외 )?D?[제수]/.test(number)) return {state: 'absent', number};
  try {
    const {file, key} = placeOf(number);
    if (!(await get('index')).files.includes(file)) return {state: 'outside', number};
    const {checkedOn, items} = await get(file);
    if (!Object.hasOwn(items, key)) return {state: 'outside', number};
    // A broken file must never put another product's facts on this plate.
    if (licenceNumber(items[key].licence) !== number) return {state: 'failed', number};
    return {state: 'found', number, checkedOn, record: items[key]};
  } catch {
    return {state: 'failed', number};
  }
}
