import assert from 'node:assert/strict';
import test from 'node:test';
import cases from './fixtures/matching.json' with { type: 'json' };
import { alignCodes, compareTitles, licenceNumber, matchPair } from '../static/match.mjs';

const entity = (id, label) => ({ id, ...(typeof label === 'string' ? { name: label } : label) });
const plate = (name, model, seller, ...match) => ({ name, model, seller, match });

// The first device is real. The other licence numbers are invented for these tests.
const devices = [
  { slug: 'cgm-23-690', licence: '제허 23-690호', kind: '개인용 체내 연속 혈당 측정 시스템', maker: '아이센스', plates: [
    plate('케어센스 에어', 'CGM-ST-002', '아이센스', '케어센스 에어', 'CareSens Air'),
    plate('바로잰 Fit', 'CGM-ST-003', '한독', '바로잰 Fit', '바로잰 핏')] },
  { slug: 'instant', licence: '예시 1호', kind: '개인용 혈당 측정기', maker: '로슈', plates: [plate('아큐첵 인스턴트', null, '로슈', '아큐첵 인스턴트', 'Accu-Chek Instant')] },
  { slug: 'instant-s', licence: '예시 2호', kind: '개인용 혈당 측정기', maker: '로슈', plates: [plate('아큐첵 인스턴트 S', null, '로슈', '아큐첵 인스턴트 S')] },
  { slug: 'thermoscan', licence: '예시 3호', kind: '귀 적외선 체온계', maker: '브라운', plates: [plate('써모스캔 7', 'IRT6520', '브라운', '써모스캔 7')] },
  { slug: 'total30', licence: '예시 4호', kind: '소프트콘택트렌즈', maker: '알콘', plates: [plate('토탈30', 'TOTAL30', '알콘', '토탈30', 'TOTAL 30')] },
  { slug: 'oasys', licence: '예시 5호', kind: '소프트콘택트렌즈', maker: '아큐브', plates: [plate('아큐브 오아시스', null, '아큐브', '아큐브 오아시스')] },
  { slug: 'hearing', licence: '예시 6호', kind: '기도형 보청기', maker: '리사운드', plates: [
    plate('옴니아 9', 'RU961-DRWC', '리사운드', '옴니아 9'), plate('비보 9', 'VO961-DRWC', '다른 판매사', '비보 9')] },
  { slug: 'libre-2', licence: '예시 8호', kind: '연속 혈당 측정 시스템', maker: '애보트', plates: [plate('프리스타일 리브레 2', 'FreeStyle Libre 2', '한국애보트', '프리스타일 리브레 2')] },
  { slug: 'green', licence: '체외 제허 12-222호', kind: '혈당측정기', maker: '녹십자메디스', plates: [
    plate('그린닥터', 'G 400', 'GC녹십자엠에스', '그린닥터', '녹십자 그린닥터'), plate('국민첵', 'G 400', 'GC녹십자엠에스', '국민첵')] },
  { slug: 'cs-n', licence: '예시 10호', kind: '혈당측정기', maker: '아이센스', plates: [plate('케어센스 N', 'GM505PAD', '아이센스', '케어센스 N')] },
  { slug: 'cs-n-voice', licence: '예시 11호', kind: '혈당측정기', maker: '아이센스', plates: [plate('케어센스 N Voice', 'GM505UAB', '아이센스', '케어센스 N Voice', '케어센스 N 보이스')] },
  { slug: 'baro-2', licence: '예시 12호', kind: '혈당측정기', maker: '아이센스', plates: [plate('바로잰 2', 'GM01IAC', '한독', '바로잰 2', '한독 바로잰 2')] },
  { slug: 'guide', licence: '예시 13호', kind: '혈당측정기', maker: '로슈', plates: [plate('아큐첵 가이드', 'Accu-Chek Guide', '한국로슈진단', '아큐첵 가이드')] },
  { slug: 'fs300', licence: '예시 14호', kind: '체온계', maker: '휴비딕', plates: [
    plate('휴비딕 FS-300', 'FS-300', '휴비딕', '휴비딕 FS-300', 'FS-300'), plate('뽀로로 비접촉 체온계', 'PS-300', '휴비딕', '뽀로로 비접촉 체온계', '뽀로로 체온계')] },
  { slug: 'bc05', licence: '예시 15호', kind: '체온계', maker: '이즈프로브', plates: [plate('붐케어 BC-05', 'BC-05', '이즈프로브', '붐케어 BC-05', 'BC-05')] },
  { slug: 'bp170', licence: '예시 16호', kind: '혈압계', maker: '인바디', plates: [plate('인바디 BP170', 'BP170', '인바디', '인바디 BP170', 'BP170')] },
  { slug: 'hem7156', licence: '예시 17호', kind: '혈압계', maker: 'Omron', plates: [plate('오므론 HEM-7156', 'HEM-7156', '한국오므론헬스케어', '오므론 HEM-7156', 'HEM-7156')] },
  { slug: 'myday', licence: '예시 18호', kind: '콘택트렌즈', maker: 'CooperVision', plates: [plate('쿠퍼비전 마이데이', 'MYDAY', '쿠퍼비전코리아', '쿠퍼비전 마이데이', '마이데이')] },
  { slug: 'silk', licence: '예시 19호', kind: '보청기', maker: 'Sivantos', plates: [
    plate('시그니아 실크 C&G IX', 'Silk C&G 2·3·5·7IX', '시그니아', '시그니아 실크 C&G IX'), plate('렉스톤 리치 inoX', 'Reach iX-CIC Li 30·40·60·80', '렉스톤', '렉스톤 리치 inoX')] },
  { slug: 'irt6525', licence: '예시 9호', kind: '귀 적외선 체온계', maker: '브라운', plates: [plate('브라운 IRT6525KO', 'IRT6525KO', '태양메디텍', '브라운 IRT6525KO', '브라운 IRT6525')] },
  { slug: 'no-number', licence: null, kind: '개인용 온열기', maker: '시험사', plates: [
    plate('가온 온열기', 'GO-100', '시험사', '가온 온열기'), plate('다온 온열기', 'DO-200', '시험사', '다온 온열기'), plate('라온 온열기', null, '시험사', '라온 온열기')] },
  { slug: 'hearing-digital', licence: 'D제인 25-4017호', kind: '기도형 보청기', maker: '오티콘', plates: [plate('오티콘 Own SI IIC', 'Oticon Own SI IIC', '오티콘', '오티콘 Own SI IIC')] },
  { slug: 'g7', licence: '예시 7호', kind: '연속 혈당 측정 시스템', maker: '덱스콤', plates: [plate('덱스콤 G7', 'G7', '덱스콤', '덱스콤 G7')] },
];

