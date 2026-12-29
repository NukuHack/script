#!/bin/sh
# init.sh -- bootstrap term-profile on a new machine. No python, no deps.
#
#   git clone https://github.com/NukuHack/script.git ~/Desktop/script
#   cd ~/Desktop/script
#   . ./init.sh            # no arguments: prints usage, changes nothing
#   . ./init.sh --run      # from bash or zsh, after reading the usage
#   sh init.sh --run       # from fish (fish cannot source sh syntax;
#                          # sourcing this file in fish just errors)
#
# Sourcing matters: a child process (sh init.sh) cannot change its parent
# shell's aliases, functions or environment. So executed mode only writes
# the stubs and tells you the one command to run, while sourced mode writes
# them and then execs a clean login shell of the same kind, replacing this
# shell entirely -- nothing unexported (aliases, functions, old profile
# leftovers) survives exec. Exported variables do survive; --clean scrubs
# those too, keeping only a whitelist of session variables (DISPLAY,
# SSH_*, TERM, ...). --clean needs sourcing, so it is bash/zsh only.
#
# Which shells get stubs: by default bash always, plus zsh and fish when
# they are installed (or already have config), so switching login shell
# later just works. --shell bash|zsh|fish limits it to one, --shell all
# writes all three regardless.
#
# What is written, and what is never clobbered:
#   bash  ~/.bashrc + ~/.bash_profile stubs -> term-profile/.bashrc
#   zsh   ~/.zshrc + ~/.zprofile: a stub if absent, otherwise a marked
#         block appended to your existing file (distro/oh-my-zsh config
#         stays, term-profile loads after it)
#   fish  ~/.config/fish/conf.d/script-term-profile.fish stub ->
#         term-profile/profile.fish; config.fish is never touched, so a
#         curated distro config (CachyOS etc.) keeps the last word
# Anything replaced is backed up first (.bak, .bak.1, ...), unless
# --force/-f is given, which overwrites without making backups.
# --revert undoes a run from those backups: restores the newest
# backup per file, removes stubs that had nothing before them, and
# strips the marked block from a kept ~/.zshrc. After a --force run
# there is no backup, so revert can only remove the stub.
# Rerunning is idempotent; rerunning after moving the clone updates
# the paths. No arguments (or -h/--help) prints the usage and writes
# nothing: reading it first is the gate before any file changes.

# Sourced or executed, and from which shell?
_init_sourced=0
_init_self=
_init_from=sh
if [ -n "${BASH_VERSION:-}" ]; then
    _init_from=bash
    eval '_init_self=${BASH_SOURCE[0]:-}'
    [ "$_init_self" != "$0" ] && _init_sourced=1
elif [ -n "${ZSH_VERSION:-}" ]; then
    _init_from=zsh
    eval '_init_self=${(%):-%x}'
    eval '_init_ctx=$zsh_eval_context'
    case $_init_ctx in
        *file*) _init_sourced=1 ;;
    esac
else
    case ${0##*/} in
        init.sh) ;;
        *) _init_sourced=1 ;;
    esac
fi

_init_usage() {
    cat <<'EOF'
init.sh -- bootstrap the script term-profile on this machine

usage:
  . ./init.sh              no arguments: this help, nothing written
  . ./init.sh --run        from bash or zsh (then execs a clean
                           login shell of the same kind)
  sh init.sh  --run        from fish, then: exec fish -l
                           (fish cannot source sh syntax)

Writes stubs pointing at term-profile/ for bash (always), plus zsh
and fish when they are installed or already configured. An existing
~/.zshrc only gains a marked block, and ~/.config/fish/config.fish
is never touched, so a distro config keeps the last word. Anything
replaced is backed up first (.bak, .bak.1, ...). Rerunning is
idempotent; rerun after moving the clone to update the paths.

options:
  -h, --help            show this help and exit (writes nothing;
                        same as running with no arguments)
      --run             actually write the stubs (any other
                        writing option below implies it)
  -f, --force           overwrite without making backups
      --revert          undo: restore the newest backup per file,
                        remove stubs that had nothing before them,
                        strip the marked block from a kept ~/.zshrc
                        (after --force there is no backup, so the
                        stub is only removed; a file that is not an
                        unmodified stub is skipped unless --force)
      --shell SHELL     only write stubs for SHELL:
                        bash, zsh, fish, or all (all three,
                        installed or not)
      --no-exec         write the stubs only, keep this shell
      --clean           scrub the environment on exec, keeping only
                        whitelisted session vars (DISPLAY, SSH_*,
                        TERM, ...); sourced bash/zsh only

examples:
  . ./init.sh                  read this first, changes nothing
  . ./init.sh --run            normal bootstrap from bash/zsh
  sh init.sh --run             normal bootstrap from fish
  sh init.sh --shell fish      fish stub only, from fish
  . ./init.sh -f --no-exec     rewrite stubs, no backups, no exec
  . ./init.sh --revert         undo the bootstrap from the backups
EOF
}

