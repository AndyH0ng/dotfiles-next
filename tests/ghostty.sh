#!/bin/sh
# Renders the Ghostty config once per terminal font and checks that each font
# answer has a family in .chezmoidata/fonts.toml. Needs chezmoi.
set -u
src=$(git rev-parse --show-toplevel)
tmp=$(mktemp -d) || exit 1
trap 'rm -rf "$tmp"' EXIT
mkdir -p "$tmp/.config/chezmoi"
status=0

fonts=$(HOME="$tmp" XDG_CONFIG_HOME="$tmp/.config" chezmoi execute-template --source "$src" \
  '{{ range (include ".chezmoidata/choices.toml" | fromToml).questions }}{{ if eq .key "font" }}{{ .options | join " " }}{{ end }}{{ end }}') || exit 1
for font in $fonts; do
  printf '[data]\nfont = "%s"\n' "$font" >"$tmp/.config/chezmoi/chezmoi.toml" || exit 1
  if config=$(HOME="$tmp" XDG_CONFIG_HOME="$tmp/.config" chezmoi execute-template --source "$src" <"$src/dot_config/ghostty/config.tmpl" 2>&1) &&
    family=$(printf '%s\n' "$config" | sed -n 's/^font-family = //p' | head -n 1) && [ -n "$family" ]; then
    echo "ok   ghostty: $font uses $family"
  else
    echo "FAIL ghostty: $font has no font family" >&2
    printf '%s\n' "$config" >&2
    status=1
  fi
done
exit "$status"