const pairs = {
  same_licence: [
    ['케어센스 에어 연속혈당측정기 15일', '[한독] 바로잰Fit CGM 연속혈당측정기 1+1'],
    ['한독 바로잰 Fit 핏 무채혈 연속 혈당측정기 15일(CGM/ST/003)', '케어센스 에어 연속혈당측정기, CGM-ST-002, 3개'],
    ['CGM-ST-002', 'cgm st 003'],
    ['[아이센스] 케어센스 에어 연속혈당측정기 + 방수패치 3매 증정', '한독 바로잰핏 2개 세트 당일발송'],
    ['리사운드 옴니아 9 보청기', '비보 9 보청기 VO961-DRWC'],
    // Typed numbers, alone or beside a name.
    ['제허23-690', '제허 23-690 호'],
    ['제허 23-690호', '케어센스 에어 연속혈당측정기'],
    ['품목허가번호 제허 23-690호', '한독 바로잰핏'],
    ['케어센스 에어 제허 23-690호', '바로잰 핏'],
    ['D제인25-4017', '오티콘 Own SI IIC'],
    ['인증번호 제인 99-1호 AB-1234', '제인 99-1 AB-5678'],
  ],
  different_licence: [
    ['아큐첵 인스턴트', '아큐첵 인스턴트 S'],
    ['케어센스 에어', '덱스콤 G7'],
    ['알콘 토탈30', '아큐브 오아시스 6개입'],
    ['제허 23-690호', '제허 23-691호'],
    ['체외 수허 18-52호', '수허 18-52호'],
    ['제인 25-4017호', '오티콘 Own SI IIC'],
    ['수인 22-4114호', '바로잰 핏'],
    ['가온 온열기 제인 11-1호', '케어센스 에어'], // the list has no number for this one, the title does
  ],
  same_model: [
    ['[본사정품] 오므론 자동전자혈압계 HEM-7121J 가정용 팔뚝형 + 어댑터 증정', 'OMRON 오므론 팔뚝식 혈압계 HEM7121J (AA건전지 포함)'],
    ['ＨＥＭ－７１２１Ｊ 오므론', '오므론 혈압계HEM-7121J가정용'],
    ['OMRON HEM-7121J', '오므론 자동 전자 혈압계 HEM 7121J, 1개'],
    ['오므론 혈압계 HEM-7121J 1+1 + 커프', '[오므론 공식 판매점] 자동혈압계 HEM-7121J / 국내정품 / 무상보증 5년'],
    ['A&D 혈압계 UA-651BLE', 'UA-651BLE'],
    ['오므론 HEM-6232T 손목 혈압계', 'OMRON HEM6232T'],
    ['🎁🎁 케어센스 에어 1개', '★케어센스 에어★'],
    ['애보트 프리스타일 리브레2 연속혈당측정기 센서 1개', 'FreeStyle Libre 2'],
    ['브라운 귀체온계 IRT6525 필터 포함', '브라운 IRT6525KO'], // both codes are registered for one plate
    ['브라운 귀체온계 IRT6520 필터 21개 포함 무료배송', '브라운 써모스캔7'],
    ['비접촉 체온계 BNT400 필터 필요없는', '브라운 BNT400'],
    ['바로잰 핏 (Fit) 연속혈당측정기', '바로잰 Fit 연속혈당측정기 본품3개+알콜솜증정, 1세트'],
    ['그린닥터 혈당측정기', '녹십자 그린닥터 개인용 혈당계 + 시험지 50매'],
    ['알콘 토탈30 6개입', 'Alcon TOTAL 30 콘택트렌즈 30P'],
    ['리사운드 RU961-DRWC', 'ReSound RU961DRWC 보청기'],
    ['무채혈 케어센스 에어 (CareSens Air) 1개', '케어센스 에어 CGM-ST-002'],
    ['로슈 아큐첵 인스턴트 혈당계+시험지 50매+침 110개+솜 100매', '아큐첵 인스턴트 혈당측정기 세트 (시험지 50매 포함)'],
    ['아큐첵 인스턴트S 혈당측정기', '아큐첵 인스턴트-S'],
  ],
  different_model: [
    ['오므론 HEM-7121', '오므론 HEM-7121J 혈압계'],
    ['오므론 손목 혈압계 HEM-6232T', '오므론 팔뚝 혈압계 HEM-7156T + 어댑터'],
    ['오므론 HEM 7121', '오므론 HEM-7156T'],
    ['브라운 귀체온계 IRT6500', '브라운 써모스캔7 IRT6520'],
    ['브라운 IRT6520 귀체온계', '브라운 비접촉 체온계 BNT400 (필터 없는)'],
    ['케어센스 에어 CGM-ST-002', '오므론 HEM-7121J'],
    ['오므론 HEM-7121 수인 14-897호', '오므론 HEM-7121J'],
    ['가온 온열기', '케어센스 에어'], // one licence number is missing
  ],
  // Every row here could tempt a looser rule into a wrong "same".
  unknown: [
    // Another kind of device, or another maker, under a registered name or code.
    ['녹십자 그린닥터 혈압계', '그린닥터 혈당측정기'],
    ['녹십자 그린닥터 자동 전자 혈압계 팔뚝형', '국민첵'],
    ['그린닥터 혈압계', '체외 제허 12-222호'],
    ['혈압계 체외 제허 12-222호', '그린닥터 혈당측정기'],
    ['케어센스 N 연속혈당측정기', '케어센스 N'],
    ['카스 FS-300 체중계', '휴비딕 FS-300 체온계'],
    ['보이러 BC-05 손목 혈압계', '붐케어 BC-05'],
    ['오므론 BP170 손목 혈압계', '인바디 BP170'],
    ['오므론 BP170', '인바디 BP170'],
    ['마이데이 임산부 체온계', '쿠퍼비전 마이데이'],
    // The gift comes with the strips, the cuff or the patches.
    ['아큐첵 인스턴트 시험지 100매 사은품 증정', '아큐첵 인스턴트 혈당측정기'],
    ['케어센스 N 검사지 100매 사은품 증정', '케어센스 N 혈당측정기'],
    ['오므론 HEM-7121J 커프 사은품 증정', '오므론 HEM-7121J'],
    ['케어센스 에어 방수패치 30매 사은품 증정', '바로잰 핏'],
    ['아큐첵 인스턴트 시험지 100매 증정', '아큐첵 인스턴트'], // nothing here says that a meter is on sale
    // Words that tell registered neighbours apart.
    ['아이센스 케어센스 N 음성안내 혈당측정기', '케어센스 N'],
    ['케어센스 N 음성안내', '케어센스 N Voice'],
    ['케어센스 N 블루투스 혈당측정기', '케어센스 N'],
    ['케어센스 N 혈당측정기 블루투스', '케어센스 N'],
    ['오므론 HEM-7156 블루투스 혈압계', '오므론 HEM-7156'],
    ['휴비딕 뽀로로 체온계 접촉식', '휴비딕 FS-300'],
    // Counts of strips, filters and boxes, and "2 sets" against "the 2".
    ['아큐첵 인스턴트 50장', '아큐첵 인스턴트 혈당측정기'],
    ['아큐첵 인스턴트 1세트 (50입)', '아큐첵 인스턴트 혈당측정기'],
    ['아큐첵 인스턴트 혈당 50입', '아큐첵 인스턴트 혈당측정기'],
    ['케어센스 N 50장', '케어센스 N'],
    ['바로잰 2 50장', '바로잰 2'],
    ['브라운 IRT6520 귀체온계 40입', '브라운 IRT6520'],
    ['아큐첵 가이드 혈당 2박스', '아큐첵 가이드'],
    ['아큐첵 인스턴트 2개', '아큐첵 인스턴트'],
    ['애보트 프리스타일 리브레 2 세트', '프리스타일 리브레 2'],
    ['한독 바로잰 2 세트', '바로잰 2'],
    // A plus that belongs to the name, or a second device in the bundle.
    ['프리스타일 리브레 2+ 연속혈당측정기 센서 (방수패치 포함)', '프리스타일 리브레 2'],
    ['케어센스 에어+ 방수패치 증정 연속혈당측정기', '케어센스 에어'],
    ['오므론 HEM-7121+ 어댑터 증정', 'HEM-7121'],
    ['오므론 HEM-7121J + HEM-7156T 파우치 세트', '오므론 HEM-7121J'],
    ['오므론 혈압계 HEM-7121J + 파우치 HEM-7156T', '오므론 HEM-7121J'],
    ['케어센스 에어 + 덱스콤 연속혈당측정기 세트', '바로잰 핏'],
    ['오므론 혈압계 HEM-7121J + 체온계', '오므론 HEM-7121J'],
    // Text in brackets is read like the rest.
    ['[팔띠] 오므론 혈압계 HEM-7121J', '오므론 HEM-7121J'],
    ['[메인보드] 오므론 HEM-7121J', '오므론 HEM-7121J'],
    ['[렌즈캡] 브라운 체온계 IRT6520', '브라운 IRT6520'],
    ['[에너시스] 쿠퍼비전 마이데이', '쿠퍼비전 마이데이'],
    ['[1IX] 시그니아 실크 C&G IX', '렉스톤 리치 inoX'],
    ['렉스톤 리치 보청기', '시그니아 실크 C&G IX'],
    // Understood by a person, but not certain enough to say "same".
    ['OMRON-HEM-7121J', '오므론 HEM-7121J'],
    ['브라운 체온계 IRT6525+브라운 프로브커버 필터 총 41p', '브라운 IRT6525'],
    ['포낙 오데오 L90-R', '포낙 오데오 L70-R'],
    ['체외 수허 18-52호 처음보는말', '체외수허 18-52호'],
    // A typed number against the named product, against another number, or with nothing to compare it to.
    ['케어센스 에어 수허 18-52호', '케어센스 에어'],
    ['케어센스 에어 수허 18-52호', '수허 18-52호'],
    ['케어센스 에어 CGM-ST-002 제허 23-691호', '바로잰 핏'],
    ['제허 23-690호 / 수허 18-52호', '제허 23-690호'],
    ['체외진단의료기기 수허 18-52호', '체외 수허 18-52호'],
    ['제허 23-690호', '오므론 HEM-7121J'],
    ['제허 23-690-1', '제허 23-690호'],
    ['23-690호', '제허 23-690호'],
    ['HEM-7121J 전용 커프 수인 22-4114호', '수인 22-4114호'],
    ['가온 온열기', '다온 온열기'], // listed as one device, but its licence number is not known
    ['라온 온열기', '케어센스 에어'],
    // An accessory, a part or a service for the device in the other title.
    ['오므론 HEM-7121J 전용 커프', '오므론 HEM-7121J'],
    ['HEM-7121J 커프 + 어댑터 증정', '오므론 HEM-7121J'],
    ['오므론 혈압계 + 커프 HEM-7121J', '오므론 HEM-7121J'],
    ['[사은품 증정] 커프 HEM-7121J 오므론', '오므론 HEM-7121J'],
    ['HEM-7121J 고무호스', '오므론 HEM-7121J'],
    ['HEM-7121J 메인보드', '오므론 HEM-7121J'],
    ['팔띠 오므론 혈압계 HEM-7121J', '오므론 HEM-7121J'],
    ['HEM-7121J 액정 교체', '오므론 HEM-7121J'],
    ['브라운 체온계 필터 40개 (IRT6520) 무료배송 사은품 증정', '브라운 IRT6520'],
    ['브라운 체온계 필터 1+1 IRT6520 체온계', '브라운 IRT6520'],
    ['브라운 IRT6520 정품 귀체온계 21p', '브라운 IRT6520'],
    ['케어센스 에어 보호 필름', '바로잰 핏'],
    ['케어센스에어 바로잰핏 겸용 방수패치 30매', '케어센스 에어'],
    ['아큐첵 인스턴트 50T', '아큐첵 인스턴트'],
    ['아큐첵 인스턴트 50개입 2박스', '아큐첵 인스턴트 혈당측정기'],
    ['아큐첵 인스턴트 2박스', '아큐첵 인스턴트 혈당측정기'],
    ['리치카드 보청기 배터리 PR48', '레이오박 보청기 배터리 PR48'],
    // A longer model, or a name that goes on.
    ['HEM-7121 J', 'HEM-7121'],
    ['HEM-7121 (J)', 'HEM-7121J'],
    ['HEM-7121 <J>', 'HEM-7121'],
    ['HEM-7121<b>J</b>', 'HEM-7121'],
    ['HEM-7121&shy;J', 'HEM-7121'],
    ['HEM-7121 J형', 'HEM-7121'],
    ['HEM-7121제이', 'HEM-7121'],
    ['HEM-7121\u0408', 'HEM-7121'], // Cyrillic J
    ['HEM-7121+', 'HEM-7121'],
    ['UA-651 BLE', 'UA-651'],
    ['HEM-7121 후속 모델', 'HEM-7121'],
    ['IRT-6030 / 6510 / 6520', 'IRT-6030'],
    ['케어센스 에어 2 연속혈당측정기', '케어센스 에어'],
    ['CareSens Air 케어센스 에어 2', '케어센스 에어'],
    ['프리스타일 리브레 2세트', '프리스타일 리브레 2'], // two of the first 리브레?
    ['프리스타일 리브레 2+1', '프리스타일 리브레 2'],
    ['케어센스 에어 Pro', '바로잰 핏'],
    ['케어센스 에어 연속혈당측정기 2세대', '케어센스 에어'],
    ['바로잰 핏 플러스', '바로잰 핏'],
    ['아큐브 오아시스 원데이 30개', '아큐브 오아시스 6개'],
    ['아큐브 오아시스 콘택트렌즈 난시용', '아큐브 오아시스 콘택트렌즈'],
    ['데일리스 TOTAL 1 30개입', '알콘 TOTAL 30'],
    // One code, but something else in the titles disagrees.
    ['브라운 써모스캔7 IRT6525', '브라운 써모스캔7 IRT6520'], // name and code are registered for two products
    ['휴비딕 써모파인더 플러스 HFS-1000', '휴비딕 HFS-1000'],
    ['오므론 AB-1234', '시티즌 AB-1234'],
    ['체온계 FT-1000', '혈압계 FT-1000'],
    ['인바디 H30', '인바디 H30'],
    ['포낙 오데오 L90-R', '포낙 나이다 L90-R'],
    ['스타키 제네시스 AI 24', '스타키 이볼브 AI 24'],
    ['벨톤 AMZ1763 RIC 보청기', '벨톤 AMZ1763 BTE 보청기'],
    // Text that only looks like a model code, or several models at once.
    ['LUCKY 777 오므론 손목형 혈압계', 'LUCKY 777 오므론 팔뚝형 혈압계'],
    ['KF94 마스크 증정 오므론 손목 혈압계', 'KF94 마스크 증정 오므론 팔뚝 혈압계'],
    ['LG G7 스마트폰', '덱스콤 G7'],
    ['케어센스 에어 AB-88231', '케어센스 에어 CGM-ST-002'],
    ['HEM-7121J + HEM-7156 세트', 'HEM-7121J'],
    ['오므론 HEM-7121J 외 모음전', 'HEM-7121J'],
    ['오므론 자동혈압계', '오므론 자동혈압계'],
  ],
};

