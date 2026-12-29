# shellcheck shell=sh
# aliases.sh -- aliases shared by bash (.bashrc) and zsh (.zshrc).
# Fish cannot source this; profile.fish carries the same list natively.
# Keep the two in sync when adding an alias.
#
# Only alias syntax both shells agree on lives here. re-source /
# re-source-f differ per shell and are defined by the entry files.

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
# zsh aborts on a glob with no match (no dotfiles) where bash passes it
# through literally; (N) is zsh's null-glob qualifier.
if [ -n "${ZSH_VERSION:-}" ]; then
    alias du-l='du -sh -- *(N) .[!.]*(N) 2>/dev/null | sort -h'
else
    alias du-l='du -sh -- * .[!.]* 2>/dev/null | sort -h'
fi
alias df-l='df -lha'

alias webp2='~/.local/share/wp2conv/target/release/wp2conv'

alias dir='ls'
alias open='xdg-open'
# A fresh Debian-family install has python3 but no python; Arch/Fedora
# have both. Point py at whichever exists.
if command -v python >/dev/null 2>&1; then
    alias py='python'
else
    alias py='python3'
fi
alias cls='clear'
alias cla='clear && ls -A'
alias sudo='sudo '
# Raw backlight value, e.g. brightness-set 1200 (dim-room step 2;
# ~900 is step 1, below that the panel does not get dimmer).
alias brightness-set='brightnessctl set'
# Capture Android logcat to /tmp, not ~. Session must be running;
# Ctrl-C stops, next run overwrites the previous capture.
alias waydroid-logcat='sudo waydroid logcat > /tmp/waydroid-logcat.txt'

alias ls='ls --color=auto'
alias ll='ls -la'
alias la='ls -A'

alias gp='git pull'
alias gst='git status'
alias gpf='git fetch origin && git reset --hard "@{u}"'
alias ga='git add'
alias gps='git push'
alias gpsf='git push --force'
alias gf='git fetch'
alias gd='git diff'
alias gc='git commit'
alias gca='git commit --amend'
alias gch='git checkout'
