import {csvCell, modelName, summarize} from './analysis.mjs';

const decisions = new Map([['same','동일 기기'], ['different','다른 기기'], ['hold','판정 보류']]);
const labels = {
  gained:'새 언급', lost:'언급 사라짐', switched:'등록 ID 변경', kept:'언급 유지',
  absent:'두 주 모두 없음', onlyBefore:'앞 주만 응답', onlyAfter:'뒤 주만 응답',
};
const order = Object.keys(labels);
const questionURL = slug => 'https://www.genrank.com/ko-kr/q/' + encodeURIComponent(slug);
const filled = value => typeof value==='string' && value.trim().length>0;
const dateOK = value => filled(value) && /^\d{4}-\d{2}-\d{2}$/.test(value) &&
  Number.isFinite(Date.parse(value)) && new Date(value).toISOString().slice(0,10)===value;

// Keep failed, empty and unobserved model-weeks distinct from valid non-mentions.
function side(row, ids, merge) {
  const version = row?.version?.trim() || '';
  if (row?.status!=='ok') return {status:row?.status ?? 'missing',version,ids:[],base:null,hit:null};
  return {
    status:'ok', version, ids:ids.filter(id=>row.ids.includes(id)),
    base:row.base, hit:merge ? row.merged : row.base,
  };
}

function classify(a,b,merge) {
  if (a.hit===null) return 'onlyAfter';
  if (b.hit===null) return 'onlyBefore';
  if (!a.hit) return b.hit ? 'gained' : 'absent';
  if (!b.hit) return 'lost';
  // Compare ID sets, not the order or multiplicity of the links in the response.
  if (merge && (a.ids.length!==b.ids.length || a.ids.some((id,i)=>id!==b.ids[i]))) return 'switched';
  return 'kept';
}

function totals(rows) {
  function count(key) {
    const valid = rows.map(row=>row[key]).filter(e=>e.hit!==null);
    return {
      valid:valid.length,
      base:valid.filter(e=>e.base).length,
      count:valid.filter(e=>e.hit).length,
      versions:[...new Set(valid.map(e=>e.version).filter(Boolean))].sort(),
    };
  }
  return {before:count('before'),after:count('after')};
}

/** Match the same model ID across two weekly measurements of one question. */
export function paired(item,from,to,ids,decision) {
  if (!dateOK(from) || !dateOK(to) || from>=to) {
    throw new Error('서로 다른 측정 주 두 개를 날짜순으로 선택해 주세요.');
  }
  if (!decisions.has(decision)) throw new Error('동일 기기, 다른 기기, 판정 보류 중 하나를 선택해 주세요.');
  if (!filled(item?.slug) || !/^[\w.-]+$/.test(item.slug) || ['.','..'].includes(item.slug) ||
      !filled(item.question) || !Array.isArray(item.entities) || !Array.isArray(item.responses)) {
    throw new Error('질문과 측정 자료를 확인해 주세요.');
  }
  const catalog = new Map();
  for (const e of item.entities) {
    if (!filled(e?.id) || !filled(e.name) || catalog.has(e.id)) {
      throw new Error('제품 ID와 등록명을 확인해 주세요. 같은 ID를 두 번 등록할 수 없습니다.');
    }
    catalog.set(e.id,e.name);
  }
  if (!Array.isArray(ids) || !ids.length || ids.some(id=>!catalog.has(id)) || new Set(ids).size!==ids.length) {
    throw new Error('선택한 제품 ID가 누락되거나 중복됐습니다. 기준명과 비교할 등록명을 다시 확인해 주세요.');
  }
  const entities = ids.map(id=>({id,name:catalog.get(id)}));
  const panels = new Map([[from,new Map()],[to,new Map()]]);
  for (const r of item.responses) {
    if (!dateOK(r?.week)) throw new Error('측정 주가 없는 응답이 있습니다. 자료를 다시 확인해 주세요.');
    const panel = panels.get(r.week);
    if (!panel) continue;
    if (!filled(r.model) || !['ok','failed','empty'].includes(r.status) ||
        (r.version!=null && typeof r.version!=='string') ||
        (r.status==='ok' && (!Array.isArray(r.ids) || r.ids.some(id=>!catalog.has(id)))) ||
        (r.slug!=null && r.slug!==item.slug)) {
      throw new Error('같은 질문의 AI 서비스, 응답 상태, 측정 버전과 제품 ID를 확인해 주세요.');
    }
    if (panel.has(r.model) && panel.get(r.model).status!==r.status) {
      throw new Error('같은 주에 같은 AI의 응답 상태가 다릅니다. 원본을 확인해 주세요.');
    }
    panel.set(r.model,r);
  }
  if (!panels.get(from).size || !panels.get(to).size) {
    throw new Error('선택한 측정 주의 자료가 없습니다. 두 주의 자료를 모두 확인해 주세요.');
  }
  const summary = summarize(item,[from,to],ids);
  const models = new Set();
  for (const row of summary.rows) {
    panels.get(row.week).set(row.model,row);
    models.add(row.model);
  }
  const merge = decision==='same';
  const counts = Object.fromEntries(order.map(k=>[k,0]));
  const rows = [...models].sort().map(model=>{
    const before = side(panels.get(from).get(model),ids,merge);
    const after = side(panels.get(to).get(model),ids,merge);
    const kind = classify(before,after,merge);
    counts[kind]++;
    return {model,name:modelName(model),kind,label:labels[kind],before,after};
  }).sort((a,b)=>order.indexOf(a.kind)-order.indexOf(b.kind));
  const all = totals(rows);
  const common = totals(rows.filter(r=>r.before.hit!==null && r.after.hit!==null));
  const nonCommonDelta = (all.after.count-common.after.count) - (all.before.count-common.before.count);
  const versionChanged = new Set([...all.before.versions,...all.after.versions]).size>1;
  const versionMissing = !all.before.valid || !all.after.valid ||
    summary.rows.some(r=>!filled(r.version));
  return {
    from,to,ids:[...ids],decision,slug:item.slug,question:item.question,entities,
    all,common,counts,nonCommonDelta,versionChanged,versionMissing,
    comparable:common.before.valid>0,rows,
  };
}

