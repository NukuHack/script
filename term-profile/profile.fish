# profile.fish -- fish entry point for term-profile.
# Loaded via the stub init.sh writes to
# ~/.config/fish/conf.d/script-term-profile.fish, so an existing
# config.fish (e.g. CachyOS's) is never touched and still loads after
# this, winning where they disagree (prompt, greeting, starship...).
#
# Fish cannot source bash/zsh syntax, so this is a native port of
# .bashrc/.zshrc + bash_main.sh + aliases.sh, not a wrapper. Deliberate
# non-parity, rather than bricking a fish session:
#   - SDKMAN has no fish support; sdkman-init.sh is NOT sourced here,
#     so sdkman-managed java etc. are not on PATH in fish.
#   - elte.sh's ~/tmp symlink surgery is NOT done here (it rm -rf's
#     ~/tmp on every shell start); bash/zsh still do it on ELTE hosts.
#   - No HISTIGNORE equivalent; fish history is left to fish.

if set -q _term_profile_loaded
    return
end
set -g _term_profile_loaded 1

# Welcome message with system info (interactive only, so not in sftp).
# conf.d files load for every fish, interactive or not.
if status is-interactive
    echo "Welcome back, "(whoami)"!"
    echo "System: "(uname -srm)
    echo "Today is "(date)
    # disable old xoff/xon (only with a real tty on stdin)
    if test -t 0
        stty -ixon
    end
    set -g fish_greeting ''
end

# --- helpers ---------------------------------------------------------------

function add_to_path --description 'Add a path to PATH if not already there'
    if not contains -- $argv[1] $PATH
        set -gx PATH $argv[1] $PATH
    end
end

function add_to_path_if_exists --description 'Add a path to PATH if it exists'
    if test -d $argv[1]
        add_to_path $argv[1]
    end
end

function mkcd --description 'Create and cd into a directory'
    mkdir -p $argv[1]; and cd $argv[1]
end

function md
    patn $argv[1] --ascii | less -R
end

function extract --description 'Extract any archive, whatever its type'
    if test (count $argv) -ne 1
        echo "usage: extract <archive>" >&2
        return 1
    end
    if not test -f $argv[1]
        echo "'$argv[1]' is not a valid file"
        return 1
    end
    switch $argv[1]
        case '*.tar.bz2'
            tar xjf $argv[1]
        case '*.tar.gz'
            tar xzf $argv[1]
        case '*.bz2'
            bunzip2 $argv[1]
        case '*.rar'
            unrar x $argv[1]
        case '*.gz'
            gunzip $argv[1]
        case '*.tar'
            tar xf $argv[1]
        case '*.tbz2'
            tar xjf $argv[1]
        case '*.tgz'
            tar xzf $argv[1]
        case '*.zip' '*.pak'
            unzip $argv[1]
        case '*.Z'
            uncompress $argv[1]
        case '*.7z'
            7z x $argv[1]
        case '*'
            echo "'$argv[1]' cannot be extracted via extract()"
    end
end

function unzip_one
    if test (count $argv) -ne 3
        echo "usage: unzip_one <archive.zip> <dest_dir> <path>" >&2
        return 1
    end
    if not test -f $argv[1]
        echo "unzip_one: archive not found: $argv[1]" >&2
        return 1
    end
    mkdir -p -- $argv[2]; or return 1
    set -l base (string replace -r '/$' '' -- $argv[3])
    unzip -o -d $argv[2] -- $argv[1] $base "$base/*"
end

function backup --description 'Create a backup copy of a file'
    cp $argv[1] $argv[1].bak
end

function git-zip --description 'Zip up the last commit\'s files'
    if test (count $argv) -ne 1
        echo "Usage: git-zip <output_filename.zip>"
        return 1
    end
    git archive --format=zip -o $argv[1] HEAD
    echo "Created $argv[1] with files from last commit"
end

function mid
    set -l skip 0
    set -l count_n ''
    while test (count $argv) -gt 0
        switch $argv[1]
            case -s
                set skip $argv[2]
                set argv $argv[3..-1]
            case -n
                set count_n $argv[2]
                set argv $argv[3..-1]
            case '-*'
                echo "mid: unknown option $argv[1]" >&2
                return 1
            case '*'
                break
        end
    end
    if not string match -qr '^[0-9]+$' -- $skip
        echo "mid: -s must be a non-negative integer" >&2
        return 1
    end
    if test -n "$count_n"; and not string match -qr '^[0-9]+$' -- $count_n
        echo "mid: -n must be a non-negative integer" >&2
        return 1
    end

    set -l src ''
    set -l tmp ''
    if test (count $argv) -eq 0; or test "$argv[1]" = -
        set tmp (mktemp); or return 1
        cat >$tmp
        set src $tmp
    else
        set src $argv[1]
    end

    set -l total (wc -l <$src | string trim)
    if test -n "$count_n"; and test (math "$skip + $count_n") -gt $total
        set skip (math "$total - $count_n")
        if test $skip -lt 0
            set skip 0
        end
    end

    if test -n "$count_n"
        tail -n +(math "$skip + 1") $src | head -n $count_n
    else
        tail -n +(math "$skip + 1") $src
    end

    if test -n "$tmp"
        rm -f $tmp
    end
