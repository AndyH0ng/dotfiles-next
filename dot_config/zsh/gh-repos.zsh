# gh completes commands and flags but not repository names. Wrap its completion
# to offer the repositories the signed-in user can reach (owner/name): their own,
# their organizations' and the ones they collaborate on, wherever gh takes one.
# Sourced after compinit, since it calls compdef.

# Prints one owner/name per line. The list is cached per host and account (so
# `gh auth switch` gets its own list) and refreshed once a day. After a failed
# fetch the old list stays and the next fetch waits five minutes, so Tab does
# not block on the network every time.
_gh_repo_names() {
  local host=${GH_HOST:-github.com}
  local account=$(gh config get -h "$host" user 2>/dev/null)
  local cache=${XDG_CACHE_HOME:-$HOME/.cache}/zsh/gh-repos-$host-${account:-unknown}
  local failed=$cache.failed
  local -a stale=($cache(N.mh+24)) waiting=($failed(N.mm-5))
  if [[ ! -e $cache ]] || (( $#stale )) && (( ! $#waiting )); then
    local list
    mkdir -p "${cache:h}"
    if list=$(gh api --hostname "$host" --paginate \
        'user/repos?per_page=100&affiliation=owner,collaborator,organization_member' \
        --jq '.[].full_name' 2>/dev/null); then
      # an empty list is a valid answer and is cached too
      [[ -n $list ]] && list+=$'\n'
      print -rn -- "$list" >"$cache.$$" && mv -f "$cache.$$" "$cache"
      /bin/rm -f "$failed"
    else
      : >| "$failed"
    fi
  fi
  [[ -r $cache ]] && <"$cache"
}

_gh_with_repos() {
  local takes_repo=0
  # gh repo <subcommand> <repository>
  if (( CURRENT == 4 )) && [[ $words[2] == repo &&
      $words[3] == (clone|view|edit|delete|archive|unarchive|fork|sync|set-default) ]]; then
    takes_repo=1
  # -R/--repo on any command
  elif [[ $words[CURRENT-1] == (-R|--repo) ]]; then
    takes_repo=1
  fi
  if (( takes_repo )); then
    local -a repos=(${(f)"$(_gh_repo_names)"})
    # l:|=* lets "heinz" match "AndyH0ng/heinz-platform"
    (( $#repos )) && compadd -M 'l:|=*' -a repos && return
  fi
  _gh "$@"
}

(( $+commands[gh] )) && compdef _gh_with_repos gh
