// Feed the same 36-model panel into the browser's real storage and CSV functions.
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {combine,loadList,saveList,compareList,watchCSV,watchSummary,dueWeek} from '../../static/watch-data.mjs';

const python=process.env.PYTHON||(process.platform==='win32'?'python':'python3');
const [panel,cases]=JSON.parse(execFileSync(python,
  ['-B','-X','utf8','-c',String.raw`
from html import unescape
import json, re, server, view_scope, view_trial
def read(page,attr):
    return json.loads(unescape(re.search('data-'+attr+'="([^"]+)"',page["html"])[1]))
print(json.dumps([read(view_scope.page(server.PLATES),"scope"),read(view_trial.page(server.PLATES),"trial")["cases"]]))
`],{cwd:new URL('../../',import.meta.url),encoding:'utf8'}));
const map=new Map();
const storage={getItem:k=>map.get(k)??null,setItem:(k,v)=>map.set(k,v),removeItem:k=>map.delete(k)};
const picks=cases.map(({key,code,slug,ai})=>({key,code,slug,ai,week:panel.weeks[2]}));
const pair=picks.filter(w=>['HEM-7180','HBP-1500'].includes(w.code));
assert.equal(pair.length,2);
saveList(pair,storage);
assert.deepEqual(watchSummary(panel,loadList(storage)),{same:1,changed:1,waiting:0,unavailable:0});
saveList(combine(loadList(storage),picks),storage);
const list=loadList(storage);
assert.equal(list.length,36);
const checks=compareList(panel,list);
for(const w of checks) {
  const c=cases.find(x=>x.key===w.key);
  assert.equal(w.state,c.coverage[0]===0?'unavailable':c.result);
  if(w.state==='same') assert.equal(w.row[3],c.found[1]);
  if(!c.coverage[0]) assert.equal(w.reason,'unlinked');
}
assert.deepEqual(watchSummary(panel,list),{same:29,changed:6,waiting:0,unavailable:1});
const csv=watchCSV(panel,checks,s=>s).trim().split('\r\n');
assert.equal(csv.length,37);
assert.ok(csv.every(row=>row.split('","').length===21));
assert.ok(checks.every((w,i)=>csv[i+1].includes(w.key)));
saveList(list.map(w=>({...w,week:panel.weeks[3]})),storage);
assert.ok(loadList(storage).every(w=>dueWeek(w)==='2027-01-03'));
assert.equal(watchSummary(panel,loadList(storage)).waiting,36);
console.log('다중 추적 검산 일치 · 12/20 기준 재생 · 유지 29 · 변동 6 · 연결 0개로 보류 1 · CSV 36행 21열');
console.log('12/27 기준 · 다음 판정 대상 2027-01-03 · 36개 대기 · 새 주 자료 미사용');