test('파이썬 판정 규칙과 같은 사례표에서 같은 결과를 낸다', () => {
  for (const [group, rows] of Object.entries(cases)) {
    for (const [left, right, expected] of rows) {
      assert.deepEqual(matchPair(entity('a', left), entity('b', right)), expected, `${group}: ${JSON.stringify([left, right])}`);
      assert.deepEqual(matchPair(entity('b', right), entity('a', left)), expected, `${group}: ${JSON.stringify([right, left])}`);
    }
  }
  const a = entity('a', 'ABC-123');
  assert.equal(matchPair(a, a), null);
  assert.equal(matchPair(a, { id: null, name: 'ABC-123' }), null);
});

for (const [verdict, rows] of Object.entries(pairs)) {
  test(`상품 제목 ${rows.length}쌍을 ${verdict}로 판정하고 좌우를 바꿔도 같다`, () => {
    for (const [left, right] of rows) {
      for (const [a, b] of [[left, right], [right, left]]) {
        const result = compareTitles(a, b, devices);
        assert.equal(result.verdict, verdict, `${a} | ${b} | ${result.reason}`);
        assert.deepEqual(Object.keys(result), ['verdict', 'left', 'right', 'reason']);
        assert.match(result.reason, /^[^\n]+다\.$/);
        assert.doesNotMatch(result.reason, /(?:같은|한) (?:제품|기기)입니다/);
        for (const [side, title] of [[result.left, a], [result.right, b]]) {
          assert.deepEqual(Object.keys(side), ['title', 'code', 'device', 'plate', 'licence']);
          assert.equal(side.title, title);
          if (side.code !== null) assert.ok(title.includes(side.code));
        }
      }
    }
  });
}

