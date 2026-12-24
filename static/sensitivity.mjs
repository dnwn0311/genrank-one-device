import {modelName} from './analysis.mjs';

// Descriptive leave-one-group-out checks, using the exact rows of the current analysis.
// Fixing the cohort matters: dropping a week must not silently admit new AI services.
const checks = {
  majority: {label:'언급률이 과반인가요?', pass:(n,d)=>n*2>d},
  extra: {label:'통합하면 답변이 추가되나요?', pass:n=>n>0},
  overlap: {label:'중복된 답변이 있나요?', pass:n=>n>0},
  presence: {label:'언급이 한 건이라도 있나요?', pass:n=>n>0},
};
const shortDate = w=>w.split('-').slice(1).map(Number).join('/');
export function sensitivity(s, decision, preference) {
  const useBase = decision==='hold' || decision==='different' || Object.keys(s.total.counts).length===1;
  const basis = useBase ? '기준 ID' : decision==='same' ? '통합 후' : '통합 가정';
  const choices = useBase ? ['presence','majority'] : ['majority','extra','overlap','presence'];
  const n = useBase ? s.total.base : s.total.merged;
  const defaultCheck = n*2>s.total.valid ? 'majority' :
    !useBase && s.total.duplicates ? 'overlap' : !useBase && s.total.extra ? 'extra' : 'presence';
  const kind=choices.includes(preference) ? preference : defaultCheck;
  const {label,pass}=checks[kind];
  function score(rows) {
    const count=rows.filter(r=>kind==='extra' ? r.merged&&!r.base :
      kind==='overlap' ? r.duplicates>0 : useBase ? r.base : r.merged).length;
    return {count,valid:rows.length,yes:rows.length ? pass(count,rows.length) : null};
  }
  const full=score(s.rows);
  const split=key=>[...new Set(s.rows.map(r=>r[key]))].sort().map(id=>{
    const result=score(s.rows.filter(r=>r[key]!==id));
    return {id,name:key==='week'?shortDate(id)+' 주':modelName(id),...result,
      flipped:result.yes!==null && result.yes!==full.yes};
  });
  const week=split('week'), model=split('model');
  const example=[...week,...model].find(r=>r.flipped);
  const reason = !full.valid ? '유효한 답변이 없습니다.' : !example ?
    ([...week,...model].some(r=>r.valid)?'비교 가능한 범위에서 결론이 같습니다.':'비교하려면 다른 주나 AI가 필요합니다.') :
    example.name+' 제외 시 '+example.count+'/'+example.valid+'건'+
    (kind==='majority' ? (example.yes?'으로 과반입니다.':example.count*2===example.valid?'으로 정확히 절반입니다.':'으로 절반 미만입니다.') :
      (example.yes?'입니다.':'으로 한 건도 남지 않습니다.'));
  return {basis,kind,label,week,model,full,example,reason,
    choices:choices.map(id=>({id,label:checks[id].label}))};
}

export function checkText(check) {
  const {basis,label,week,model,full}=check;
  if(!full.valid)return '';
  function line(rows, group){
    const comparable=rows.filter(r=>r.yes!==null);
    if(!comparable.length)return group+' 제외 비교 불가';
    const flips=comparable.filter(r=>r.flipped);
    return group+' 하나씩 제외 · '+(flips.length?
      '결론 변경 '+flips.map(r=>r.name+' 제외 시 '+r.count+'/'+r.valid+'건').join(', '):
      comparable.length+'가지 모두 같은 결론');
  }
  return ['결론 점검 · '+basis+' · '+label+' '+(full.yes?'예':'아니요')+' ('+full.count+'/'+full.valid+'건)',
    line(week,'측정 주'),line(model,'AI 서비스'),
    '선택한 답변에서 한 번에 한 그룹만 뺐습니다. 표본 구성에 따른 차이만 보여 줍니다.'].join('\n');
}

export function versions(s) {
  return [...new Set(s.rows.map(row=>row.version).filter(Boolean))];
}
