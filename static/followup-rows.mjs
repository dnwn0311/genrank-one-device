import {csvCell} from './csv-cell.mjs';

export const names = {all:'전체', id:'같은 ID', model:'다른 ID · 같은 모델', hold:'판정 보류', missing:'표본 미확인'};

// Only match a saved list with its very next observation. All labels and links
// come from the built site. Never interpolate browser storage into the page.
export function savedGroup(saved, week, items) {
  const source = saved?.week === week ? saved : saved?.last;
  if (!source || source.week !== week || ![0,1,2].includes(source.index) ||
      !Array.isArray(source.ids) || !source.ids.length || new Set(source.ids).size !== source.ids.length)
    return null;
  const ids = new Set(source.ids);
  const matched = items.filter(x => ids.has(x.before.id));
  if (matched.length !== ids.size) return null;
  const known = new Map(matched.map(x=>[x.before.id, x.before]));
  if (source.models !== undefined) {
    if (!Array.isArray(source.models) || source.models.length !== source.ids.length) return null;
    for (const [i,id] of source.ids.entries()) {
      const row = known.get(id), old = source.models[i];
      if (!row || !Array.isArray(old) || row.licence !== old[0] || row.code !== old[1]) return null;
    }
  }
  return {length:source.index+1, ids, legacy:source.models === undefined};
}

export function followCSV(meta, items, labels, filter) {
  const cols = ['등록명','제품 ID','허가번호','모델명','AI','순위','GenRank.com 질문 URL'];
  const row = r => r ? [r.name,r.id,r.licence,r.code,labels[r.ai] || r.ai,r.rank,
    'https://www.genrank.com/ko-kr/q/'+encodeURIComponent(r.slug)] : cols.map(()=>'');
  const data = [['후보 선정 주','대조한 이전 주 수','다음 주','선정 주 버전','다음 주 버전','다음 주 허가 연결 수','다음 주 전체 등록명 수',
    '선택한 범위','판정',...cols.map(k=>'선정 주 '+k),...cols.map(k=>'다음 주 '+k),'확인 범위','출처']];
  for (const x of items) {
    if (filter !== 'all' && x.status !== filter) continue;
    data.push([meta.week,meta.length,meta.next,...meta.versions,meta.linked,meta.total,names[filter],names[x.status],
      ...row(x.before),...row(x.after),'허가 연결 표본 · 후보별 대표 답변 1건','출처: GenRank.com']);
  }
  return '\uFEFF' + data.map(x=>x.map(csvCell).join(',')).join('\r\n') + '\r\n';
}
