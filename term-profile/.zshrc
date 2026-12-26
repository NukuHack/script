# .zshrc -- zsh entry point for term-profile.
# Loaded via the stub/block init.sh puts in ~/.zshrc and ~/.zprofile.
# A login+interactive zsh reads both of those, so the guard below keeps
# the profile to one load per shell; re-source clears it first.
# Shared parts are bash_main.sh (functions/PATH), elte.sh, aliases.sh --
# all written in the sh subset zsh also speaks. Bash has .bashrc next
# to this file, fish has profile.fish.

if [[ -n ${_term_profile_loaded:-} ]]; then
    return 0
fi
typeset -g _term_profile_loaded=1

# Welcome message with system info (interactive only, so not in sftp)
if [[ -o interactive ]]; then
    echo "Welcome back, $(whoami)!"
    echo "System: $(uname -srm)"
    echo "Today is $(date)"
    # disable old xoff/xon (only with a real tty on stdin)
    [ -t 0 ] && stty -ixon
fi

# %x is this file as sourced; :A makes it absolute, :h is its folder.
# _term_profile_dir tells bash_main.sh where this checkout lives, so
# the repo's tools land on PATH wherever it was cloned.
typeset -g _term_profile_dir=${${(%):-%x}:A:h}
source "$_term_profile_dir/bash_main.sh"
source "$_term_profile_dir/elte.sh"
source "$_term_profile_dir/aliases.sh"
unset _term_profile_dir

alias re-source='unset _term_profile_loaded; source ~/.zshrc'
alias re-source-f='exec zsh -l'

# Completion, mirroring the bash bind settings: show all matches when
# ambiguous, ignore case, colored stats, Tab cycles the menu.
if [[ -o interactive ]]; then
    autoload -Uz compinit && compinit -i
    zstyle ':completion:*' matcher-list 'm:{a-zA-Z}={A-Za-z}'
    if [[ -n ${LS_COLORS:-} ]]; then
        zstyle ':completion:*' list-colors "${(s.:.)LS_COLORS}"
    fi
    setopt AUTO_LIST AUTO_MENU
    bindkey '^I' menu-complete
fi

# Prompt: green user, blue working directory (same shape as bash PS1)
PROMPT='%F{green}%n%f:%F{blue}%~%f$ '

# History: erasedups + ignorespace, zsh spelling
HISTFILE=~/.zsh_history
HISTSIZE=10000
SAVEHIST=10000
setopt APPEND_HISTORY HIST_IGNORE_ALL_DUPS HIST_IGNORE_SPACE
HISTORY_IGNORE='(clear|ls|ls *|exit|la|la *|cls|\.\.|\.\.\.|\.\. *|\.\.\. *)'

export CC_x86_64_unknown_linux_musl="musl-gcc"
