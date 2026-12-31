import {csvCell} from './csv-cell.mjs';

export const names = {all:'전체', id:'같은 ID', model:'다른 ID · 같은 모델', hold:'판정 보류',
  missing:'표본 미확인', single:'AI 한 곳만', multi:'두 곳 이상'};

// Keep candidate selection and model resolution fixed. Only the following
// week's service-level coverage varies. A repeated ID never adds a service.
export function services(x) {
  return ['id','model'].includes(x.status) ? [...new Set((x.sources||[]).map(r=>r.ai))] : [];
}

export function includesRow(x,filter,omit='') {
  const ais = services(x);
  if (omit) return ais.length === 1 && ais[0] === omit;
  if (filter === 'single') return ais.length === 1;
  if (filter === 'multi') return ais.length > 1;
  return filter === 'all' || x.status === filter;
}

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

export function followCSV(meta, items, labels, filter, omit='') {
  const cols = ['등록명','제품 ID','허가번호','모델명','AI','순위','GenRank.com 질문 URL'];
  const row = r => r ? [r.name,r.id,r.licence,r.code,labels[r.ai] || r.ai,r.rank,
    'https://www.genrank.com/ko-kr/q/'+encodeURIComponent(r.slug)] : cols.map(()=>'');
  const data = [['후보 선정 주','대조한 이전 주 수','다음 주','선정 주 버전','다음 주 버전','다음 주 허가 연결 수','다음 주 전체 등록명 수',
    '선택한 범위','판정',...cols.map(k=>'선정 주 '+k),...cols.map(k=>'다음 주 '+k),
    '다음 주 AI 수','AI별 대표 답변 (AI · 순위 · 제품 ID · 질문)','다음 주에서 제외한 AI',
    '제외 전 재확인 수','제외 후 재확인 수','제외 후 판정','확인 범위','출처']];
  const matched = items.filter(x=>services(x).length).length;
  const lost = omit ? items.filter(x=>includesRow(x,'single',omit)).length : 0;
  for (const x of items) {
    if (!includesRow(x,filter,omit)) continue;
    const ais = services(x);
    const proof = ais.map(ai=>{
      const r=x.sources.find(source=>source.ai===ai);
      return [labels[ai] || ai,r.rank ? r.rank+'위' : '순위 없음',r.id,row(r).at(-1)].join(' · ');
    }).join(' | ');
    data.push([meta.week,meta.length,meta.next,...meta.versions,meta.linked,meta.total,
      omit?'AI 제외 시 빠지는 후보':names[filter],names[x.status],...row(x.before),...row(x.after),
      ais.length||'',proof,omit?(labels[omit]||omit):'',omit?matched:'',omit?matched-lost:'',
      omit?'표본 미확인':'','허가 연결 표본 · 후보별 대표 답변 1건과 다음 주 AI별 근거','출처: GenRank.com']);
  }
  return '\uFEFF' + data.map(x=>x.map(csvCell).join(',')).join('\r\n') + '\r\n';
}