_init_dirname() {
    case $1 in
        */*)
            _init_dir=${1%/*}
            [ -n "$_init_dir" ] || _init_dir=/
            ;;
        *)
            _init_dir=.
            ;;
    esac
    printf '%s\n' "$_init_dir"
}

_init_repo_dir() {
    for _init_cand in "$@"; do
        [ -n "$_init_cand" ] || continue
        if [ -f "$_init_cand/init.sh" ] &&
            [ -f "$_init_cand/term-profile/.bashrc" ]; then
            (CDPATH= cd -- "$_init_cand" 2>/dev/null && pwd -P)
            return 0
        fi
    done
    return 1
}

# Stub bodies. $_init_esc_* are the entry paths, quote-escaped for the
# shell that will read the stub (sh quoting and fish quoting differ).
_init_stub_bash() {
    cat <<EOF
# generated by script/init.sh -- do not edit; edit term-profile/.bashrc in the repo
# rerun init.sh in the repo to regenerate (e.g. after moving the clone)
if [ -n "\${BASH_VERSION:-}" ]; then
    _profile='$_init_esc_bash'
    if [ -f "\$_profile" ]; then
        . "\$_profile"
    else
        case \$- in
            *i*) echo "term-profile missing: \$_profile (repo moved? rerun init.sh)" >&2 ;;
        esac
    fi
    unset _profile
fi
EOF
}

_init_stub_zsh() {
    cat <<EOF
# generated by script/init.sh -- do not edit; edit term-profile/.zshrc in the repo
# rerun init.sh in the repo to regenerate (e.g. after moving the clone)
if [ -n "\${ZSH_VERSION:-}" ]; then
    _profile='$_init_esc_zsh'
    if [ -f "\$_profile" ]; then
        . "\$_profile"
    else
        case \$- in
            *i*) echo "term-profile missing: \$_profile (repo moved? rerun init.sh)" >&2 ;;
        esac
    fi
    unset _profile
fi
EOF
}

_init_stub_fish() {
    cat <<EOF
# generated by script/init.sh -- do not edit; edit term-profile/profile.fish in the repo
# rerun init.sh in the repo to regenerate (e.g. after moving the clone)
if test -f '$_init_esc_fish'
    source '$_init_esc_fish'
else if status is-interactive
    echo "term-profile missing: $_init_esc_fish (repo moved? rerun init.sh)" >&2
end
EOF
}

_init_zsh_block() {
    cat <<EOF
# >>> script term-profile (init.sh) >>>
if [ -n "\${ZSH_VERSION:-}" ] && [ -f '$_init_esc_zsh' ]; then
    . '$_init_esc_zsh'
fi
# <<< script term-profile <<<
EOF
}

# Install $_init_tmp as $1: no-op if identical, back up what was there
# (unless --force: overwrite it, no backup).
_init_install_tmp() {
    _init_dest=$1
    if [ -f "$_init_dest" ] && command -v cmp >/dev/null 2>&1 &&
        cmp -s -- "$_init_tmp" "$_init_dest"; then
        rm -f -- "$_init_tmp"
        echo "  unchanged  $_init_dest"
        return 0
    fi
    if [ -e "$_init_dest" ] || [ -L "$_init_dest" ]; then
        if [ "${_init_force:-0}" -eq 1 ]; then
            if ! rm -f -- "$_init_dest"; then
                rm -f -- "$_init_tmp"
                echo "init.sh: cannot overwrite $_init_dest" >&2
                return 1
            fi
        else
            _init_bak=$_init_dest.bak
            _init_n=1
            while [ -e "$_init_bak" ] || [ -L "$_init_bak" ]; do
                _init_bak=$_init_dest.bak.$_init_n
                _init_n=$((_init_n + 1))
            done
            if ! mv -- "$_init_dest" "$_init_bak"; then
                rm -f -- "$_init_tmp"
                echo "init.sh: cannot back up $_init_dest" >&2
                return 1
            fi
            echo "  backed up  $_init_dest -> $_init_bak"
        fi
    fi
    if ! mv -- "$_init_tmp" "$_init_dest"; then
        echo "init.sh: cannot write $_init_dest" >&2
        return 1
    fi
    chmod 644 -- "$_init_dest" 2>/dev/null || :
    echo "  wrote      $_init_dest"
}

# _init_write_stub DEST GENERATOR -- write a generated stub file.
_init_write_stub() {
    _init_tmp=$1.init-tmp.$$
    if ! "$2" >"$_init_tmp"; then
        rm -f -- "$_init_tmp"
        echo "init.sh: cannot write $_init_tmp" >&2
        return 1
    fi
    _init_install_tmp "$1"
}

# _init_strip_zsh_block SRC DEST -- SRC without our marked block,
# trailing blank lines trimmed so reruns stay byte-identical.
_init_strip_zsh_block() {
    awk '
        /^# >>> script term-profile/ { skip = 1 }
        !skip { lines[++n] = $0 }
        /^# <<< script term-profile/ { skip = 0 }
        END {
            while (n > 0 && lines[n] == "") n--
            for (i = 1; i <= n; i++) print lines[i]
        }
    ' "$1" >"$2"
}

# _init_ensure_zsh DEST -- stub if absent or already ours; if the user
# has their own file, keep it and (re)append our marked block instead
# of replacing a config we did not write.
_init_ensure_zsh() {
    if [ ! -e "$1" ] && [ ! -L "$1" ]; then
        _init_write_stub "$1" _init_stub_zsh
        return $?
    fi
    if grep -q 'generated by script/init.sh' "$1" 2>/dev/null; then
        _init_write_stub "$1" _init_stub_zsh
        return $?
    fi
    _init_tmp=$1.init-tmp.$$
    # Drop any previous block of ours (repo may have moved), keep the
    # rest, so reruns stay byte-identical instead of growing a blank
    # line (and a fresh backup) every time.
    if ! _init_strip_zsh_block "$1" "$_init_tmp"; then
        rm -f -- "$_init_tmp"
        echo "init.sh: cannot read $1" >&2
        return 1
    fi
    if [ -s "$_init_tmp" ]; then
        # Blank line before the block; also fixes a missing final newline.
        printf '\n' >>"$_init_tmp"
    fi
    _init_zsh_block >>"$_init_tmp"
    _init_install_tmp "$1"
}

# Newest backup of $1 in $_init_bak, or empty. Backups are .bak,
# then .bak.1, .bak.2, ... in creation order, so newest = highest
# suffix that exists (gaps tolerated).
_init_latest_bak() {
    _init_bak=
    if [ -e "$1.bak" ] || [ -L "$1.bak" ]; then
        _init_bak=$1.bak
    fi
    _init_n=1
    while [ "$_init_n" -le 999 ]; do
        if [ -e "$1.bak.$_init_n" ] || [ -L "$1.bak.$_init_n" ]; then
            _init_bak=$1.bak.$_init_n
        fi
        _init_n=$((_init_n + 1))
    done
    [ -n "$_init_bak" ]
}

# _init_revert_one DEST GENERATOR KIND -- undo one file. Restores the
# newest backup (consuming it), removes a stub that had nothing
# before it, or strips the marked block from a kept zsh file.
# Revert makes no backups of its own. A dest that is not an
# unmodified stub of ours is skipped unless --force discards it.
_init_revert_one() {
    _init_rdest=$1
    _init_rgen=$2
    _init_rkind=$3
    _init_latest_bak "$_init_rdest" || _init_bak=
    if [ ! -e "$_init_rdest" ] && [ ! -L "$_init_rdest" ]; then
        if [ -n "$_init_bak" ]; then
            mv -- "$_init_bak" "$_init_rdest" || return 1
            echo "  restored   $_init_rdest <- $_init_bak"
        else
            echo "  nothing    $_init_rdest (absent, no backup)"
        fi
        return 0
    fi
    if [ "$_init_rkind" = zsh ] &&
        grep -q '^# >>> script term-profile' "$_init_rdest" 2>/dev/null &&
        ! grep -q 'generated by script/init.sh' "$_init_rdest" 2>/dev/null; then
        _init_tmp=$_init_rdest.init-tmp.$$
        if ! _init_strip_zsh_block "$_init_rdest" "$_init_tmp"; then
            rm -f -- "$_init_tmp"
            echo "init.sh: cannot read $_init_rdest" >&2
            return 1
        fi
        if [ -n "$_init_bak" ] && cmp -s -- "$_init_tmp" "$_init_bak"; then
            # Untouched since init: exact undo, backup consumed.
            rm -f -- "$_init_tmp" "$_init_rdest"
            mv -- "$_init_bak" "$_init_rdest" || return 1
            echo "  restored   $_init_rdest <- $_init_bak"
        elif [ -s "$_init_tmp" ]; then
            mv -- "$_init_tmp" "$_init_rdest" || return 1
            echo "  unblocked  $_init_rdest (block removed, your edits kept)"
            if [ -n "$_init_bak" ]; then
                echo "             (pre-init backup kept at $_init_bak)"
            fi
        else
            rm -f -- "$_init_tmp" "$_init_rdest"
            echo "  removed    $_init_rdest (only our block was in it)"
        fi
        return 0
    fi
    _init_tmp=$_init_rdest.init-tmp.$$
    if ! "$_init_rgen" >"$_init_tmp"; then
        rm -f -- "$_init_tmp"
        echo "init.sh: cannot write $_init_tmp" >&2
        return 1
    fi
    if ! cmp -s -- "$_init_tmp" "$_init_rdest" &&
        [ "${_init_force:-0}" -ne 1 ]; then
        rm -f -- "$_init_tmp"
        echo "  skipped    $_init_rdest (not an unmodified init.sh stub;" \
            "--force discards it)" >&2
        return 1
    fi
    rm -f -- "$_init_tmp" "$_init_rdest"
    if [ -n "$_init_bak" ]; then
        mv -- "$_init_bak" "$_init_rdest" || return 1
        echo "  restored   $_init_rdest <- $_init_bak"
    else
        echo "  removed    $_init_rdest (no backup to restore)"
    fi
}

_init_main() {
    # No arguments = help. Nobody changes files on this system
    # without having had the usage in front of them first.
    if [ $# -eq 0 ]; then
        _init_usage
        return 0
    fi
    _init_exec=1
    _init_clean=0
    _init_force=0
    _init_revert=0
    _init_shell=
    while [ $# -gt 0 ]; do
        case $1 in
            --run) ;;
            --revert) _init_revert=1 ;;
            --no-exec) _init_exec=0 ;;
            --clean) _init_clean=1 ;;
            -f | --force) _init_force=1 ;;
            --shell)
                shift
                if [ $# -eq 0 ]; then
                    echo "init.sh: --shell needs bash, zsh, fish or all" >&2
                    return 2
                fi
                _init_shell=$1
                ;;
            --shell=*) _init_shell=${1#--shell=} ;;
            -h | --help)
                _init_usage
                return 0
                ;;
            *)
                echo "init.sh: unknown option: $1 (try -h)" >&2
                return 2
                ;;
        esac
        shift
    done
    case $_init_shell in
        '' | bash | zsh | fish | all) ;;
        *)
            echo "init.sh: unknown shell: $_init_shell" >&2
            return 2
            ;;
    esac

    if [ -z "${HOME:-}" ] || [ ! -d "$HOME" ]; then
        echo "init.sh: HOME is unset or not a directory" >&2
        return 1
    fi

    # Find this checkout: BASH_SOURCE/%x when sourced, $0 when executed,
    # and the current directory for the cd script; . ./init.sh flow.
    _init_self_dir=$(_init_dirname "$_init_self")
    _init_zero_dir=$(_init_dirname "$0")
    _init_repo=$(_init_repo_dir "$_init_self_dir" "$_init_zero_dir" "$PWD") || {
        echo "init.sh: cannot find the script checkout; cd into it first" >&2
        return 1
    }

    # Which shells get stubs, and which shell exec would land in.
    _init_login=${SHELL##*/}
    case $_init_login in
        bash | zsh | fish) ;;
        *) _init_login= ;;
    esac
    _init_do_bash=0
    _init_do_zsh=0
    _init_do_fish=0
    case $_init_shell in
        bash) _init_do_bash=1 ;;
        zsh) _init_do_zsh=1 ;;
        fish) _init_do_fish=1 ;;
        all)
            _init_do_bash=1
            _init_do_zsh=1
            _init_do_fish=1
            ;;
        *)
            _init_do_bash=1
            if command -v zsh >/dev/null 2>&1 || [ -e "$HOME/.zshrc" ] ||
                [ -e "$HOME/.zprofile" ] || [ "$_init_from" = zsh ] ||
                [ "$_init_login" = zsh ]; then
                _init_do_zsh=1
            fi
            if command -v fish >/dev/null 2>&1 || [ -d "$HOME/.config/fish" ] ||
                [ "$_init_login" = fish ]; then
                _init_do_fish=1
            fi
            ;;
    esac
    case $_init_shell in
        bash | zsh | fish) _init_target=$_init_shell ;;
        *)
            if [ "$_init_sourced" -eq 1 ] &&
                { [ "$_init_from" = bash ] || [ "$_init_from" = zsh ]; }; then
                _init_target=$_init_from
            elif [ -n "$_init_login" ]; then
                _init_target=$_init_login
            else
                _init_target=bash
            fi
            ;;
    esac

    # Check every entry file and destination before writing anything,
    # so a half-written set of stubs cannot brick a login. Revert
    # needs no entry files, only the stubs it compares against.
    if [ "$_init_revert" -eq 0 ] && [ "$_init_do_bash" -eq 1 ] && [ ! -f "$_init_repo/term-profile/.bashrc" ]; then
        echo "init.sh: missing $_init_repo/term-profile/.bashrc" >&2
        return 1
    fi
    if [ "$_init_revert" -eq 0 ] && [ "$_init_do_zsh" -eq 1 ] && [ ! -f "$_init_repo/term-profile/.zshrc" ]; then
        echo "init.sh: missing $_init_repo/term-profile/.zshrc" >&2
        return 1
    fi
    if [ "$_init_revert" -eq 0 ] && [ "$_init_do_fish" -eq 1 ] && [ ! -f "$_init_repo/term-profile/profile.fish" ]; then
        echo "init.sh: missing $_init_repo/term-profile/profile.fish" >&2
        return 1
    fi
    _init_fish_dest=$HOME/.config/fish/conf.d/script-term-profile.fish
    for _init_dest in \
        "$HOME/.bashrc" "$HOME/.bash_profile" \
        "$HOME/.zshrc" "$HOME/.zprofile" "$_init_fish_dest"; do
        if [ -d "$_init_dest" ]; then
            echo "init.sh: $_init_dest is a directory, refusing" >&2
            return 1
        fi
    done
    if [ "$_init_revert" -eq 0 ] && [ "$_init_do_fish" -eq 1 ]; then
        if ! mkdir -p -- "$HOME/.config/fish/conf.d"; then
            echo "init.sh: cannot create $HOME/.config/fish/conf.d" >&2
            return 1
        fi
    fi

    _init_esc_bash=$(printf %s "$_init_repo/term-profile/.bashrc" | sed "s/'/'\\\\''/g")
    _init_esc_zsh=$(printf %s "$_init_repo/term-profile/.zshrc" | sed "s/'/'\\\\''/g")
    _init_esc_fish=$(printf %s "$_init_repo/term-profile/profile.fish" |
        sed -e 's/\\/\\\\/g' -e "s/'/\\\\'/g")

    _init_shells=
    [ "$_init_do_bash" -eq 1 ] && _init_shells="$_init_shells bash"
    [ "$_init_do_zsh" -eq 1 ] && _init_shells="$_init_shells zsh"
    [ "$_init_do_fish" -eq 1 ] && _init_shells="$_init_shells fish"
    if [ "$_init_revert" -eq 1 ]; then
        echo "term-profile revert: $_init_repo"
        _init_done=reverted
        _init_again="--revert --clean"
    else
        echo "term-profile bootstrap: $_init_repo"
        _init_done="stubs written"
        _init_again=--clean
    fi
    echo "shells:${_init_shells}$([ "$_init_force" -eq 1 ] && echo '  (--force: no backups)')"

    if [ "$_init_revert" -eq 1 ]; then
        _init_rc=0
        if [ "$_init_do_bash" -eq 1 ]; then
            _init_revert_one "$HOME/.bashrc" _init_stub_bash bash || _init_rc=1
            _init_revert_one "$HOME/.bash_profile" _init_stub_bash bash || _init_rc=1
        fi
        if [ "$_init_do_zsh" -eq 1 ]; then
            _init_revert_one "$HOME/.zshrc" _init_stub_zsh zsh || _init_rc=1
            _init_revert_one "$HOME/.zprofile" _init_stub_zsh zsh || _init_rc=1
        fi
        if [ "$_init_do_fish" -eq 1 ]; then
            _init_revert_one "$_init_fish_dest" _init_stub_fish fish || _init_rc=1
        fi
        if [ "$_init_rc" -ne 0 ]; then
            echo "init.sh: some files were skipped, see above" >&2
            return 1
        fi
    else
        if [ "$_init_do_bash" -eq 1 ]; then
            _init_write_stub "$HOME/.bashrc" _init_stub_bash || return 1
            _init_write_stub "$HOME/.bash_profile" _init_stub_bash || return 1
        fi
        if [ "$_init_do_zsh" -eq 1 ]; then
            _init_ensure_zsh "$HOME/.zshrc" || return 1
            _init_ensure_zsh "$HOME/.zprofile" || return 1
        fi
        if [ "$_init_do_fish" -eq 1 ]; then
            _init_write_stub "$_init_fish_dest" _init_stub_fish || return 1
        fi
    fi

    if [ "$_init_exec" -eq 0 ]; then
        echo "$_init_done; run: exec $_init_target -l"
        return 0
    fi
    if [ "$_init_sourced" -eq 0 ]; then
        echo "$_init_done. A child process cannot replace your shell; run:"
        if [ "$_init_clean" -eq 1 ] && [ "$_init_target" != fish ]; then
            echo "    . ./init.sh $_init_again"
        else
            if [ "$_init_clean" -eq 1 ]; then
                echo "    (--clean needs sourcing, which fish cannot do;"
                echo "     the environment will be inherited instead)"
            fi
            echo "    exec $_init_target -l"
        fi
        if [ "$_init_target" != fish ] && [ "$_init_revert" -eq 0 ]; then
            echo "(next time: . ./init.sh --run does it in one step)"
        fi
        return 0
    fi
    if ! command -v "$_init_target" >/dev/null 2>&1; then
        echo "init.sh: $_init_done, but $_init_target not found to exec" >&2
        return 1
    fi

    echo "replacing this shell with a clean login $_init_target..."
    if [ "$_init_clean" -eq 1 ]; then
        [ -n "${USER:-}" ] || USER=$(id -un 2>/dev/null)
        [ -n "${LOGNAME:-}" ] || LOGNAME=${USER:-}
        set -- env -i \
            "HOME=$HOME" \
            "PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin" \
            "SHELL=$(command -v "$_init_target")"
        for _init_var in USER LOGNAME TERM COLORTERM LANG LANGUAGE \
            LC_ALL LC_CTYPE DISPLAY WAYLAND_DISPLAY XDG_RUNTIME_DIR \
            XDG_SESSION_TYPE XDG_CURRENT_DESKTOP DBUS_SESSION_BUS_ADDRESS \
            SSH_AUTH_SOCK SSH_CONNECTION SSH_CLIENT SSH_TTY \
            TMUX TMUX_PANE; do
            eval "_init_val=\${$_init_var:-}"
            if [ -n "$_init_val" ]; then
                set -- "$@" "$_init_var=$_init_val"
            fi
        done
        exec "$@" "$_init_target" -l
    else
        exec "$_init_target" -l
    fi
    echo "init.sh: exec $_init_target -l failed" >&2
    return 1
}