end

# --- environment / PATH ----------------------------------------------------

set -gx SDKMAN_DIR $HOME/.sdkman
set -gx CC_x86_64_unknown_linux_musl musl-gcc

add_to_path_if_exists $HOME/.bun/bin
add_to_path_if_exists $HOME/Desktop
# Unconditional: on a fresh install ~/.local/bin may not exist yet when
# the profile first runs (install.py creates it), and a PATH entry for
# a not-yet-existing dir is harmless while a missing one hides the shims.
add_to_path $HOME/.local/bin
add_to_path_if_exists $HOME/.local/script
# script repo (wherever it is cloned): active tools on PATH, derived
# from this file's own location like the bash/zsh entries do.
set -l _term_profile_dir (realpath (dirname (status current-filename)) 2>/dev/null)
if test -n "$_term_profile_dir"
    set -l _script_repo (dirname $_term_profile_dir)
    add_to_path_if_exists $_script_repo/tools/shell
    add_to_path_if_exists $_script_repo/tools/python
end
add_to_path_if_exists $HOME/.local/script/tools/shell
add_to_path_if_exists $HOME/.local/script/tools/python
add_to_path_if_exists $HOME/Desktop/script/tools/shell
add_to_path_if_exists $HOME/Desktop/script/tools/python
add_to_path_if_exists $HOME/bin
add_to_path_if_exists /usr/bin
add_to_path_if_exists $HOME/.bend/bin
add_to_path_if_exists $HOME/.local/share/flatpak/exports/bin
add_to_path_if_exists /var/lib/flatpak/exports/bin

# Toolchains: cargo ships a fish env file; ghcup's env is sh, so just
# take its bin dir; SDKMAN is skipped entirely (see header).
if test -f $HOME/.cargo/env.fish
    source $HOME/.cargo/env.fish
else
    add_to_path_if_exists $HOME/.cargo/bin
end
add_to_path_if_exists $HOME/.ghcup/bin

# --- ELTE (non-destructive parts only; see header) -------------------------

set -g neptun_code i7zbe7
if test (id -un) = $neptun_code
    set -gx DOTNET_ROOT /tmp/$neptun_code/dotnet
    set -gx LD_LIBRARY_PATH $HOME/.local/lib
    add_to_path_if_exists $DOTNET_ROOT
    alias fs-q 'fs listquota'
else
    if status is-interactive
        echo "You are not $neptun_code, some profile paths are left alone"
    end
    set -gx TERMINAL ghostty
end
alias sftp-elte "sftp $neptun_code@szamrend.inf.elte.hu"
alias ssh-elte "ssh $neptun_code@szamrend.inf.elte.hu"

# --- aliases (keep in sync with aliases.sh) --------------------------------
# No sudo='sudo ' here: trailing-space alias expansion is a bash/zsh
# trick with no fish meaning.

alias rm 'rm -i'
alias cp 'cp -i'
alias mv 'mv -i'

alias .. 'cd ..'
alias ... 'cd ../..'
alias .... 'cd ../../..'
alias ..... 'cd ../../../..'

alias desk 'cd ~/Desktop'
alias idea /opt/idea/bin/idea
# Function, not alias: fish aborts on a glob with no match, so the
# bash/zsh du-l alias errors in a directory without dotfiles.
function du-l
    set -l entries (find . -mindepth 1 -maxdepth 1)
    if test (count $entries) -gt 0
        du -sh -- $entries 2>/dev/null | sort -h
    end
end
alias df-l 'df -lha'

alias webp2 '~/.local/share/wp2conv/target/release/wp2conv'

alias dir ls
alias open xdg-open
if type -q python
    alias py python
else
    alias py python3
end
alias cls clear
alias cla 'clear && ls -A'
# Raw backlight value, e.g. brightness-set 1200 (dim-room step 2;
# ~900 is step 1, below that the panel does not get dimmer).
alias brightness-set 'brightnessctl set'
# Capture Android logcat to /tmp, not ~. Session must be running;
# Ctrl-C stops, next run overwrites the previous capture.
alias waydroid-logcat 'sudo waydroid logcat > /tmp/waydroid-logcat.txt'

alias ls 'ls --color=auto'
alias ll 'ls -la'
alias la 'ls -A'

alias gp 'git pull'
alias gst 'git status'
alias gpf 'git fetch origin && git reset --hard "@{u}"'
alias ga 'git add'
alias gps 'git push'
alias gpsf 'git push --force'
alias gf 'git fetch'
alias gd 'git diff'
alias gc 'git commit'
alias gca 'git commit --amend'
alias gch 'git checkout'

function re-source --description 'Reload term-profile'
    set -e _term_profile_loaded
    source $HOME/.config/fish/conf.d/script-term-profile.fish
end
alias re-source-f 'exec fish -l'

# --- prompt ----------------------------------------------------------------
# Green user, blue working directory, same shape as bash/zsh. A later
# config.fish (starship etc.) overrides this, which is fine.

set -g fish_prompt_pwd_dir_length 0
function fish_prompt
    set_color green
    echo -n (whoami)
    set_color normal
    echo -n ':'
    set_color blue
    echo -n (prompt_pwd)
    set_color normal
    echo -n '$ '
end
