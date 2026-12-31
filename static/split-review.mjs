// A run identifies the displayed evidence, not the reviewer. Reviews contain no
// automatic decisions, notes or identity claims. Only local data enters the CSV.
import { csvCell } from './csv-cell.mjs';

const FORMAT = 'one-device-review/v1';

export function replayCSV(entry, names) {
  const fields = ['시작 주','등록명','제품 ID','허가번호','모델명','AI','AI ID','순위','질문','GenRank.com 질문 URL'];
  const record = r => r ? [r.week,r.name,r.id,r.licence,r.code,names[r.model] || r.model,r.model,
    r.rank,r.question,'https://www.genrank.com/ko-kr/q/' + encodeURIComponent(r.slug)] : fields.map(() => '');
  const reasons = {id:'같은 ID',model:'다른 ID · 같은 모델',other:'판정 보류'};
  const rows = [['평가 주','기준 주','추가 확인한 주','추가 전 후보','추가 후 후보','제외 이유',
    ...fields.map(k => '평가 ' + k), ...fields.map(k => '이전 ' + k), '비교 기준', '출처']];
  for (const x of entry.removed) rows.push([entry.target,entry.baseline,entry.restored.join(' | '),
    entry.before,entry.after,reasons[x.reason],...record(x.now),...record(x.past),
    '현재 허가 자료로 재계산 · 평가 주 이후 답변 제외','출처: GenRank.com']);
  return '\uFEFF' + rows.map(r=>r.map(csvCell).join(',')).join('\r\n') + '\r\n';
}
const choices = new Set(['moved', 'seen', 'hold', 'candidate']);
const decisions = new Map([
  ['moved', '다른 질문에 이미 등장'], ['seen', '기존 모델 연결'],
  ['hold', '판정 보류'], ['candidate', '표본 내 첫 모델 후보'],
  ['duplicate', '대상 주 중복 ID 보류'],
]);
const comparisons = new Map([
  ['candidate', '양쪽 모두 후보'], ['agreed', '일치'],
  ['disagree', '불일치'], ['unreviewed', '미검토'],
]);

// Tuples avoid silent last-key-wins behaviour for duplicate JSON object keys.
function checked(run, items, entries) {
  if (typeof run !== 'string' || !run.trim() || !items.length)
    throw new Error('검토할 자료가 없습니다. 측정 주와 등록 ID를 확인하세요.');
  const expected = new Set(items.map(item => item.id));
  if (expected.size !== items.length || items.some(({id}) => typeof id !== 'string' || !id.trim()))
    throw new Error('현재 자료에서 등록 ID가 중복되거나 비어 있습니다.');
  if (!Array.isArray(entries)) throw new Error('검토 목록의 형식을 확인하세요.');
  const votes = new Map();
  for (const entry of entries) {
    if (!Array.isArray(entry) || entry.length !== 2)
      throw new Error('각 등록 ID에는 판정 하나만 있어야 합니다.');
    const [id, vote] = entry;
    if (!expected.has(id)) throw new Error('현재 자료와 다른 등록 ID가 있습니다.');
    if (votes.has(id)) throw new Error('같은 등록 ID를 두 번 검토한 파일입니다.');
    if (!choices.has(vote)) throw new Error('허용되지 않은 판정입니다. 네 가지 판정 중 하나를 고르세요.');
    votes.set(id, vote);
  }
  if (votes.size !== items.length) throw new Error('모든 등록 ID의 판정을 마쳐야 합니다.');
  return votes;
}

export function makeReview(run, items, votes) {
  if (!votes || typeof votes !== 'object' || Array.isArray(votes))
    throw new Error('검토 결과를 확인하세요.');
  const entries = checked(run, items, Object.entries(votes));
  // Stable order independent of the order in which the reviewer worked.
  return JSON.stringify([FORMAT, run, items.map(({id}) => [id, entries.get(id)])]);
}

export function parseReview(raw, run, items) {
  if (typeof raw !== 'string' || raw.length > 1024 * 1024)
    throw new Error('1MB 이내의 검토 JSON 파일을 선택하세요.');
  let doc;
  try { doc = JSON.parse(raw.replace(/^\uFEFF/, '')); }
  catch { throw new Error('검토 JSON 파일을 읽을 수 없습니다. 파일 내용을 확인하세요.'); }
  if (!Array.isArray(doc) || doc.length !== 3 || doc[0] !== FORMAT)
    throw new Error('이 화면에서 내보낸 검토 파일을 선택하세요.');
  if (doc[1] !== run) throw new Error('측정 주 또는 근거 자료가 다른 검토 파일입니다.');
  return Object.fromEntries(checked(run, items, doc[2]));
}

export function reconcile(items, votes) {
  return items.map(item => {
    const vote = votes && Object.hasOwn(votes, item.id) ? votes[item.id] : null;
    const auto = item.status === 'duplicate' ? 'hold' : item.status;
    const status = !choices.has(vote) || !choices.has(auto) ? 'unreviewed'
      : vote !== auto ? 'disagree' : vote === 'candidate' ? 'candidate' : 'agreed';
    return {item, vote, status};
  });
}

const questionURL = row => 'https://www.genrank.com/ko-kr/q/' + encodeURIComponent(row.slug);
const questionURLs = rows => Array.from(new Set(rows.filter(r => r.slug).map(questionURL))).join(' | ');
const evidence = rows => rows.map(r => [
  r.week, r.question, r.ai, r.rank == null ? '순위 미확인' : r.rank + '위',
  r.name, r.id, r.licence || '허가 미확인', r.code || '모델 미확인',
].join(' · ')).join(' | ');