if [ "$_init_sourced" -eq 1 ]; then
    # Invoking in a condition keeps a caller's set -e from killing their
    # shell if something here fails.
    if _init_main "$@"; then
        _init_rc=0
    else
        _init_rc=$?
    fi
    # Only reached with --no-exec/--help/error; exec replaces the shell.
    eval "unset -f _init_usage _init_dirname _init_repo_dir _init_stub_bash \
        _init_stub_zsh _init_stub_fish _init_zsh_block _init_install_tmp \
        _init_write_stub _init_strip_zsh_block _init_ensure_zsh \
        _init_latest_bak _init_revert_one _init_main; \
        unset _init_sourced _init_rc _init_exec _init_clean _init_force \
        _init_revert _init_done _init_again _init_rdest _init_rgen \
        _init_rkind _init_shell _init_shells \
        _init_self _init_from _init_ctx _init_self_dir _init_zero_dir \
        _init_repo _init_login _init_do_bash _init_do_zsh _init_do_fish \
        _init_target _init_fish_dest _init_esc_bash _init_esc_zsh \
        _init_esc_fish _init_dest _init_tmp _init_bak _init_n _init_cand \
        _init_dir _init_var _init_val; \
        return $_init_rc"
else
    _init_main "$@"
    exit $?
fi
