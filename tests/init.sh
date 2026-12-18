#!/bin/sh
# Runs `chezmoi init` in throwaway homes and checks the answers it stores
# against .chezmoidata/choices.toml, then shellchecks every rendered run_ script.
# Needs chezmoi, jq and shellcheck.
# shellcheck disable=SC2016 # $data and $q in single quotes are jq variables
set -u
src=$(git rev-parse --show-toplevel)
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
status=0

render() { # render <template>: run a template against the source without the user's config
  mkdir -p "$tmp/render"
  HOME="$tmp/render" XDG_CONFIG_HOME="$tmp/render/.config" chezmoi execute-template --source "$src" "$1"
}

init() { # init <case> <answers toml> [flags]: written answers stand in for the prompts
  name=$1 home="$tmp/$1" answers=$2
  shift 2
  mkdir -p "$home/.config/chezmoi"
  printf '%s\n' "$answers" >"$home/.config/chezmoi/chezmoi.toml"
  if ! HOME="$home" XDG_CONFIG_HOME="$home/.config" chezmoi init --source "$src" --no-tty --promptDefaults "$@" >/dev/null 2>"$home/stderr"; then
    echo "FAIL $name: chezmoi init" >&2
    cat "$home/stderr" >&2
    status=1
  fi
}

check() { # check <case> <description> <jq filter over $data and $q>
  data=$(HOME="$tmp/$1" XDG_CONFIG_HOME="$tmp/$1/.config" chezmoi data --source "$src" --format json 2>/dev/null) || data=null
  if jq -en --argjson data "$data" --argjson q "$questions" "$3" >/dev/null; then
    echo "ok   $1: $2"
  else
    echo "FAIL $1: $2" >&2
    status=1
  fi
}

questions=$(render '{{ (include ".chezmoidata/choices.toml" | fromToml).questions | toJson }}')

# choices.toml itself
check schema "every default is one of its options" '
  all($q[]; if .type == "choice" then .default as $d | .options | index([$d]) != null
            elif .type == "multi" then (.default - .options) == []
            else .default | type == "boolean" end)'
