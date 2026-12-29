import {paired, pairedText} from './paired.mjs';

// A watch belongs to one immutable decision. Neither the decision nor its snapshot is overwritten.
export const prefix='oneDevice:weekly:v1:';
const days=w=>new Date(w+'T00:00:00Z');
const validWeek=w=>typeof w==='string'&&/^\d{4}-\d{2}-\d{2}$/.test(w)&&Number.isFinite(+days(w))&&days(w).toISOString().slice(0,10)===w;
const weeksOf=item=>[...new Set(item.responses.map(r=>r.week).filter(validWeek))].sort();
export const short=w=>w.slice(5).replace('-','.');
export const updated=(a,b)=>+days(b)-days(a)===604800000;
export const labels={same:'동일 기기',different:'다른 기기',hold:'판정 보류'};
export const questions={stable:'언급한 AI가 같았나요?',growth:'언급한 AI가 늘었나요?',alias:'같은 AI에서 연결된 ID가 바뀌었나요?'};

export function compareWeeks(item,weeks,ids,decision,from,to){
  const options=[...new Set(weeks)].filter(w=>validWeek(w)&&weeksOf(item).includes(w)).sort();
  if(options.length<2)throw Error('비교할 측정 주를 두 개 이상 선택하세요.');
  const run=(a,b)=>paired(item,a,b,ids,decision);
  if(from&&to){
    if(!options.includes(from)||!options.includes(to)||from>=to)throw Error('앞선 주와 그보다 늦은 주를 선택하세요.');
    return run(from,to);
  }
  // The example is selected from the data, never from a preset device or calendar date.
  const pairs=options.slice(1).map((w,i)=>run(options[i],w));
  return pairs.slice().reverse().find(p=>p.comparable&&p.common.before.count===p.common.after.count&&p.counts.gained)
    ?? pairs.slice().reverse().find(p=>p.comparable&&p.counts.switched)
    ?? pairs.slice().reverse().find(p=>p.comparable) ?? pairs.at(-1);
}

export function findingFor(p,kind){
  if(!p.comparable)return {answer:'비교 불가',line:'두 주에 모두 응답한 AI가 없습니다. 다른 주를 선택하세요.'};
  const {gained,lost,switched}=p.counts, a=p.common.before.count,b=p.common.after.count;
  if(kind==='growth')return {answer:b>a?'예':'아니요',line:a===b?'언급한 AI는 두 주 모두 '+a+'곳입니다.':'언급한 AI가 '+a+'곳에서 '+b+'곳으로 '+(b>a?(b-a)+'곳 늘었습니다.':(a-b)+'곳 줄었습니다.')};
  if(kind==='alias'){
    if(p.decision!=='same'||p.ids.length<2)return {answer:'해당 없음',line:'두 이름 이상을 같은 기기로 묶을 때만 ID 전환을 셉니다.'};
    if(!switched&&!p.counts.kept)return {answer:'비교 불가',line:'두 주 모두 언급한 AI가 없어 연결 ID를 대조할 수 없습니다.'};
    return {answer:switched?'예':'아니요',line:switched?'두 주 모두 언급한 AI 중 '+switched+'곳에서 연결된 ID가 달라졌습니다.':'두 주 모두 언급한 AI에서 ID 전환을 찾지 못했습니다.'};
  }
  if(!a&&!b)return {answer:'언급 없음',line:'공통 AI 중 두 주 모두 이 기기를 언급한 곳이 없습니다.'};
  return {answer:gained||lost?'아니요':'예',line:gained||lost?
    (a===b?'두 주 모두 '+a+'곳이 언급했지만, 구성은 달랐습니다.':'언급한 AI가 '+a+'곳에서 '+b+'곳으로 바뀌었습니다.'):
    '두 주 모두 같은 AI '+a+'곳이 언급했습니다.'};
}

// Keep the same denominator for both the single-ID and the grouped comparison.
export function sentence(p,preview=false){
  if(!p.comparable)return '공통으로 응답한 AI가 없어 같은 AI끼리의 변화는 판단할 수 없다.';
  const a=p.common.before,b=p.common.after;
  const base='「'+p.entities[0].name.replace(/\s+/g,' ').replace(/(?:https?:\/\/|www\.)\S+/gi,'').trim()+'」';
  const merge=p.decision==='same'&&p.ids.length>1;
  const intro=p.from+' 주와 '+p.to+' 주에 공통으로 응답한 AI '+a.valid+'곳에서 ';
  const counts=merge?base+' ID만 세면 '+a.base+'→'+b.base+'건, 선택한 '+p.ids.length+'개 ID를 한 기기로 '+(preview?'가정하면 ':'묶으면 ')+a.count+'→'+b.count+'건이다.':
    base+' ID가 연결된 답변은 '+a.count+'→'+b.count+'건이다.';
  const {gained,lost}=p.counts;
  const makeup=a.count===b.count&&gained?' 총건수는 같지만 '+gained+'곳에서 언급이 새로 나타나고 '+lost+'곳에서 사라졌다.':'';
  const caution=p.versionMissing?' 측정 버전이 누락돼 변화의 원인은 판단할 수 없다.':p.versionChanged?' 측정 방법이 달라 변화의 원인은 판단할 수 없다.':'';
  return intro+counts+makeup+caution;
}

