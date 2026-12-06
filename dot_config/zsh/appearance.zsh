source ~/.config/zsh/theme.zsh
# Regenerate colors only when the theme or vivid changes.
_colors_cache="${XDG_CACHE_HOME:-$HOME/.cache}/zsh/ls-colors-${VIVID_THEME}"
if [[ ! -s $_colors_cache || ~/.config/zsh/theme.zsh -nt $_colors_cache || ${commands[vivid]} -nt $_colors_cache ]]; then
  export LS_COLORS="$(vivid generate "$VIVID_THEME")"
  if [[ -n $LS_COLORS ]]; then
    mkdir -p "${_colors_cache:h}"
    print -rn -- "$LS_COLORS" > "${_colors_cache}.$$"
    mv -f "${_colors_cache}.$$" "$_colors_cache"
  fi
else
  export LS_COLORS="$(<"$_colors_cache")"
fi
unset _colors_cache
zstyle ':completion:*' list-colors "${(s.:.)LS_COLORS}"
# smart case: lowercase matches either case, uppercase only itself
zstyle ':completion:*' matcher-list 'm:{a-z}={A-Za-z}'
zstyle ':completion:*' menu no                   # fzf-tab replaces the menu
zstyle ':completion:*:descriptions' format '[%d]' # fzf-tab needs this for groups
zstyle ':completion:*:git-checkout:*' sort false # keep git's recency order
zstyle ':fzf-tab:*' switch-group '<' '>'
zstyle ':fzf-tab:complete:(cd|__zoxide_z):*' fzf-preview 'eza -1 --color=always --icons=always -- "$realpath"'

# ---- tinty ----
export BASE16_SHELL_SET_BACKGROUND=false
TINTY_ARTIFACTS="$HOME/.local/share/tinted-theming/tinty/artifacts"
[ -f "$TINTY_ARTIFACTS/tinted-shell-scripts-file.sh" ] && . "$TINTY_ARTIFACTS/tinted-shell-scripts-file.sh"
[ -f "$TINTY_ARTIFACTS/tinted-fzf-sh-file.sh" ] && . "$TINTY_ARTIFACTS/tinted-fzf-sh-file.sh"
