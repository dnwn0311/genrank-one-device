import {grade, reviewedOn, savedReview} from './verification.mjs';

// All counts refer to answers to one question. A model contributes at most once a week.
const modelNames = new Map([
  ['anthropic/claude-haiku-5.5', 'Claude'],
  ['google/gemini-3.5-flash-lite', 'Gemini'],
  ['openai/gpt-6-luna', 'ChatGPT'],
  ['serpapi/bing-copilot', 'Bing Copilot'],
  ['serpapi/google-ai-mode', '구글 AI 모드'],
  ['serpapi/google-ai-overview', '구글 AI 개요'],
  ['serpapi/naver-ai-mode', '네이버 AI탭'],
  ['serpapi/naver-ai-overview', '네이버 AI 브리핑'],
]);

export function modelName(model) {
  return modelNames.get(model) ?? model;
}

function newCounts(ids) {
  return {
    valid: 0, base: 0, merged: 0, extra: 0, duplicates: 0,
    counts: Object.fromEntries(ids.map(id => [id, 0])),
  };
}

function addAnswer(counts, row, matched) {
  counts.valid++;
  counts.base += Number(row.base);
  counts.merged += Number(row.merged);
  counts.extra += Number(row.merged && !row.base);
  counts.duplicates += row.duplicates;
  for (const id of matched) counts.counts[id]++;
}

function groupAnswers(item, weeks) {
  const groups = new Map(weeks.map(week => [week, new Map()]));
  for (const response of item.responses) {
    const models = groups.get(response.week);
    if (!models || response.status !== 'ok') continue;
    if (!response.model || !Array.isArray(response.ids)) {
      throw new Error('응답의 AI 서비스 또는 제품 ID 목록이 없습니다. 데이터를 다시 확인해 주세요.');
    }
    const previous = models.get(response.model);
    if (previous && previous.version !== response.version) {
      throw new Error('같은 주, 같은 AI 서비스의 측정 방법 버전이 다릅니다. 원본을 확인해 주세요.');
    }
    const ids = new Set([...(previous?.ids ?? []), ...response.ids]);
    models.set(response.model, { ...response, ids: [...ids] });
  }
  return groups;
}

/** The first selected entity is the baseline. All other selected IDs form a preview with it. */
export function summarize(item, weeks, ids, common = false) {
  if (!Array.isArray(weeks) || !weeks.length) throw new Error('측정 주를 선택해 주세요.');
  if (!Array.isArray(ids) || !ids.length) throw new Error('기준 제품을 선택해 주세요.');
  const selected = [...new Set(ids)];
  if (selected.some(id => !item.entities.some(entity => entity.id === id))) {
    throw new Error('이 질문에 없는 제품 ID입니다. 선택한 제품을 확인해 주세요.');
  }
  const groups = groupAnswers(item, weeks);
  const panels = [...groups.values()];
  const total = newCounts(selected);
  const rows = [];
  const byWeek = [];
  for (const [week, models] of groups) {
    const summary = { week, ...newCounts(selected) };
    byWeek.push(summary);
    for (const response of models.values()) {
      if (common && !panels.every(panel => panel.has(response.model))) continue;
      const matched = selected.filter(id => response.ids.includes(id));
      const row = {
        ...response,
        base: matched.includes(selected[0]),
        merged: matched.length > 0,
        duplicates: Math.max(0, matched.length - 1),
      };
      rows.push(row);
      addAnswer(total, row, matched);
      addAnswer(summary, row, matched);
    }
  }
  return { total, byWeek, rows };
}

export function csvCell(value) {
  let text = String(value ?? '').replace(/\r\n?|\n/g, '\r\n');
  // Quoting alone does not stop a spreadsheet from executing a pasted formula.
  if (/^[\s\u0000-\u001f]*[=+@\-＝＋－＠]|^[\t\r\n]/u.test(text)) text = "'" + text;
  return '"' + text.replaceAll('"', '""') + '"';
}