// Clear by themselves; only the other title of the pair makes these unknown.
const certain = new Set(['제허 23-690호', '가온 온열기', '라온 온열기', '오므론 AB-1234', '체온계 FT-1000']);

test('확실하지 않은 제목은 자기 자신과 비교해도 unknown이다', () => {
  for (const [title] of pairs.unknown.filter(([title]) => !certain.has(title))) {
    assert.equal(compareTitles(title, title, devices).verdict, 'unknown', title);
  }
  for (const title of ['케어센스 에어', '제허 23-690호', '오므론 HEM-7121J', '브라운 귀체온계 IRT6520 필터 21개 포함 무료배송']) {
    assert.match(compareTitles(title, title, devices).verdict, /^same_/, title);
  }
});

test('소모품 이름이 길게 되풀이돼도 0.1초 안에 끝난다', () => {
  const items = ['커프 / ', '커프 및 ', '커프, ', '커프 + ', '+커프', 'cover / ', 'cover ', 'filter 21 / ', '필터 21개 ', '시험지 (50매) ', '필터 포함 ',
    '커프 / 어댑터 / 파우치 / 케이스 / ', 'cover / case / filter / cuff / ', '사은품: 커프 ', '전용 '];
  compareTitles('HEM-7121J 커프', 'HEM-7121J', devices);
  for (const item of items) {
    const start = performance.now();
    assert.equal(compareTitles(`HEM-7121J ${item.repeat(300)}`.slice(0, 300), 'HEM-7121J', devices).verdict, 'unknown');
    assert.ok(performance.now() - start < 100, item);
  }
});

