import {PAIR,revisit} from './scope-data.mjs';
import {csvCell} from './csv-cell.mjs';

export const WATCH='oneDevice:pairs:v2';

function entry(item) {
  const {key,week,code,slug,ai}=item??{};
  if (![key,week,code,slug,ai].every(s=>typeof s==='string' && s.trim() && s.length<200 && !/[\u0000-\u001f]/.test(s))
    || !/^[a-z0-9-]+-[0-9a-f]{12}$/.test(key) || !/^[a-z0-9-]+$/.test(slug)
    || !/^\d{4}-\d{2}-\d{2}$/.test(week) || !Number.isFinite(Date.parse(week))
    || new Date(week).toISOString().slice(0,10)!==week) throw Error('invalid watch');
  return {key,week,code,slug,ai};
}

function checked(list) {
  if (!Array.isArray(list) || list.length>1000) throw Error('invalid watch list');
  const clean=Array.from(list,entry);
  if (new Set(clean.map(w=>w.key)).size!==clean.length) throw Error('duplicate watch');
  return clean;
}

// Read v1 without writing anything until the user changes the list. An
// intentionally empty v2 list must never bring back an old selection.
export function loadList(storage=localStorage) {
  const raw=storage.getItem(WATCH);
  if (raw!==null) return checked(JSON.parse(raw));
  const legacy=storage.getItem(PAIR);
  return legacy===null?[]:checked([JSON.parse(legacy)]);
}

export function saveList(list,storage=localStorage) {
  const clean=checked(list);
  storage.setItem(WATCH,JSON.stringify(clean));
  storage.removeItem(PAIR);
  return clean;
}

export function combine(list,rows) {
  if (!Array.isArray(rows)) throw Error('invalid watch rows');
  const merged=new Map(checked(list).map(w=>[w.key,w]));
  for (const row of rows) {
    const w=entry(row);
    if (!merged.has(w.key)) merged.set(w.key,w);
  }
  return checked([...merged.values()]);
}

const WEEK=7*24*60*60*1000;
const emptyPair=(panel,w)=>panel.empty?.some(([s,a])=>s===w.slug && a===w.ai);

export function dueWeek(w) {
  const start=Date.parse(w.week);
  if (!Number.isFinite(start) || new Date(start).toISOString().slice(0,10)!==w.week) throw Error('invalid week');
  return new Date(start+WEEK).toISOString().slice(0,10);
}

export function compareList(panel,list) {
  const last=Date.parse(panel.weeks.at(-1));
  return checked(list).map(w=>{
    const elapsed=last-Date.parse(w.week);
    // This is a prospective one-week check. A later week is not a substitute.
    if (elapsed>WEEK) return {...w,state:'unavailable',reason:'skipped'};
    if (elapsed>0 && elapsed<WEEK) return {...w,state:'waiting'};
    // No usable answer for this pair. A hit elsewhere does not resolve it.
    if (elapsed===WEEK && emptyPair(panel,w)) return {...w,state:'unavailable',reason:'empty'};
    if (elapsed===WEEK && panel.unlinked?.some(([s,a])=>s===w.slug&&a===w.ai))
      return {...w,state:'unavailable',reason:'unlinked'};
    return {...w,...revisit(panel,w)};
  });
}

export function watchSummary(panel,list) {
  const counts={same:0,changed:0,waiting:0,unavailable:0};
  for (const {state} of compareList(panel,list)) {
    if (state==='other' || state==='missing') counts.changed++;
    else if (state==='older') counts.unavailable++;
    else counts[state]++;
  }
  return counts;
}

const labels={
  waiting:'다음 측정 대기', older:'기준 주보다 이전 자료', unavailable:'질문 또는 AI 미수집',
  same:'같은 질문·AI에서 확인', other:'다른 답변에서만 확인', missing:'연결된 표본에서 미확인',
  empty:'빈 답변으로 비교 불가', unlinked:'등록명 연결 0개로 비교 불가', skipped:'최신 자료가 추적 시작 7일 뒤를 지나 비교 불가'
};

// These two observations describe the latest panel independently of the
// prospective outcome. Never use a different question or AI as a fallback.
function fixedEvidence(pool,w,url) {
  const hit=pool?.[w.key]?.find(([s,a])=>s===w.slug && a===w.ai);
  return [hit?.[2],hit?.[3]?url(hit[3]):''];
}

export function watchCSV(panel,compared,url) {
  if (!compared.length) return '';
  const out=[['모델명','모델 구분 키','추적 시작 주','고정 질문','고정 AI','고정 AI 식별자','최신 자료 주','최신 측정 방법',
    '비교 결과','관찰 질문','관찰 AI','관찰 AI 식별자','순위','측정 근거','고정 질문 출처: GenRank.com','관찰 질문 출처: GenRank.com',
    '전주 고정 질문·AI 순위','전주 고정 질문·AI 근거 URL','이번 주 고정 질문·AI 순위','이번 주 고정 질문·AI 근거 URL','다음 판정 대상 주']];
  const title=(map,id)=>map && Object.hasOwn(map,id)?map[id]:id;
  const source=slug=>'https://www.genrank.com/ko-kr/q/'+encodeURIComponent(slug);
  const method=panel.versions?.split(' → ').at(-1)||'미확인';
  const previous=panel.weeks.length<2 || Date.parse(panel.weeks.at(-1))-Date.parse(panel.weeks.at(-2))===WEEK
    ?panel.previous:null;
  for (const w of compared) {
    const [slug,ai,rank,trace]=w.row||[];
    out.push([w.code,w.key,w.week,title(panel.questions,w.slug),title(panel.ai,w.ai),w.ai,panel.weeks.at(-1),method,
      labels[w.reason??w.state],title(panel.questions,slug),title(panel.ai,ai),ai,rank,
      trace?url(trace):'',source(w.slug),slug?source(slug):'',
      ...fixedEvidence(previous,w,url),...fixedEvidence(emptyPair(panel,w)?null:panel.recent,w,url),dueWeek(w)]);
  }
  return '\uFEFF'+out.map(row=>row.map(csvCell).join(',')).join('\r\n')+'\r\n';
}
