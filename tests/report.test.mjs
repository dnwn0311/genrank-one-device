import test from 'node:test';
import assert from 'node:assert/strict';
import demo from '../data/demo.json' with {type:'json'};
import {summarize} from '../static/analysis.mjs';
import {finding, reportText} from '../static/report.mjs';
import {reviewedOn} from '../static/verification.mjs';

function record(key, decision='same') {
  const data = demo.cases[key];
  return {data, weeks:demo.weeks, ids:data.entities.map(e=>e.id), common:false, decision,
    note:'개인용 메모', time:'2026-12-21T09:00:00Z', reviewedOn:key==='alcon' ? reviewedOn : undefined};
}
const summary = r => summarize(r.data, r.weeks, r.ids, r.common);

test('바로잰의 과반 변화와 동일 AI로 비교한 두 주를 구분한다', () => {
  const s = summary(record('baro'));
  const preview = finding(s);
  assert.match(preview.title, /합치면 과반/);
  assert.match(preview.detail, /9\/26.*14\/26/);
  assert.match(preview.detail, /12\/6→12\/13.*0→3.*3→3/);
  assert.match(preview.detail, /AI 구성이 다릅니다/);
  assert.match(finding(s,'same').title, /통합 후/);
  assert.match(finding(s,'different').title, /따로/);
});

test('공통 패널과 비연속 주를 구분하고 과반을 정확히 계산한다', () => {
  const r = record('baro');
  r.common = true;
  assert.match(finding(summary(r)).detail, /13\/24/);
  r.weeks = [demo.weeks[1], demo.weeks[2]];
  const preview = finding(summary(r));
  assert.doesNotMatch(preview.title, /과반/);
  assert.match(reportText(r), /정확히 절반/);
  r.weeks = [demo.weeks[0],demo.weeks[2]];
  assert.doesNotMatch(finding(summary(r)).detail, /11\/29→12\/13/);
  assert.doesNotMatch(reportText(r), /2026-12-06/);
});

test('유효 응답 수가 같아도 모델이 다르면 동일 표본으로 설명하지 않는다', () => {
  const r = record('baro');
  r.weeks = demo.weeks.slice(1,3);
  const s = summary(r);
  s.rows[0].model = 'changed';
  assert.match(finding(s).detail, /구성이 다릅니다/);
  assert.doesNotMatch(finding(s).detail, /0→3/);
});

test('휴비딕은 중복 한 건을 빼고 개인 메모를 제외한다', () => {
  const r = record('hfs');
  assert.match(finding(summary(r)).detail, /합계 4건.*중복 1건/);
  const text = reportText(r, {name:'휴비딕 체온계', productUrl:'https://evil.invalid'});
  assert.match(text, /판정 전 2\/26.*판정 후 3\/26/);
  assert.match(text, /출처: GenRank\.com.*health-monitors-best-thermometer/);
  assert.match(text, /기기 성능/);
  assert.doesNotMatch(text, /개인용 메모|evil/);
});

test('알콘 보류는 기준값을 유지하고 당시 검토 자료만 인용한다', () => {
  const r = record('alcon','hold');
  assert.match(finding(summary(r),undefined,true).detail, /합치면 2\/26.*기준명의 1\/26/);
  assert.match(finding(summary(r),'hold',true).title, /유지/);
  assert.match(reportText(r), /판정 전 1\/26건 → 판정 후 1\/26건/);
  assert.match(reportText(r), /www\.myalcon\.com/);
  assert.doesNotMatch(reportText({...r, reviewedOn:undefined}), /www\.myalcon\.com/);
});

test('한 이름, 빈 자료, 검증된 제품 링크를 처리한다', () => {
  const r = record('baro');
  r.ids = r.ids.slice(0,1);
  const productUrl = 'https://www.handok.co.kr/product/detail?idx=244';
  assert.ok(reportText(r,{productUrl}).includes(productUrl));
  assert.match(finding(summary(r)).title, /기준명만/);
  r.data = {...r.data, responses:[]};
  assert.match(finding(summary(r)).title, /유효한 답변이 없습니다/);
  assert.doesNotMatch(reportText(r), /0\/0|NaN|과반/);
});
