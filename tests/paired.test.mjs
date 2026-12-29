import assert from 'node:assert/strict';
import test from 'node:test';
import demo from '../data/demo.json' with {type:'json'};
import {paired, pairedCSV, pairedText} from '../static/paired.mjs';

const {weeks:[first,from,to,last],cases:{baro,hfs,alcon}} = demo;
const ids = item=>item.entities.map(e=>e.id);
const [a,b] = ids(baro);
const example = (item,decision='same')=>paired(item,from,to,ids(item),decision);
const before = {week:from,model:'A',status:'ok',version:'1',ids:[a]};
const after = {...before,week:to};
const sample = (...responses)=>({...baro,responses});

test('바로잰 3건→3건에 숨어 있는 새 언급 1곳, 이탈 1곳, ID 변경 2곳을 분리한다',()=>{
  const original = structuredClone(baro);
  const r = example(baro);
  assert.deepEqual(r.all,r.common);
  assert.deepEqual(r.common.before,{valid:6,base:0,count:3,versions:['7.0']});
  assert.deepEqual(r.common.after,{valid:6,base:3,count:3,versions:['7.1']});
  assert.deepEqual(r.counts,{gained:1,lost:1,switched:2,kept:0,absent:2,onlyBefore:0,onlyAfter:0});
  assert.equal(r.rows.find(x=>x.kind==='gained').name,'ChatGPT');
  assert.equal(r.rows.find(x=>x.kind==='lost').name,'Gemini');
  const switched = r.rows.filter(x=>x.kind==='switched');
  assert.deepEqual(switched.map(x=>x.name),['구글 AI 개요','네이버 AI 브리핑']);
  assert.ok(switched.every(x=>x.before.ids[0]===b && x.after.ids[0]===a));
  assert.ok(r.comparable && r.versionChanged && !r.versionMissing);
  assert.match(pairedText(r),/3\/6건 → 3\/6건/);
  assert.match(pairedText(r),/새 언급 1곳 \(ChatGPT\).*언급 사라짐 1곳 \(Gemini\)/);
  assert.match(pairedText(r),/등록 ID 변경 2곳.*구글 AI 개요, 네이버 AI 브리핑 \(바로잰 핏 → 바로잰 Fit\)/);
  assert.match(pairedText(r),/7\.0 → 7\.1.*원인을 단정/);
  assert.deepEqual(baro,original);
});

test('앞 주에만 응답한 AI 때문에 생긴 -1건은 공통 AI의 이탈로 계산하지 않는다',()=>{
  const r = paired(baro,first,from,[a,b],'same');
  assert.equal(r.all.before.count,4);
  assert.equal(r.common.before.count,3);
  assert.equal(r.common.after.count,3);
  assert.equal(r.counts.onlyBefore,2);
  assert.equal(r.nonCommonDelta,-1);
  assert.equal(r.counts.gained,r.counts.lost);
  assert.ok(r.rows.filter(x=>x.kind==='onlyBefore').every(x=>x.after.status==='missing' && x.after.hit===null));
  assert.match(pairedText(r),/앞 주만 응답 2곳/);
});

test('휴비딕의 한 답변에 붙은 두 ID는 한 건이고, 집합이 바뀌면 ID 변경이다',()=>{
  const r = paired(hfs,to,last,ids(hfs),'same');
  const google = r.rows.find(x=>x.kind==='switched');
  assert.equal(google.name,'구글 AI 개요');
  assert.equal(google.after.ids.length,2);
  assert.equal(r.all.after.count,1);
  assert.equal(r.counts.gained+r.counts.lost,0);
});

test('알콘을 보류하거나 다른 제품으로 판정하면 영어 등록명만 연결된 주를 합치지 않는다',()=>{
  for (const decision of ['hold','different']) {
    const r = paired(alcon,from,last,ids(alcon),decision);
    assert.equal(r.common.before.count,1);
    assert.equal(r.common.after.count,0);
    assert.equal(r.counts.lost,1);
    assert.equal(r.counts.switched,0);
    assert.match(pairedText(r),/첫 등록명만 집계/);
    const alternate = r.rows.find(x=>x.name==='Claude').after;
    assert.deepEqual(alternate.ids,[ids(alcon)[1]]);
    assert.equal(alternate.hit,false);
  }
});

test('기준을 바꿔도 ID 순서나 중복 응답으로 ID 변경과 건수를 부풀리지 않는다',()=>{
  const item = sample(before,{...before,ids:[b,a,b]},{...after,ids:[b,a]});
  const r = paired(item,from,to,[b,a],'same');
  assert.equal(r.rows.length,1);
  assert.equal(r.counts.kept,1);
  assert.equal(r.counts.switched,0);
  assert.deepEqual(r.rows[0].before.ids,[b,a]);
  assert.equal(paired(sample(before,after),from,to,[b,a],'hold').common.before.base,0);
  assert.equal(example(sample(before,{...after,ids:[a,b]}),'hold').counts.kept,1);
});

