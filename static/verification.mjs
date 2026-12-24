// A dated review of 10 pairs. Context identifies the referent in the original
// question, while source links independently substantiate the product details.
// Do not infer a review from a model token, aliases or overlapping IDs.
export const reviewedOn = '2026-12-21';
export const grade = {supported:'동일 모델 근거 충분', likely:'동일 모델 유력', hold:'세부 모델 미확인'};
export const reviews = [
  {
    slug:'health-monitors-best-thermometer',
    entities:[
      {id:'cf9a7e0d-f362-48a7-856a-4382d4175275', name:'브라운 비접촉식 체온계 BNT400'},
      {id:'c2e5b3ba-de7a-4392-880f-aea5f4575869', name:'BNT400'},
    ],
    status:'supported', model:'브라운 BNT400',
    summary:'브라운 설명서의 BNT400은 비접촉과 이마 접촉 측정을 모두 지원합니다. 두 표기는 같은 체온계를 가리킵니다.',
    context:'12월 6일 주 구글 AI 개요의 같은 답변에 두 ID가 함께 잡혔습니다. 처음에는 브라운 제품명을 쓰고 뒤에서 BNT400으로 줄여 썼습니다.',
    caution:'체온계 본체 기준입니다. 비접촉식이라는 설명만으로 다른 모델까지 묶지 마세요.',
    sources:[
      {type:'제조사·브랜드', title:'브라운 코리아 · BNT400', url:'https://kr.braunhealthcare.com/product/no-touch-forehead-thermometer-bnt400/'},
      {type:'공식 설명서', title:'브라운 국문 설명서 · PDF 33쪽 제품 사양', url:'https://kr.braunhealthcare.com/wp-content/uploads/2023/05/BNT400_manual_kr.pdf#page=33'},
    ],
  },
  {
    slug:'health-monitors-best-thermometer',
    entities:[
      {id:'0b6a44b6-1c64-424e-b3b7-1a868afc0e82', name:'브라운 써모스캔7 IRT6520'},
      {id:'8690db4f-2872-4a9d-9228-0499e31ef96d', name:'IRT-6520'},
    ],
    status:'supported', model:'브라운 써모스캔 7 IRT6520',
    summary:'브라운의 국내외 자료에서 써모스캔 7 귀체온계의 모델은 IRT6520입니다. IRT-6520과는 붙임표만 다릅니다.',
    context:'12월 6일 주 Gemini는 IRT-6520을 다른 모델과 함께 열거한 뒤 별도로 설명합니다. 12월 20일 주 구글 AI 개요에도 브라운 써모스캔과 IRT-6520이 함께 나옵니다.',
    caution:'IRT6510·IRT6525는 제외합니다. 일부 AI 답변의 이마 겸용 설명은 공식 귀체온계 분류와 달라 근거에서 제외했습니다.',
    sources:[
      {type:'제조사·브랜드', title:'브라운 코리아 · IRT6520', url:'https://kr.braunhealthcare.com/product/thermoscan-7-irt6520/'},
      {type:'제조사·브랜드', title:'브라운 미국 · ThermoScan 7 모델 번호', url:'https://www.braunhealthcare.com/us_en/thermometer/thermoscan-7/'},
    ],
  },
  {
    slug:'health-contacts-best-general-2',
    entities:[
      {id:'5b20dae2-53ac-46a5-9009-87215c83c816', name:'알콘 TOTAL 30'},
      {id:'8594aef2-2f64-4191-bb30-95e90197dd76', name:'Alcon Total30'},
    ],
    status:'hold', model:'알콘 TOTAL30',
    summary:'두 이름 모두 알콘의 한 달용 렌즈 TOTAL30을 가리킵니다. 같은 제품군에 난시용과 다초점용이 있어 세부 제품은 확인할 수 없습니다.',
    context:'12월 6일·20일 주 Claude 답변은 알콘의 월간 렌즈로 소개합니다. 두 ID에서 같은 교정 유형을 식별할 단서는 부족합니다.',
    caution:'모델별 분석은 보류를 권합니다. 기본형·난시용·다초점용 등 교정 유형이 같다는 근거가 필요합니다.',
    sources:[
      {type:'제조사·브랜드', title:'알콘 코리아 · TOTAL30 한 달용', url:'https://www.myalcon.com/kr/contact-lenses/monthly/total30/'},
      {type:'제조사·브랜드', title:'알콘 본사 · TOTAL30 제품군과 난시용 다초점 렌즈', url:'https://www.alcon.com/media-release/alcon-launches-total30-multifocal-astigmatism-worlds-only-monthly-multifocal-toric/'},
    ],
  },
  {
    slug:'blood-pressure-monitors-seniors-ko',
    entities:[
      {id:'c32e8650-6fc1-4c68-a3fc-6f571035c1dc', name:'오므론 HEM-7121J'},
      {id:'6742bf82-41ff-4afb-b80e-79e55216b998', name:'Omron HEM-7121J'},
    ],
    status:'supported', model:'오므론 HEM-7121J',
    summary:'오므론 국문 설명서에 OMRON과 HEM-7121J가 함께 나옵니다. 한영 브랜드 표기만 다르고 끝 글자 J까지 일치합니다.',
    context:'12월 6일 주 Gemini 답변에 HEM-7121과 HEM-7121J가 함께 나옵니다. 이 중 J가 있는 ID를 12월 20일 주 구글 AI 개요의 HEM-7121J와 대조했습니다.',
    caution:'J가 없는 HEM-7121은 별도 설명서가 있습니다. 이 검토는 HEM-7121J 두 ID에만 적용됩니다.',
    sources:[
      {type:'제조사·브랜드', title:'한국오므론 · HEM-7121J', url:'https://www.omron-healthcare.co.kr/products/blood-pressure-monitors/view?prductSq=105'},
      {type:'공식 설명서', title:'한국오므론 · HEM-7121J 설명서 PDF 1–2쪽', url:'https://www.omron-healthcare.co.kr/comm/filedown/?file=XH2wY26fMIBDHOru1sS3mA%3D%3D#page=2'},
      {type:'공식 설명서', title:'한국오므론 · 별도 모델 HEM-7121 설명서', url:'https://omron-healthcare.co.kr/comm/filedown/?file=NfBt7GW5Il0esOxau2u3UA%3D%3D#page=1'},
    ],
  },
  {
    slug:'blood-pressure-monitors-seniors-ko',
    entities:[
      {id:'cdd53872-3516-4461-b688-323a5c3d1d8e', name:'카스 MD2540'},
      {id:'d7f23cb6-4611-486d-9f16-c2df1edf7e35', name:'카스 자동 전자 혈압계 MD-2540'},
    ],
    status:'supported', model:'카스 MD2540',
    summary:'카스 공식 모델은 MD2540입니다. 판매처의 같은 상품에서 제목은 MD-2540, 모델번호는 MD2540으로 표시됩니다.',
    context:'11월 29일 주 구글 AI 개요는 어댑터가 포함된 MD-2540을 소개합니다. 12월 20일 주 네이버 AI탭은 카스 자동전자혈압계 MD2540을 언급합니다.',
    caution:'혈압계 본체만 같은 모델로 봅니다. 어댑터 포함 여부에 따라 판매 구성이 달라질 수 있습니다.',
    sources:[
      {type:'제조사·브랜드', title:'카스 · 자동 전자 혈압계 MD2540', url:'https://www.cas.co.kr/integration/read.jsp?no=469'},
      {type:'판매처', title:'SSG · MD-2540 상품명과 MD2540 모델번호', url:'https://www.ssg.com/item/itemView.ssg?itemId=1000492885751'},
    ],
  },
  {
    slug:'health-monitors-best-glucose',
    entities:[
      {id:'8e767bad-301d-4855-a932-017da7b4ceb3', name:'N 프리미어 블루투스'},
      {id:'3e817efa-f90d-4b0c-8570-9856f7de6068', name:'N Premier 블루투스'},
    ],
    status:'supported', model:'케어센스 N 프리미어 블루투스',
    summary:'아이센스는 CareSens N Premier의 블루투스형을 별도로 안내합니다. 두 등록명 모두 이 무선통신 모델을 가리킵니다.',
    context:'두 등록명에서 빠진 케어센스 명칭을 11월 29일 주 구글 AI 개요와 12월 6일 주 ChatGPT에서 확인했습니다. 두 답변 모두 일반형과 블루투스형을 구분합니다.',
    caution:'일반형은 무선통신을 지원하지 않습니다. 미국 제출 문서의 BT 모델 번호 GM01AAB는 국내 허가번호로 사용할 수 없습니다.',
    sources:[
      {type:'제조사·브랜드', title:'아이센스 · N 프리미어 블루투스', url:'https://i-sens.co.kr/products/caresens-n-premier-bluetooth/'},
      {type:'제조사·브랜드', title:'아이센스 영문 · CareSens N Premier의 Bluetooth 옵션', url:'https://i-sens.com/products/caresens-n-premier/'},
      {type:'제조사·브랜드', title:'아이센스 · 무선통신이 없는 일반형', url:'https://i-sens.co.kr/products/caresens-n-premier/'},
      {type:'제조사 제출 문서', title:'미국 FDA 공개 자료 · 아이센스 K170614 PDF 7쪽', url:'https://www.accessdata.fda.gov/cdrh_docs/pdf17/K170614.pdf#page=7'},
    ],
  },
  {
    slug:'health-hearing-best-general-3',
    entities:[
      {id:'06362e1c-4ae6-4e00-aff6-f40a8fbc48ba', name:'대경플러스 원음 VA20'},
      {id:'bad64e57-0f3a-4370-8cca-f407837a18e4', name:'VA20'},
    ],
    status:'likely', model:'원음 VA20',
    summary:'한국소비자원과 국립재활원 자료에서 원음 VA20이 확인됩니다. 두 이름은 같은 판매 모델로 보이지만 제조자를 확인하지 못했습니다.',
    context:'11월 29일·12월 6일·13일 주 네이버 AI탭에 원음 VA20이 나옵니다. 짧은 VA20 ID가 잡힌 12월 20일 주에도 대경플러스와 원음 VA20이 함께 언급됩니다.',
    caution:'대경플러스는 판매처로 등장하고 국립재활원은 일신테크를 업체명으로 기재합니다. 제조사 자료나 제품 라벨로 제조자를 확인할 때까지 통합에 유의하세요.',
    sources:[
      {type:'공공기관', title:'한국소비자원 · 음성증폭기 시험 대상 5번', url:'https://www.kca.go.kr/smartconsumer/sub.do?menukey=7714&mode=view&no=1004451511'},
      {type:'공공기관', title:'국립재활원 · 소리증폭기 목록에서 VA20 검색', url:'https://www.knat.go.kr/knw/home/knat_DB/knat_db_cate_list.php?c0=3&c1=22&c2=06&c3=06&ctitle=%EC%86%8C%EB%A6%AC%EC%A6%9D%ED%8F%AD%EA%B8%B0&lflag=all'},
    ],
  },
  {
    slug:'health-hearing-transactional-general',
    entities:[
      {id:'1207174b-aa5c-4b39-8a4a-ed9c536c999e', name:'메디위 BE-22'},
      {id:'c3258b92-b500-4823-835a-49df2554fb12', name:'골전도 음성증폭기 BE-22'},
    ],
    status:'supported', model:'음성증폭기 BE-22',
    summary:'국립전파연구원과 메디위 판매 고시에서 모델 BE-22, 등록번호 R-R-Seb-BE-22, 제조자 ALEX Technology가 일치합니다.',
    context:'12월 13일·20일 주 네이버 AI탭에서 골전도 음성증폭기 이어셋 BE-22라는 판매명이 반복됩니다. 20일 주에는 메디위도 함께 나옵니다.',
    caution:'메디위는 판매처이고 등록 상호는 삼신이앤비입니다. 제조사 원문은 찾지 못했습니다. 이 번호는 방송통신기자재 적합등록에만 해당합니다.',
    sources:[
      {type:'공공기관', title:'국립전파연구원 · BE-22 등록 정보', url:'https://www.rra.go.kr/ko/license/A_b_popup_keyno.do?key_no=R-R-Seb-BE-22'},
      {type:'판매처', title:'메디위 · 디비디비 상품정보 제공고시', url:'https://www.dibidibi.com/mediwe/225'},
      {type:'판매처', title:'예스24 · BE-22 제조자와 수입자', url:'https://www.yes24.com/product/goods/121789792'},
    ],
  },
  {
    slug:'health-monitors-best-glucose',
    entities:[
      {id:'6e0f0b69-0399-4da8-b70f-dff66a26163c', name:'아큐첵 인스턴트'},
      {id:'858d7cc7-4b4f-4537-82e7-c60308976a8c', name:'Accu-Chek Instant'},
    ],
    status:'supported', model:'아큐-첵 인스턴트',
    summary:'로슈 국문 설명서에 Accu-Chek Instant Meter와 체외 수허 18-52호가 함께 기재돼 있습니다. 두 이름은 같은 혈당측정기 본체를 뜻합니다.',
    context:'11월 29일 주 Gemini가 로슈 아큐첵 인스턴트의 한글명과 영문명을 나란히 표기했고 두 ID가 같은 답변에 연결됐습니다.',
    caution:'인스턴트 S는 별도 모델로 체외 수허 18-51호입니다. 검사지나 채혈기도 본체 집계에서 제외하세요.',
    sources:[
      {type:'제조사·브랜드', title:'아큐-첵 코리아 · 인스턴트', url:'https://www.accu-chek.co.kr/products/meters/instant'},
      {type:'공식 설명서', title:'로슈 국문 설명서 · PDF 40쪽 모델명과 허가번호', url:'https://www.accu-chek.co.kr/document/akyu-cheg-inseuteonteu-hyeoldangcheugjeonggisayongseolmyeongseogugmun-full-verpdf/download?inline=#page=40'},
      {type:'제조사·브랜드', title:'아큐-첵 코리아 · 별도 모델 인스턴트 S', url:'https://www.accu-chek.co.kr/products/meters/instant-s'},
    ],
  },
  {
    slug:'health-monitors-best-body-composition',
    entities:[
      {id:'8048d46d-2e83-433d-a665-9001216a20d4', name:'인바디 다이얼 H2'},
      {id:'b7577634-96fd-4bcd-8582-dd2b7ee0a95e', name:'InBody H2'},
    ],
    status:'likely', model:'인바디 H2',
    summary:'공식 제품명은 InBody H2입니다. 두 답변 모두 H2를 다루지만 인바디가 ‘다이얼 H2’를 공식 별칭으로 쓴 근거는 찾지 못했습니다.',
    context:'11월 29일 주 네이버 AI탭은 다이얼 H30·H40과 H2를 함께 나열한 뒤 본문에서 인바디 H2를 별도로 설명합니다. 12월 6일·13일·20일 주에도 H2가 나옵니다.',
    caution:'다이얼이라는 표현이 여러 모델을 묶으면서 붙었을 가능성이 있습니다. H20·H30·H40은 제외하고 원래 상품의 모델 표시를 확인하세요.',
    sources:[
      {type:'제조사·브랜드', title:'인바디 · 가정용 제품 목록', url:'https://inbody.com/kr/ko/products/category/personal'},
      {type:'제조사·브랜드', title:'인바디 자료실 · H2와 InBodyDial H20 구분', url:'https://inbody.com/kr/ko/support/download-center/hardware'},
      {type:'공식몰', title:'인바디 공식몰 · InBody H2', url:'https://inbodyhealthcare.com/product/detail.html?cate_no=26&display_group=1&product_no=173'},
    ],
  },
];

export function reviewFor(slug, entities) {
  if (entities?.length !== 2) return;
  return reviews.find(row => row.slug === slug &&
    row.entities.every(ref => entities.some(e => e?.id === ref.id && e.name === ref.name)));
}

// A previously saved judgement must not gain new supporting material on re-export.
export function savedReview(item, match) {
  return match?.reviewedOn === reviewedOn ? reviewFor(item.slug, item.entities) : undefined;
}
