# 한 기기, 두 이름 · 개발 인수인계

**2027년 1월 2일 기준.** 이 브랜치에서 바로 실행할 수 있다. [실시간 검증을 통과한 코드](https://github.com/dnwn0311/genrank-one-device/commit/a4933acd0f055e9d51e3daed9d192308981ab108) 위에 인수인계와 검증 문서만 추가했다. `main`은 기존 공개 버전이며, **병합·배포·공모전 재제출은 보류 중**이다.

## 어디서 이어가나

| 구분 | 위치와 상태 |
|---|---|
| 이어서 개발할 기준 | [`handoff/genrank-20270102`](https://github.com/dnwn0311/genrank-one-device/tree/handoff/genrank-20270102) · 이 문서와 최신 코드 포함 |
| 검증한 원본 | [`verify/genrank-trial-watch-20270102`](https://github.com/dnwn0311/genrank-one-device/tree/verify/genrank-trial-watch-20270102) · `a4933acd0f055e9d51e3daed9d192308981ab108` |
| 기존 공개판 | [사이트](https://dnwn0311.github.io/genrank-one-device/) · 인수인계 시점의 [main a8ff0c6](https://github.com/dnwn0311/genrank-one-device/commit/a8ff0c677ff4c8a4d3f83697c5dd42d9150035d1) |
| 공모전 | [GenRank 개발 트랙 안내](https://www.genrank.com/ko-kr/contest) · [기존 출품작 0270](https://www.genrank.com/ko-kr/contest/works/dev/0270#part-judges) · 작업 기준 마감 2027년 1월 11일 23시 59분 KST |
| 검증 근거 | [Actions 53234870209](https://github.com/dnwn0311/genrank-one-device/actions/runs/53234870209) · [결과와 로그 발췌](docs/verification-20270102.md) · [화면 예시와 상세 설명](README.md) |

개발 트랙의 의료 AI 연구 도구를 다룬다. 별도 영상 트랙과 공통 참가 등록은 이 저장소의 작업 범위 밖이다. 기존 공개판의 예선 점수는 52.1/80점이다. 최신 검증본은 공식 재심사 전이다. 개발 목표는 확산을 제외한 평가 항목에서 72/80점 이상이다.

## 처음 실행하기

터미널에서 아래 명령을 실행한다. 이미 저장소가 있다면 작업 중인 변경을 보존하도록 별도 디렉터리를 쓰는 편이 좋다. 링크만으로 저장소를 읽기 어려운 환경에서는 [이 버전 전체 ZIP](https://github.com/dnwn0311/genrank-one-device/archive/refs/heads/handoff/genrank-20270102.zip)을 내려받아 압축을 풀 수 있다.

```sh
git clone --branch handoff/genrank-20270102 https://github.com/dnwn0311/genrank-one-device.git genrank-handoff
cd genrank-handoff
git switch -c work/continue-trial
python -B -X utf8 server.py --open
```

Python 3.12 이상을 사용한다. 환경에 따라 `python` 대신 `python3`를 사용한다. 직접 확인할 때는 키 없이 저장 자료로 시작한다. 개발 서버 주소는 [첫 화면](http://127.0.0.1:8765/) · [한 주 가리기](http://127.0.0.1:8765/continuity/trial) · [다음 주 추적](http://127.0.0.1:8765/continuity/check#watch)다. 이 서버의 세부 주소는 마지막에 슬래시가 없다.

### 1분 확인 순서

1. 첫 화면에서 HEM-7180의 4주차를 예상한다. 고정한 네이버 AI탭에서는 등록명 10개 중 허가 자료에 연결된 5개에 이 모델이 없다. 같은 질문의 Gemini에서는 3위다. 두 근거를 각각 열 수 있다.
2. **같은 조건의 모델 비교**에서 HEM-7142T2를 해제한다. HEM-7180과 HBP-1500만 함께 추적한다. 최근 두 주의 결과는 차례로 5위 → 미확인과 2위 → 2위다.
3. 새로고침해 두 기기가 유지되는지 확인한다. 추적 CSV를 내려받고 한 기기만 삭제한다. 12월 27일 시작 주에 새로 저장한 항목은 1월 3일 시작 주 자료가 들어올 때까지 대기한다.
4. **4주 검토**에서는 바로잰 핏과 바로잰 Fit의 등록 ID가 다르지만 허가번호·모델명이 일치하는 근거를 확인하고 연결 여부를 직접 결정할 수 있다.

개인 판정·추적 목록은 브라우저와 접속 주소별로 저장된다. 다른 브라우저나 기기로 자동 이전되지 않는다. 공유 링크에는 모델과 예상 선택이 포함되며 자료가 바뀌면 옛 결과는 복원되지 않는다. 당시 결과 보존에는 CSV를 사용한다.

## 무엇을 검증했나

2026년 12월 6·13·20·27일 시작 주를 대상으로 13문항 × 4주 × AI 6곳의 **312건**을 다시 조회해 저장 항목과 대조했다. 완료 주 조회를 포함한 53건이 모두 HTTP 200이었다. 허가 자료에 연결된 등록명은 1,525회 중 867회다. 미연결 항목은 총수만 확인했다. 전체 답변 원문은 보관하지 않는다.

- **한 주 가리기**는 앞 3주만 보고 대표 질문과 AI를 고정한다. 36개 중 4주차에 동일 조건으로 29개, 같은 질문에서 모든 AI를 허용하면 33개, 모든 답변에서는 34개가 확인된다. 차이는 5/36, 약 13.9%p다. GENESIS AI 20 IIC NW의 고정 답변은 연결 0/8이어서 예상 채점을 보류한다.
- **다중 추적**은 12월 20일에 저장했다고 가정하고 27일 실측 자료를 대조했다. 유지 29개·변동 6개·보류 1개로 재현된다. 추적 기준일의 정확히 7일 후만 판정한다. 주차 누락이나 빈 답변을 변동으로 세지 않는다.
- **4주 기록 복구**는 네 주 전체에서 먼저 같은 ID로 이어지는 38개와 검토 후보 9개를 찾는다. 한 주 가리기의 36개와 분모가 다르다. 관찰 표본에서 보이지 않았다는 것만으로 실제 미언급이나 제품 성능을 단정할 수 없다.

### 키 없는 재현 명령

저장소 루트에서 실행한다. JavaScript 검사는 Node.js 22 이상을 권장한다.

```sh
python -B -X utf8 .github/scripts/verify_trial.py
node .github/scripts/verify_watch.mjs
python -B -X utf8 -m unittest discover -s tests -p "test_preregister.py"
node --test tests/watch-data.test.mjs tests/scope-data.test.mjs
```

전체 회귀 검사와 임시 빌드는 Linux의 Git 복제본에서 `bash .github/scripts/checks.sh`로 실행한다. 이 과정은 일부 검사에 시험용 답변을 쓰므로 위의 저장본 검산도 별도로 실행한다.

## 다음 작업의 우선순위

1. **새 주의 실제 전환 확인.** 1월 3일 주가 완료됐는지 확인하고, 기존 12월 검증 자료를 보존한 별도 작업 공간에서 새 자료를 대조한다. 검증 시점에는 1월 3일의 실제 결과가 없었다. 12월 27일에 저장한 목록의 유지·변동·보류와 CSV, 재방문 요약을 다시 확인한다.
2. **발견의 근거와 모바일 경험.** 320~1280px 브라우저 검사를 마쳤다. iOS 실기기와 실제 연구자의 재방문은 검증 전이다. 모델 선택부터 근거 열기와 CSV 저장까지 이어지는 흐름을 우선 확인한다.
3. **제출 준비.** 기존 시연 영상에는 이번 기능이 포함되지 않았다. 필요하면 한 주 가리기, 두 혈압계 동시 비교, 실시간 검증 근거 순으로 새 시연을 준비한다. 공개 전환과 재제출은 별도 요청을 받은 뒤 진행한다.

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

> 한국어로 진행해 주세요. https://github.com/dnwn0311/genrank-one-device/tree/handoff/genrank-20270102 브랜치를 열어 HANDOFF.md와 최신 검증 기록을 읽고, 키 없이 36개 모델 재등장과 다중 추적을 재현해 주세요. 1월 3일 주의 실제 전환 검증이 남았는지 확인한 뒤 로컬에서 작업을 이어가세요. 기존 검증 커밋과 main은 유지하고 공개 배포와 공모전 재제출은 보류해 주세요.
