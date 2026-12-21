# dotfiles

명령 한 줄로 새 Mac에 개발 환경을 갖출 수 있어요. 설치할 때 폰트, 언어, AI 에이전트 같은 선택지를 고르면 고른 것만 설치하고 설정해요. 셸은 zsh, 터미널은 Ghostty예요. 설치와 적용은 [chezmoi](https://chezmoi.io/)가 맡아요.

> [!IMPORTANT]
> Apple Silicon Mac만 지원해요. Homebrew가 `/opt/homebrew`에 있다고 가정하기 때문이에요.

## 시작하기

1. Xcode Command Line Tools를 설치하세요. 저장소를 받을 때 git이 필요해요.

   ```sh
   xcode-select --install
   ```

2. chezmoi로 저장소를 받고 적용하세요. Homebrew가 없으면 이 단계에서 함께 설치해요.

   ```sh
   sh -c "$(curl -fsLS get.chezmoi.io)" -- init --apply AndyH0ng/dotfiles-next
   ```

3. 설치 질문에 답하세요. 답은 처음 한 번만 물어보고 이 Mac에 저장해요.
4. 설치가 끝나면 Ghostty를 여세요. 프롬프트와 폰트, 테마가 바로 적용돼 있어요.

## 설치 질문

| 질문 | 선택지 | 기본값 |
|---|---|---|
| 터미널 폰트 | SF Mono Ligature, Cascadia Code, IBM Plex Mono, SF Mono | SF Mono Ligature |
| 언어 | Node, Python, Bun, Java, Rust | Node, Python |
| VS Code | 설치, 설치 안 함 | 설치 안 함 |
| AI 에이전트 | Claude Code, Codex | 없음 |
| MCP 서버 | [Chrome DevTools](https://github.com/ChromeDevTools/chrome-devtools-mcp), Safari, Atuin | 없음 |
| 앱 | [OrbStack](https://orbstack.dev/), UI 폰트 SF Pro와 SUIT, Notion, Figma, [LaunchOS](https://launchosapp.com/), [wBlock](https://skula.me/project/wblock/) | 없음 |
| macOS 설정 | 키 반복 속도와 Finder 기본 설정, Caps Lock 한영 전환, 덮개를 닫아도 에이전트 작업 계속 | 없음 |
| Git 사용자 | 이름, 이메일 | 현재 git 설정 |

- MCP 서버는 AI 에이전트를 하나 이상 골랐을 때만 물어봐요.
- 덮개를 닫아도 에이전트 작업 계속은 AI 에이전트를 하나 이상 골랐을 때만 설치해요.
- Codex를 고르면 Python도 설치해요. Codex 설정을 합치는 스크립트가 uv로 돌아가기 때문이에요.
- Chrome DevTools MCP를 고르면 Bun과 Chrome Canary도 설치해요.

목록 질문은 방향키로 움직이고 `x`로 켜고 끈 뒤 Enter로 넘어가요. 폰트는 하나만 고를 수 있고, 아무것도 고르지 않으면 기본값을 써요.

질문 없이 모두 기본값으로 설치하려면 `--promptDefaults`를 붙이세요.

```sh
sh -c "$(curl -fsLS get.chezmoi.io)" -- init --apply --promptDefaults AndyH0ng/dotfiles-next
```

## 구성

| 영역 | 설치하고 설정하는 것 |
|---|---|
| 셸 | zsh, [antidote](https://antidote.sh/) 플러그인, [starship](https://starship.rs/) 프롬프트, [zsh-patina](https://github.com/michel-kraemer/zsh-patina) 문법 강조, [atuin](https://atuin.sh/) 히스토리, [zoxide](https://github.com/ajeetdsouza/zoxide), 첫 프롬프트를 먼저 띄우는 [zsh-defer](https://github.com/romkatv/zsh-defer), 도구 초기화 스크립트 캐시 |
| 터미널 | Ghostty, 고른 폰트와 Pretendard 한글 폰트, [tinty](https://github.com/tinted-theming/tinty)로 맞춘 [base16-snazzy](https://github.com/tinted-theming/schemes/blob/spec-0.11/base16/snazzy.yaml) 테마 |
| CLI 도구 | [eza](https://eza.rocks), [bat](https://github.com/sharkdp/bat), [fd](https://github.com/sharkdp/fd), [ripgrep](https://github.com/BurntSushi/ripgrep), [ast-grep](https://ast-grep.github.io/), [yq](https://github.com/mikefarah/yq), [fzf](https://junegunn.github.io/fzf/), jq, [xh](https://github.com/ducaale/xh), [lazygit](https://github.com/jesseduffield/lazygit), gh |
| Git | [delta](https://dandavison.github.io/delta/)로 보는 diff, [mergiraf](https://mergiraf.org) 구조 병합, 서명 키가 있는 Mac에서만 SSH 커밋 서명 |
| 언어 | [mise](https://mise.jdx.dev/)로 `mise.lock`에 고정한 버전의 고른 언어 설치, Python을 고르면 [uv](https://docs.astral.sh/uv/)와 [ruff](https://docs.astral.sh/ruff/)도 설치 |
| AI 에이전트 | Claude Code와 Codex 공통 설정, 일회용 Python 스크립트를 실행할 uv, 상태 표시줄, 고른 MCP 서버 등록, atuin으로 에이전트 세션과 실행한 명령 기록, Codex 상주 데몬 끄기, [gh-stack](https://github.com/github/gh-stack)과 [gh-pr-review](https://github.com/agynio/gh-pr-review) 확장, gh-stack 스킬 |
| 개인정보 | Homebrew, gh와 여러 CLI 도구의 사용 통계 전송 끄기 |
| macOS | 키 반복 속도, 자동 고침 끄기, Finder 경로 막대, `.DS_Store` 만들지 않기 |

### AI 에이전트용 gh 도구

에이전트가 PR을 쌓고 리뷰 스레드를 처리할 수 있게 gh 확장 두 개와 gh-stack 스킬을 설치해요. 버전은 [gh.toml](.chezmoidata/gh.toml)에 고정해요.

- gh-stack으로 앞 PR에 기대는 PR을 쌓고, 앞 PR이 머지되면 나머지를 rebase해서 다시 올려요.
- gh-pr-review로 리뷰 스레드를 JSON으로 읽고, 답하고, 해결 처리해요.

gh 확장은 gh에 로그인해야 설치돼요. 처음 적용할 때 로그인하지 않았으면 로그인한 뒤 다시 적용하세요.

```sh
gh auth login
chezmoi apply
```

### AI 에이전트 안전장치

에이전트를 고르면 에이전트가 실수해도 되돌릴 수 있게 환경을 바꿔요.

- 에이전트 셸의 `rm`은 파일을 휴지통으로 옮겨요. 임시 폴더 안의 파일만 바로 지워요. Claude Code는 세션을 시작할 때 hook이, Codex는 셸 환경 변수가 이 `rm`을 PATH 앞에 넣어요.
- 강제 푸시와 작업을 버리는 git 명령은 실행하기 전에 사용자에게 물어요. 시키면 승인한 뒤 실행하고, 에이전트가 혼자서는 실행하지 못해요.
  - Claude Code는 Bash 명령을 셸처럼 나눠 읽는 hook으로 알아봐요. `-uf`처럼 묶은 플래그, `git -c`나 `git -C` 뒤, `&&` 뒤, `bash -c` 안에 쓴 `--force` 계열, `-f`, `+` refspec, `--mirror`를 모두 찾아요. 권한 설정의 확인 패턴도 함께 둬요.
  - 작업을 버리는 명령은 `reset --hard`, `clean -f`, `checkout -- <경로>`, `restore`, `stash drop`, `branch -D`, 원격 브랜치 삭제예요.
  - Codex 규칙도 같은 명령을 물어요. Codex 규칙은 명령의 앞부분만 비교해서 `git push` 바로 뒤나 원격 이름 바로 뒤에 쓴 옵션만 알아봐요.
- Claude Code가 SSH 키, AWS·Docker·npm·gh 자격 증명, Codex 인증 파일, `.env` 파일을 읽지 못하게 막아요.
- Chrome DevTools MCP 서버는 나온 지 7일이 지난 버전으로 고정해요. 브라우저 세션에 붙는 서버라 검토하지 않은 최신판을 바로 쓰지 않아요.

### 에이전트 세션 기록

에이전트를 고르면 Claude Code와 Codex 세션을 셸 기록처럼 검색하고 이어 갈 수 있어요. `atuin resume`으로 지난 세션을 골라 이어 가세요.

- 세션은 atuin 데몬이 모아요. atuin이 처음 필요할 때 데몬을 띄워요.
- 에이전트가 실행한 명령은 셸 기록에도 남아요. 어느 에이전트가 실행했는지도 함께 남아서 `atuin search`와 Ctrl+R로 찾을 수 있어요. 적용할 때 `atuin setup`이 Claude Code와 Codex에 hook을 걸어요.
- 명령 출력은 기록하지 않아요. 비밀값은 atuin이 아는 형식만 가려요.
- Atuin 18.29에서는 `atuin threads`로 에이전트 대화를 검색하고 읽을 수 있어요. 예전 명령인 `atuin ai`도 호환성을 위해 남아 있어요. `[ai]`의 `enabled = false`는 구버전에서 AI 명령 생성을 끄는 설정이에요.
- 다른 형식의 비밀값을 가리려면 [atuin 설정 템플릿](dot_config/private_atuin/config.toml.tmpl)의 `[security]`에 `redact_patterns`로 패턴을 넣으세요. 기록하지 않을 명령은 같은 파일 맨 위의 `history_filter`에 넣으세요. `~/.config/atuin/config.toml`을 직접 고치면 다음 적용 때 덮어써져요.
- 기록은 이 Mac에만 남아요. atuin 동기화를 켜면 종단 간 암호화해서 올려요.
- Ctrl+T는 그대로 fzf 파일 찾기예요. atuin이 Ctrl+T를 가져가지 않게 막았어요.
- 켜기 전에 있던 세션은 `atuin threads import`로 가져오세요.
- MCP 서버에서 Atuin을 고르면 에이전트가 셸 기록과 지난 세션을 검색할 수 있어요.

### 덮개를 닫아도 에이전트 작업 계속

에이전트가 작업하는 동안에는 덮개를 닫아도 Mac이 잠들지 않아요. 전원에 연결하지 않은 채 배터리가 30% 아래로 떨어지면 다시 잠들 수 있게 풀어요.

시스템 설정을 바꾸기 때문에 처음 적용할 때 sudo 암호를 물어요. `pmset disablesleep`을 바꿀 수 있는 sudoers 규칙과, 부팅할 때 이 값을 0으로 되돌리는 LaunchDaemon을 설치해요. 직접 `pmset disablesleep`을 켜 두고 쓴다면 이 옵션을 고르지 마세요. 작업이 끝나면 가드가 값을 0으로 되돌려요.

### 셸 시작 캐시

starship, zoxide, fzf, atuin, Homebrew의 초기화 스크립트를 `~/.cache/zsh/init-*.zsh`에 저장해 두고 셸을 열 때마다 읽어요. 도구를 매번 실행하지 않아서 셸이 더 빨리 떠요.

- 도구를 업그레이드하면 캐시를 자동으로 다시 만들어요.
- mise는 초기화 출력에 그때의 PATH가 들어가서 캐시하지 않아요.
- 캐시가 꼬인 것 같으면 `~/.cache/zsh/init-*.zsh`를 지우고 새 셸을 여세요.

### 자동 완성

Homebrew로 설치한 도구는 완성 파일이 함께 설치돼요. mise로 설치한 도구처럼 완성 파일이 없는 도구는 도구가 직접 출력하는 완성 스크립트를 셸 시작 캐시에 저장해서 써요.

- pnpm, bun, lefthook, rustup, tinty, qpdf는 초기화 스크립트처럼 캐시해요. 설치하지 않은 도구는 건너뛰어요.
- cargo는 Rust 툴체인에 들어 있는 완성 파일을 써요.
- gh는 git의 pager 설정을 따르지 않아서 `GH_PAGER=delta`를 따로 지정해요. `gh pr diff`도 `git diff`처럼 delta로 보여요.
- gh는 저장소 이름을 완성하지 않아요. `gh repo clone`, `view`처럼 저장소를 받는 자리와 `-R`, `--repo` 뒤에서는 내 저장소와 내가 속한 조직, 협업 중인 저장소 목록을 보여 줘요. 목록은 처음 Tab을 누를 때 받아서 계정별로 `~/.cache/zsh/gh-repos-<호스트>-<계정>`에 하루 동안 저장해요. 받지 못하면 이전 목록을 쓰고 5분 뒤에 다시 받아요. 새로 만든 저장소가 안 보이면 이 파일을 지우세요.

### Caps Lock 한영 전환

macOS 기본 Caps Lock 전환은 키를 뗄 때 입력 소스가 바뀌어서, 빠르게 치면 첫 글자가 이전 언어로 들어가요. 이 설정은 Caps Lock을 F18로 바꾸고, F18을 누르는 순간 입력 소스가 바뀌게 해요. 로그인할 때마다 LaunchAgent가 매핑을 다시 적용해요.

## 사용법

다른 Mac에서 바꾼 설정을 받아 적용하세요.

```sh
chezmoi update
```

설치할 항목을 바꾸려면 다음 명령을 실행하세요. 전에 고른 답이 기본값으로 나와요.

```sh
chezmoi init --prompt --apply
```

선택을 해제해도 설치한 앱과 언어는 그대로 남아요. 이미 적용한 설정은 아래 방법으로 되돌리세요.

| 선택을 해제한 항목 | 되돌리는 방법 |
|---|---|
| 키 반복 속도와 Finder 기본 설정 | [처음 저장한 값으로 복원하세요.](#macos-기본-설정-복원) |
| MCP 서버 | Claude Code는 `claude mcp remove <이름> -s user`를 실행하세요. Codex는 `~/.codex/config.toml`에서 해당 `[mcp_servers.<이름>]`을 지우세요. |
| Caps Lock 한영 전환 | `~/.local/bin/hangul-capslock uninstall`을 실행하세요. |
| 덮개를 닫아도 에이전트 작업 계속 | 아래 명령을 실행하세요. |

```sh
launchctl bootout "gui/$(id -u)/local.agent-sleep-guard"
rm ~/Library/LaunchAgents/local.agent-sleep-guard.plist ~/.local/bin/agent-sleep-guard
sudo pmset -a disablesleep 0 && pmset -g | grep -Eq 'SleepDisabled[[:space:]]+0$' \
  && sudo rm /etc/sudoers.d/agent-sleep-guard /Library/LaunchDaemons/local.agent-sleep-guard-reset.plist
```

### macOS 기본 설정 복원

키 반복 속도와 Finder 설정을 처음 저장한 값으로 되돌릴 수 있어요. [이 저장소가 관리하는 설정](.chezmoidata/macos.toml)만 복원해요. 처음에 값이 없던 항목은 삭제해요.

> [!IMPORTANT]
> 처음 저장한 뒤에 직접 바꾼 값도 덮어써요. 저장 기능을 쓰기 전에 이미 바뀐 값은 그 이전으로 되돌릴 수 없어요.

1. `chezmoi init --prompt --apply`를 실행하세요. `macOS tweaks`에서 `Key repeat and Finder defaults` 선택을 해제하세요.
2. 다음 명령으로 저장한 값을 복원하세요.

   ```sh
   "$(chezmoi source-path)/scripts/macos-defaults" restore
   ```

3. 로그아웃한 뒤 다시 로그인하세요.

설정을 적용하기 전에 항목별로 값을 한 번씩 저장해요. 기본 저장 경로는 `~/.local/state/dotfiles/macos-defaults`예요. `XDG_STATE_HOME`을 지정했다면 `$XDG_STATE_HOME/dotfiles/macos-defaults`에 저장해요.

### 개인 설정

`~/.claude/CLAUDE.md`와 `~/.codex/AGENTS.md`에서는 `dotfiles:agent-instructions` 표시 사이만 이 저장소가 관리해요. 표시 밖에 쓴 개인 지침은 적용해도 그대로 남아요. `~/.claude/settings.json`에는 공통 키만 합치고, 플러그인과 모델 같은 개인 설정은 건드리지 않아요.

## 기여하기

커밋 메시지와 PR 제목은 [Conventional Commits](https://www.conventionalcommits.org/ko/v1.0.0/)를 따르고, 설명은 한국어로 써요.

```text
feat(ghostty): 폰트 선택지 추가
```

커밋하기 전에 검사 도구를 설치하고 저장소의 git hook을 켜세요. hook은 커밋 메시지 형식, 비밀값 유출, 스크립트 문법을 검사해요. 설치 질문의 여러 조합으로 파일을 만들어 적용까지 시험해요. CI도 같은 검사를 실행해요.

```sh
brew install gitleaks shellcheck actionlint zizmor chezmoi jq mise uv ruff
git config core.hooksPath .githooks
```

설치 질문을 고쳤으면 직접 답해 보세요. 임시 폴더에서 질문만 하고 저장될 답을 보여 줘요. 아무것도 설치하거나 적용하지 않아요.

```sh
scripts/try-init
```

`main`에는 PR로만 반영할 수 있어요. PR은 squash로 머지해서 PR 제목이 그대로 커밋 메시지가 돼요.