check schema "when and requires point at existing multi options" '
  ($q | map(select(.type == "multi") | {(.key): .options}) | add) as $multi
  | all($q[]; [(.when // [])[], ((.requires // {}) | .[] | .[])]
      | all(split(".") as [$k, $o] | ($multi[$k] // []) | index([$o]) != null))'

check schema "labels name existing options without commas or slashes" '
  all($q[]; .options as $o | (.labels // {}) | to_entries
      | all(.key as $k | ($o | index([$k]) != null) and (.value | test("[,/]") | not)))'

# A data key named like a question is replaced by that answer, so templates
# reading the data table break once the question is answered.
for f in "$src"/.chezmoidata/*.toml; do
  name=.chezmoidata/$(basename "$f")
  [ "$name" = .chezmoidata/choices.toml ] && continue
  keys=$(render "{{ include \"$name\" | fromToml | keys | toJson }}")
  check schema "$name has no key named like a question" "
    ($keys) - [\$q[].key] == ($keys)"
done

init default ''
check default "every answer is its default" '
  all($q[]; .key as $k | $data[$k] == .default)'

init when '' --promptMultichoice 'MCP servers for the agents=Safari'
check when "mcp is skipped without an agent" '$data.mcp == []'

init labels '' --promptMultichoice 'Terminal font=IBM Plex Mono,Languages=Bun/Rust'
check labels "prompts show labels and answers store options" '
  $data.font == "ibm-plex-mono" and $data.languages == ["bun", "rust"]'

init again '[data]
font = "sf-mono"
languages = ["rust"]
vscode = true
apps = ["notion"]
[data.git]
name = "A Person"' --prompt
check again "asking again defaults to the stored answers" '
  $data.font == "sf-mono" and $data.languages == ["rust"] and $data.vscode
  and $data.apps == ["notion"] and $data.git.name == "A Person"'

init all-on "$(render '[data]
{{- range (include ".chezmoidata/choices.toml" | fromToml).questions }}
{{ .key }} = {{ if eq .type "choice" }}{{ last .options | toJson }}{{ else if eq .type "multi" }}{{ .options | toJson }}{{ else }}true{{ end }}
{{- end }}')"
check all-on "every option is on" '
  all($q[]; .key as $k | $data[$k] == (if .type == "choice" then .options[-1]
                                       elif .type == "multi" then .options else true end))'

init all-off "$(render '[data]
{{- range (include ".chezmoidata/choices.toml" | fromToml).questions }}
{{ .key }} = {{ if eq .type "choice" }}{{ .default | toJson }}{{ else if eq .type "multi" }}[]{{ else }}false{{ end }}
{{- end }}')"
check all-off "every option is off" '
  all($q[]; .key as $k | $data[$k] == (if .type == "choice" then .default
                                       elif .type == "multi" then [] else false end))'

init requires '[data]
languages = ["node"]
agents = ["codex"]
mcp = ["chrome-devtools"]'
check requires "codex turns on python and chrome-devtools turns on bun" '
  ($data.languages | sort) == ["bun", "node", "python"]'

# The sleep guard needs both an agent and macos.lid-awake.
# Both keys are set, as chezmoi init always stores every answer.
for answers in 'agents = ["claude"]
macos = []|no' 'agents = ["claude"]
macos = ["lid-awake"]|yes' 'agents = []
macos = ["lid-awake"]|no'; do
  want=${answers##*|}
  mkdir -p "$tmp/guard/.config/chezmoi"
  printf '[data]\n%s\n' "${answers%|*}" >"$tmp/guard/.config/chezmoi/chezmoi.toml"
  got=no
  if ! HOME="$tmp/guard" XDG_CONFIG_HOME="$tmp/guard/.config" chezmoi execute-template --source "$src" \
    <"$src/run_after_agent-sleep-guard.sh.tmpl" >"$tmp/guard/rendered.sh"; then
    got=render-error
  elif grep -q 'launchctl bootstrap' "$tmp/guard/rendered.sh"; then
    got=yes
  fi
  if [ "$got" = "$want" ]; then
    echo "ok   guard: installs=$want with $(echo "${answers%|*}" | tr '\n' ' ')"
  else
    echo "FAIL guard: installs=$got with $(echo "${answers%|*}" | tr '\n' ' ')" >&2
    status=1
  fi
done
rm -rf "$tmp/guard"

# atuin hooks into each picked agent under its own name.
for answers in 'agents = ["claude", "codex"]|claude-code,codex' 'agents = ["codex"]|codex' 'agents = []|none'; do
  want=${answers##*|}
  mkdir -p "$tmp/atuin/.config/chezmoi"
  printf '[data]\n%s\n' "${answers%|*}" >"$tmp/atuin/.config/chezmoi/chezmoi.toml"
  if ! got=$(HOME="$tmp/atuin" XDG_CONFIG_HOME="$tmp/atuin/.config" chezmoi execute-template --source "$src" \
    <"$src/run_onchange_after_atuin-agent-history.sh.tmpl"); then
    got=render-error
  else
    got=$(printf '%s\n' "$got" | sed -n 's/.*--agents //p')
    got=${got:-none}
  fi
  if [ "$got" = "$want" ]; then
    echo "ok   atuin: hooks $want with ${answers%|*}"
  else
    echo "FAIL atuin: hooks $got with ${answers%|*}" >&2
    status=1
  fi
done
rm -rf "$tmp/atuin"

# Every file must render with each case's answers, and every run_ script must
# pass shellcheck after rendering.
for home in "$tmp"/*/; do
  [ -f "$home/.config/chezmoi/chezmoi.toml" ] || continue
  name=$(basename "$home")
  if HOME="$home" XDG_CONFIG_HOME="$home/.config" chezmoi apply --dry-run --force --source "$src" >/dev/null 2>"$home/apply"; then
    echo "ok   $name: apply --dry-run"
  else
    echo "FAIL $name: apply --dry-run" >&2
    cat "$home/apply" >&2
    status=1
  fi
  for f in "$src"/run_*.tmpl; do
    [ -e "$f" ] || continue
    name=$(basename "$home"):$(basename "$f")
    rendered="$home/rendered.sh"
    if ! HOME="$home" XDG_CONFIG_HOME="$home/.config" chezmoi execute-template --source "$src" <"$f" >"$rendered"; then
      echo "FAIL $name: render" >&2
      status=1
    elif shellcheck "$rendered"; then
      echo "ok   $name: shellcheck"
    else
      echo "FAIL $name: shellcheck" >&2
      status=1
    fi
  done
done

exit "$status"
