# 한 기기, 두 이름 · 동일 커밋 검증 기록

2027년 1월 2일 11시 18분 47초 KST 실시간 대조 시작 · 11시 25분 33초 KST 검증 후 상태 확인

**GitHub Actions 성공** · [실행 53234870209](https://github.com/dnwn0311/genrank-one-device/actions/runs/53234870209) · [실시간 대조 작업](https://github.com/dnwn0311/genrank-one-device/actions/runs/53234870209/job/164856342984) · [회귀 검사와 빌드](https://github.com/dnwn0311/genrank-one-device/actions/runs/53234870209/job/164856342797)

- [검증 브랜치 verify/genrank-trial-watch-20270102](https://github.com/dnwn0311/genrank-one-device/tree/verify/genrank-trial-watch-20270102)에 서비스 변경 288개와 검증용 파일 4개를 한 커밋으로 올렸다.
- [검증 커밋 a4933acd0f055e9d51e3daed9d192308981ab108](https://github.com/dnwn0311/genrank-one-device/commit/a4933acd0f055e9d51e3daed9d192308981ab108)을 두 작업에서 직접 체크아웃했다. 원격 브랜치, 실행을 발생시킨 커밋, 두 작업의 체크아웃, 검증 종료 시점의 커밋이 일치했다.
- [워크플로](https://github.com/dnwn0311/genrank-one-device/blob/a4933acd0f055e9d51e3daed9d192308981ab108/.github/workflows/verify-trial-watch.yml)는 이 브랜치의 최초 생성 시에만 동작한다. 저장소 읽기 권한만 사용하며 API 키는 실시간 대조 단계에서만 받는다. 배포·제출 단계가 없다.
- 원격 main은 전후 모두 [a8ff0c677ff4c8a4d3f83697c5dd42d9150035d1](https://github.com/dnwn0311/genrank-one-device/commit/a8ff0c677ff4c8a4d3f83697c5dd42d9150035d1)이었다. [공개 빌드](https://dnwn0311.github.io/genrank-one-device/build.txt)는 전후 모두 `2026-12-27 ac5be26f6a05cb4f0661ec203122b698f7a43e6fcfc790561bf4d87a3327d599`였고, 첫 화면 본문의 SHA-256도 `DF6835AA08A04E9A2EE80500BDED9F1F8BEF0BCCF581EA801D9CFED4EE104D32`로 같았다. 공개 사이트에 새 한 주 가리기 링크는 나타나지 않았다. 재제출하지 않았다.

## 4주 실시간 대조

[GenRank.com API](https://www.genrank.com/data/api) 완료 주 1회와 질문별 결과 52회가 모두 HTTP 200이었다. 로그에서 13개 질문 각각에 대해 2026년 12월 6·13·20·27일 시작 주가 한 번씩 나왔는지 확인했다. [대조 코드](https://github.com/dnwn0311/genrank-one-device/blob/a4933acd0f055e9d51e3daed9d192308981ab108/.github/scripts/verify_trial_live.py)는 저장된 질문과 분류, 측정 주, AI, 상태, 방법 버전, 등록명 수, 연결된 항목의 등록명·ID·슬러그·순위·기기와 허가 자료 대응을 확인했다.

| 대상 | AI 응답 | 허가 자료에 연결된 등록명 관찰 | 대조 |
|---|---:|---:|---|
| 혈압계 질문 1개 | 24 | 61/90회 | 일치 |
| 혈압계 포함 13개 질문 | 312 | 867/1,525회 | 일치 |

저장하지 않은 전체 답변 원문은 대조 대상에 포함되지 않는다. 허가 자료와 연결되지 않은 등록명은 개별 항목을 비교할 수 없어 총수에 반영했다. 저장된 답변과 허가 자료의 파일 체크섬은 실행 전후 같았다. 실시간 응답은 메모리에서만 계산했다.

## 한 주 가리기와 다중 추적

[독립 검산](https://github.com/dnwn0311/genrank-one-device/blob/a4933acd0f055e9d51e3daed9d192308981ab108/.github/scripts/verify_trial.py)은 앞 3주 주별 집합의 교집합과 가능한 관찰 조합을 계산해 서비스의 선정 결과 및 화면의 36개 모델별 근거를 대조했다. [서비스 계산](https://github.com/dnwn0311/genrank-one-device/blob/a4933acd0f055e9d51e3daed9d192308981ab108/preregister.py)에 13개 질문의 새 응답을 넣고 다시 계산한 결과도 저장본과 일치했다.

| 4주차 확인 범위 | 확인 모델 | 비율 |
|---|---:|---:|
| 같은 질문·AI | 29/36 | 80.6% |
| 같은 질문·모든 AI | 33/36 | 91.7% |
| 모든 질문·AI | 34/36 | 94.4% |

첫 기준과 마지막 기준의 차이는 5/36으로, 반올림 전 수치 기준 13.9%p다. 전체에서 찾지 못한 두 모델 중 GENESIS AI 20 IIC NW는 고정 답변의 등록명 8개 중 허가 자료와 연결된 이름이 없어 예상 판정을 보류했다. 연결된 표본의 미확인을 실제 미언급으로 간주하지 않는다.

[다중 추적 검산](https://github.com/dnwn0311/genrank-one-device/blob/a4933acd0f055e9d51e3daed9d192308981ab108/.github/scripts/verify_watch.mjs)은 브라우저에서 쓰는 저장·비교·CSV 모듈에 12월 20일 기준을 적용했다. 12월 27일 측정에서 유지 29개, 변동 6개(다른 답변에만 5개, 연결 표본 미확인 1개), 보류 1개다. 36행 21열 CSV도 확인했다. 12월 27일부터 새로 추적하면 2027년 1월 3일 주의 실제 자료가 없어 36개 모두 대기다.

회귀 검사에서는 Python 343건, Node 161건이 통과했다. 시험 자료와 미생성 등록 색인으로 3건이 생략됐다. 실제 저장본의 한 주 가리기 검사 9건과 추적 모듈 검사 14건은 별도 작업에서 모두 통과했다. 400쪽을 임시 폴더에 빌드했다.

## Actions 로그 발췌

실행 기록에서 요청 결과와 검산 관련 행만 남겼다. 시각 접두어와 작업 제어 문구는 제외했다.

```text
Verified checkout a4933acd0f055e9d51e3daed9d192308981ab108
GenRank.com · 2027-01-02 02:18:45 UTC
대조 후 후보 수 · 5 → 2 → 1
Ran 9 tests in 0.079s
같은 질문·AI 29/36 · 같은 질문 33/36 · 전체 34/36 · 차이 5/36 (13.9%p)
다른 답변에만 5개 · 연결 표본 미확인 2개 · 그중 연결 0/8인 1개는 예상 판정 보류
연결 0개인 모델 제외 시 29/35 → 34/35 · 네 주 같은 ID 유지 27개
혈압계 HBP-1500 · 네이버 AI탭 2·3·2위 → 네이버 AI탭 2위
혈압계 HEM-7142T2 · 네이버 AI탭 3·1·4위 → 네이버 AI탭 5위
혈압계 HEM-7180 · 네이버 AI탭 1·2·5위 → Gemini 3위
한 주 가리기 검산 일치 · 저장 질문 13개 · AI 6곳 · 36개 모델 · 29 → 33 → 34개
재등장 검산 일치 · 저장 질문 13개 · 3구간 · AI 6곳 · CSV 24종 각 31열
# tests 14
# pass 14
# fail 0
# skipped 0
다중 추적 검산 일치 · 12/20 기준 재생 · 유지 29 · 변동 6 · 연결 0개로 보류 1 · CSV 36행 21열
12/27 기준 · 다음 판정 대상 2027-01-03 · 36개 대기 · 새 주 자료 미사용
data/answers.json: OK
data/licences.json: OK
GenRank.com · 2027-01-02 02:18:47 UTC
GET /api/v2/runs?language=ko&scope=national&weeks=26 · HTTP 200
GET /api/v2/questions/blood-pressure-monitors-seniors-ko/results?language=ko&week=2026-12-06 · HTTP 200
GET /api/v2/questions/blood-pressure-monitors-seniors-ko/results?language=ko&week=2026-12-13 · HTTP 200
GET /api/v2/questions/blood-pressure-monitors-seniors-ko/results?language=ko&week=2026-12-20 · HTTP 200
GET /api/v2/questions/blood-pressure-monitors-seniors-ko/results?language=ko&week=2026-12-27 · HTTP 200
혈압계 실시간 일치 · 4주 · AI 응답 24건 · 허가 연결 61/90회
질문 대조 완료 1/13 · blood-pressure-monitors-seniors-ko · AI 응답 24건
GET /api/v2/questions/baby-feeding-best-breast-pump/results?language=ko&week=2026-12-06 · HTTP 200
GET /api/v2/questions/baby-feeding-best-breast-pump/results?language=ko&week=2026-12-13 · HTTP 200
GET /api/v2/questions/baby-feeding-best-breast-pump/results?language=ko&week=2026-12-20 · HTTP 200
GET /api/v2/questions/baby-feeding-best-breast-pump/results?language=ko&week=2026-12-27 · HTTP 200
질문 대조 완료 2/13 · baby-feeding-best-breast-pump · AI 응답 24건
GET /api/v2/questions/breast-pumps-working-mothers-ko/results?language=ko&week=2026-12-06 · HTTP 200
GET /api/v2/questions/breast-pumps-working-mothers-ko/results?language=ko&week=2026-12-13 · HTTP 200
GET /api/v2/questions/breast-pumps-working-mothers-ko/results?language=ko&week=2026-12-20 · HTTP 200
GET /api/v2/questions/breast-pumps-working-mothers-ko/results?language=ko&week=2026-12-27 · HTTP 200
질문 대조 완료 3/13 · breast-pumps-working-mothers-ko · AI 응답 24건
GET /api/v2/questions/health-contacts-best-general-2/results?language=ko&week=2026-12-06 · HTTP 200
GET /api/v2/questions/health-contacts-best-general-2/results?language=ko&week=2026-12-13 · HTTP 200
GET /api/v2/questions/health-contacts-best-general-2/results?language=ko&week=2026-12-20 · HTTP 200
GET /api/v2/questions/health-contacts-best-general-2/results?language=ko&week=2026-12-27 · HTTP 200
질문 대조 완료 4/13 · health-contacts-best-general-2 · AI 응답 24건
GET /api/v2/questions/health-contacts-transactional-general/results?language=ko&week=2026-12-06 · HTTP 200
GET /api/v2/questions/health-contacts-transactional-general/results?language=ko&week=2026-12-13 · HTTP 200
GET /api/v2/questions/health-contacts-transactional-general/results?language=ko&week=2026-12-20 · HTTP 200
GET /api/v2/questions/health-contacts-transactional-general/results?language=ko&week=2026-12-27 · HTTP 200
질문 대조 완료 5/13 · health-contacts-transactional-general · AI 응답 24건
GET /api/v2/questions/health-hearing-best-general-3/results?language=ko&week=2026-12-06 · HTTP 200
GET /api/v2/questions/health-hearing-best-general-3/results?language=ko&week=2026-12-13 · HTTP 200
GET /api/v2/questions/health-hearing-best-general-3/results?language=ko&week=2026-12-20 · HTTP 200
GET /api/v2/questions/health-hearing-best-general-3/results?language=ko&week=2026-12-27 · HTTP 200
질문 대조 완료 6/13 · health-hearing-best-general-3 · AI 응답 24건
GET /api/v2/questions/health-hearing-transactional-general/results?language=ko&week=2026-12-06 · HTTP 200
GET /api/v2/questions/health-hearing-transactional-general/results?language=ko&week=2026-12-13 · HTTP 200
GET /api/v2/questions/health-hearing-transactional-general/results?language=ko&week=2026-12-20 · HTTP 200
GET /api/v2/questions/health-hearing-transactional-general/results?language=ko&week=2026-12-27 · HTTP 200
질문 대조 완료 7/13 · health-hearing-transactional-general · AI 응답 24건
GET /api/v2/questions/health-massage-best-thermal-massage/results?language=ko&week=2026-12-06 · HTTP 200
GET /api/v2/questions/health-massage-best-thermal-massage/results?language=ko&week=2026-12-13 · HTTP 200
GET /api/v2/questions/health-massage-best-thermal-massage/results?language=ko&week=2026-12-20 · HTTP 200
GET /api/v2/questions/health-massage-best-thermal-massage/results?language=ko&week=2026-12-27 · HTTP 200
질문 대조 완료 8/13 · health-massage-best-thermal-massage · AI 응답 24건
GET /api/v2/questions/health-monitors-best-glucose/results?language=ko&week=2026-12-06 · HTTP 200
GET /api/v2/questions/health-monitors-best-glucose/results?language=ko&week=2026-12-13 · HTTP 200
GET /api/v2/questions/health-monitors-best-glucose/results?language=ko&week=2026-12-20 · HTTP 200
GET /api/v2/questions/health-monitors-best-glucose/results?language=ko&week=2026-12-27 · HTTP 200
질문 대조 완료 9/13 · health-monitors-best-glucose · AI 응답 24건
GET /api/v2/questions/health-monitors-best-glucose-2/results?language=ko&week=2026-12-06 · HTTP 200
GET /api/v2/questions/health-monitors-best-glucose-2/results?language=ko&week=2026-12-13 · HTTP 200
GET /api/v2/questions/health-monitors-best-glucose-2/results?language=ko&week=2026-12-20 · HTTP 200
GET /api/v2/questions/health-monitors-best-glucose-2/results?language=ko&week=2026-12-27 · HTTP 200
질문 대조 완료 10/13 · health-monitors-best-glucose-2 · AI 응답 24건
GET /api/v2/questions/health-monitors-best-thermometer/results?language=ko&week=2026-12-06 · HTTP 200
GET /api/v2/questions/health-monitors-best-thermometer/results?language=ko&week=2026-12-13 · HTTP 200
GET /api/v2/questions/health-monitors-best-thermometer/results?language=ko&week=2026-12-20 · HTTP 200
GET /api/v2/questions/health-monitors-best-thermometer/results?language=ko&week=2026-12-27 · HTTP 200
질문 대조 완료 11/13 · health-monitors-best-thermometer · AI 응답 24건
GET /api/v2/questions/health-vision-best-color-lens/results?language=ko&week=2026-12-06 · HTTP 200
GET /api/v2/questions/health-vision-best-color-lens/results?language=ko&week=2026-12-13 · HTTP 200
GET /api/v2/questions/health-vision-best-color-lens/results?language=ko&week=2026-12-20 · HTTP 200
GET /api/v2/questions/health-vision-best-color-lens/results?language=ko&week=2026-12-27 · HTTP 200
질문 대조 완료 12/13 · health-vision-best-color-lens · AI 응답 24건
GET /api/v2/questions/health-vision-best-contact-lens/results?language=ko&week=2026-12-06 · HTTP 200
GET /api/v2/questions/health-vision-best-contact-lens/results?language=ko&week=2026-12-13 · HTTP 200
GET /api/v2/questions/health-vision-best-contact-lens/results?language=ko&week=2026-12-20 · HTTP 200
GET /api/v2/questions/health-vision-best-contact-lens/results?language=ko&week=2026-12-27 · HTTP 200
질문 대조 완료 13/13 · health-vision-best-contact-lens · AI 응답 24건
전체 실시간 일치 · 13개 질문 × 4주 × AI 6곳 · 응답 312건 · 허가 연결 867/1525회
대조 후 후보 수 · 5 → 2 → 1
실시간 재검산 일치 · 36개 모델 · 29 → 33 → 34개 · 차이 13.9%p
data/answers.json: OK
data/licences.json: OK
Verified read-only inputs at a4933acd0f055e9d51e3daed9d192308981ab108
```
