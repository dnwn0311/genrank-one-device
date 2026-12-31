// One answer can disprove several first appearances. Cover only IDs actually
// found in earlier answers, never the candidates with no earlier observation.
export function evidenceCover(rows) {
  const groups = rows.map(row => [...new Set(row)]);
  const counts = new Map();
  for (const ids of groups) {
    for (const id of ids) counts.set(id, (counts.get(id) || 0) + 1);
  }
  const unique = groups.map(ids => ids.filter(id => counts.get(id) === 1));
  const required = [];
  const remaining = new Set(counts.keys());
  unique.forEach((ids, i) => {
    if (!ids.length) return;
    required.push(i);
    for (const id of groups[i]) remaining.delete(id);
  });
  if (!remaining.size) return {indices:required, exact:true, unique};

  // For large panels remove redundant answers in reverse input order. This
  // linear pass preserves full coverage but does not certify a minimum.
  function fallback() {
    const kept = [];
    for (let i = groups.length - 1; i >= 0; --i) {
      if (groups[i].some(id => counts.get(id) === 1)) kept.push(i);
      else for (const id of groups[i]) counts.set(id, counts.get(id) - 1);
    }
    return {indices:kept.reverse(), exact:false, unique};
  }
  // Limit bit width, memory and transitions on phones, even for disjoint rows.
  if (remaining.size > 30 || groups.length > 64) return fallback();
  const bit = new Map([...remaining].map((id, i) => [id, 1 << i]));
  const masks = groups.map(ids => ids.reduce((mask, id) => mask | (bit.get(id) ?? 0), 0));
  const full = (1 << remaining.size) - 1;
  // Map iteration visits appended states in insertion order. Breadth first
  // gives the fewest answers, and input order breaks ties between paths.
  const queue = new Map([[0, []]]);
  for (const [mask, path] of queue) {
    for (let i = 0; i < masks.length; ++i) {
      const next = mask | masks[i];
      if (queue.has(next)) continue;
      if (next === full) {
        return {indices:required.concat(path, i).sort((a,b) => a-b), exact:true, unique};
      }
      if (queue.size >= 2048) return fallback();
      queue.set(next, [...path, i]);
    }
  }
  throw new Error('The union must be covered by all input rows.');
}
