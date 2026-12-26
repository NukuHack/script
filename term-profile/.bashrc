# .bashrc -- bash entry point for term-profile.
# Loaded via the generated ~/.bashrc and ~/.bash_profile stubs that
# init.sh writes; both point here, so login and non-login shells agree.
# zsh has .zshrc next to this file, fish has profile.fish; the shared
# parts are bash_main.sh (functions/PATH), elte.sh and aliases.sh.

# Welcome message with system info (only in interactive sessions, so not in sftp)
if [[ $- == *i* ]]; then
    echo "Welcome back, $(whoami)!"
    echo "System: $(uname -srm)"
    echo "Today is $(date)"
    # disable old xoff/xon (only with a real tty on stdin)
    [ -t 0 ] && stty -ixon

	# Better completion behavior
	bind 'set show-all-if-ambiguous on'
	bind 'set completion-ignore-case on'
	bind 'set colored-stats on'
	bind 'TAB:menu-complete'
fi

# to make it visible for other apps nicely
shopt -s expand_aliases

# Uncomment the following line if you don't like systemctl's auto-paging feature:
# export SYSTEMD_PAGER=

# User specific aliases and functions. Explicit order, not a glob:
# elte.sh uses add_to_path_if_exists from bash_main.sh, and a stray file
# dropped in this folder should not execute on every shell.
# _term_profile_dir tells bash_main.sh where this checkout lives, so the
# repo's tools land on PATH wherever it was cloned.
_term_profile_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
. "$_term_profile_dir/bash_main.sh"
. "$_term_profile_dir/elte.sh"
. "$_term_profile_dir/aliases.sh"
unset _term_profile_dir

alias re-source="source ~/.bashrc"
alias re-source-f="exec bash -l"

# Enable programmable completion features
if ! shopt -oq posix; then
    if [ -f /usr/share/bash-completion/bash_completion ]; then
        . /usr/share/bash-completion/bash_completion
    elif [ -f /etc/bash_completion ]; then
        . /etc/bash_completion
    fi
fi

# Set custom prompt
export PS1="\[\e[32m\]\u\[\e[0m\]:\[\e[34m\]\w\[\e[0m\]$ "

export HISTCONTROL=erasedups:ignorespace
export HISTIGNORE="clear:ls:ls *:exit:la:la *:cls:..:...:.. *:... *"
export CC_x86_64_unknown_linux_musl="musl-gcc"