test('제목에 적힌 그대로의 코드와 등록된 이름을 돌려준다', () => {
  assert.deepEqual(compareTitles('케어센스 에어 연속혈당측정기 cgm st 002', '한독 바로잰핏', devices), {
    verdict: 'same_licence',
    left: { title: '케어센스 에어 연속혈당측정기 cgm st 002', code: 'cgm st 002', device: 'cgm-23-690', plate: '케어센스 에어', licence: '제허 23-690호' },
    right: { title: '한독 바로잰핏', code: null, device: 'cgm-23-690', plate: '바로잰 Fit', licence: '제허 23-690호' },
    reason: '허가번호 제허 23-690호가 같습니다. 모델명은 CGM-ST-002와 CGM-ST-003으로 다릅니다.',
  });
  assert.equal(compareTitles('ＨＥＭ－７１２１', 'HEM-7121J').left.code, 'ＨＥＭ－７１２１');
  assert.match(compareTitles('HEM-7121', 'HEM-7121J').reason, /‘HEM-7121’, ‘HEM-7121J’/);
  assert.match(compareTitles('HEM-7121J 메인보드', 'HEM-7121J').reason, /메인보드’/);
  assert.equal(compareTitles('아큐첵 인스턴트 S', '', devices).left.device, 'instant-s');
});