// Only compare the answer to the same question, for adjacent, non-overlapping transitions.
export function previousAnswer(entries,p,kind){
  const e=entries.find(e=>e.kind===kind&&e.to===p.from&&typeof e.answer==='string');
  if(!e||!p.comparable||!updated(e.from,e.to)||!updated(p.from,p.to))return '';
  const current=findingFor(p,kind).answer;
  if(!['예','아니요'].includes(e.answer)||!['예','아니요'].includes(current))return '';
  return '지난 비교('+short(e.from)+' → '+short(e.to)+')에서 ‘'+e.answer+'’'+
         (current===e.answer?'였고, 이번에도 같습니다.':'였던 답이 이번에는 ‘'+current+'’로 바뀌었습니다.');
}

// Both weeks lose the same model. The raw cohort and the decision stay fixed.
export function omitOne(p){
  const a=p.common.before,b=p.common.after;
  const direction=(x,y)=>x===y?'유지':y>x?'증가':'감소';
  const result={direction:p.comparable?direction(a.count,b.count):null,n:a.valid-1,changes:[]};
  if(a.valid<2)return {...result,n:0};
  for(const {name,model,before,after} of p.rows){
    if(before.hit===null||after.hit===null)continue;
    const x=a.count-Number(before.hit),y=b.count-Number(after.hit);
    const d=direction(x,y);
    if(d!==result.direction)result.changes.push({model,name,x,y,d});
  }
  return result;
}

export function stressText(p){
  const {direction,n,changes}=omitOne(p);
  if(!n)return '공통 AI가 2곳 미만이라 한 곳씩 제외하는 점검은 생략했습니다.';
  if(!changes.length)return '공통 AI 중 어느 한 곳을 빼도 언급 건수의 방향('+direction+')은 같습니다.';
  return '공통 AI 한 곳씩 제외 · 원래 '+direction+' → '+
    changes.map(c=>c.name.replace(/\s+/g,' ').replace(/(?:https?:\/\/|www\.)\S+/gi,'').trim()+
      ' 제외 시 '+c.d+' ('+c.x+'/'+n+' → '+c.y+'/'+n+')').join(' · ');
}

export function textFor(p,kind,preview=false){
  const verdict=findingFor(p,kind);
  return [preview?'미저장 미리보기 · 판정 확정 전':'주간 추적 · '+labels[p.decision],
    questions[kind]+' '+verdict.answer+'. '+verdict.line,sentence(p,preview),stressText(p),
    preview?pairedText(p).replace(' · '+labels[p.decision]+' · ',' · '+(p.decision==='same'?'통합 가정':'기준명만 가정')+' · '):pairedText(p)].join('\n');
}

export function checkSnapshot(r,item){
  if(item?.slug!==r.data.slug||item.question!==r.data.question)throw Error('질문이 변경되었습니다. 원래 질문과 다시 대조해 주세요.');
  for(const id of r.ids){
    const original=r.data.entities.find(e=>e.id===id);
    const incoming=item.entities.find(e=>e.id===id);
    if(!original||!incoming||original.name!==incoming.name)throw Error('등록명 또는 ID가 달라졌습니다. 새 판정을 먼저 저장하세요.');
  }
  return weeksOf(item);
}
export function nextPeriod(ws,log){
  const dates=[...new Set(ws)].filter(validWeek).sort();
  if(dates.length<2)return null;
  const last=log?.entries?.[0];
  if(!last)return dates.slice(-2);
  const i=dates.indexOf(last.to);
  if(i>=0&&i<dates.length-1)return dates.slice(i,i+2);
  if(i>=0&&dates.includes(last.from))return [last.from,last.to];
  return dates.slice(-2);
}

export function readWatch(store,uid){
  const raw=store.getItem(prefix+uid);
  if(raw==null)return null;
  const watch=JSON.parse(raw);
  if(watch?.uid!==uid||!Array.isArray(watch.entries)||!watch.entries.length||!watch.entries.every(e=>
    validWeek(e?.from)&&validWeek(e.to)&&e.from<e.to&&Object.hasOwn(questions,e.kind)&&
    typeof e.text==='string'&&typeof e.stamp==='string'&&Number.isFinite(Date.parse(e.stamp))))
    throw Error('추적 기록을 읽을 수 없습니다. 기존 내용을 보호합니다.');
  return watch;
}
export function savedResult(entry,p,kind){
  return entry.kind===kind&&entry.from===p.from&&entry.to===p.to&&entry.text===textFor(p,kind)
    && JSON.stringify(entry.rows)===JSON.stringify(p.rows);
}

export function remember(store,r,p,kind){
  if(!p.comparable||!Object.hasOwn(questions,kind)||p.slug!==r.data.slug||p.question!==r.data.question||r.decision!==p.decision||
    (kind==='alias'&&(p.decision!=='same'||p.ids.length<2))||
    JSON.stringify(p.ids)!==JSON.stringify(r.ids))throw Error('저장한 판정과 이 비교의 기준이 일치하지 않습니다.');
  const previous=readWatch(store,r.uid);
  const text=textFor(p,kind);
  const entries=previous?.entries||[];
  if(entries.some(e=>savedResult(e,p,kind)))return false;
  const entry={from:p.from,to:p.to,kind,answer:findingFor(p,kind).answer,text,rows:p.rows,stamp:new Date().toISOString()};
  // Keep previous versions even if the measurement source is revised later.
  store.setItem(prefix+r.uid,JSON.stringify({uid:r.uid,entries:[entry,...entries].sort((a,b)=>b.to.localeCompare(a.to))}));
  return true;
}