const decisions = new Map([
  ['same', '동일 기기'],
  ['different', '다른 기기'],
  ['hold', '판정 보류'],
]);

/** One record per valid answer. Report totals repeat on each row and are not summable. */
export function makeCSV(item, weeks, ids, common, decision, note, sourceUrl, decidedAt, match = null, demoReviewDate) {
  if (!decisions.has(decision)) throw new Error('동일 기기, 다른 기기, 판단 보류 중 하나를 선택해 주세요.');
  const { total, byWeek, rows } = summarize(item, weeks, ids, common);
  if (!rows.length) throw new Error('내보낼 유효 응답이 없습니다. 측정 주와 AI 서비스 범위를 확인해 주세요.');
  const selected = [...new Set(ids)];
  const names = new Map(item.entities.map(entity => [entity.id, entity.name]));
  const apply = decision === 'same';
  const questionUrl = 'https://www.genrank.com/ko-kr/q/' + encodeURIComponent(item.slug);
  const records = [[
    '판단 시각', '판단', '판단 코드', '메모', '제품 근거 URL', '출처', '질문 URL', '질문', '질문 식별자',
    '측정 범위', '선택한 주', '기준 제품명', '기준 ID', '선택한 이름', '선택한 ID',
    '측정 주', '방법론 버전', 'AI 서비스', '모델 ID', '응답 상태', '일치한 이름', '일치한 ID',
    '판단 전 포함', '통합 가정 시 포함', '통합 가정 시 중복 차감', '판단 후 포함',
    '전체 유효 응답 수', '전체 판단 전 건수', '전체 통합 가정 건수', '전체 통합 가정 추가 건수',
    '전체 통합 가정 중복 차감 건수', '전체 판단 후 건수',
  ]];
  const provenance = match ? [
    match.kind, {strong:'모델 코드 일치',review:'표기 유사',manual:'직접 선택'}[match.level],
    match.reason, 'https://www.genrank.com/ko-kr/e/' + encodeURIComponent(item.entities[1].slug),
  ] : [];
  if (match) {
    records[0][4] = '기준 등록명 URL';
    records[0].push('기기 분류', '후보 선정 방식', '후보 선정 근거', '비교 등록명 URL');
  }
  const check = savedReview(item, match ?? {reviewedOn:demoReviewDate});
  if (check) {
    records[0].push('자료 검토일', '검토 모델', '자료 대조 결과', '검토 근거', '판정 시 주의점',
      '등록명 확인 문맥(2026.11.29–12.20 시작 주)', '자료 구분과 제목', '근거 자료 URL');
    provenance.push(reviewedOn, check.model, grade[check.status], check.summary, check.caution,
      check.context, check.sources.map(s => s.type + ' · ' + s.title).join(' | '),
      check.sources.map(s => s.url).join(' | '));
  }
  const context = [
    decidedAt, decisions.get(decision), decision, note, sourceUrl, 'GenRank.com', questionUrl,
    item.question, item.slug, common ? '모든 선택 주에 응답한 서비스' : '모든 유효 응답',
    byWeek.map(row => row.week).join(' | '), names.get(ids[0]), ids[0],
    selected.map(id => names.get(id)).join(' | '), selected.join(' | '),
  ];
  for (const row of rows) {
    const matched = selected.filter(id => row.ids.includes(id));
    records.push([
      ...context, row.week, row.version, modelName(row.model), row.model, row.status,
      matched.map(id => names.get(id)).join(' | '), matched.join(' | '),
      Number(row.base), Number(row.merged), row.duplicates, Number(apply ? row.merged : row.base),
      total.valid, total.base, total.merged, total.extra, total.duplicates, apply ? total.merged : total.base,
      ...provenance,
    ]);
  }
  return '\uFEFF' + records.map(row => row.map(csvCell).join(',')).join('\r\n') + '\r\n';
}
