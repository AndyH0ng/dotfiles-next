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

## 마우스 스크롤

`Reverse and smooth scrolling for wheel mice`는 [작은 Swift 프로그램](../dot_local/share/mouse-scroll/mouse-scroll.swift)을 빌드해서 로그인할 때 실행해요.
휠 마우스의 스크롤만 바꾸고 트랙패드와 매직 마우스는 그대로 둬요.
천천히 돌리면 조금씩 움직이고, 빠르게 돌릴수록 더 멀리 오래 미끄러져요. 미끄러지는 중에 휠을 반대로 돌리면 멈춰요.
⌘, ⌃, ⌥를 누른 채 휠을 돌리면 방향만 바꿔요. 휠을 멈춘 뒤에도 확대·축소가 이어지는 걸 막기 위해서예요.

설치한 뒤 권한을 직접 추가하세요. macOS 27.3 이상에서는 **손쉬운 사용** 목록에 나오지 않아요.

1. **시스템 설정 > 개인정보 보호 및 보안 > 시스템 및 앱 보호 기능 오버라이드**에서 `+`를 누르세요.
2. ⌘⇧G를 누르고 `~/.local/libexec/mouse-scroll.app`을 입력해서 고르세요.
3. **시스템 보호 기능 오버라이드**를 고르고 경고를 확인한 뒤 허용하세요.
4. 10초쯤 뒤 `~/.local/bin/mouse-scroll status`를 실행하세요. 로그에 `running`이 나오면 켜진 거예요.

**이 권한을 받은 앱은 Mac 전체를 제어하고 모든 데이터에 접근할 수 있어요.** 스크롤만 바꾸는 권한은 따로 없어요.
프로그램 소스가 바뀌면 다시 빌드하므로 권한도 다시 허용해야 해요.

게임에서는 아이템 칸이 한꺼번에 넘어가지 않게 방향만 바꾸고 한 칸씩 스크롤해요. 게임으로 인식하지 못하는 앱은 `PLAIN`에 추가하세요.

이동 거리, 가속, 관성은 [`mouse-scroll`](../dot_local/bin/executable_mouse-scroll) 위쪽의 값으로 조절해요. 값만 바꾸면 권한은 그대로예요.

제거하면 프로그램과 LaunchAgent를 지우고 권한도 초기화해요.

```sh
~/.local/bin/mouse-scroll uninstall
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
