# Sources a tool's shell init script from a cache instead of running the tool
# on every shell. Only for init scripts that come out the same in any
# environment: `mise activate` writes the current PATH into its output, so it
# keeps running live.
#
# The cache's first line records the resolved binary and the arguments. An
# upgrade moves a Homebrew binary to a new Cellar path, so the key changes even
# when the bottle keeps an old mtime; a binary edited in place is newer than
# the cache.
_cached_init() { # _cached_init <name> <command> [args...]
  local name=$1; shift
  local bin
  [[ $1 == /* ]] && bin=${1:A} || bin=${commands[$1]:A}
  [[ -n $bin && -x $bin ]] || return 0
  local cache=${XDG_CACHE_HOME:-$HOME/.cache}/zsh/init-$name.zsh
  local key="# $bin ${(j: :)@[2,-1]}" first=
  [[ -r $cache ]] && IFS= read -r first <"$cache"
  if [[ $first != "$key" || $bin -nt $cache ]]; then
    local out
    out=$("$@") || { eval "$out"; return; }
    if [[ -n $out ]]; then
      mkdir -p "${cache:h}"
      print -r -- "$key"$'\n'"$out" >"$cache.$$" && mv -f "$cache.$$" "$cache"
    fi
    eval "$out"
    return
  fi
  source "$cache"
}
