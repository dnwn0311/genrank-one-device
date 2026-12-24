import {summarize} from './analysis.mjs';
import {sensitivity,checkText,versions} from './sensitivity.mjs';
import {grade, reviewedOn, savedReview} from './verification.mjs';

const decisions = new Map([['same', '동일 기기'], ['different', '다른 기기'], ['hold', '판정 보류']]);
const genrank = 'https://www.genrank.com/ko-kr/';
const official = new Set(['제조사·브랜드', '공식 설명서', '제조사 제출 문서', '공공기관']);

function monthDay(week) {
  return week.split('-').slice(1).map(Number).join('/');
}

// Compare adjacent weeks only when exactly the same model IDs answered both.
function weeklyContext(s, applied) {
  const weeks = [...s.byWeek].sort((a, b) => a.week.localeCompare(b.week));
  const panels = weeks.map(w => JSON.stringify(s.rows.filter(r => r.week === w.week).map(r => r.model).sort()));
  const lines = [];
  for (let i = 1; i < weeks.length; i++) {
    const a = weeks[i-1], b = weeks[i];
    if (!a.valid || !b.valid || a.valid !== b.valid || panels[i-1] !== panels[i]) continue;
    if (Date.parse(b.week) - Date.parse(a.week) !== 7 * 86400000) continue;
    if (a.base !== b.base && a.merged === b.merged && !s.total.duplicates) {
      lines.push(`${monthDay(a.week)}→${monthDay(b.week)} 주에 기준명은 ${a.base}→${b.base}건, ${applied ? '통합 후에는' : '합치면'} ${a.merged}→${b.merged}건입니다.`);
      const versionsCompared = versions({rows:s.rows.filter(r=>r.week===a.week||r.week===b.week)});
      if(versionsCompared.length>1)lines.push('두 주의 측정 방법이 달라 총건수만 비교하세요.');
      break;
    }
  }
  if (weeks.some(w => !w.valid)) lines.push('유효 답변이 없는 주는 비교에서 제외했습니다.');
  else if (new Set(panels).size > 1) lines.push('일부 주는 응답한 AI 구성이 다릅니다.');
  return lines.join(' ');
}

/** Pure interpretation for the current question, name selection and panel. */
export function finding(s, decision, holdDemo = false) {
  const t = s.total;
  if (!t.valid) return {title:'유효한 답변이 없습니다', detail:'측정 주나 AI 서비스 범위를 바꿔 보세요.'};
  const n = Object.keys(t.counts).length;
  if (n < 2) return {title:'기준명만 집계했습니다', detail:`유효 답변 ${t.valid}건 중 ${t.base}건입니다. 비교할 등록명을 더 선택하세요.`};
  const applied = decision === 'same';
  const kept = decision === 'hold' || decision === 'different';
  const group = n === 2 ? '두 이름' : n === 3 ? '세 이름' : `${n}개 이름`;
  const threshold = t.base * 2 <= t.valid && t.merged * 2 > t.valid;
  const caveat = holdDemo ? '렌즈의 교정 유형이 확인되지 않았습니다.' : '';
  const fraction = `${t.base}/${t.valid}건`;
  const hypothetical = `${t.merged}/${t.valid}건`;
  if (kept) {
    return {
      title: decision === 'hold' ? '판정을 보류해 기준값을 유지했습니다' : '다른 기기로 판단해 따로 집계했습니다',
      detail: `기준명은 ${fraction}입니다. ${hypothetical}은 통합 가정치입니다. ${caveat}`.trim(),
    };
  }
  if (holdDemo && !applied) {
    return {title:'세부 모델 확인 전에는 보류를 권합니다',
      detail:`${caveat} 합치면 ${hypothetical}, 보류하면 기준명의 ${fraction}을 유지합니다.`};
  }
  let title;
  if (threshold) title = applied ? '통합 후 언급 비율이 절반을 넘었습니다' : `${group}을 합치면 과반이 됩니다`;
  else if (t.duplicates) title = applied ? '같은 답변은 한 번만 셌습니다' : '같은 답변은 한 번만 셉니다';
  else if (t.extra) title = applied ? `통합 후 ${t.extra}건이 늘었습니다` : `${group}을 합치면 ${t.extra}건이 늘어납니다`;
  else title = applied ? '통합 후에도 건수가 같습니다' : '합쳐도 건수는 같습니다';
  const parts = [`기준명 ${fraction} → ${applied ? '통합 후' : '통합 가정'} ${hypothetical}.`];
  if (t.duplicates) parts.push(`이름별 합계 ${t.merged+t.duplicates}건에서 중복 ${t.duplicates}건을 ${applied ? '뺐습니다' : '뺍니다'}.`);
  parts.push(caveat, weeklyContext(s, applied));
  return {title, detail:parts.filter(Boolean).join(' ')};
}

