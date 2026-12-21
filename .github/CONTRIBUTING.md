# 기여하기

저장소 루트에서 검사 도구를 설치하고 Git 훅을 켜세요.

```sh
brew install gitleaks shellcheck actionlint zizmor chezmoi jq mise uv ruff
git config core.hooksPath .githooks
```

커밋 전에 [린트와 테스트](../.githooks/lint)를 직접 실행하려면 다음 명령을 쓰세요.

```sh
.githooks/lint
```

[설치 질문](../.chezmoidata/choices.toml)을 고쳤다면 `scripts/try-init`으로 답을 확인하세요.
임시 홈 디렉터리에서 질문만 띄우고 실제 설정은 바꾸지 않아요.

커밋 메시지와 PR 제목은 [Conventional Commits](https://www.conventionalcommits.org/ko/v1.0.0/) 형식으로 쓰고 설명은 한국어로 적어 주세요.
`main`에 squash로 병합할 때 PR 제목이 커밋 메시지가 돼요.

```text
feat(ghostty): 폰트 선택지 추가
```
