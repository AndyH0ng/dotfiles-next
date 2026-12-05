#!/bin/sh
# Checks that mise.lock pins every language, so any pick installs with
# `mise install --locked`. Needs chezmoi and mise.
set -u
src=$(git rev-parse --show-toplevel)
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT

mkdir -p "$tmp/.config/chezmoi"
HOME="$tmp" XDG_CONFIG_HOME="$tmp/.config" chezmoi execute-template --source "$src" '[data]
{{- range (include ".chezmoidata/choices.toml" | fromToml).questions }}{{ if eq .key "languages" }}
languages = {{ .options | toJson }}
{{- end }}{{ end }}' >"$tmp/.config/chezmoi/chezmoi.toml" || exit 1
HOME="$tmp" XDG_CONFIG_HOME="$tmp/.config" chezmoi execute-template --source "$src" <"$src/dot_config/mise/config.toml.tmpl" >"$tmp/mise.toml" || exit 1
cp "$src/dot_config/mise/mise.lock" "$tmp/mise.lock"

: >"$tmp/empty.toml"
cd "$tmp" || exit 1
export MISE_GLOBAL_CONFIG_FILE="$tmp/empty.toml" MISE_SYSTEM_CONFIG_FILE="$tmp/empty.toml"
mise trust --quiet "$tmp/mise.toml"
if mise install --locked --dry-run >"$tmp/out" 2>&1; then
  echo "ok   mise: mise.lock pins every language"
else
  echo "FAIL mise: mise.lock is missing a language. Run scripts/bump-mise-lock." >&2
  cat "$tmp/out" >&2
  exit 1
fi
