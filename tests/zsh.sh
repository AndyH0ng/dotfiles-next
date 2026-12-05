#!/bin/sh
# Parses every zsh file without running it. Needs zsh.
set -u
cd "$(git rev-parse --show-toplevel)" || exit 1
status=0
for f in dot_zshenv dot_zprofile dot_zshrc dot_config/zsh/*.zsh; do
  if zsh -n "$f"; then
    echo "ok   zsh: $f"
  else
    echo "FAIL zsh: $f" >&2
    status=1
  fi
done
exit "$status"
