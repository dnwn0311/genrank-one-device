import {csvCell} from './csv-cell.mjs';

export const JOURNAL = 'oneDevice:continuity:v1';
export const BASELINE = 'oneDevice:continuity-baseline:v1';
const choices = {join:'연결',hold:'보류'};
export function decode(raw) {
  if (!raw) return {};
  const records = JSON.parse(raw);
  if (!Array.isArray(records) || records.length>1000) throw Error('invalid records');
  const saved = {};
  for (const x of records) {
    if (!x || typeof x.key!=='string' || !/^[a-z0-9-]+-[a-f0-9]{12}$/.test(x.key) ||
        !/^[a-f0-9]{20}$/.test(x.stamp) || !Object.hasOwn(choices,x.choice) ||
        !Array.isArray(x.ids) || !x.ids.length || x.ids.some(id=>typeof id!=='string') ||
        ['licence','code','name','week'].some(k=>typeof x[k]!=='string') ||
        !/^\d{4}-\d{2}-\d{2}$/.test(x.week) || saved[x.key]) throw Error('invalid record');
    saved[x.key] = x;
  }
  return saved;
}

export function decision(item, saved, last) {
  const v=saved[item.key];
  return v && v.stamp===item.stamp && v.week===last && v.code===item.code &&
    v.licence===item.licence && JSON.stringify(v.ids)===JSON.stringify(item.ids) ? v.choice : '';
}

export function totals(panel, saved) {
  const counter = {join:0,hold:0,left:0};
  for (const item of panel.items) counter[decision(item,saved,panel.weeks.at(-1))||'left']++;
  return {...counter, count:panel.stable + counter.join};
}

export function changed(panel, saved) {
  const current = new Map(panel.items.map(x=>[x.key,x]));
  const reports=[];
  for (const old of Object.values(saved)) {
    const item = current.get(old.key);
    if (item && decision(item,saved,panel.weeks.at(-1))) continue;
    const seen = panel.watch[old.key];
    const label = item?'근거 변경 · 재검토':seen?.stable?'같은 ID로 4주 확인':seen?
      '4주 중 '+seen.weeks.length+'주 확인':'현재 표본 미확인';
    const extra = seen ? seen.ids.filter(x=>!old.ids.includes(x)).length : 0;
    reports.push({old,label,extra,recheck:!!item});
  }
  return reports;
}

export function csv(panel, saved, review, url) {
  const out=[['첫 주','마지막 주','허가번호','모델명','대표 등록명','구분','확인한 주','관찰된 ID','근거 주소','출처']];
  const items=new Map(panel.items.map(i=>[i.key,i]));
  const last=panel.weeks.at(-1);
  for (const [key, model] of Object.entries(panel.watch)) {
    const item=items.get(key);
    if (!model.stable && !item) continue;
    const choice = item ? decision(item,saved,last) : '';
    if ((model.stable || choice==='join') === review) continue;
    out.push([panel.weeks[0],last,model.licence,model.code,model.name,
      model.stable?'동일 ID 4주':choices[choice]||'미검토',model.weeks.join(' | '),
      model.ids.join(' | '),url(key,model,item),'출처: GenRank.com · 전체 질문·AI 합산'+(panel.versions?' · 측정 방법 '+panel.versions:'')]);
  }
  return out.length>1 ? '\uFEFF'+out.map(row=>row.map(csvCell).join(',')).join('\r\n')+'\r\n' : '';
}

export function baseline(panel,saved) {
  const week=panel.weeks.at(-1);
  const included=new Set(panel.items.filter(x=>decision(x,saved,week)==='join').map(x=>x.key));
  const rows=Object.entries(panel.watch).filter(([k,x])=>x.stable||included.has(k))
    .map(([key,{name,ids}])=>({key,name,ids}));
  return {week,rows};
}

export function compare(panel,base) {
  if (!base || !/^\d{4}-\d{2}-\d{2}$/.test(base.week) || !Array.isArray(base.rows) ||
      !base.rows.length || base.rows.length>1000) throw Error('invalid baseline');
  const keys=new Set(),changes=[];
  let present=0;
  for(const row of base.rows) {
    if (!row || !/^[a-z0-9-]+-[a-f0-9]{12}$/.test(row.key) || typeof row.name!=='string' ||
        keys.has(row.key) || !Array.isArray(row.ids) || !row.ids.length ||
        row.ids.some(i=>typeof i!=='string')) throw Error('invalid baseline row');
    keys.add(row.key);
    const now=panel.watch?.[row.key];
    if (!now?.weeks.includes(panel.weeks.at(-1))) {
      changes.push({name:row.name,reason:'마지막 주 표본 미확인',key:row.key});
      continue;
    }
    present++;
    const added=now.ids.filter(id=>!row.ids.includes(id));
    if (added.length || !now.stable) changes.push({name:row.name,key:row.key,
      reason:(added.length?'새 ID '+added.length+'개 · ':'')+(now.stable?'4주 유지':now.weeks.length===4?'연결 재검토':'4주 중 '+now.weeks.length+'주 확인')});
  }
  return {present,changes};
}