// Only links already supplied by this app or by the matching, dated verification record.
function productLink(url, item) {
  const links = [
    'https://www.handok.co.kr/product/detail?idx=244',
    genrank + 'e/' + encodeURIComponent(item.entities[0].slug),
    'https://hubdic.co.kr/product/' + encodeURIComponent('비접촉-적외선-체온계-hfs-1000') + '/27',
    'https://www.myalcon.com/kr/contact-lenses/monthly/total30/',
  ];
  return links.includes(url) ? url : '';
}

function plain(value) {
  return String(value ?? '').replace(/\s+/g, ' ').replace(/(?:https?:\/\/|www\.)\S+/gi, '').trim();
}

export function reportText(r, {name, productUrl, holdDemo = false} = {}) {
  const s = summarize(r.data, r.weeks, r.ids, r.common);
  const t = s.total;
  const check = savedReview(r.data, r.match ?? r);
  const names = new Map(r.data.entities.map(e => [e.id, plain(e.name)]));
  const selected = [...new Set(r.ids)].map(id => `${names.get(id)}(${t.counts[id]}건)`);
  const final = r.decision === 'same' ? t.merged : t.base;
  const weeks = s.byWeek.map(w => w.week).sort().join(', ');
  const lines = [
    `${plain(name) || names.get(r.ids[0])} · ${decisions.get(r.decision) ?? '미판정'}`,
    `질문 「${plain(r.data.question)}」`,
    `측정 주 시작일 ${weeks} · ${r.common ? '선택한 모든 주에 응답한 AI만' : '전체 AI'} · 유효 답변 ${t.valid}건`,
    `등록명(첫 항목이 기준) · ${selected.join(' / ')}`,
  ];
  if (t.valid) {
    const share = final * 2 > t.valid ? '과반' : final * 2 === t.valid ? '정확히 절반' : '절반 미만';
    lines.push(`판정 전 ${t.base}/${t.valid}건 → 판정 후 ${final}/${t.valid}건 · ${share}`,
      `${r.decision === 'same' ? '통합 결과' : '통합 가정'} · 이름별 합계 ${t.merged+t.duplicates}건 − 중복 ${t.duplicates}건 = 답변 ${t.merged}건`);
    const context = weeklyContext(s, r.decision === 'same');
    if (context) lines.push(context);
    const v = versions(s).map(plain);
    if (v.length > 1) lines.push('측정 방법 버전 '+v.join(' → ')+'. 주별 차이의 원인은 단정할 수 없습니다.');
    if (s.byWeek.length>1 || s.rows.length>1) lines.push(checkText(sensitivity(s,r.decision)).split('\n').map(plain).join('\n'));
  } else lines.push('유효한 답변이 없어 비율을 계산하지 않았습니다.');
  if (holdDemo && !check) lines.push('두 등록명만으로는 렌즈의 교정 유형을 확인할 수 없습니다.');
  lines.push('같은 질문에 대한 AI별 주간 답변을 한 번씩 셌습니다. 기기 성능이나 판매량은 알 수 없습니다.',
    `출처: GenRank.com · ${genrank}q/${encodeURIComponent(r.data.slug)}`);
  const link = productLink(productUrl, r.data);
  if (link) lines.push(`${link.startsWith(genrank) ? '기준 등록명' : '제품 자료'} · ${link}`);
  if (check) {
    lines.push(`자료 검토(${reviewedOn}) · ${grade[check.status]} · ${check.caution}`);
    for (const source of check.sources) {
      if (official.has(source.type) && source.url.startsWith('https://') && source.url !== link)
        lines.push(`${source.title} · ${source.url}`);
    }
  }
  return lines.join('\n');
}
