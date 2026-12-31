# 한 기기, 두 이름

의료 AI 연구자가 주간 평가 세트를 만들 때, 이미 나온 의료기기가 새 이름으로 들어오는지 확인합니다. 12월 20일 후보 20개 중 같은 ID로 다시 나온 기기는 7개였습니다. 허가번호와 모델명까지 대조하자 [다른 이름으로 돌아온 보청기](#지난주-후보가-다음-주에도-나왔을까) 1개를 더 찾아 **8개**를 확인했습니다.

**이 8개 중 7개는 다음 주에 AI 한 곳에서만 나왔습니다.** [AI 한 곳을 빼면 어떤 기기를 다시 확인해야 할까](#ai-한-곳을-빼면-어떤-기기를-다시-확인해야-할까)에서 후보를 고정하고 추가 검토가 필요한 기기와 답변을 추립니다.

**AI별 재등장 검증 버전** · [이번 브랜치의 GitHub Actions](https://github.com/dnwn0311/genrank-one-device/actions?query=branch%3Averify%2Fgenrank-bp-ai-follow-20261231)에서 실행 상태와 커밋을 확인할 수 있습니다. [GenRank.com 인증 GET 요청](genrank_api.py#L32-L41)으로 혈압계 4주를 대조합니다. 별도로 [저장 자료 검산](.github/scripts/verify_follow.py)은 질문 13개에서 AI별 재등장을 다시 세고, 화면과 같은 코드로 세 구간의 CSV 24종을 검사합니다. 이 검산은 해당 버전에서 키 없이 `python -B -X utf8 .github/scripts/verify_follow.py`로 실행할 수 있습니다. Node.js도 필요합니다.

### 이전 재등장 추적 버전의 API 실행 기록

[실제 API 전송 코드](https://github.com/dnwn0311/genrank-one-device/blob/7e7a1ac3b9543a37b0c36afbfc44e781433e0563/genrank_api.py#L32-L41) · [GitHub Actions 성공 기록](https://github.com/dnwn0311/genrank-one-device/actions/runs/52887281110) · [검증 커밋 7e7a1ac](https://github.com/dnwn0311/genrank-one-device/commit/7e7a1ac3b9543a37b0c36afbfc44e781433e0563) · [검증 화면](docs/api-follow-verification-20261231.png)

| 같은 커밋에서 확인한 두 가지 | 사용한 자료 | 검증 결과 |
|---|---|---|
| [GenRank.com API 실제 호출](#genrankcom-api-실제-호출-검증) | 실행 당시 새로 조회한 혈압계 질문 1개 | GET 5건 모두 HTTP 200 · 4주간 AI 응답 24/24건의 저장값 일치 |
| [다음 주 재등장 추적](#지난주-후보가-다음-주에도-나왔을까) | 저장된 13개 질문 | 세 구간의 후보 수와 판정별 집계 일치 · 후보 ID 중복 없음 |

2026년 12월 31일 11시 34분 31초 KST에 API 대조를 시작했습니다. [검증 작업](https://github.com/dnwn0311/genrank-one-device/blob/7e7a1ac3b9543a37b0c36afbfc44e781433e0563/.github/workflows/verify-qualification.yml#L16-L73)은 실행한 코드와 GitHub에 올린 커밋이 같은지 먼저 확인했습니다. [원본 작업 로그](https://github.com/dnwn0311/genrank-one-device/actions/runs/52887281110/job/163730452914)와 [로그 발췌](docs/genrank-run-52887281110.txt)의 `Verified checkout`에서 커밋 번호를 대조할 수 있습니다.

<details><summary>API 대조와 재등장 검산을 한 화면에서 보기</summary>

![혈압계 4주 응답 24건 일치와 별도 저장 자료에서 확인한 세 구간의 재등장 결과](docs/api-follow-verification-20261231.png)

검증한 코드는 `7e7a1ac`입니다. 이 설명과 화면은 실행을 마친 뒤 결과를 연결한 것입니다. 이후 저장 자료나 추적 코드가 달라지면 화면에서 당시 결과와 현재 계산을 구분합니다.
</details>

## GenRank.com API 실제 호출 검증

서버는 `GENRANK_API_KEY`로 인증합니다. 아래는 [genrank_api.py의 실제 전송 부분](https://github.com/dnwn0311/genrank-one-device/blob/7e7a1ac3b9543a37b0c36afbfc44e781433e0563/genrank_api.py#L32-L41)입니다. 주간 수집과 검증이 같은 함수를 사용합니다.

```python
conn.request("GET", url, headers={
    "Authorization": "Bearer " + key, "Accept": "application/json",
})
res = conn.getresponse()
```

1. `GET https://www.genrank.com/api/v2/runs`로 완료된 주를 찾았습니다. [수집 코드](https://github.com/dnwn0311/genrank-one-device/blob/7e7a1ac3b9543a37b0c36afbfc44e781433e0563/collect.py#L144-L174)가 `GET /api/v2/questions/blood-pressure-monitors-seniors-ko/results`를 주별로 한 번씩 호출했습니다.
2. [대조 코드](https://github.com/dnwn0311/genrank-one-device/blob/7e7a1ac3b9543a37b0c36afbfc44e781433e0563/verify_genrank.py#L120-L138)가 새로 받은 혈압계 답변을 [저장 응답](https://github.com/dnwn0311/genrank-one-device/blob/7e7a1ac3b9543a37b0c36afbfc44e781433e0563/data/answers.json)과 비교했습니다. 실행 후 저장 응답과 [허가 자료](https://github.com/dnwn0311/genrank-one-device/blob/7e7a1ac3b9543a37b0c36afbfc44e781433e0563/data/licences.json) 파일이 그대로인지 확인했습니다.
3. [평가 후보 계산](https://github.com/dnwn0311/genrank-one-device/blob/7e7a1ac3b9543a37b0c36afbfc44e781433e0563/split_sensitivity.py)에 새 혈압계 응답과 다른 12개 질문의 저장 자료를 넣었습니다. 네이버 AI탭을 제외하면 후보는 5개입니다. 12월 13일 답변에서 이미 나온 ID 3개, 20일 답변에서 1개를 더 찾아 제외하면 **5개 → 2개 → 1개**가 됩니다.

| ‘어르신에게 좋은 혈압계는?’ 측정 주 | 12월 6일 | 12월 13일 | 12월 20일 | 12월 27일 |
|---|---:|---:|---:|---:|
| 저장값이 일치한 응답 / 전체 | 6/6 | 6/6 | 6/6 | 6/6 |
| 허가 자료에 연결된 등록명 / 전체 | 17/20 | 13/19 | 14/24 | 17/27 |

질문과 분류, AI별 측정 주·상태·방법론 버전·고유 ID 수를 비교했습니다. 등록명 90회 중 허가 자료에 연결한 61회는 ID·이름·슬러그·순위와 연결 정보까지 확인했고 나머지 29회는 건수만 비교했습니다. 답변 원문과 인용은 비교하지 않았습니다.

## 지난주 후보가 다음 주에도 나왔을까

새 후보 목록에서는 직전 주의 ID가 빠집니다. 두 주의 새 후보 목록만 비교하면 같은 ID로 다시 나온 기기를 놓칩니다. [추적 코드](https://github.com/dnwn0311/genrank-one-device/blob/7e7a1ac3b9543a37b0c36afbfc44e781433e0563/split_followup.py)는 선정 당시의 후보를 고정하고 **다음 주 전체 질문**에서 허가 자료에 연결된 등록명을 찾습니다. 같은 ID를 먼저 찾고, ID가 달라지면 허가번호와 단일 모델명이 모두 일치해야 셉니다. 한 후보가 여러 번 나와도 한 번만 셉니다.

**‘양쪽 돌핀스’와 ‘돌핀스 보청기’**가 한 예입니다. [보청기 질문](https://www.genrank.com/ko-kr/q/health-hearing-transactional-general)에서 네이버 AI탭 7위의 제품 ID가 12월 20일 `318edb11…`에서 27일 `a60b7d4b…`로 바뀌었습니다. 두 기록 모두 허가번호 **수인 25-4225호**, 모델명 **JH-DW5A**에 연결됩니다.

| 후보 선정 주 → 확인 주 | 직전 기간 | 후보 | 같은 ID | 다른 ID의 같은 모델 | 재등장 합계 | 표본 미확인 | 보류 |
|---|---:|---:|---:|---:|---:|---:|---:|
| 12월 20일 → 27일 | 1주 | 20 | 7 | 1 | **8** | 12 | 0 |
| 12월 20일 → 27일 | 2주 | 14 | 5 | 0 | **5** | 9 | 0 |
| 12월 13일 → 20일 | 1주 | 26 | 8 | 2 | **10** | 16 | 0 |

[저장 자료 검산 단계](https://github.com/dnwn0311/genrank-one-device/blob/7e7a1ac3b9543a37b0c36afbfc44e781433e0563/.github/workflows/verify-qualification.yml#L25-L55)에서 추적·화면 검사 10건과 저장 후보·CSV 검사 3건이 통과했습니다. 이어서 세 구간의 결과를 각각 검산했습니다. 구간마다 후보 선정 기준이 달라 결과를 합산하지 않습니다.

12월 27일 등록명 387회 중 허가 자료에 연결된 210회만 대조했습니다. 측정 버전도 7.2에서 7.3으로 바뀌었습니다. 미확인 12개가 실제로 언급되지 않았다거나 인기가 줄었다고 해석할 수 없습니다.

<p><img src="docs/follow-period.png" width="31%" alt="이전 1주와 2주 비교, 다른 평가 주 선택, 전체 판정과 미확인 수"> <img src="docs/follow-pair.png" width="31%" alt="양쪽 돌핀스와 돌핀스 보청기의 제품 ID, 동일 허가번호와 모델명 대조"></p>

## AI 한 곳을 빼면 어떤 기기를 다시 확인해야 할까

**검증 기록 이후 추가한 기능입니다.** 위의 GitHub Actions 실행은 혈압계 실시간 대조와 재등장 세 구간까지 검증했습니다. 아래 실험은 같은 13개 질문의 저장 자료로 따로 계산했습니다.

평가 후보를 고르는 기존 실험과 달리 이번에는 후보와 허가번호·모델명 연결을 고정합니다. 다음 주에서만 AI 한 곳을 제외합니다. 한 AI에서 같은 모델의 다른 ID가 여러 번 나와도 한 곳으로 셉니다. 표본 미확인과 판정 보류는 AI별 재확인 수에서 제외합니다.

| 후보 주 → 대조 주 | 이전 기간 | 재확인 | AI 한 곳만 | 두 곳 이상 |
|---|---:|---:|---:|---:|
| 12월 20일 → 27일 | 1주 | 8 | 7 | 1 |
| 12월 20일 → 27일 | 2주 | 5 | 5 | 0 |
| 12월 13일 → 20일 | 1주 | 10 | 7 | 3 |

- 12월 20일 후보를 1주 기준으로 고정하고 **네이버 AI탭**만 빼면 8개 중 6개가 남습니다. 돌핀스와 녹십자MS 지씨핏 두 기기가 검토 목록에 나옵니다. AI 한 곳에서만 나온 7개가 한 번에 모두 빠지는 것은 아닙니다.
- 같은 조건에서 **바슈롬 울트라 원데이**는 Gemini 3위와 네이버 AI 브리핑 4위에 나와 어느 한 곳을 빼도 남습니다. 12월 13일 후보 **휴비딕 HFS-1000**은 다음 주 두 제품 ID가 한 AI의 답변에 함께 나와 한 곳으로 셉니다.
- [AI별 근거 선택](follow_evidence.py)과 [목록·CSV 계산](static/followup-rows.mjs)은 서로 다른 서비스를 셉니다. 같은 회사의 서비스도 구분합니다. 이 수치로 근거의 독립성이나 의료기기 성능을 판단할 수 없습니다.

<p><img src="docs/follow-omit.png" width="35%" alt="네이버 AI탭을 뺐을 때 재등장 8개 중 6개가 남고 2개가 검토 목록에 표시된다"> <img src="docs/follow-multi.png" width="35%" alt="바슈롬 모델을 두 AI가 언급한 답변과 순위"></p>

### API 키 없이 결과 확인하기

Python 3.12 이상에서 `python -B -X utf8 server.py --open`을 실행한 뒤 아래 로컬 링크를 엽니다. 첫 화면의 **GenRank API 검증 기록**에서도 시작할 수 있습니다.

1. [실제 요청 코드](http://127.0.0.1:8765/genrank-api#send)와 [주별 응답](http://127.0.0.1:8765/genrank-api#records)에서 ‘오므론 EZ Lite HEM-7180’의 ID를 확인합니다. [평가 세트 점검](http://127.0.0.1:8765/split#sensitivity)에서 두 답변을 대조합니다.
2. [세 구간의 검산 결과](http://127.0.0.1:8765/genrank-api#follow-up)를 열고 [돌핀스 두 답변](http://127.0.0.1:8765/split/follow#w2026-12-20-1.model) 또는 [휴비딕과 시밀레](http://127.0.0.1:8765/split/follow#w2026-12-13-1.model)를 확인합니다. 날짜·AI·순위를 누르면 해당 제품 ID로 이동합니다.
3. **CSV 저장**으로 선택한 판정의 양쪽 근거를 보관합니다. **결과 링크 복사**에는 날짜·기간·필터만 담깁니다. 최근 4주 자료가 바뀌면 이전 결과를 열지 못할 수 있습니다.
4. [AI 한 곳에서만 나온 7개](http://127.0.0.1:8765/split/follow#w2026-12-20-1.single)에서 ‘AI 한 곳 빼 보기’로 네이버 AI탭을 고릅니다. CSV에는 제외한 AI와 전후 건수, 빠지는 두 후보의 근거가 담깁니다. [두 곳 이상에 나온 기기](http://127.0.0.1:8765/split/follow#w2026-12-20-1.multi)에서 각 AI의 순위를 누르면 해당 답변으로 이동합니다.

[공개 사이트](https://dnwn0311.github.io/genrank-one-device/) · [의료 AI 연구 작업대](https://dnwn0311.github.io/genrank-one-device/review/baro/) · [영상 속 교차검산 실험](https://dnwn0311.github.io/genrank-one-device/demo/baro/#cross-check)에는 이전 버전이 표시될 수 있습니다.

## 평가 세트에 넣기 전 확인하는 세 가지

<p><img src="docs/weekly-period.png" width="31%" alt="이전 1주·2주·3주에 따라 후보 19개·6개·1개를 고르고 저장하는 첫 화면"> <img src="docs/weekly-pair.png" width="31%" alt="12월 20일과 6일의 두 ID가 수인 22-4114호와 HEM-7121J로 연결된 근거"> <img src="docs/weekly-cover.png" width="31%" alt="네이버 AI탭의 답변 2건을 대조하자 같은 ID 4개가 빠지고 한 후보만 남은 결과"></p>

1. **대조할 기간을 바꿉니다.** 2026년 12월 27일 시작 주의 모델 후보는 과거 1주만 보면 19개, 2주를 보면 6개, 3주를 보면 1개입니다. **후보 CSV**에는 선택한 기간과 제품 ID·허가번호·모델명·대표 답변의 AI·순위·출처가 담깁니다. **이 기준 저장**은 이 브라우저에 평가 주와 기간, 후보 ID·허가번호·모델명을 보관합니다. 바로 다음 주에 **저장한 후보의 이번 주 답변 확인**을 누르면 저장한 대상만 대조합니다. 이번 주 후보도 저장하면 직전 주까지 보관하며 **지우기**로 두 주 모두 삭제합니다. 개인 저장분은 공유 링크에 넣지 않습니다.
2. **이전 주로 돌아가 당시 놓칠 뻔한 기기를 확인합니다.** [12월 20일 평가 주](http://127.0.0.1:8765/split#past-2026-12-20)의 직전 1주 기준 후보 20개에 6일 답변까지 대조하면 14개가 남습니다. ID가 같은 5개 외에 `오므론 HEM-7121J`와 `Omron HEM-7121J`의 ID가 달라도 수인 22-4114호와 HEM-7121J가 모두 같아 1개가 더 빠집니다. [기간별 재계산](split_replay.py)은 현재 허가표를 쓰며 평가 주 이후의 답변은 읽지 않습니다. **제외 근거 CSV**에 양쪽 ID와 출처가 담깁니다.
3. **먼저 볼 답변을 고릅니다.** 네이버 AI탭을 제외한 조건에서 **최소 2건으로 검산하기**를 누릅니다. 12월 13일과 20일 답변만으로 이전에 나온 ID 4개를 모두 확인합니다. [답변 조합 계산](static/evidence-cover.mjs)은 같은 ID를 한 번만 세고, 탐색 한도에 걸린 경우 최소임을 주장하지 않습니다. 이 실험은 ID만 대조합니다. 등록명이 달라진 모델은 2단계에서 별도로 확인합니다.

## GenRank.com API 실제 요청 코드

[**genrank_api.py 32–70행 · HTTPS 전송과 응답 처리**](genrank_api.py#L32-L70)에서 `https://www.genrank.com/api/v2/`에 인증된 GET 요청을 보냅니다. 주간 수집, 연구 작업대, 실시간 검산에서 같은 전송 함수를 사용합니다. 정적 페이지는 서버가 받은 자료를 읽으므로 브라우저에 API 키가 필요하지 않습니다.

| 확인할 내용 | 실제 사용 파일 |
|---|---|
| 인증과 전송 | [서버의 환경 변수 읽기](collect.py#L357-L378) → [Authorization 헤더와 conn.request](genrank_api.py#L32-L41) |
| 어떤 자료를 요청하는가 | [GET /api/v2/runs](collect.py#L209-L212) → [GET /api/v2/questions/{slug}/results](collect.py#L144-L174) |
| 어떤 값을 보존하는가 | [제품 ID·이름·순위 선별](collect.py#L122-L141) → [주별 응답 요약](data/answers.json)과 [허가 자료](data/licences.json) |
| 무엇을 계산하는가 | [첫 등장 판정](split_audit.py) · [AI 한 곳씩 제외](split_sensitivity.py) · [다음 주 재등장](split_followup.py) · [검증 화면](view_api.py) |
| 다시 확인하는 방법 | [실제 요청 검산](verify_genrank.py) · [주간 수집](.github/workflows/pages.yml#L49-L63) · [이번 검증에 쓴 작업](https://github.com/dnwn0311/genrank-one-device/blob/7e7a1ac3b9543a37b0c36afbfc44e781433e0563/.github/workflows/verify-qualification.yml#L16-L73) |

**키가 없을 때**는 `python verify_genrank.py`로 저장된 혈압계 답변과 후보 변화를 재현합니다. 2026년 12월 27일 시작 주의 5 → 2 → 1은 해당 기간의 결과입니다.

**서버에 활성 키를 설정했을 때**는 `python collect.py --check-api`로 최근 완료 주와 혈당측정기 질문을 확인합니다. `python verify_genrank.py --live`는 완료 주 조회 1회와 혈압계 질문 4주 조회 4회를 수행해 각 요청 결과를 출력합니다. 저장본과 측정 주·질문·방법 버전·AI·제품 ID·순위·허가 연결이 일치해야 마지막에 실시간 일치 결과가 나옵니다. 새로 받은 혈압계 자료와 나머지 질문의 저장 자료로 실험을 재계산합니다. 어느 명령도 자료를 덮어쓰지 않습니다.

첫 화면의 **GenRank API 검증 기록**에서 요청 코드 발췌와 주별 답변을 확인할 수 있습니다. [공식 API 안내](https://www.genrank.com/data/api) · [키 관리](https://www.genrank.com/api-key) · [운영 중 오류 대처](docs/operations.md#api-키-바꾸기)

## 처음 나온 기기인지 검산하기

<details><summary>3주 기준의 세부 판정과 독립 검토 화면 보기</summary>
<p><img src="docs/split-proof.png" width="35%" alt="답변 두 건을 대조하고 오므론 혈압계의 이전 기록 세 건을 확인하는 모습"> <img src="docs/split-review.png" width="35%" alt="자동 판정을 가리고 양쪽의 모델명과 ID를 대조하는 독립 검토"></p>
</details>

아래는 2026년 12월 6·13·20일 시작 주를 기준으로 27일 시작 주를 대조한 예입니다. [GenRank.com API 수집과 요청 코드](#genrankcom-api에서-첫-화면까지)로 받은 [주별 기록](data/answers.json)과 [허가 대응표](data/licences.json)를 사용합니다. 주마다 결과는 달라지며, 공개 사이트와 영상은 이전 판일 수 있습니다.

1. 첫 화면에서 대조 범위를 바꿉니다. 해당 질문에서 처음 본 ID 6개 중 2개는 다른 질문에 있었습니다. 남은 4개 중 기존 모델 2개와 모델이 불분명한 1개를 제외하면 세라젬 마스터 S4가 남습니다. [판정 코드](split_audit.py)에서 원 ID와 허가번호·모델을 따로 확인합니다.
2. **이유 검산하기**에서 네이버 AI탭을 기준 주와 평가 주 양쪽에서 빼면 후보가 1개에서 5개로 늘어납니다. ‘어르신에게 좋은 혈압계는?’의 12월 13일 답변에 같은 ID 3개가 있습니다. 20일 답변까지 대조하면 총 4개입니다. **5개 → 2개 → 1개**를 재현해 보세요. 대조한 답변에서 중복된 ID는 한 번만 뺍니다. 이 단계에서는 제외 실험의 후보를 고정하고 과거 ID만 검사합니다.
3. **이 조건과 결과 복사**로 현재 실험을 다시 열고 **모든 조건 검산 CSV**에서 과거·현재의 주, AI, 순위, 출처를 확인합니다. [조건별 재계산](split_sensitivity.py)은 전체 패널에서 기준을 1~3주로 변경하는 실험과 4주 전체에서 한 AI씩 제외하는 실험을 구분합니다. 이전 링크는 근거가 바뀌면 만료됩니다.
4. 동료는 결과를 미리 보지 않도록 `/split/blind`로 바로 들어가 모든 ID를 검토하고 JSON을 저장합니다. 선택은 창을 닫으면 사라집니다. `/split`에서 파일을 열면 [검토자와 자동 판정이 모두 채택한 후보](static/split-review.mjs)만 후보 CSV로 내보냅니다. 비교 파일에는 검토자 이름이나 인증 정보가 없습니다. 검토자 간 신뢰도를 측정한 결과로 사용할 수 없습니다.

측정 방식은 매주 7.0에서 7.3까지 변했습니다. 13개 질문, 312개 정상 답변의 등록명 1,525회 중 허가 자료와 연결된 867회만 사용했습니다. 마지막 주는 387회 중 210회입니다. 관측된 범위에서의 첫 등장만 판정하며, 신제품 출시나 모델 학습 이력은 알 수 없습니다. [검증 코드](tests/test_split_sensitivity.py)는 새 자료로도 같은 ID를 중복해서 제외하거나 누락 주를 최초 등장으로 세지 않는지 확인합니다.

## 언급 순서 실험

2026년 12월 20일 시작 주 ‘집에서 쓰기 편한 혈당측정기 추천해 줘’의 정상 답변 6건에서 케어센스 에어는 3곳, 바로잰 Fit은 2곳이 언급했습니다. 같은 허가번호의 첫 모델만 남기면 각각 1곳과 2곳입니다. 구글 AI 개요와 네이버 AI 브리핑에서 빠진 케어센스 에어를 하나씩 복원하면 **1대 2 → 2대 2 → 3대 2**가 됩니다. 같은 답변의 집계 단위만 바꾼 결과입니다.

<p><img src="docs/restore-first.png" width="31%" alt="같은 여섯 답변에서 언급이 3대 2와 1대 2로 달라진 두 모델"> <img src="docs/restore-tie.png" width="31%" alt="한 답변을 복원해 두 모델이 동률이 된 상태"> <img src="docs/restore-trace.png" width="31%" alt="각 AI에서 남긴 모델과 빠진 모델, 등록 ID로 이어지는 주별 근거"></p>

- **답변 6건과 등록 ID**에서 저장한 API 경로·측정 버전·순위·제품 ID와 허가 근거를 대조합니다. [순서가 뒤집힌 사례 찾기](model_reversals.py)와 [화면 생성](view_reversals.py), [근거 화면](view_detail.py), [복원 처리](static/model-check.mjs)를 연결했습니다.
- **보고서 문장 복사**에는 선택한 복원 상태를 다시 여는 링크가 포함됩니다. 이 PC의 로컬 주소는 다른 기기에서 열리지 않습니다. 질문·답변·허가 대응이 바뀌어 같은 사례를 찾지 못하면 만료를 알립니다. **검산 CSV 저장**으로 보관한 파일에서는 모델별·첫 모델만·현재 실험의 여섯 열을 각각 합산하면 됩니다.
- **이 주를 기준으로 저장**은 현재 브라우저에서 질문·허가 항목·주 한 건을 기억합니다. 다음 접속 때 두 주의 공통 AI로 겹침 변화를 보여 주고, 응답한 AI가 같으면 같은 두 모델의 순서가 다시 뒤집혔는지도 알립니다.
- 혈당측정기 1건과 브라운 체온계 2건은 [고정 응답](tests/fixtures/answers.json) 기준입니다. `python -B -X utf8 -m unittest discover -s tests -p "test_model_reversals.py"`로 재현할 수 있습니다. 매주 자료가 달라지면 순서가 뒤집힌 사례도 바뀝니다. 동률·불명확한 첫 순위와 모델군은 역전이라고 표시하지 않습니다.

## GenRank.com API에서 첫 화면까지

**출처: GenRank.com** · [공식 API](https://www.genrank.com/data/api)에서 주별 AI 답변을 받습니다. [GitHub Actions](.github/workflows/pages.yml#L49-L63)가 매일 새 측정 주를 확인하고, [빌드 코드](build.py)가 저장된 결과로 공개 페이지를 만듭니다. 방문자는 키 없이 최신 배포본을 엽니다.

1. [측정 주 확인](collect.py#L209-L212)에서 `GET /api/v2/runs`로 측정이 끝난 한국어 전국 자료 중 최근 4주를 고릅니다. 새 주가 생기면 [질문별 수집](collect.py#L144-L174)에서 `GET /api/v2/questions/{slug}/results`로 빠진 주의 응답을 받습니다. 허가 목록이 바뀌면 해당 자료도 다시 받습니다.
2. 두 요청 모두 [고정 API 주소](genrank_api.py#L11)와 [같은 HTTPS 클라이언트](genrank_api.py#L32-L70)를 씁니다. [환경 변수](collect.py#L357-L378) `GENRANK_API_KEY`는 인증 헤더로만 보내고, 공개 페이지나 저장 파일에 넣지 않습니다. 아래는 요청 부분을 발췌한 코드입니다.

   ```python
   GENRANK_API_BASE = "https://www.genrank.com/api/v2/"

   def _get(key, path, **params):
       api = urlsplit(GENRANK_API_BASE)
       url = api.path + path + "?" + urlencode({"language": "ko", **params})
       conn = HTTPSConnection(api.hostname, timeout=10)
       try:
           conn.request("GET", url, headers={
               "Authorization": "Bearer " + key, "Accept": "application/json",
           })
           res = conn.getresponse()
           # 상태·응답 크기 검사와 JSON 변환은 원본 참조
       finally:
           conn.close()
   ```

3. 응답의 `responses[].entities`에 있는 등록명을 [허가 목록](data/licences.json)과 대조하고 [답변별 요약](data/answers.json)을 저장합니다. [허가번호별 분류](model_audit.py)가 각각의 답변에서 모델명을 확인합니다. [주간 비교](static/model-counts.mjs)는 두 주에 모두 응답한 AI만 대조합니다. [첫 화면](view_home.py)과 연구 작업대의 [주별 ID 대조](data_service.py#L66-L145)는 같은 API 클라이언트로 수집한 자료를 씁니다.

**저장 자료 재현** · 키 없이 `python3 -B -X utf8 plates.py`를 실행하면 질문별 허가번호 겹침 건수와 전체 답변 수가 나옵니다. 2026년 12월 6~27일 시작 4주의 결과는 `합계 38/312`입니다. 첫 화면에서 ‘질문별 답변 수와 모델명’을 펼치면 38건 중 모델명 다름 30건, 같음 5건, 확인 부족 3건을 확인할 수 있습니다. 저장된 측정 주가 바뀌면 수치도 달라집니다.

**실제 연결 점검** · 로컬에 `GENRANK_API_KEY`를 설정한 뒤 `python3 -B -X utf8 collect.py --check-api`를 실행하세요. [점검 명령](collect.py#L215-L240)은 최근 완료 주와 그 주의 연속혈당측정기 질문 하나를 조회합니다. 정상 시 두 번 요청하며 일시적인 장애에는 요청별로 한 번 재시도할 수 있습니다. 성공하면 두 요청의 경로와 HTTP 상태, 측정 주, 정상 답변과 등록명 및 허가 연결 수를 출력합니다. 저장된 답변은 읽거나 덮어쓰지 않습니다.

**점검 실패 시** · `GenRank.com API 인증 실패(HTTP 401)`가 뜨면 설정한 키가 유효한지 [키 관리 화면](https://www.genrank.com/api-key)에서 확인하세요. `GenRank.com API 접근 거부(HTTP 403)`가 뜨면 해당 API의 조회 권한을 확인하세요. 브라우저로 질문 원문을 열 때 생긴 403만으로는 API 상태를 알 수 없습니다. 키 값은 문의나 로그에 넣지 마세요.

**오프라인 테스트** · `python3 -B -X utf8 -m unittest discover -s tests -p "test_collect.py"`는 [모의 HTTPS 응답](tests/test_collect.py#L131-L253)으로 요청 호스트·경로·인증 헤더, 집계, 파일 보존, 401·403 처리를 확인합니다. 실제 API 요청을 보내지 않습니다.

## 한 답변에서 빠지는 모델을 주별로 비교하기

예를 들어 ‘바로잰 Fit’과 ‘바로잰 핏’을 따로 세면 같은 모델의 언급을 놓칩니다. 반대로 ‘케어센스 에어’와 ‘바로잰 Fit’을 허가번호 하나로 합치면 다른 모델 하나가 사라집니다. 두 실수를 각각 재현하고 어떤 AI의 어떤 표기에서 차이가 났는지 확인할 수 있습니다.

1. 두 제품 명판 아래 **주별 누락 실험**을 엽니다. 2026년 12월 6~27일 시작 주 자료에는 질문과 허가번호의 조합이 7개 있습니다. 각 답변에서 같은 허가번호의 첫 모델만 남겼다고 가정하면 30건에서 모델 언급 32개가 사라집니다. 서로 다른 제품 32종이라는 뜻은 아닙니다.
2. 연속혈당측정기 질문과 제허 23-690호에서 12월 27일을 선택해 **첫 모델만 남기기**를 누릅니다. 정상 답변 6건 중 두 모델을 함께 언급한 4건만 보면 언급 8개가 4개로 줄어듭니다. 모델별로는 바로잰 Fit 3회와 케어센스 에어 1회가 빠집니다. 원자료는 바뀌지 않습니다.
3. **12월 13일**을 누르면 전주와 똑같은 3/6이어도 새로 두 모델을 함께 언급한 ChatGPT와 더는 함께 언급하지 않은 Gemini가 보입니다. 측정 방법도 달라졌습니다. CSV에 각 AI의 표기와 대표명, 모델 코드, 측정 버전이 따로 남습니다.
4. **12월 6일을 기준으로 저장**한 뒤 같은 브라우저에서 다시 열면 맨 위에 3곳 → 4곳이 표시됩니다. 저장하는 내용은 질문 식별자·허가 항목·기준 주 한 세트입니다. 비교는 최근 4주 안에서만 됩니다.

<p><img src="docs/restore-return.png" width="31%" alt="12월 20일을 저장한 뒤 첫 화면에서 같은 질문의 변화를 확인하는 모습"></p>

## 구매와 연구에 쓰는 방법

AI에게 연속혈당측정기를 물으면 케어센스 에어와 바로잰 Fit을 서로 다른 후보로 알려 주곤 합니다. 두 제품의 허가번호는 `제허 23-690호` 하나입니다. 만든 곳은 같고 모델명, 파는 곳, 앱이 다릅니다. 이 사이트는 두 제품의 명판을 겹쳐 무엇이 같고 무엇이 다른지 보여 줍니다.

**구매 전**에는 두 상품의 모델과 허가번호를 확인하고 모델명이 담긴 문의 문장을 복사할 수 있습니다. 제품 이름이 모두 확인되면 어느 AI가 두 이름을 한 답에 함께 적었는지 주별로 대조할 수 있습니다.

**연구 보고서를 쓰기 전**에는 같은 모델의 두 등록명인 바로잰 Fit과 바로잰 핏을 검토합니다. 이때는 두 제품의 허가번호를 비교할 때와 집계 단위가 다릅니다. [영상과 같은 4주](https://dnwn0311.github.io/genrank-one-device/demo/baro/)에선 유효 답변 26건 중 기준명 9건(34.6%), 통합 가정 14건(53.8%)입니다. 기간을 바꿔 생긴 증가가 아닙니다.

[검산 실험](https://dnwn0311.github.io/genrank-one-device/demo/baro/#cross-check)에서는 실험용 복사본의 연결 한 건을 Gemini에서 Claude로 옮깁니다. 두 주 모두 3/6건인데도 잘못 연결된 곳이 드러납니다. 직접 받은 재현 노트북도 파일을 전송하거나 실행하지 않고 대조할 수 있습니다.

## 무엇을 찾았나

2026년 11월 29일부터 12월 20일까지 네 번의 측정에서 질문 13개의 정상 답변 338건을 셌습니다. 답변에 나온 이름 1,662개 중 허가번호를 확인한 935개만 센 결과라, 나머지에도 겹치는 제품이 있을 수 있습니다.

- **47건**이 허가번호가 같은 제품을 둘 이상 답했습니다. 16건은 파는 곳이 다른 케어센스 에어와 바로잰 Fit이고, 31건은 한 브랜드의 모델, 등급, 무늬가 한 허가에 든 경우입니다.
- "연속혈당측정기 어떤 제품이 좋아?"에서는 **26건 중 14건**이 케어센스 에어와 바로잰 Fit을 함께 답했습니다. 이 14건의 원문을 12월 24일에 하나씩 읽어 보니, 바로잰 Fit이 아이센스 제품이거나 케어센스 에어의 다른 이름이라고 알린 답은 **4건**이었습니다. 이 숫자는 자동으로 세지 않으며 화면에도 싣지 않습니다.
- 혈압계와 척추 온열기 등 네 질문에서는 겹치는 이름을 찾지 못했습니다.

2026년 12월 6일부터 27일까지의 네 주에는 정상 답변 312건 중 허가번호가 겹친 답변이 38건이었습니다. 두 제품이 함께 나온 16건 중 14건은 연속혈당측정기 질문, 2건은 가정용 혈당측정기 질문에서 나왔습니다. 이름 1,525개 중 허가와 연결한 867개에 한정한 집계입니다.

아래 명령은 현재 체크아웃한 자료의 측정 주와 겹침 건수를 다시 셉니다. 매주 수집하므로 결과가 달라질 수 있습니다.

```bash
python3 plates.py
```

## 써 보는 순서

1. 언급 순서 실험 아래에서 **명판 겹쳐 보기**를 누르거나 아래 명판을 위로 끕니다. 같은 줄은 검게 합쳐지고 다른 줄은 두 색으로 남습니다.
2. **판매처에 물을 말 복사**를 눌러 쇼핑몰 문의 칸에 붙여 넣습니다. **식약처에서 번호 확인**은 그 허가의 공식 기록을 엽니다.
3. **지금 보고 있는 두 제품**에 쇼핑몰 상품명을 붙여 넣습니다. `오므론 HEM-7121`과 `HEM-7121J`처럼 한 글자만 달라도 허가가 다르면 알려 줍니다.
4. 상자에 적힌 `제허 23-690호`만 넣으면 같은 번호로 확인한 이름을 모두 보여 줍니다. 취하된 허가는 취하됐다고 알립니다.
5. 모르는 제품이면 번호가 적힌 곳(상품정보, 상자, 기기 뒷면)을 알려 줍니다. 번호를 넣으면 비교가 이어집니다.

첫 번째 칸에 넣은 제품은 이 브라우저에만 남고, 체크를 풀면 지워집니다. 비교한 두 제품은 주소에 들어가므로 그대로 가족에게 보낼 수 있습니다.

## 어떻게 세나

| 자료 | 쓰는 곳 | 파일 |
|---|---|---|
| GenRank.com API의 주별 AI 답변 | 어느 AI가 어떤 이름을 함께 답했는지 | [data/answers.json](data/answers.json) |
| 식약처 의료기기 목록, 제조사와 판매사 자료 | 이름마다 허가번호, 모델명, 만든 곳, 파는 곳 | [data/licences.json](data/licences.json) |

[collect.py](collect.py#L122-L141)는 답변별로 같은 제품 ID를 한 번만 세고, 여러 순위가 있으면 가장 높은 순위를 남깁니다. 등록명 전체가 허가 목록의 이름과 일치하면 ID·이름·슬러그·순위와 허가 연결 정보를 저장합니다. 연결되지 않은 이름은 답변의 고유 ID 수에만 포함합니다. 답변 전문과 점수는 저장하지 않습니다.

허가 167건과 이름 235개를 2026년 12월 24일에 AI 도구로 조사한 뒤, 식약처 목록에서 한 건씩 다시 조회해 맞췄습니다. 판매처와 식약처의 번호가 엇갈리거나 세대를 알 수 없는 이름은 넣지 않았습니다. 명판 아래에 근거 링크가 있습니다. 찾지 못한 항목은 "확인하지 못함"으로 남깁니다. 허가를 더하고 고치는 규칙은 [docs/licences.md](docs/licences.md)에 있습니다.

**허가번호가 같다는 것은 허가가 같다는 뜻일 뿐입니다.** 성능이 같거나, 센서와 소모품과 앱을 서로 바꿔 써도 된다는 뜻이 아닙니다. 다시 센 숫자는 이 사이트의 계산이며 GenRank.com의 순위가 아닙니다.

## 쓰는 GenRank.com API

| 경로 | 용도 |
|---|---|
| `GET /api/v2/runs?language=ko&scope=national&weeks=26` | 측정이 끝난 최근 4주 확인 |
| `GET /api/v2/questions/{slug}/results?language=ko&week=YYYY-MM-DD` | 질문마다 주별 AI 답변과 나온 이름 |

새 주가 없으면 요청 1회로 끝냅니다. 새 주가 있으면 빠진 주만 받아 `1 + 질문 수`회(질문 13개면 14회) 요청합니다. 기존 작업대(`/review/`)가 쓰는 경로는 [docs/workbench.md](docs/workbench.md)에 있습니다.

## 연구용 판정 작업대

의료 AI 주간 보고서를 쓸 때는 [작업대 사용법](docs/workbench.md)을 참고하세요. 같은 기기의 두 이름을 합쳐 두 주를 비교하고, 특정 AI를 제외하면 증가와 감소가 뒤집히는지 확인합니다. 판정과 질문을 같은 브라우저에 저장해 다음 주에 이어서 검토할 수 있습니다. 재현 노트북을 내려받으면 API 키 없이 Python에서 결과를 검산할 수 있습니다.

## 실행

Python 3.12 이상이면 됩니다. 설치할 패키지가 없습니다.

```bash
python3 server.py --open
```

API 키 없이도 저장된 자료로 열립니다. 새 답변을 받으려면 키를 환경 변수로 넣습니다. 키는 코드, 화면, 로그에 남기지 않습니다.

```bash
GENRANK_API_KEY=여기에_키 python3 collect.py
```

배포용 정적 사이트를 만듭니다.

```bash
python3 build.py --origin https://example.org --base / --out dist
```

테스트와 시험 빌드를 한 번에 돌립니다. 배포할 때도 같은 검사를 거칩니다. Node.js 22 이상이 필요합니다.

```bash
bash .github/scripts/checks.sh
```

## 운영

처음 배포하기 전에 저장소를 공개하고, 비밀 값 `GENRANK_API_KEY`를 넣고, Settings → Pages에서 Source를 GitHub Actions로 바꿉니다.

[pages.yml](.github/workflows/pages.yml)이 날마다 새 측정 주가 있는지 확인하고, 검사를 통과한 사이트만 GitHub Pages에 올린 뒤 공개 주소를 다시 열어 봅니다. 실패하면 사이트는 마지막으로 성공한 상태로 남고 GitHub 이슈 하나가 열립니다. 키 교체, 되돌리기, 멈추기는 [docs/operations.md](docs/operations.md)에 있습니다.

허가를 더하거나 이름을 바꾼 뒤에는 공유 그림과 글꼴을 다시 만듭니다. 그림은 Mac에서만 만들 수 있고, 없으면 공통 그림이 나옵니다.

```bash
python3 og/render.py
```

```bash
uv run --with fonttools --with brotli python make_fonts.py
```

식약처 공공데이터로 모든 허가번호를 찾게 하는 기능은 준비되어 있지만 아직 자료가 없습니다. 켜는 방법은 [docs/registry.md](docs/registry.md)에 있습니다.

## 안 될 때 보이는 것

- [제품 비교 도구](static/compare-loader.mjs)를 여는 데 1.8초 이상 걸리면 준비 중이라는 문구를 띄웁니다. 파일을 받을 수 없으면 새로고침과 아래 허가 목록을 안내합니다. [질문 상세](view_detail.py)에서 정상·빈 응답·실패 건수를 각각 확인할 수 있습니다.
- [주간 수집](collect.py#L248-L353)에서 해당 질문의 한 주 응답이 모두 실패했다면 다음 실행에서 그 주를 다시 요청합니다. 이미 정상 또는 빈 응답이 있는 주를 모두 실패한 결과로 덮어쓰려 하면 쓰기 전 중단합니다. [오프라인 회귀 검사](tests/test_collect.py#L374-L433)로 확인합니다.

| 상황 | 화면 |
|---|---|
| 목록에 없는 제품 | 같은 제품이나 다른 제품으로 정하지 않습니다. 번호가 적힌 곳을 알려 주고 식약처에서 찾게 합니다 |
| 넣은 번호가 제품명과 맞지 않음 | 맞지 않는다고 알리고 판정하지 않습니다 |
| 3초 넘게 느림, 불러오기 실패 | 느리다는 안내, 다시 누르라는 안내 |
| 새 측정을 받지 못함 | 지금 보이는 자료의 측정 주 |

## 만든 도구와 자료

- **AI 도구:** OpenAI Codex(처음 만든 판정 작업대), Claude Code(공개 사이트의 기획, 코드, 문구, 허가번호 조사와 교차 확인, 테스트).
- **자료:** [GenRank.com](https://www.genrank.com) API, [식약처 의료기기 전자민원창구](https://emedi.mfds.go.kr), 명판마다 적은 제조사와 판매사 페이지.
- **글꼴과 아이콘:** [Pretendard](licenses/pretendard.txt)(SIL OFL 1.1), [Lucide](licenses/lucide.txt)(ISC, MIT).

출처: GenRank.com
