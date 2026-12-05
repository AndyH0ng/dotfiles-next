#!/bin/sh
# Renders the Brewfile with every option on and checks that each formula and
# cask exists in Homebrew. Needs chezmoi and brew.
set -u
src=$(git rev-parse --show-toplevel)
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT

mkdir -p "$tmp/.config/chezmoi"
HOME="$tmp" XDG_CONFIG_HOME="$tmp/.config" chezmoi execute-template --source "$src" '[data]
{{- range (include ".chezmoidata/choices.toml" | fromToml).questions }}
{{ .key }} = {{ if eq .type "choice" }}{{ .default | toJson }}{{ else if eq .type "multi" }}{{ .options | toJson }}{{ else }}true{{ end }}
{{- end }}' >"$tmp/.config/chezmoi/chezmoi.toml" || exit 1

# The default font pulls the third-party tap; render every other font too.
fonts=$(HOME="$tmp" XDG_CONFIG_HOME="$tmp/.config" chezmoi execute-template --source "$src" \
  '{{ range (include ".chezmoidata/choices.toml" | fromToml).questions }}{{ if eq .key "font" }}{{ .options | join " " }}{{ end }}{{ end }}') || exit 1
for font in $fonts; do
  sed "s/^font = .*/font = \"$font\"/" "$tmp/.config/chezmoi/chezmoi.toml" >"$tmp/font.toml"
  HOME="$tmp" XDG_CONFIG_HOME="$tmp/.config" chezmoi execute-template --source "$src" --config "$tmp/font.toml" \
    '{{ includeTemplate "Brewfile" . }}' >>"$tmp/Brewfile" || exit 1
done

# Third-party taps are skipped: brew can't look them up before they are tapped.
formulae=$(sed -n 's/^brew "\([^"/]*\)".*/\1/p' "$tmp/Brewfile" | sort -u)
casks=$(sed -n 's/^cask "\([^"/]*\)".*/\1/p' "$tmp/Brewfile" | sort -u)

# One lookup for all; on failure, look each up to name the missing ones.
lookup() { # lookup <formula|cask> <names>
  # shellcheck disable=SC2086 # one argument per name
  brew info --json=v2 --"$1" $2 >/dev/null 2>&1 && return 0
  for name in $2; do
    brew info --json=v2 --"$1" "$name" >/dev/null 2>&1 || echo "FAIL brewfile: no $1 $name" >&2
  done
  return 1
}
status=0
lookup formula "$formulae" || status=1
lookup cask "$casks" || status=1
[ "$status" = 0 ] && echo "ok   brewfile: $(echo "$formulae" | wc -l | tr -d ' ') formulae and $(echo "$casks" | wc -l | tr -d ' ') casks exist"
exit "$status"