/** One export row per model with at least one valid answer, never a fabricated zero. */
export function pairedCSV(result) {
  const {from,to,decision,slug,question,entities,ids,rows} = result;
  if (!rows.length) throw new Error('내보낼 유효 답변이 없습니다.');
  const fields = ['측정 주','측정 버전','응답 상태','일치한 ID','기준명 포함','판정 후 포함'];
  const records = [[
    '출처','질문 URL','질문 식별자','질문','판정','판정 코드','기준 ID','선택한 등록명','선택한 ID',
    'AI 서비스','모델 ID','공통 응답','변화','변화 코드',
    ...['앞 주','뒤 주'].flatMap(t=>fields.map(f=>t+' '+f)),
  ]];
  const context = [
    '출처: GenRank.com',questionURL(slug),slug,question,decisions.get(decision),decision,
    ids[0],entities.map(e=>e.name).join(' | '),ids.join(' | '),
  ];
  const flag = value => value===null ? '' : Number(value);
  const values = (week,r)=>[week,r.version,r.status,r.ids.join(' | '),flag(r.base),flag(r.hit)];
  for (const {name,model,kind,label,before,after} of rows) {
    records.push([
      ...context,name,model,Number(before.hit!==null && after.hit!==null),label,kind,
      ...values(from,before),...values(to,after),
    ]);
  }
  return '\uFEFF'+records.map(row=>row.map(csvCell).join(',')).join('\r\n')+'\r\n';
}

export function pairedText(result) {
  const {from,to,decision,entities,question,slug,all,common,counts,rows,comparable,versionChanged,versionMissing} = result;
  const plain = v=>v.replace(/\s+/g,' ').replace(/(?:https?:\/\/|www\.)\S+/gi,'').trim();
  const fraction = r=>r.valid ? r.count+'/'+r.valid+'건' : '유효 답변 없음';
  const versions = r=>r.versions.map(plain).join(', ') || '미확인';
  const lines = [
    '질문 「'+plain(question)+'」 · 측정 주 시작일 '+from+' → '+to,
    entities.map(e=>plain(e.name)).join(' / ')+' · '+decisions.get(decision)+
      (decision==='same' ? ' · 한 답변은 한 번만 집계' : ' · 첫 등록명만 집계'),
    '전체 AI '+fraction(all.before)+' → '+fraction(all.after),
  ];
  const group = kind=>{
    const names = rows.filter(r=>r.kind===kind).map(r=>plain(r.name));
    return labels[kind]+' '+counts[kind]+'곳'+(names.length ? ' ('+names.join(', ')+')' : '');
  };
  if (comparable) {
    const base = decision==='same' && entities.length>1 ?
      ' · 기준명만 보면 '+common.before.base+'→'+common.after.base+'건' : '';
    lines.push('공통 AI '+fraction(common.before)+' → '+fraction(common.after)+base,
      group('gained')+' · '+group('lost'));
    if (counts.switched) {
      const names = new Map(entities.map(e=>[e.id,plain(e.name)]));
      const linked = r=>r.ids.map(id=>names.get(id)).join(' + ');
      // Group identical switches while preserving each model and its direction of change.
      const changes = new Map();
      for (const r of rows.filter(r=>r.kind==='switched')) {
        const direction = linked(r.before)+' → '+linked(r.after);
        if (!changes.has(direction)) changes.set(direction,[]);
        changes.get(direction).push(plain(r.name));
      }
      const detail = [...changes].map(([direction,models])=>models.join(', ')+' ('+direction+')');
      lines.push('언급 유지 중 등록 ID 변경 '+counts.switched+'곳 · '+detail.join(' / '));
    }
  } else lines.push('두 주 모두 유효하게 응답한 AI가 없어 같은 AI끼리 비교할 수 없습니다.');
  if (counts.onlyBefore || counts.onlyAfter) {
    lines.push('공통 AI 비교에서 제외 · '+group('onlyBefore')+' · '+group('onlyAfter'));
  }
  const caveat = versionMissing ? '측정 버전이 누락되어' : versionChanged ? '측정 방법이 달라' : '';
  lines.push('측정 버전 '+versions(all.before)+' → '+versions(all.after)+
    (caveat ? ' · '+caveat+' 변화의 원인을 단정할 수 없습니다.' : ''));
  lines.push('출처: GenRank.com · '+questionURL(slug));
  return lines.join('\n');
}