test('허가번호를 한 가지 모양으로 읽는다', () => {
  const same = {
    '제허 23-690호': ['제허 23-690 호', '제허23-690호', '제허 23-690', '제허　２３－６９０호', '제허 23 – 690호', '제허 23-690호'.normalize('NFD'),
      '케어센스 에어 (품목허가번호:제허 23-690호) 15일', '제허 23-690호, 제허23-690', '의료기기제허 23-690호환 패치'],
    '수허 18-52호': ['수허 18-52호', '수허18-52'],
    '체외 수허 18-52호': ['체외 수허 18-52호', '체외수허18-52호', '체외진단의료기기 체외 수허 18-52호'],
    '제인 10-213호': ['제인 10-213호'], '수인 22-4114호': ['수인22-4114호'], '제신 12-3호': ['제신 12-3 호'], '수신 12-3호': ['수신 12-3'],
    'D제인 25-4017호': ['D제인 25-4017호', 'd 제인25-4017'],
    '경인제신 13-280호': ['경인제신 13-280호', '경인 제신13-280', '신고번호:경인제신13-280 호'], '서울수신 14-2475호': ['서울 수신 14-2475 호'],
  };
  for (const [number, texts] of Object.entries(same)) {
    for (const text of texts) assert.equal(licenceNumber(text), number, text);
  }
  for (const text of ['', null, 42, '23-690호', '제허', '제허 23-690-1', '제허 23-690a', '제허 2023-690호', '제허 23-0690호', '제허 23-6901234호', '어제인 10-213',
    '블루투스 수신 10-20m', 'HEM-7121J', '제허 23-690호 / 수허 18-52호', '체외진단의료기기 수허 18-52호', `${'가'.repeat(290)} 제허 23-6901호`,
    '부산식약청 수신 14-2475 호', '대리점서울 수신 14-2475호', '인천 제신 13-280호']) {
    assert.equal(licenceNumber(text), null, String(text));
  }
});

