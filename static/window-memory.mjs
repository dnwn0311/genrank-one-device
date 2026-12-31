import {csvCell} from './csv-cell.mjs';

export function windowCSV(data, index) {
  const weeks = data.dates.slice(-index - 2, -1);
  const rows = [['평가 주','대조한 주 수','대조한 주','후보 수','등록명','제품 ID','허가번호','모델명',
    '대표 답변 AI','순위','GenRank.com 질문 URL','판정 범위','출처']];
  const ids = data.options[index];
  for (const id of ids) {
    const item = data.evidence[id];
    rows.push([data.week,weeks.length,weeks.join(' | '),ids.length,item.name,id,item.licence,item.code,
      item.ai,item.rank,'https://www.genrank.com/ko-kr/q/' + encodeURIComponent(item.slug),
      '해당 기간의 허가 연결 표본에서 처음 본 모델 후보','출처: GenRank.com']);
  }
  return '\uFEFF' + rows.map(row=>row.map(csvCell).join(',')).join('\r\n') + '\r\n';
}

// Compare the same observation window only. IDs can disappear simply because
// a different week entered the history; no claim about product launches.
export function weeklyDelta(snapshot, saved, index) {
  if (!saved || !Number.isInteger(saved.index) || !snapshot.options[saved.index] ||
      !Array.isArray(saved.ids) || !saved.ids.every(id => typeof id === 'string' && id.length) ||
      new Set(saved.ids).size !== saved.ids.length || !/^\d{4}-\d\d-\d\d$/.test(saved.week))
    return {state:'invalid'};
  if (!snapshot.dates.includes(saved.week)) return {state:'expired'};
  if (saved.index !== index) return {state:'other'};
  const old = new Set(saved.ids), current = new Set(snapshot.options[index]);
  const added = [...current].filter(id => !old.has(id)).length;
  const gone = [...old].filter(id => !current.has(id)).length;
  const state = saved.week !== snapshot.week ? 'later' : added || gone ? 'corrected' : 'same';
  return {state, added, gone, before:old.size, after:current.size};
}