test('실패, 빈 답변, 미수집은 미언급과 구별하며 유효 응답이 없는 AI를 분모에서 뺀다',()=>{
  const r = example(sample(before,{...after,status:'failed'},
    {...before,model:'B',status:'empty'},{...after,model:'B',ids:[]},
    {...after,model:'C'},{...after,model:'D',status:'empty'}));
  assert.equal(r.rows.length,3);
  assert.equal(r.comparable,false);
  assert.equal(r.all.before.valid,1);
  assert.equal(r.all.after.valid,2);
  assert.equal(r.common.before.valid,0);
  assert.equal(r.counts.gained+r.counts.lost+r.counts.absent,0);
  assert.equal(r.counts.onlyAfter,2);
  const [A,B,C] = r.rows;
  assert.equal(A.after.status,'failed');
  assert.equal(A.after.hit,null);
  assert.deepEqual(A.after.ids,[]);
  assert.equal(B.before.status,'empty');
  assert.equal(B.after.hit,false);
  assert.equal(C.before.status,'missing');
  assert.match(pairedText(r),/비교할 수 없습니다/);
  assert.doesNotMatch(pairedText(r),/0\/0/);
});

test('양 주 모두 유효 응답이 없는 경우 0%로 쓰지 않고 빈 CSV도 만들지 않는다',()=>{
  const r = example(sample({...before,status:'failed'},{...after,status:'empty'}));
  assert.equal(r.comparable,false);
  assert.match(pairedText(r),/유효 답변 없음/);
  assert.doesNotMatch(pairedText(r),/0\/0|0%/);
  assert.throws(()=>pairedCSV(r),/유효 답변/);
});

test('버전 누락을 드러내고 다른 측정 방법을 같은 모델·주에서 병합하지 않는다',()=>{
  const r = example(sample({...before,version:null},after));
  assert.ok(r.versionMissing && !r.versionChanged);
  assert.equal(r.rows[0].before.version,'');
  assert.match(pairedText(r),/미확인/);
  assert.throws(()=>example(sample(before,{...before,version:'2'},after)),/버전/);
  assert.throws(()=>example(sample(before,{...before,status:'empty'},after)),/상태/);
});

test('날짜·질문·등록명이 누락되거나 섞인 자료는 비교하지 않는다',()=>{
  for (const [start,end] of [[to,from],[from,from],['2026-11-31',to],[null,to]]) {
    assert.throws(()=>paired(baro,start,end,[a,b],'same'),/측정 주/);
  }
  assert.throws(()=>paired(null,from,to,[a,b],'same'),/질문/);
  assert.throws(()=>paired(baro,from,to,[a,'없는 ID'],'same'),/제품 ID/);
  assert.throws(()=>paired(baro,from,to,[b,b],'same'),/중복/);
  assert.throws(()=>paired(baro,from,to,[a,b],null),/판정/);
  assert.throws(()=>example(sample(before)),/자료가 없습니다/);
  assert.throws(()=>example(sample(before,{...after,slug:'foreign'})),/질문/);
  assert.throws(()=>example(sample(before,{...after,ids:['missing']})),/제품 ID/);
});

test('CSV는 주별 전체 ID·응답 상태·측정 버전과 결측을 보존하고 수식 입력을 방어한다',()=>{
  const input = {
    ...sample({...before,model:'=A1'},{...after,model:'=A1',status:'failed'}),
    question:' +식, "본문"',note:'개인 메모',
  };
  const csv = pairedCSV(example(input));
  assert.ok(csv.startsWith('\uFEFF') && csv.endsWith('\r\n'));
  const [header,row] = csv.slice(1,-2).split('\r\n').map(line=>
    Array.from(line.matchAll(/"((?:""|[^"])*)"(?:,|$)/g),m=>m[1].replaceAll('""','"')));
  assert.equal(header.length,row.length);
  const data = Object.fromEntries(header.map((k,i)=>[k,row[i]]));
  assert.equal(data['모델 ID'],"'=A1");
  assert.equal(data['질문'],"'"+input.question);
  assert.equal(data['앞 주 일치한 ID'],a);
  assert.equal(data['선택한 ID'],[a,b].join(' | '));
  assert.equal(data['뒤 주 응답 상태'],'failed');
  assert.equal(data['뒤 주 판정 후 포함'],'');
  assert.equal(data['뒤 주 측정 버전'],'1');
  assert.equal(data['앞 주 측정 주'],from);
  assert.equal(data['판정 코드'],'same');
  assert.equal(data['질문 식별자'],input.slug);
  assert.ok(data['질문 URL'].endsWith(input.slug));
  assert.ok(!csv.includes(input.note));
});

test('모든 사례·측정 주 쌍·판정에서 전체 증감은 공통 AI 증감과 비공통 순변화의 합이다',()=>{
  for (const item of Object.values(demo.cases)) {
    for (const earlier of demo.weeks) for (const later of demo.weeks.filter(w=>w>earlier)) {
      for (const decision of ['same','hold','different']) {
        const r = paired(item,earlier,later,ids(item),decision);
        const {gained,lost,switched,kept,absent,onlyBefore,onlyAfter} = r.counts;
        assert.equal(r.common.before.valid,gained+lost+switched+kept+absent);
        assert.equal(r.common.after.valid,r.common.before.valid);
        assert.equal(r.all.before.valid,r.common.before.valid+onlyBefore);
        assert.equal(r.all.after.valid,r.common.after.valid+onlyAfter);
        assert.equal(r.common.after.count-r.common.before.count,gained-lost);
        assert.equal(r.all.after.count-r.all.before.count,gained-lost+r.nonCommonDelta);
      }
    }
  }
});
