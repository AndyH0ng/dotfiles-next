# Keep the abbr CLI available even before deferred initialization runs.
typeset -g _dotfiles_abbr_defaults_ready=0
_dotfiles_load_abbreviations() {
  (( ! ${_dotfiles_abbr_defaults_ready:-0} )) || return 0
  if (( ! ${_dotfiles_abbr_loaded:-0} )); then
    local plugin_dir
    plugin_dir=$(antidote path olets/zsh-abbr) || return
    [[ -r "$plugin_dir/zsh-abbr.plugin.zsh" ]] || return
    # abbr's final cleanup can return 1 even after initialization succeeds.
    source "$plugin_dir/zsh-abbr.plugin.zsh"
    # A broken plugin leaves the stand-in below, which would call itself.
    [[ ${functions[abbr]} != *_dotfiles_load_abbreviations* ]] || return 1
    typeset -g _dotfiles_abbr_loaded=1
  fi
  # Session abbreviations leave pasted commands and their POSIX flags intact.
  abbr -S -q -f ls='eza --icons --group-directories-first' >/dev/null
  abbr -S -q -f cat='bat --style=plain' >/dev/null
  abbr -S -q -f tree='eza --tree --icons' >/dev/null
  typeset -g _dotfiles_abbr_defaults_ready=1
}

if (( ! $+functions[abbr] )); then
  abbr() {
    _dotfiles_load_abbreviations || return
    abbr "$@"
  }
fi

_dotfiles_init_editing() {
  # Abbreviations failing to load must not cost the widgets and highlighting below.
  _dotfiles_load_abbreviations || print -u2 "zshrc: zsh-abbr did not load"
  # Bind once after fzf, Atuin, local customizations and abbr installed widgets.
  (( ! $+functions[_zsh_autosuggest_bind_widgets] )) || _zsh_autosuggest_bind_widgets
  eval "$(/opt/homebrew/opt/zsh-patina/bin/zsh-patina activate)"
}
