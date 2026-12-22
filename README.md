# dotfiles

Apple Silicon Mac에서 쓰는 Ghostty, zsh, Git 설정이에요.
[chezmoi](https://chezmoi.io/)로 설정을 적용하고 Homebrew와 mise로 개발 도구를 설치해요.

## 설치

Xcode Command Line Tools가 없으면 먼저 설치하세요.

```sh
xcode-select --install
```

설치가 끝나면 아래 명령을 실행하세요. Homebrew가 없으면 `/opt/homebrew`에 자동으로 설치돼요.

```sh
sh -c "$(curl -fsLS get.chezmoi.io)" -- init --apply AndyH0ng/dotfiles-next
```

목록에서 `x`로 항목을 고르고 Enter로 넘어가세요. 기본값을 쓰려면 `--apply` 뒤에 `--promptDefaults`를 붙이세요.

## 기본 구성

| 항목 | 설정 |
| --- | --- |
| [Ghostty](dot_config/ghostty/config.tmpl) | Snazzy 테마, 한글 폰트 Pretendard, 다른 창에서 작업할 때 10초 이상 걸린 명령의 완료 알림 |
| [zsh](dot_zshrc) | Starship 프롬프트, 명령 자동 제안과 문법 강조, Tab으로 완성 후보 검색, 초기화·자동 완성 스크립트 캐시 |
| 탐색 | Ctrl+R로 명령 기록 검색, Ctrl+T로 파일 검색과 미리 보기, `z`로 자주 쓰는 디렉터리 찾아가기 |
| [Git](dot_gitconfig) | delta로 diff 보기, Mergiraf로 코드 구조에 맞춰 병합, 서명 키가 있으면 SSH 커밋 서명 |
| [GitHub CLI](dot_config/zsh/gh-repos.zsh) | `gh repo clone`이나 `-R` 뒤에서 Tab으로 저장소 이름 완성, `gh pr diff`도 delta로 보기 |
| [CLI](.chezmoitemplates/Brewfile) | `ls`와 `tree`는 eza로, `cat`은 bat으로 확장. fd, ripgrep, ast-grep, jq, yq, gh, lazygit 설치 |
| [사용 통계](.chezmoidata/telemetry.toml) | Homebrew, gh, Next.js 등의 사용 통계 전송 끄기 |

## 설치 옵션

| 항목 | 기본값 | 다른 선택지 |
| --- | --- | --- |
| 터미널 폰트 | SF Mono Ligature | Cascadia Code, IBM Plex Mono, SF Mono |
| [언어](dot_config/mise/mise.lock) | Node.js + pnpm, Python + uv + Ruff | Bun, Java 21, Rust |
| 앱 | 없음 | VS Code, OrbStack, Notion, Figma, LaunchOS, wBlock |
| UI 폰트 | 없음 | SF Pro, SF Compact, SUIT, SUITE 묶음 |

에이전트와 macOS 설정은 기본으로 꺼져 있어요.

### [Claude Code와 Codex](docs/agents.md)

- Atuin에 세션과 명령을 기록해요. `atuin resume`으로 지난 작업을 이어갈 수 있어요.
- 에이전트 셸의 `rm`은 파일을 휴지통으로 옮겨요. 임시 디렉터리 안에서는 바로 삭제해요.
- 강제 푸시나 `git reset --hard` 같은 명령에 [승인 규칙](docs/agents.md#파일-삭제와-git)을 적용해요.
- gh-stack으로 PR을 쌓고 gh-pr-review로 리뷰에 답하거나 스레드를 해결할 수 있어요.
- MCP 서버는 Chrome DevTools, Safari, Atuin 중에서 고를 수 있어요.

Codex를 고르면 Python을, Chrome DevTools MCP를 고르면 Bun과 Chrome Canary를 함께 설치해요.

### [macOS 설정](docs/macos.md)

- **키 반복과 Finder**를 고르면 키 반복이 빨라지고 Finder에 경로 막대가 생겨요. 네트워크·USB 드라이브에 `.DS_Store`를 만들지 않고, 휴지통에 넣은 지 30일이 지난 항목은 자동으로 삭제해요.
- **Caps Lock 한영 전환**은 기본적으로 키를 뗄 때 동작해요. 그래서 빠르게 타이핑하면 첫 글자가 이전 언어로 입력돼요. 이 옵션을 켜면 키를 누르는 즉시 전환돼요.
- **마우스 스크롤**을 켜면 휠 마우스만 트랙패드와 반대 방향으로 부드럽게 스크롤돼요. [Mac 전체를 제어하는 권한](docs/macos.md#마우스-스크롤)이 필요해요.
- **잠자기 방지**를 켜면 덮개를 닫아도 에이전트가 계속 작업해요. 설치할 때 `sudo` 권한이 필요해요.

## 설정 변경

| 작업 | 명령 |
| --- | --- |
| 원격 변경 사항을 받아서 적용 | `chezmoi update` |
| 로컬 변경 사항 적용 | `chezmoi apply` |
| 설치 옵션 다시 선택 | `chezmoi init --prompt --apply` |

선택을 해제해도 설치한 앱과 언어는 남아요. [macOS 설정 복원](docs/macos.md)과 [MCP 서버 삭제](docs/agents.md#mcp-서버-삭제)는 따로 해야 해요.

이 Mac에서만 쓸 셸 설정은 `~/.zshrc.local`에, Ghostty 설정은 `~/.config/ghostty/config.local`에 넣으세요.
`~/.gitconfig`는 심볼릭 링크라서 `git config --global`로 설정을 바꾸면 [저장소의 파일](dot_gitconfig)도 바뀌어요.

[전체 설치 옵션](.chezmoidata/choices.toml) · [기여 가이드](.github/CONTRIBUTING.md)
