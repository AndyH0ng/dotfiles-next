# gh completes commands and flags but not repository names. Wrap its completion
# to offer the repositories the signed-in user can reach (owner/name): their own,
# their organizations' and the ones they collaborate on, wherever gh takes one.
# Sourced after compinit, since it calls compdef.

# Prints one owner/name per line from a cache that is refreshed once a day.
_gh_repo_names() {
  local cache=${XDG_CACHE_HOME:-$HOME/.cache}/zsh/gh-repos
  local -a stale=($cache(N.mh+24))
  if [[ ! -s $cache ]] || (( $#stale )); then
    local list
    list=$(gh api --paginate 'user/repos?per_page=100&affiliation=owner,collaborator,organization_member' \
      --jq '.[].full_name' 2>/dev/null) || list=
    if [[ -n $list ]]; then
      mkdir -p "${cache:h}"
      print -r -- "$list" >"$cache.$$" && mv -f "$cache.$$" "$cache"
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
