# Claude Code와 Codex

개인 지침은 `~/.claude/CLAUDE.md`와 `~/.codex/AGENTS.md`의 `dotfiles:agent-instructions` 블록 밖에 적으세요.
Claude Code의 모델과 플러그인, Codex의 프로젝트 신뢰 설정은 그대로 유지돼요.

## GitHub CLI 확장

`gh-tools: skipped gh extensions`가 뜨면 로그인한 뒤 다시 적용하세요.
이때 [gh-stack과 gh-pr-review](../.chezmoidata/gh.toml)를 설치해요.

```sh
gh auth login
chezmoi apply
```

## 세션과 명령 기록

| 작업 | 단축키 또는 명령 |
| --- | --- |
| 셸과 에이전트가 실행한 명령 검색 | Ctrl+R |
| 지난 대화 검색 | `atuin threads` |
| 세션 이어가기 | `atuin resume` |
| 설치 전 세션 가져오기 | `atuin threads import` |

Atuin 동기화를 켜기 전까지 기록은 이 Mac에만 남아요.
Atuin MCP를 켜면 에이전트도 셸 기록과 지난 대화를 검색할 수 있어요.

명령 출력은 저장하지 않지만 명령에 직접 쓴 비밀값은 남을 수 있어요.
[Atuin 설정](../dot_config/private_atuin/config.toml.tmpl)에서 제외할 명령은 최상위 `history_filter`에, 가릴 패턴은 `[security]`의 `redact_patterns`에 추가하세요.

## 파일 삭제와 Git

- [에이전트용 `rm`](../dot_local/agent-bin/executable_rm)은 `/tmp`, `/private/tmp`, `$TMPDIR` 안의 파일을 바로 삭제해요. `/bin/rm`도 휴지통을 거치지 않아요.
- [Claude Code 훅](../dot_claude/hooks/executable_git-guard.py)은 셸 명령을 분석해 강제 푸시나 작업을 버리는 Git 명령에 승인을 요청해요. [Read 권한](../.chezmoidata/claude.toml)으로 SSH 키, 인증 파일, `.env` 읽기도 제한해요.
- [Codex 규칙](../private_dot_codex/rules/dotfiles.rules)은 명령 앞부분만 비교해요. `git push origin --force`는 확인하지만 `git push origin main --force`는 놓쳐요.

## MCP 서버 삭제

`chezmoi init --prompt --apply`에서 서버 선택을 해제한 뒤 각 에이전트에서 등록을 지우세요.
[서버 이름](../.chezmoidata/mcp.toml)은 `chrome-devtools`, `safari-mcp`, `atuin`이에요.

Atuin을 예로 들면 Codex에서는 `~/.codex/config.toml`의 `[mcp_servers.atuin]` 섹션을 지우고, Claude Code에서는 아래 명령을 실행하세요.

```sh
claude mcp remove atuin -s user
```
