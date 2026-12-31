# 운영 안내

사이트는 스스로 돌아갑니다. 확인할 일이 생기면 GitHub 이슈가 열리고 메일이 옵니다. 이슈가 없으면 할 일도 없습니다.

아래 명령은 터미널에 그대로 붙여 넣으면 됩니다. `gh`로 GitHub에 로그인되어 있어야 합니다.

## 무엇이 언제 도나

시각은 한국 시간입니다. GitHub이 바쁘면 몇십 분 늦거나 하루 거를 수 있습니다. 다음 날 이어서 하므로 그냥 두면 됩니다.

| 언제 | 하는 일 | 작업 이름 |
|---|---|---|
| 날마다 05:17, `main`에 올릴 때 | GenRank.com에 새 측정 주가 있는지 보고, 사이트를 만들어 검사하고, 배포하고, 공개 주소를 열어 확인 | Pages |
| 직접 실행할 때만 | 허가번호 자료를 식약처 목록과 대조. 자료는 고치지 않음. 한 달에 한 번쯤 권합니다. 식약처 검색 사이트의 약관이 정기적인 자동 조회를 정해 두지 않아 예약하지 않았습니다 | Register |
| 매달 3일 01:41 | 식약처 허가 목록(`static/registry/`)을 새로 받음 | Register |
| 풀 리퀘스트를 열거나 고칠 때 | 테스트와 시험 빌드. 배포하지 않고 키도 쓰지 않음 | Checks |

최근에 돈 기록을 봅니다.

```bash
gh run list -R dnwn0311/genrank-one-device --limit 10
```

지금 바로 한 번 돌립니다.

```bash
gh workflow run pages.yml -R dnwn0311/genrank-one-device
```

```bash
gh workflow run register.yml -R dnwn0311/genrank-one-device
```

## 실패 알림 읽는 법

이슈는 종류마다 하나만 열립니다. 계속 실패하면 같은 글의 내용이 바뀌고, 새 문제가 더해질 때만 댓글이 달립니다. 다시 성공하면 저절로 닫힙니다. 이슈는 누구나 볼 수 있으므로 키나 받은 답변의 글은 적지 않습니다. **하루 이틀은 두고 봐도 됩니다.** 사이트는 마지막으로 성공한 상태로 계속 열립니다.

