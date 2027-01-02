# 한 기기, 두 이름 · 개발 인수인계

**2027년 1월 2일 기준.** 이 브랜치 하나에 서비스 코드와 12월 저장 자료가 모두 있다. [실시간 검증 커밋](https://github.com/dnwn0311/genrank-one-device/commit/a4933acd0f055e9d51e3daed9d192308981ab108) 이후에는 인수인계 문서와 로컬 검사용 도구·테스트만 바뀌었다. `main`은 기존 공개 버전이며, **병합·배포·공모전 재제출은 보류 중**이다.

## 심사와 개선 요약

**[심사위원 6명의 점수와 심사평, 공식 기준, 개선 이력, 남은 과제](docs/review-0270.md)**를 먼저 읽는다. 이 브랜치에 두 차례의 기록을 함께 보존했다. 이전 대화나 참가자 로그인이 없어도 읽을 수 있다.

| 시점 | 결과 | 다음 개발자가 기억할 점 |
|---|---|---|
| 12월 29일 최초 제출 | 공식 60.8/80 · 예선 미통과 | 심사위원 4명이 실제 API 요청 코드를 찾지 못했다. |
| 12월 31일 재제출 | 공식 52.1/80 · 예선 통과 | API 기반 결과는 6/6이 인정했다. 모바일 완성도와 개별 주소는 각각 0/6, 재방문은 2/6, 결과에서 이어지는 행동은 3/6이었다. |
| 1월 2일 인수인계 개발본 | 실제 API 검증 성공 · 미제출 | 4주 기록 복구, 같은 질문·AI 고정 검산, 한 주 가리기, 다중 모델 추적을 구현했다. 이 기능들은 기존 공개판과 제출 영상에서 볼 수 없다. |

1. [심사위원별 기록](docs/review-0270.md#심사위원-6명의-기록)에서 개인 점수와 이름이 붙은 최초 예선 의견을 확인한다. [24개 조건별 심사평](docs/review-0270.md#24개-조건별-심사평)은 익명이다.
2. [공식 기준과 점수 변화](docs/review-0270.md#공식-기준과-점수-변화)와 [개선 이력](docs/review-0270.md#개선-이력)을 읽고 아래 명령으로 재현한다. 90점 목표는 1차 항목 72/80의 환산값이다. [내부 모의점수](docs/review-0270.md#점수-해석)는 공식 점수와 분리한다.
3. [남은 과제와 완료 기준](docs/review-0270.md#남은-과제) 중 실사용자·모바일 확인과 새 주 전환을 우선한다. 과거 자료 재생과 실제 새 주의 결과를 구분한다.

## 어디서 이어가나

| 구분 | 위치와 상태 |
|---|---|
| 이어서 개발할 기준 | [`handoff/genrank-20270102`](https://github.com/dnwn0311/genrank-one-device/tree/handoff/genrank-20270102) · 이 문서와 최신 코드 포함 |
| 검증한 원본 | [`verify/genrank-trial-watch-20270102`](https://github.com/dnwn0311/genrank-one-device/tree/verify/genrank-trial-watch-20270102) · `a4933acd0f055e9d51e3daed9d192308981ab108` |
| 기존 공개판 | [사이트](https://dnwn0311.github.io/genrank-one-device/) · 인수인계 시점의 [main a8ff0c6](https://github.com/dnwn0311/genrank-one-device/commit/a8ff0c677ff4c8a4d3f83697c5dd42d9150035d1) |
| 공모전 | [GenRank 개발 트랙 안내](https://www.genrank.com/ko-kr/contest) · [기존 출품작 0270](https://www.genrank.com/ko-kr/contest/works/dev/0270#part-judges) · 작업 기준 마감 2027년 1월 11일 23시 59분 KST |
| 검증 근거 | [Actions 53234870209](https://github.com/dnwn0311/genrank-one-device/actions/runs/53234870209) · [결과와 로그 발췌](docs/verification-20270102.md) · [화면 예시와 상세 설명](README.md) |

개발 트랙의 의료 AI 연구 도구를 다룬다. 별도 영상 트랙과 공통 참가 등록은 이 저장소의 작업 범위 밖이다.

## 처음 실행하기

**새 계정에서 필요한 것**은 터미널을 사용할 수 있는 작업 공간과 Python 3.12 이상이다. 복제에는 Git을 사용한다. 추적·CSV와 연구 노트북 검산에는 Node.js 22 이상을 권장한다. 별도 패키지 설치나 GitHub 로그인, API 키 없이 시작할 수 있다. 기존 작업과 겹치지 않는 폴더에서 실행한다.

```sh
git clone --single-branch --no-tags --branch handoff/genrank-20270102 https://github.com/dnwn0311/genrank-one-device.git genrank-handoff
cd genrank-handoff
git switch -c work/continue-trial
python -B -X utf8 check_handoff.py
python -B -X utf8 server.py
```

- **Python 명령**은 환경에 따라 `python3` 또는 Windows의 `py -3.12` 등으로 바꾼다. [검사 도구](check_handoff.py)는 실행한 Python을 노트북과 추적 검산에도 사용한다. Node.js가 없으면 Python 검산과 로컬 HTTP 확인 후 **부분 확인**이라고 표시한다. 자동 검사에는 `python -B -X utf8 check_handoff.py --require-node`를 쓴다. Node.js가 없으면 종료 코드 2를 반환한다.
- **Git을 쓸 수 없다면** [브랜치 전체 ZIP](https://github.com/dnwn0311/genrank-one-device/archive/refs/heads/handoff/genrank-20270102.zip)을 풀어 `HANDOFF.md`와 숨김 폴더 `.github/`가 있는 위치에서 마지막 두 명령만 실행한다. 문서만 열리는 환경에서는 [인수인계 원문](https://raw.githubusercontent.com/dnwn0311/genrank-one-device/refs/heads/handoff/genrank-20270102/HANDOFF.md)을 먼저 읽는다. ZIP에는 커밋 이력이 없다.
- **화면 확인**은 서버를 실행한 환경의 브라우저에서 [첫 화면](http://127.0.0.1:8765/) · [한 주 가리기](http://127.0.0.1:8765/continuity/trial) · [다음 주 추적](http://127.0.0.1:8765/continuity/check#watch)을 연다. 주소 끝에 슬래시를 덧붙이지 않는다. 원격 작업 환경의 주소는 내 PC에서 바로 열리지 않는다. 같은 PC에서는 `server.py --open`으로 자동 실행할 수 있다. 8765가 사용 중이면 `server.py --port 8766`을 쓰고 출력된 주소를 연다. 종료는 Ctrl+C다.
- **키와 저장 상태**를 분리한다. 검사 도구는 GenRank 키를 제거하고 임시 포트와 빈 캐시를 쓴다. 평소 쓰는 터미널에 `GENRANK_API_KEY`가 있다면 서버 실행 전 현재 세션에서만 해제한다. PowerShell은 `$env:GENRANK_API_KEY=$null`, Bash는 `unset GENRANK_API_KEY`다. 기존 브라우저와 같은 주소를 쓰면 예전 선택이 남아 있을 수 있으므로 처음에는 새 비공개 창을 쓴다.

### 1분 확인 순서

1. 첫 화면에서 HEM-7180의 4주차를 예상한다. 고정한 네이버 AI탭에서는 등록명 10개 중 허가 자료에 연결된 5개에 이 모델이 없다. 같은 질문의 Gemini에서는 3위다. 두 근거를 각각 열 수 있다.
2. **같은 조건의 모델 비교**에서 HEM-7142T2를 해제한다. HEM-7180과 HBP-1500만 함께 추적한다. 최근 두 주의 결과는 차례로 5위 → 미확인과 2위 → 2위다.
3. 새로고침해 대기 2개가 유지되는지 확인한다. 추적 CSV는 머리글 외 2행, 21열이다. 한 기기만 삭제하고 첫 화면으로 돌아가면 1개가 남는다. 12월 27일 시작 주에 저장한 항목은 1월 3일 시작 주 자료가 들어올 때까지 대기한다.
4. **4주 검토**에서 바로잰 핏과 바로잰 Fit의 서로 다른 등록 ID, 같은 허가번호·모델명을 확인한다. 비공개 창에서 두 이름을 연결하면 기록이 이어지는 모델이 38개에서 39개가 된다.

개인 판정·추적 목록은 브라우저와 접속 주소별로 저장된다. 다른 브라우저나 기기로 자동 이전되지 않는다. 공유 링크에는 모델과 예상 선택이 포함되며 자료가 바뀌면 옛 결과는 복원되지 않는다. 당시 결과 보존에는 CSV를 사용한다.

## 무엇을 검증했나

2026년 12월 6·13·20·27일 시작 주를 대상으로 13문항 × 4주 × AI 6곳의 **312건**을 다시 조회해 저장 항목과 대조했다. 완료 주 조회를 포함한 53건이 모두 HTTP 200이었다. 허가 자료에 연결된 등록명은 1,525회 중 867회다. 미연결 항목은 총수만 확인했다. 전체 답변 원문은 보관하지 않는다.

- **한 주 가리기**는 앞 3주만 보고 대표 질문과 AI를 고정한다. 36개 중 4주차에 동일 조건으로 29개, 같은 질문에서 모든 AI를 허용하면 33개, 모든 답변에서는 34개가 확인된다. 차이는 5/36, 약 13.9%p다. GENESIS AI 20 IIC NW의 고정 답변은 연결 0/8이어서 예상 채점을 보류한다.
- **다중 추적**은 12월 20일에 저장했다고 가정하고 27일 실측 자료를 대조했다. 유지 29개·변동 6개·보류 1개로 재현된다. 추적 기준일의 정확히 7일 후만 판정한다. 주차 누락이나 빈 답변을 변동으로 세지 않는다.
- **4주 기록 복구**는 네 주 전체에서 먼저 같은 ID로 이어지는 38개와 검토 후보 9개를 찾는다. 한 주 가리기의 36개와 분모가 다르다. 관찰 표본에서 보이지 않았다는 것만으로 실제 미언급이나 제품 성능을 단정할 수 없다.

### 키 없는 재현 명령

위의 `check_handoff.py`로 한 번에 실행할 수 있다. 실패 지점을 따로 확인하려면 저장소 루트에서 해당 명령을 쓴다. Node.js에서 호출할 Python 경로를 직접 지정할 때는 `PYTHON` 환경 변수에 실행 파일 경로만 넣는다.

```sh
python -B -X utf8 .github/scripts/verify_trial.py
node .github/scripts/verify_watch.mjs
python -B -X utf8 -m unittest discover -s tests -p "test_preregister.py"
python -B -X utf8 -m unittest discover -s tests -p "test_view_trial.py"
node --test tests/watch-data.test.mjs tests/scope-data.test.mjs tests/replication.test.mjs
```

### 새 복제본에서 나온 결과

| 확인 범위 | 재현 기준 |
|---|---|
| 저장본 검사 · Python 3.14와 Node.js 24 | 36개 모델 검산, 추적 CSV 36행 21열, Python 12개와 Node.js 19개 통과, 로컬 HTTP 5개 경로 응답 확인 |
| 브라우저 · Chrome 390px와 1280px | 두 근거 열기, 두 모델 저장·새로고침·CSV·하나 삭제, 바로잰 연결 후 39개 확인 |
| Linux 전체 회귀 · Git 복제본에서 `bash .github/scripts/checks.sh` | Python 343개 통과·2개 생략, Node.js 161개 통과·1개 생략, 400쪽 임시 빌드 성공 |

전체 회귀 검사는 임시 사본에 시험용 답변을 넣는다. 그래서 12월 자료 전용 검사 1개는 위의 저장본 검사에서 별도로 확인한다. 나머지 2개는 [식약처 허가번호 검색용 전체 목록](docs/registry.md)이 있어야 한다. 이 선택 자료는 복제본에 없다. 시연에 쓰는 [기기별 허가 자료](data/licences.json)는 포함돼 있다. 실시간 신규 검색과 수집에는 별도 인증이 필요하다.

## 다음 작업의 우선순위

1. **새 주의 실제 전환 확인.** 1월 3일 주가 완료됐는지 확인하고, 기존 12월 검증 자료를 보존한 별도 작업 공간에서 새 자료를 대조한다. 검증 시점에는 1월 3일의 실제 결과가 없었다. 12월 27일에 저장한 목록의 유지·변동·보류와 CSV, 재방문 요약을 다시 확인한다.
2. **발견의 근거와 모바일 경험.** 320~1280px 브라우저 검사를 마쳤다. iOS 실기기와 실제 연구자의 재방문은 검증 전이다. 모델 선택부터 근거 열기와 CSV 저장까지 이어지는 흐름을 우선 확인한다.
3. **제출 준비.** 기존 시연 영상에는 이번 기능이 포함되지 않았다. 필요하면 한 주 가리기, 두 혈압계 동시 비교, 실시간 검증 근거 순으로 새 시연을 준비한다. 공개 전환과 재제출은 별도 요청을 받은 뒤 진행한다.

작업 언어는 한국어다. 디자인 작업을 할 때는 사용할 스킬을 먼저 알린다. 새 화면은 `ui-ux-pro-max` → `frontend-design` 순서로, 기존 화면 개선은 `impeccable`로 진행한다. 개인 환경의 스킬과 설정은 이 저장소에 포함되지 않는다.

### 자주 수정할 파일

| 영역 | 코드 |
|---|---|
| API와 저장 자료 | [요청](genrank_api.py) · [수집](collect.py) · [주별 답변](data/answers.json) · [허가 자료](data/licences.json) |
| 한 주 가리기 | [선정·대조](preregister.py) · [화면](view_trial.py) · [조작](static/trial.mjs) |
| 다중 추적 | [자료 구성](view_scope.py) · [화면 조작](static/scope.mjs) · [저장·판정·CSV](static/watch-data.mjs) |
| 4주 복구와 고정 검산 | [연결](continuity.py) · [고정 검산](scope_audit.py) · [화면](view_continuity.py) |
| 실행과 검증 | [서버](server.py) · [정적 빌드](build.py) · [검증 워크플로](.github/workflows/verify-trial-watch.yml) · [실시간 대조](.github/scripts/verify_trial_live.py) |

**운영 주의사항**

실시간 검증은 저장소의 GitHub Actions 비밀값 `GENRANK_API_KEY`를 사용했다. 키를 채팅이나 저장소에 넣지 않는다. 다른 계정에서 저장소를 읽는 권한과 GitHub 작업을 실행하거나 푸시하는 권한은 별개다.

이번 검증 워크플로는 지정한 검증 브랜치의 최초 생성 때만 동작한다. 새 작업 브랜치에 올리는 것만으로 재실행되지 않는다. 12월 검증 스크립트는 해당 기간과 수치를 고정하므로 최신 완료 주가 바뀌면 중단된다. 새 기간의 검증은 기준을 별도로 만들어야 한다. [Pages 워크플로](.github/workflows/pages.yml)는 main에 푸시하면 배포되며 예약 실행도 있다.

## 새 대화에서 시작할 요청

> 한국어로 진행해 주세요. https://github.com/dnwn0311/genrank-one-device/tree/handoff/genrank-20270102 브랜치만 새 폴더에 복제해 HANDOFF.md, docs/review-0270.md, docs/verification-20270102.md를 순서대로 읽으세요. 두 차례의 공식 심사와 개발본 모의평가를 구분하고, 6명의 점수와 익명 의견을 섞지 마세요. 별도 로컬 작업 브랜치에서 check_handoff.py를 실행해 통과·생략 항목을 확인하고, 이미 개선한 부분과 아직 검증이 필요한 과제를 우선순위대로 정리해 주세요. 기존 검증 커밋과 main은 유지하고, 별도 요청 전에는 푸시·배포·게시·공모전 재제출을 보류해 주세요.