test('허가번호를 양쪽에 채우고 어긋나면 이유를 밝힌다', () => {
  const read = (a, b) => compareTitles(a, b, devices);
  const typed = read('제허23-690', '한독 바로잰핏');
  assert.deepEqual(typed.left, { title: '제허23-690', code: null, device: null, plate: null, licence: '제허 23-690호' });
  assert.equal(typed.right.licence, '제허 23-690호');
  assert.equal(typed.reason, '허가번호 제허 23-690호가 같습니다. 모델명까지 같은지는 확인하지 못했습니다.');

  const contrary = read('케어센스 에어 수허 18-52호', '케어센스 에어');
  assert.deepEqual(contrary.left, { title: '케어센스 에어 수허 18-52호', code: null, device: null, plate: null, licence: '수허 18-52호' });
  assert.equal(contrary.reason, '첫 번째 제목에 적힌 허가번호 수허 18-52호가 ‘케어센스 에어’ 표기로 찾은 허가번호 제허 23-690호와 다릅니다.');

  assert.equal(read('체외 수허 18-52호', '수허 18-52호').reason, '허가번호가 체외 수허 18-52호와 수허 18-52호로 다릅니다.');
  assert.match(read('제허 23-690호 처음보는말', '제허 23-690호').reason, /‘처음보는말’/);
  assert.match(read('그린닥터 혈압계', '그린닥터').reason, /‘혈압’.*‘그린닥터’/);
  assert.equal(read('가온 온열기', '').left.licence, null);
  assert.equal(read('가온 온열기 제인 11-1호', '').left.licence, '제인 11-1호');
  assert.equal(read('케어센스 에어 제허 23-690호', '케어센스 에어').verdict, 'same_model');
});

