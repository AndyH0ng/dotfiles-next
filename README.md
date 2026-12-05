# dotfiles

macOS 개발 환경을 chezmoi 하나로 설치하고 맞추는 저장소예요. 처음 설치할 때 폰트, 언어, 에디터, AI 에이전트를 고를 수 있어서 필요한 것만 설치할 수 있어요. 셸은 zsh, 터미널은 Ghostty로 고정이에요.

> [!NOTE]
> 기존 저장소의 설정을 영역별 PR로 옮기는 중이에요. 아직 설치할 수 있는 상태가 아니에요.

## 선택지

| 질문 | 선택지 | 기본값 |
|---|---|---|
| 터미널 폰트 | SF Mono Ligature, Cascadia Code, IBM Plex Mono, SF Mono | SF Mono Ligature |
| 언어 | Node, Python, Bun, Java, Rust | Node, Python |
| 에디터 | VS Code 설치 여부 | 설치 안 함 |
| AI 에이전트 | Claude Code, Codex | 설치 안 함 |

## 기여하기

커밋 메시지와 PR 제목은 [Conventional Commits](https://www.conventionalcommits.org/ko/v1.0.0/)를 따르고, 설명은 한국어로 써요.

```text
feat(ghostty): 폰트 선택지 추가
```

커밋하기 전에 저장소의 git hook을 켜세요. 커밋 메시지 형식, 비밀값 유출, 스크립트 문법과 init 선택지를 검사해요. CI도 같은 검사를 실행해요.

```sh
brew install gitleaks shellcheck actionlint zizmor chezmoi jq mise uv ruff
git config core.hooksPath .githooks
```

`main`에는 PR로만 반영해요. PR은 squash로 머지해서 PR 제목이 그대로 커밋 메시지가 돼요.
