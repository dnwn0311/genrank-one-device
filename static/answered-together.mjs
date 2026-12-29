// Compare the two resolved product names, never their shared licence or the raw shopping titles.
const day = iso => {
  const [year, month, date] = iso.split('-');
  return `${year}년 ${Number(month)}월 ${Number(date)}일`;
};

export function together({verdict, sides}, data) {
  const empty = message => ({message, questions: []});
  if (verdict === 'unknown' || sides.some(s => !s.slug || !s.plate))
    return empty('두 제품명을 모두 확인해야 AI가 한 답변에 함께 언급했는지 알 수 있습니다.');
  if (sides[0].slug === sides[1].slug && sides[0].plate === sides[1].plate)
    return empty('두 입력이 한 제품명에 해당해 AI 답변에서도 이름 하나로 셉니다.');
  if (!data?.weeks.length || !data.questions.some(q => q.total))
    return empty('아직 대조할 GenRank.com 답변을 받지 못했습니다.');

  const ids = sides.map(s => data.products.findIndex(([slug, name]) => s.slug === slug && s.plate === name));
  const {weeks} = data;
  const period = weeks.length === 1 ? `${day(weeks[0])} 주` : `${day(weeks[0])} 주부터 ${day(weeks.at(-1))} 주까지`;
  if (ids.includes(-1))
    return empty(`${period} 확인한 GenRank.com 답변에 두 이름을 대조할 자료가 부족합니다.`);

  const questions = [];
  for (const {slug, text, samples, total} of data.questions) {
    const matches = samples.filter(row => ids.every(id => row.ids.includes(id)));
    if (!matches.length) continue;
    const rows = [...weeks].reverse().map(week => ({
      week, models: matches.filter(row => row.week === week).map(row => row.ai),
    })).filter(row => row.models.length);
    questions.push({slug, text, total, hits: matches.length, rows});
  }
  if (!questions.length)
    return empty(`${period} 확인한 GenRank.com 답변에서 두 이름이 함께 나온 기록을 찾지 못했습니다.`);
  questions.sort((a, b) => b.rows[0].week.localeCompare(a.rows[0].week) || b.hits - a.hits);
  const count = questions.reduce((n, q) => n + q.hits, 0);
  return {message: `두 이름이 함께 나온 AI 답변 ${count}건`, period, questions};
}

export function weekLine({week, models}) {
  return `${day(week)} 주 · ${models.join(', ')}`;
}
