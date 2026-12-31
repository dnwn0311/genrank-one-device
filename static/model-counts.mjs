import { csvCell } from './csv-cell.mjs';

// One line per successful answer, including non-matches and single-model answers.
// Six binary columns recompute the two original, reduced and restored counts.
export function trialCSV(item, week, rows, products, restored, labels) {
  const lines = [['측정 주','방법 버전','질문','허가번호','AI','AI 모델 ID',
    '확인 순서와 등록명','제품 ID(같은 순서)','모델 코드(같은 순서)',
    ...['모델별','첫 모델만','현재 실험'].flatMap(rule => products.map(p => rule + ' · ' + p)),
    '질문 원문','출처']];
  for (const {ai, models} of rows) {
    const flags = group => [0,1].map(side => Number(group.some(m => m.side === side)));
    const current = models.filter((m,i) => i === 0 || restored.some(a => a.ai === ai && a.side === m.side));
    lines.push([week.week, week.version || '미확인', item.question, item.licence,
      Object.hasOwn(labels,ai) ? labels[ai] : ai, ai,
      models.map(m => (m.rank ?? '미확인') + ' · ' + m.spelling).join(' | '),
      models.map(m => m.id || '미확인').join(' | '), models.map(m => m.code).join(' | '),
      ...flags(models), ...flags(models.slice(0,1)), ...flags(current),
      'https://www.genrank.com/ko-kr/q/' + encodeURIComponent(item.slug),'출처: GenRank.com']);
  }
  return '\uFEFF' + lines.map(row => row.map(csvCell).join(',')).join('\r\n') + '\r\n';
}

// Each hit is one answer to the same question for the same licence.
// Models have already been de-duplicated in response order by model_audit.py.
export function summarize(week) {
  let models = 0, lost = 0;
  const counts = new Map();
  for (const hit of week.hits) {
    models += hit.models.length;
    for (const {code} of hit.models.slice(1)) {
      lost++;
      counts.set(code, (counts.get(code) ?? 0) + 1);
    }
  }
  const byCode = Array.from(counts, ([code, count]) => ({code, count}))
    .sort((a, b) => b.count - a.count);
  return {responses: week.ok.length, hits: week.hits.length, models, lost, byCode};
}

// Reordering only the omitted models leaves the simulated result unchanged.
function different(a, b) {
  if (a.models[0].code !== b.models[0].code || a.models.length !== b.models.length) return true;
  const omitted = new Set(a.models.slice(1).map(m => m.code));
  return b.models.slice(1).some(m => !omitted.has(m.code));
}

export function compareWeeks(before, after) {
  const first = new Set(before.ok), last = new Set(after.ok);
  const hits = week => new Map(week.hits.map(hit => [hit.ai, hit]));
  const prior = hits(before), next = hits(after);
  const common = [], excluded = [], entered = [], left = [], changed = [];
  let beforeCount = 0, afterCount = 0;
  for (const ai of [...new Set([...first, ...last])].sort()) {
    if (!first.has(ai) || !last.has(ai)) {
      excluded.push(ai);
      continue;
    }
    common.push(ai);
    const a = prior.get(ai), b = next.get(ai);
    if (a) beforeCount++;
    if (b) afterCount++;
    if (!a && b) entered.push(ai);
    else if (a && !b) left.push(ai);
    else if (a && b && different(a, b)) changed.push(ai);
  }
  return {common, before: beforeCount, after: afterCount, entered, left, changed, excluded};
}

// Include every valid response so the monthly denominator can be reproduced.
// No hit means no *confirmed* overlap; it does not establish absence of a model.
export function auditCSV(item, aiLabels = {}) {
  const rows = [[
    '측정 주 시작일', 'AI 서비스', 'AI 모델 ID', '질문', '기기 분류', '허가번호',
    '한 답변에 같은 허가의 서로 다른 모델 2개 이상 확인',
    '첫 모델만 남길 경우 유지할 모델', '유지할 모델의 대표 제품명',
    '첫 모델만 남길 경우 제외할 모델', '제외할 모델의 대표 제품명', '가정상 제외 모델 수',
    '모델명 확인 부족 제품명(겹친 답변 내)', '유지할 모델의 답변 표기', '제외할 모델의 답변 표기',
    '측정 방법 버전', '질문 원문 URL', '출처',
  ]];
  const url = 'https://www.genrank.com/ko-kr/q/' + encodeURIComponent(item.slug);
  for (const week of item.weeks) {
    const byAI = new Map(week.hits.map(hit => [hit.ai, hit]));
    for (const id of week.ok) {
      const hit = byAI.get(id);
      const [kept, ...omitted] = hit?.models ?? [];
      rows.push([
        week.week, Object.hasOwn(aiLabels, id) ? aiLabels[id] : id, id,
        item.question, item.kind, item.licence, hit ? '예' : '미확인',
        kept?.code, kept?.names.join(' / '),
        omitted.map(m => m.code).join(' | '), omitted.map(m => m.names.join(' / ')).join(' | '),
        omitted.length, hit?.unknown.join(' | '), kept?.spellings?.join(' / '),
        omitted.map(m => m.spellings?.join(' / ')).join(' | '), week.version || '미확인',
        url, '출처: GenRank.com',
      ]);
    }
  }
  return '\uFEFF' + rows.map(row => row.map(csvCell).join(',')).join('\r\n') + '\r\n';
}
