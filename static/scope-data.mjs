import {decision} from './continuity-data.mjs';
import {csvCell} from './csv-cell.mjs';

export const PAIR='oneDevice:pair:v1';

export function split(rows,panel,saved) {
  const picked=new Map(panel.items.map(x=>[x.key,decision(x,saved,panel.weeks.at(-1))]));
  const out={keep:[],lost:[],wait:[]};
  for(const r of rows) {
    const choice=r.stable?'stable':picked.get(r.key);
    const group=choice==='stable'||choice==='join'?(r.mode==='fixed'?'keep':'lost'):'wait';
    out[group].push({...r,choice});
  }
  return out;
}

export function revisit(panel,watch) {
  if(!watch) return null;
  if(!['week','key','code','slug','ai'].every(k=>typeof watch[k]==='string' && watch[k].length>0 && watch[k].length<200)
     || !/^\d{4}-\d{2}-\d{2}$/.test(watch.week) || !/^[a-z0-9-]+-[0-9a-f]{12}$/.test(watch.key)) throw Error('invalid watch');
  const last=panel.weeks.at(-1);
  if (watch.week>=last) return {state:watch.week===last?'waiting':'older'};
  const pool=panel.recent[watch.key]||[];
  if(!Object.hasOwn(panel.questions,watch.slug)||!panel.services.includes(watch.ai)) return {state:'unavailable'};
  const hit=pool.find(([s,a])=>s===watch.slug && a===watch.ai);
  return hit?{state:'same',row:hit}:pool.length?{state:'other',row:pool[0]}:{state:'missing'};
}

export function exportRows(rows, versions, scope) {
  if (!rows.length) return '';
  const table=[['분석 기준','허가번호','모델명','대표 등록명','분석 포함 근거','고정 질문','고정 AI','같은 질문·AI로 확인한 주 수','4주 조합 수','측정 주','측정 방법','해당 주의 대표 질문','관찰 AI','등록명 ID','순위','고정 조합 여부','측정 근거','출처: GenRank.com']];
  for (const r of rows) r.evidence.forEach((e,i)=>{
    table.push([scope,r.licence,r.code,r.name,r.choice==='stable'?'같은 ID 4주':'직접 연결',r.question,r.provider,
      r.count,r.pairs,e.week,versions.split(' → ')[i]||'미확인',e.question,e.provider,e.id,e.rank,
      e.matched?'같은 조합':'다른 답변',e.url,e.source]);
  });
  return '\uFEFF'+table.map(row=>row.map(csvCell).join(',')).join('\r\n')+'\r\n';
}
