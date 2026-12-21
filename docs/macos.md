# macOS 설정 복원

먼저 `chezmoi init --prompt --apply`를 실행하고 `macOS tweaks`에서 되돌릴 항목의 선택을 해제하세요.

## 키 반복과 Finder

[`Key repeat and Finder defaults`](../.chezmoidata/macos.toml)는 항목별로 처음 바꾸기 직전의 값을 저장해요.
저장 위치는 `${XDG_STATE_HOME:-$HOME/.local/state}/dotfiles/macos-defaults`예요.

**복원하면 처음 저장한 뒤에 직접 바꾼 값도 덮어써요.** 원래 값이 없던 항목은 삭제해요.

```sh
"$(chezmoi source-path)/scripts/macos-defaults" restore
```

복원 후 로그아웃했다가 다시 로그인하세요.

## Caps Lock 한영 전환

`Caps Lock switches input source`는 Caps Lock을 F18로 매핑하고 F18에 ‘다음 입력 소스 선택’을 연결해요.
이 단축키는 키를 누르는 즉시 동작해서 Caps Lock을 떼기 전에 첫 글자를 쳐도 새 언어로 입력돼요.

제거하면 `hidutil` 키 매핑을 모두 지우고 다음 입력 소스 단축키를 ⌃⌥Space로 되돌려요.

```sh
~/.local/bin/hangul-capslock uninstall
```

## 잠자기 방지

`Agents keep working with the lid closed`는 Claude Code나 Codex가 작업하는 동안 잠자기를 막아요.
전원에 연결하지 않은 상태에서 배터리가 30% 미만이면 다시 잠들 수 있어요.

처음에는 `sudo`로 [sudoers 규칙과 부팅 시 실행할 LaunchDaemon](../run_after_agent-sleep-guard.sh.tmpl)을 설치해요.
작업이 끝나거나 Mac을 재시동하면 `pmset disablesleep`을 0으로 바꾸므로 이 값을 직접 관리한다면 꺼 두세요.

제거할 때는 잠자기가 다시 켜진 걸 확인한 뒤에만 시스템 파일을 지워요.

```sh
launchctl bootout "gui/$(id -u)/local.agent-sleep-guard"
rm ~/Library/LaunchAgents/local.agent-sleep-guard.plist ~/.local/bin/agent-sleep-guard
sudo pmset -a disablesleep 0 && pmset -g | grep -Eq 'SleepDisabled[[:space:]]+0$' \
  && sudo rm /etc/sudoers.d/agent-sleep-guard /Library/LaunchDaemons/local.agent-sleep-guard-reset.plist
```