| 이슈에 적힌 말 | 뜻 | 할 일 |
|---|---|---|
| 질문 … 주 실패 | 질문 하나의 그 주 답변을 받지 못했습니다. 나머지는 새 자료입니다 | 날마다 다시 시도합니다. 일주일 넘으면 GenRank.com에서 그 질문이 아직 있는지 확인합니다 |
| 더는 묻지 않는 질문입니다 | GenRank.com이 질문을 끝냈습니다 | `data/licences.json`의 `questions`에서 빼거나 알려 준 새 질문으로 바꿉니다 |
| 등록명을 바꿔 더는 세지 못합니다 | GenRank.com에서 제품 이름이 바뀌었습니다 | 같은 제품이 맞는지 확인하고 새 이름을 `data/licences.json`의 `match`에 넣습니다 |
| API 인증 실패(401) | 현재 실행 환경에서 제공한 키로 인증할 수 없습니다 | 실행 환경의 키 설정과 발급 상태를 확인한 뒤 필요할 때만 [키 바꾸기](#api-키-바꾸기) |
| API 접근 거부(403) | API 요청에 대한 접근이 거부됐습니다 | 조회 권한을 확인하세요. 브라우저의 질문 원문 접속 오류와는 별개입니다. |
| GENRANK_API_KEY가 없습니다 | 저장소에 키가 없습니다 | [키 바꾸기](#api-키-바꾸기) |
| 요청 한도에 도달했습니다 | 오늘이나 이번 달 요청을 다 썼습니다 | 그냥 둡니다. 다음 날 이어서 받습니다 |
| 자료 형식이 예상과 다릅니다 | GenRank.com API가 바뀌었습니다 | 이틀 넘게 이어지면 코드를 고쳐야 합니다 |
| 최신 주(…)가 저장된 주보다 이전 | GenRank.com이 최근 측정을 거둬들였습니다 | 그냥 둡니다. 일주일 넘으면 GenRank.com에 문의합니다 |
| 새 측정이 없습니다 | 2주 가까이 새 자료가 없습니다 | GenRank.com에 측정이 멈췄는지 확인합니다 |
| 작업대(/review/)의 자료를 새로 받지 못했습니다 | 연구용 화면만 예전 자료입니다 | 급하지 않습니다 |
| 저장소에 올리지 못했습니다 | 새 자료가 사이트에는 실렸지만 저장소에는 없습니다 | 다음 날 저절로 풀립니다. 이어지면 `main` 브랜치 보호 규칙을 확인합니다 |
| 테스트가 실패해, 사이트를 만들지 못했습니다 | 최근에 고친 내용에 문제가 있습니다 | 이슈의 "이 실행" 링크를 열어 빨간 단계를 봅니다. 마지막에 올린 변경을 고치거나 되돌립니다 |
| 배포가 실패했습니다 | GitHub 쪽 문제일 때가 많습니다 | [GitHub 상태](https://www.githubstatus.com)를 보고 하루 기다립니다 |
| 공개 주소에서 새 자료를 확인하지 못했습니다 | 배포는 끝났는데 옛 화면이 보입니다 | 사이트를 직접 열어 봅니다. 열리지 않으면 [되돌리기](#이전-배포로-되돌리기) |
| 허가 재확인에서 확인할 것 | 식약처 기록이 우리 자료와 다릅니다 | 적힌 허가번호를 식약처에서 찾아보고 `data/licences.json`을 고칩니다. **사기 전에 보는 정보이므로 먼저 처리합니다** |
| 식약처 목록에 연결하지 못했습니다 | GitHub 서버에서 식약처가 열리지 않습니다 | 두 주 넘게 이어지면 내 컴퓨터에서 아래 명령으로 확인합니다 |
| 허가 목록을 새로 받지 못했습니다 | 저장된 목록을 그대로 씁니다 | 키 문제라면 [키 바꾸기](#api-키-바꾸기), 아니면 다음 달에 다시 시도합니다 |

프로젝트 폴더에서 허가번호를 직접 대조합니다. 10분쯤 걸립니다.

```bash
python3.12 check_licences.py
```

공개된 사이트가 정상인지 확인합니다.

```bash
python3.12 .github/scripts/live_check.py https://dnwn0311.github.io/genrank-one-device/
```

이슈조차 오지 않고 멈출 수도 있습니다. 자료가 13일 넘게 오래되면 사이트가 화면에 어느 주 자료인지 알리므로, 가끔 사이트를 열어 보세요.

## API 키 바꾸기

공개 사이트의 수집 작업은 GitHub Actions 비밀 값 `GENRANK_API_KEY`를 사용합니다. 로컬 PC의 키는 별도입니다. 한쪽을 바꿔도 다른 쪽은 변경되지 않습니다.

[공식 키 관리 안내](https://www.genrank.com/api-key)에 따르면 한 계정에 활성 키는 하나입니다. 새로 발급하면 종전 키는 1분 안에 중지됩니다. 사용 중인 키를 이미 갖고 있다면 해당 환경의 설정만 수정합니다. API 키 자체를 코드·명령 인수·이슈·채팅·로그에 적지 마세요.

키 교체 전후에는 `python -B -X utf8 collect.py --check-api`로 실제 두 경로를 점검합니다. 401이면 재시도 없이 중단합니다. 서버가 전달한 사유는 정해진 진단 문구로만 표시합니다. 403은 권한, 429는 사용량을 먼저 확인합니다. 배포 성공만으로 API 인증 상태를 판단할 수 없습니다.

1. 키가 유출되거나 사라져 재발급이 필요할 때는 먼저 기존 키를 사용하는 다른 작업을 확인하고, GenRank.com 계정에서 교체합니다.
2. 아래 명령을 실행하고 새 키를 붙여 넣습니다. 화면에 보이지 않는 것이 정상입니다.

```bash
gh secret set GENRANK_API_KEY -R dnwn0311/genrank-one-device
```

3. 저장소의 main에 검증 워크플로가 있다면 아래 명령으로 실행합니다. 배포 및 자료 변경 없이 GitHub에 설정된 키로 최근 4주를 대조합니다.

```bash
gh workflow run verify-genrank.yml --ref main -R dnwn0311/genrank-one-device
```

4. 실행 로그에서 각 요청과 최종 일치 결과를 확인합니다. 자료의 주가 달라 검산을 중단한 경우는 인증 실패와 구분합니다. 공개 사이트 업데이트는 별도 배포 절차를 따릅니다.

식약처 허가 목록에 쓰는 공공데이터포털 키도 같은 방법으로 바꿉니다. 키를 받는 방법은 [registry.md](registry.md)에 있습니다. 이 키를 넣지 않으면 목록 갱신만 건너뜁니다.

```bash
gh secret set DATA_GO_KR_KEY -R dnwn0311/genrank-one-device
```

## 이전 배포로 되돌리기

최근 14일 안의 배포로 되돌릴 수 있습니다. **순서가 중요합니다.** 멈춘 작업은 다시 실행할 수 없으므로, 먼저 되돌리고 그다음에 멈춥니다.

1. 바로 전에 성공한 배포를 다시 올립니다. 1~2분 걸립니다.

```bash
R=dnwn0311/genrank-one-device; gh run rerun -R $R --job "$(gh run view -R $R "$(gh run list -R $R --workflow pages.yml --branch main --status success --limit 2 --json databaseId --jq '.[1].databaseId')" --json jobs --jq '.jobs[] | select(.name=="deploy").databaseId')"
```

   '공개 주소에서 새 자료를 확인하지 못했습니다' 이슈를 보고 왔다면 명령의 `.[1]`을 `.[0]`으로 바꿉니다. 그때는 실패한 배포가 성공 목록에 없어서 첫 번째가 바로 전 배포입니다.

   더 예전으로 가려면 [Pages 실행 목록](https://github.com/dnwn0311/genrank-one-device/actions/workflows/pages.yml)에서 날짜를 골라 열고, 왼쪽 `deploy` 옆의 다시 실행 단추를 누릅니다.

2. 사이트를 열어 돌아왔는지 확인합니다.
3. 다음 날 아침 문제의 상태로 다시 배포되지 않게 멈춥니다.

```bash
gh workflow disable pages.yml -R dnwn0311/genrank-one-device
```

4. 문제를 고쳐 `main`에 올린 뒤 다시 켜고 돌립니다.

```bash
gh workflow enable pages.yml -R dnwn0311/genrank-one-device
```

```bash
gh workflow run pages.yml -R dnwn0311/genrank-one-device
```

## 모두 멈추기

자동 작업을 멈춥니다. 사이트는 지금 모습으로 계속 열립니다.

```bash
gh workflow disable pages.yml -R dnwn0311/genrank-one-device
```

```bash
gh workflow disable register.yml -R dnwn0311/genrank-one-device
```

다시 켭니다.

```bash
gh workflow enable pages.yml -R dnwn0311/genrank-one-device
```

```bash
gh workflow enable register.yml -R dnwn0311/genrank-one-device
```

사이트까지 내리려면 저장소의 Settings → Pages에서 **Unpublish site**를 누릅니다.

## 비용과 한도

공개 저장소로 두면 돈이 들지 않습니다. 2026년 12월 24일에 GitHub 문서에서 확인한 내용입니다.

| 항목 | 한도 | 지금 쓰는 양 |
|---|---|---|
| GitHub Actions | 공개 저장소는 무료 | 하루 5분 안팎 |
| GitHub Pages | 사이트 1 GB, 한 달 전송량 100 GB(권고) | 사이트 약 10 MB |
| GenRank.com 요청 | 1분에 10회. 2027년 1월 19일 뒤에는 하루 100회 | 평소 하루 2회, 새 주가 나온 날 27회, `data/licences.json`을 고친 날 54회 |

- 저장소를 비공개로 돌리면 무료 계정에서는 Pages가 꺼지고 Actions 시간도 셉니다.
- 하루 한도를 넘으면 받은 데까지 저장하고 다음 날 이어서 받습니다.
- 공개 저장소에 60일 동안 아무 활동이 없으면 GitHub이 예약 작업을 끕니다. 새 측정 주가 저장될 때마다 커밋이 생기므로 평소에는 해당하지 않습니다. GenRank.com 측정이 오래 멈췄다면 [모두 멈추기](#모두-멈추기)의 "다시 켭니다" 명령으로 켭니다.

## 고치기 전에 확인하기

배포 전에 도는 검사와 같습니다. 프로젝트 폴더에서 실행합니다. Python 3.12 이상과 Node.js 22 이상이 필요합니다.

```bash
PYTHON=python3.12 bash .github/scripts/checks.sh
```

`tests/fixtures/answers.json`은 테스트가 쓰는 고정 자료입니다. 매주 바뀌는 `data/answers.json`으로 시험하면 자료가 달라졌다는 이유로 사이트가 멈출 수 있어 따로 둡니다.