// One row per ID, even when multiple AI answers mentioned it. A partial
// comparison is never treated as permission to include unreviewed candidates.
export function splitCSV(bundle, review = null, candidatesOnly = false) {
  const records = [[
    '기준 측정 주', '대상 주', '등록 ID', '등록명', '대표명', '기기 분류', '허가번호', '모델명',
    '자동 판정', '자동 판정 이유', '검토자 판정', '대조 결과',
    '대상 주 근거', '대상 질문 URL', '이전 주 근거', '이전 질문 URL',
    '대상 주의 다른 ID 근거', '다른 ID 질문 URL', '비교 제한', '주별 측정 방식과 연결 범위', 'AI 한 곳씩 제외해도 모두 남음', '출처',
  ]];
  const items = [...(bundle.moved ?? []), ...bundle.items];
  for (const {item, vote, status} of reconcile(items, review)) {
    if (candidatesOnly && (bundle.complete === false ||
        (review === null ? item.status !== 'candidate' : status !== 'candidate'))) continue;
    const {rows = [], prior = [], peers = []} = item;
    records.push([
      bundle.weeks.join(' | '), bundle.target, item.id, item.name, item.plate, item.kind,
      item.licence || '미확인', item.code || '미확인',
      decisions.get(item.status), item.reason, decisions.get(vote) || '', comparisons.get(status),
      evidence(rows), questionURLs(rows), evidence(prior), questionURLs(prior),
      evidence(peers), questionURLs(peers), (bundle.warnings || []).join(' | '), coverage(bundle),
      item.status !== 'candidate' || !bundle.sensitivity?.complete ? '해당 없음'
        : bundle.sensitivity.stable.some(x => x.id === item.id) ? '예' : '아니요', '출처: GenRank.com',
    ]);
  }
  return '\uFEFF' + records.map(r => r.map(csvCell).join(',')).join('\r\n') + '\r\n';
}

function coverage({sensitivity}) {
  return (sensitivity?.weeks || []).map(w =>
    `${w.week} · ${w.versions.join('/') || '방식 미확인'} · ${w.linked}/${w.total}`).join(' | ');
}

// Bringing back even one earlier occurrence with the same ID disproves first
// appearance. It does not put a whole AI back into the evaluation panel.
export function restoreEarlier(row, ids) {
  const eligible = row.items.filter(x => x.previous?.id === x.id &&
    x.source?.id === x.id && x.previous.week < x.source.week);
  const removed = eligible.filter(x => ids.has(x.id));
  if (removed.length !== ids.size) throw new Error('이 조건에 없는 과거 기록입니다.');
  return {eligible, removed, kept:row.items.filter(x => !ids.has(x.id))};
}

export function witnesses(row) {
  const groups = new Map();
  for (const candidate of restoreEarlier(row, new Set()).eligible) {
    for (const r of candidate.history || []) {
      if (r.id !== candidate.id || r.week >= candidate.source.week) continue;
      const key = JSON.stringify([r.week,r.slug,r.ai]);
      if (!groups.has(key)) groups.set(key, {record:r, ids:new Set()});
      groups.get(key).ids.add(candidate.id);
    }
  }
  return [...groups.values()].sort((a,b) => b.ids.size-a.ids.size ||
    (a.record.week < b.record.week ? -1 : a.record.week > b.record.week ? 1 : 0));
}

export function sensitivityCSV(bundle, active = null, ids = new Set(), selected = []) {
  const s = bundle.sensitivity;
  if (!s?.complete) throw new Error('동일한 구성으로 측정된 4주가 필요합니다.');
  const records = [['평가 주','기준 주','제외한 AI','자동 후보 수','후보 등록 ID','후보 이름',
    '전체 및 모든 제외 조건 공통','전체 표본의 측정 방식과 연결 범위','평가 주 관측','평가 질문',
    '조건 변경으로 빠진 동일 ID의 직전 기록','이전 질문','빠진 동일 ID 전체 기록','화면 선택 조건','복원한 답변','복원 결과','복원 뒤 남은 수','출처']];
  for (const row of [...s.windows, ...s.panels]) {
    const weeks = bundle.weeks.slice(-(row.length || 3)).join(' | ');
    const n = active === row ? restoreEarlier(row, ids).kept.length : null;
    // Keep explicit zero-candidate trials in the exported evidence.
    for (const item of row.items.length ? row.items : [null]) {
      records.push([bundle.target, weeks, row.ai || '없음', row.candidates, item?.id, item?.name,
        item ? (s.stable.some(x=>x.id===item.id) ? '예' : '아니요') : '', coverage(bundle),
        item?.source ? evidence([item.source]) : '', item?.source ? questionURL(item.source) : '',
        item?.previous ? [item.previous.week, item.previous.ai, item.previous.rank, item.previous.name,
          item.previous.id, item.previous.question].join(' · ') : '',
        item?.previous ? questionURL(item.previous) : '',
        (item?.history || []).map(x => [x.week, x.ai, x.rank, x.name, x.id, questionURL(x)].join(' · ')).join(' | '),
        n === null ? '' : '예', n === null ? '' : selected.map(({record:r})=>[r.week,r.ai,r.slug].join(' · ')).join(' | '),
        n !== null && ids.has(item?.id) ? '복원하여 제외' : '', n, '출처: GenRank.com']);
    }
  }
  return '\uFEFF' + records.map(r => r.map(csvCell).join(',')).join('\r\n') + '\r\n';
}
