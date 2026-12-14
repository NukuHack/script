# .bashrc
# Loaded via the generated ~/.bashrc and ~/.bash_profile stubs that
# init.sh writes; both point here, so login and non-login shells agree.

# Welcome message with system info (only in interactive sessions, so not in sftp)
if [[ $- == *i* ]]; then
    echo "Welcome back, $(whoami)!"
    echo "System: $(uname -srm)"
    echo "Today is $(date)"
    # disable old xoff/xon
    stty -ixon
    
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
_here=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
. "$_here/bash_main.sh"
. "$_here/elte.sh"
unset _here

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

# Safety first
alias rm='rm -i' # Confirm before removing
alias cp='cp -i' # Confirm before overwriting
alias mv='mv -i' # Confirm before overwriting

# Navigation shortcuts
alias ..='cd ..'
alias ...='cd ../..'
alias ....='cd ../../..'
alias .....='cd ../../../..'

alias desk='cd ~/Desktop'
alias idea="/opt/idea/bin/idea"
alias du-l='du -sh -- * .[!.]* 2>/dev/null | sort -h'
alias df-l='df -lha'
alias re-source="source ~/.bashrc"
alias re-source-f="exec bash -l"

alias webp2='~/.local/share/wp2conv/target/release/wp2conv'

alias dir='ls'
alias open='xdg-open'
alias py='python'
alias cls='clear'
alias cla='clear && ls -A'
alias sudo='sudo '

alias ls='ls --color=auto'
alias ll='ls -la'
alias la='ls -A'

alias gp='git pull'
alias gst='git status'
alias gpf='git fetch origin && git reset --hard @{u}'
alias ga='git add'
alias gps='git push'
alias gpsf='git push --force'
alias gf='git fetch'
alias gd='git diff'
alias gc='git commit'
alias gca='git commit --amend'
alias gch='git checkout'

export HISTCONTROL=erasedups:ignorespace
export HISTIGNORE="clear:ls:ls *:exit:la:la *:cls:..:...:.. *:... *"
export CC_x86_64_unknown_linux_musl="musl-gcc"

