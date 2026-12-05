#!/bin/sh
# Parses the git config files, rendering local.tmpl with and without an identity.
# Needs chezmoi and git.
set -u
src=$(git rev-parse --show-toplevel)
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
mkdir -p "$tmp/.config/chezmoi"
status=0

check() { # check <name> <file> [expected user.name]
  if ! git config --file "$2" --list >/dev/null; then
    echo "FAIL git: $1 does not parse" >&2
    status=1
    return
  fi
  names=$(git config --file "$2" --get-all user.name)
  if [ "$names" = "${3:-}" ]; then
    echo "ok   git: $1"
  else
    echo "FAIL git: $1 sets user.name to '$names', want '${3:-}'" >&2
    status=1
  fi
}

check gitconfig "$src/dot_gitconfig"

for identity in "A Person" ""; do
  printf '[data.git]\nname = "%s"\nemail = ""\n' "$identity" >"$tmp/.config/chezmoi/chezmoi.toml"
  HOME="$tmp" XDG_CONFIG_HOME="$tmp/.config" chezmoi execute-template --source "$src" <"$src/dot_config/git/local.tmpl" >"$tmp/local" || status=1
  check "local with name '$identity'" "$tmp/local" "$identity"
done
exit "$status"
