import { csvCell } from './analysis.mjs';

const labels = new Map([
  ['same', '동일 기기'],
  ['different', '다른 기기'],
  ['hold', '판정 보류'],
]);
const genrank = 'https://www.genrank.com/ko-kr/';

/** Map each selected ID within its own saved decision. Never chain IDs across records. */
export function mappingCSV(records) {
  const rows = [[
    '기록 UID', '판정 시각', '판정', '판정 코드',
    '기준 ID', '기준 등록명', '비교 ID', '비교 등록명',
    '기준 집계용 ID', '비교 집계용 ID',
    '질문 식별자', '질문', '선택한 측정 주', 'AI 서비스 범위',
    '출처 표기', '질문 URL', '기준 등록명 URL', '비교 등록명 URL',
  ]];
  for (const { uid, time, decision, ids, data, weeks, common } of records) {
    const [base, ...others] = new Set(ids);
    if (!others.length) continue;
    const names = new Map(data.entities.map(e => [e.id, e]));
    const label = labels.get(decision);
    if (!label || !names.has(base) || others.some(id => !names.has(id))) {
      throw new Error('판정과 선택한 등록명을 확인해 주세요.');
    }
    const url = id => names.get(id).slug ? genrank + 'e/' + encodeURIComponent(names.get(id).slug) : '';
    for (const other of others) {
      rows.push([
        uid, time, label, decision,
        base, names.get(base).name, other, names.get(other).name,
        base, decision === 'same' ? base : other,
        data.slug, data.question, weeks.join(' | '),
        common ? '모든 선택 주에 응답한 서비스' : '모든 유효 응답',
        '출처: GenRank.com', genrank + 'q/' + encodeURIComponent(data.slug), url(base), url(other),
      ]);
    }
  }
  if (rows.length === 1) throw new Error('대조표에 담을 판정이 없습니다. 등록명 두 개 이상을 선택해 판정을 저장해 주세요.');
  return '\uFEFF' + rows.map(row => row.map(csvCell).join(',')).join('\r\n') + '\r\n';
}