test('이상한 입력에도 오류 없이 자료만 돌려준다', () => {
  const link = 'https://www.example.com/products/HEM-7121J?id=1';
  const script = '<script>alert("HEM-7121J")</script>';
  const odd = ['제허 '.repeat(50_000), '체외진단 '.repeat(50_000), undefined, null, 42, {}, Symbol('x'), Object.create(null), '', '   ', '\ud83d', '\u0301', link, script, '🎁👨‍👩‍👧', '$&', '\\', '('.repeat(500),
    ...['필터 ', '필터 1개 ', ' ', '+1', 'a-', 'a1', '가', '<a =', '사은품 : '].map(s => s.repeat(50_000))];
  const start = performance.now();
  for (const a of odd) {
    for (const b of [a, 'HEM-7121J']) {
      const result = compareTitles(a, b, devices);
      assert.equal(result.verdict, 'unknown');
      assert.equal(compareTitles(b, a, devices).verdict, 'unknown');
      assert.ok(result.left.title.length <= 300);
    }
    alignCodes(a, 'HEM-7121J');
  }
  assert.ok(performance.now() - start < 5000);
  assert.equal(compareTitles(link, link).left.code, null);
  assert.equal(compareTitles(script, 'x').left.title, script);
  assert.equal(compareTitles('HEM-7121J 🎁사은품 증정🎁', '★오므론★ HEM-7121J').verdict, 'same_model');
  for (const none of [undefined, null, []]) assert.equal(compareTitles('HEM-7121J', 'HEM7121J', none).verdict, 'same_model');
});

test('300자에서 잘린 코드를 짧은 모델로 읽지 않는다', () => {
  const title = `${'혈압계 '.repeat(73)}HEM-7121J`;
  assert.equal(title.slice(0, 300), title.slice(0, -1));
  const { verdict, left } = compareTitles(title, 'HEM-7121');
  assert.equal(verdict, 'unknown');
  assert.equal(left.code, null);
});

test('모델 코드에서 다른 글자만 표시한다', () => {
  const differing = (a, b) => alignCodes(a, b).filter(c => !c.same).map(c => [c.a, c.b]);
  assert.deepEqual(alignCodes('A-1', 'a 1B'), [
    { a: 'A', b: 'a', same: true }, { a: '1', b: '1', same: true }, { a: null, b: 'B', same: false }]);
  assert.deepEqual(differing('HEM-7121', 'HEM-7121J'), [[null, 'J']]);
  assert.deepEqual(differing('HEM 7121J', 'hem7121'), [['J', null]]);
  assert.deepEqual(differing('HEM-7121', 'HEM-7156T'), [['2', '5'], ['1', '6'], [null, 'T']]);
  assert.deepEqual(differing('HEM-J7121', 'HEM-7121'), [['J', null]]);
  assert.deepEqual(differing('CGM/ST/003', 'ＣＧＭ－ＳＴ－００３'), []);
  assert.deepEqual(alignCodes('', null), []);
});
