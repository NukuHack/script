# piton

> A collection of Python scripts, tools, and experiments.
> A toolbox I pull to whatever PC I'm working on — flat single-file
> scripts on purpose, most of them stdlib-only, so they just run.

## Quick start

```sh
git clone https://github.com/NukuHack/script.git
cd script
python3 install.py list      # what is in here, and what's alive
python3 install.py doctor    # what would actually run on this machine
python3 install.py install   # shims for the active tools -> ~/.local/bin
```

`install.py` needs Python ≥ 3.11; the tools themselves mostly run on much
older Pythons (the ELTE ones even on 2.7). Shims exec the real script in
this checkout, so `git pull` updates the installed tools. Scripts with
dependencies declare them inline (PEP 723), so with
[uv](https://docs.astral.sh/uv/) installed they run via `uv run --script`
and fetch their own deps; without uv, `doctor` tells you what's missing.

[`scripts.toml`](scripts.toml) is the manifest: every script, its status
(`active` / `experiment` / `broken` / `learn`), dependencies and external
commands. If it's not in the manifest, it doesn't exist.

## Layout

```
tools/python/    active Python tools (+ elteui/, their shared library)
tools/shell/     active shell tools
experiments/     games, toys, GUI things, html one-offs — labeled, not deleted
learn/           Python basics
term-profile/    the terminal profile I source on a new machine
templates/       docs I copy into new repos at git init time
tests/           tests for the active tools + manifest/installer sanity
```

## Active tools

| Tool | What it does |
|---|---|
| `download` | Resumable downloader (wget `--continue`, retries, partial adoption) |
| `cbuild` | Merge C/C++ sources into one translation unit, compile, run |
| `canvas` | Terminal client for canvas.elte.hu |
| `progenv` | Terminal browser + submitter for progenv.inf.elte.hu |
| `tms` | Terminal client for tms.inf.elte.hu |
| `apidisco` | Passive API endpoint discovery for a web page / HAR |
| `har_breakdown` | Where a HAR file's size and entry count went |
| `pdf2md` | TeX PDF → Markdown with LaTeX math (needs pymupdf) |
| `tailog` | Run a command, freeze its log after a trigger line |
| `img_saver` | Save clipboard images, sequential naming (needs PyQt5) |
| `build` | Rust build/run helper |
| `openr` / `chat` | OpenRouter chat from the terminal |
| `combine` | Combine files/folders into one txt |
| `cleanup` | Clean out old files |
| `csharp_install` | .NET SDK into /tmp, dodging AFS quota |
| `macro` | Repeat click/key, toggled by Caps Lock |
| `make-system-backup` | Backup/restore for Fedora-family systems |
| `sshddd` | SaSSHimi SOCKS5 proxy through SSH |
| `docx_merger` | Merge 2 docx files in the browser (`experiments/html/`) |

Experiments and broken stuff (`music`, `keyboard_to_mouse`, …) are listed
by `install.py list` — broken means labeled, not deleted.
