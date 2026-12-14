#!/usr/bin/env python3
"""
backup_tree.py - visual tree picker for make-system-backup.sh

Parses ETC_CURATED / DOTFILES_LIST straight out of make-system-backup.sh
(so the lists never drift), builds a tree of what a backup would save,
what is opt-in, and what is deliberately left out, and writes a single
self-contained HTML file. Open it in a browser:

  - tree is expanded from the root down to depth 2, deeper nodes are
    collapsed; every node can be opened/closed
  - colors + hover text say saved / partially saved / opt-in / left out
  - checkboxes enable/disable nodes (tri-state: a parent with mixed
    children shows "partially saved")
  - "Export selection" downloads system-backup-selection.txt, which the
    backup script honors for real:

        sudo ./make-system-backup.sh backup --selection ~/Downloads/system-backup-selection.txt

Usage:
  backup_tree.py [--script PATH] [--out FILE] [--home DIR] [--no-sizes]
                 [--print-selection-defaults]

Stdlib only. No server, no network: the HTML is fully self-contained.
"""

import argparse
import html
import json
import os
import re
import sys
import webbrowser
from pathlib import Path

# Paths that are NOT in the backup by default, shown so the tree explains
# the holes instead of hiding them. (path, status, reason)
# status: "optin" = saved only if you pick the matching extra / enable it
#         "out"   = deliberately left out
EXTRA_NODES = [
    ("etc/machine-id", "out", "regenerate on the new install; cloning duplicates machine identity"),
    ("etc/ssh/ssh_host_*", "optin", "SSH host keys: extra [1] only, and only for same-machine restore"),
    ("var/lib/docker", "optin", "container data: extra [8]; tar of a live daemon can be inconsistent"),
    ("var/lib/libvirt", "optin", "VM data: extra [8]"),
    ("var/lib/containers", "optin", "rootful podman data: extra [8]"),
    ("var/lib/tailscale", "out", "node identity/state; re-auth on the new install instead"),
    ("home/.ssh", "optin", "personal SSH keys: extra [2], or enable here (rides in dotfiles archive)"),
    ("home/.cache", "out", "regenerable cache bulk"),
    ("home/.mozilla", "out", "browser profile: use sync/export, profiles churn and are huge"),
    ("home/.config/google-chrome", "out", "browser profile: use sync/export"),
    ("home/.config/chromium", "out", "browser profile: use sync/export"),
    ("home/.local/share/Steam", "out", "game library: re-download / cloud saves; huge"),
    ("home/.local/share/containers", "optin", "rootless podman data: only via full home [4], or enable here"),
    ("home/.local/share/keyrings", "optin", "GNOME keyring: sensitive; enable only into an encrypted archive"),
    ("home/.cargo/registry", "out", "regenerable crate cache; cargo install --list is inventoried"),
    ("home/.rustup/toolchains", "out", "reinstall via rustup; toolchain list is inventoried"),
    ("home/.password-store", "optin", "password store: sensitive; enable only into an encrypted archive"),
    ("home/.aws", "optin", "cloud credentials: sensitive"),
    ("home/.kube", "optin", "kubernetes config/credentials: sensitive"),
]


def parse_bash_array(text, name):
    """Extract quoted strings from a bash array literal NAME=( ... )."""
    m = re.search(rf"^{re.escape(name)}=\((.*?)^\)", text, re.M | re.S)
    if not m:
        raise ValueError(f"array {name} not found in backup script")
    body = re.sub(r"#[^\n]*", "", m.group(1))  # strip comments
    return re.findall(r'"([^"]+)"', body)


def dir_size(path, cap_entries=20000):
    """Best-effort size; returns None if unreadable, stops at the cap."""
    try:
        if os.path.islink(path) or os.path.isfile(path):
            return os.path.getsize(path)
        total, seen = 0, 0
        for dirpath, dirnames, filenames in os.walk(path):
            dirnames[:] = [d for d in dirnames
                           if not os.path.islink(os.path.join(dirpath, d))]
            for f in filenames:
                seen += 1
                if seen > cap_entries:
                    return total
                try:
                    total += os.path.getsize(os.path.join(dirpath, f))
                except OSError:
                    pass
        return total
    except OSError:
        return None


class Node:
    __slots__ = ("name", "path", "status", "reason", "children",
                 "exists", "size", "leaf_default")

    def __init__(self, name, path):
        self.name = name
        self.path = path            # selection path, e.g. etc/fstab, home/.gnupg
        self.status = None          # saved | optin | out | None (pure container)
        self.reason = ""
        self.children = {}
        self.exists = None
        self.size = None
        self.leaf_default = None    # True/False if this exact path is a list entry

    def child(self, name, path):
        if name not in self.children:
            self.children[name] = Node(name, path)
        return self.children[name]

    def to_json(self):
        return {
            "name": self.name,
            "path": self.path,
            "status": self.status,
            "reason": self.reason,
            "exists": self.exists,
            "size": self.size,
            "leaf": self.leaf_default,
            "children": [c.to_json() for c in
                         sorted(self.children.values(), key=lambda n: n.name.lower())],
        }


def build_tree(etc_curated, dotfiles, home_dir, sizes=True):
    root = Node("/", "")
    entries = [(p, "saved", "in etc-minimal.tgz by default", True)
               for p in etc_curated]
    entries += [(f"home/{p}", "optin", "dotfiles extra [3]", False)
                for p in dotfiles]
    entries += [(p, status, reason, False) for p, status, reason in EXTRA_NODES]

    for path, status, reason, default_on in entries:
        parts = path.split("/")
        node, acc = root, ""
        for part in parts:
            acc = f"{acc}/{part}" if acc else part
            node = node.child(part, acc)
        node.status = status
        node.reason = reason
        node.leaf_default = default_on

    def annotate(node):
        if node.path:
            if node.path.startswith("home/"):
                real = os.path.join(home_dir, node.path[len("home/"):])
            elif node.path == "home":
                real = home_dir
            else:
                real = "/" + node.path
            node.exists = os.path.lexists(real)
            # Size only list entries, not containers: walking every
            # container subtree too would be O(n^2) on a real home.
            if (sizes and node.exists and "*" not in node.path
                    and node.leaf_default is not None):
                node.size = dir_size(real)
        for c in node.children.values():
            annotate(c)

    annotate(root)
    return root


def default_selection_lines(root):
    """Selection file that reproduces the script's default behavior.

    Mirrors the export logic in the page's JS: unchecked list entries get
    an explicit exclude, checked non-defaults get an include.
    """
    lines = []

    def walk(node):
        # Dotfiles are opt-in as a group, but the selection file pins the
        # exact set: unchecked dotfiles get an explicit exclude so that
        # enabling one does not silently enable all of extra [3].
        if (node.leaf_default is False and node.path.startswith("home/")
                and node.reason.startswith("dotfiles")):
            lines.append(f"exclude {node.path}")
        for c in node.children.values():
            walk(c)

    walk(root)
    return lines


HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<title>system backup — what gets saved</title>
<style>
  body { font-family: system-ui, sans-serif; margin: 1.2rem; color: #1a1a1a;
         background: #fafafa; }
  @media (prefers-color-scheme: dark) {
    body { color: #e6e6e6; background: #16181d; }
    .node:hover { background: #22262f; } button { background:#22262f; color:#e6e6e6;
    border-color:#444; } input[type=search]{background:#22262f;color:#e6e6e6;border-color:#444}
  }
  h1 { font-size: 1.15rem; margin: 0 0 .3rem; }
  .sub { opacity: .75; font-size: .9rem; margin-bottom: .8rem; }
  .bar { display: flex; gap: .5rem; flex-wrap: wrap; align-items: center;
         margin-bottom: .8rem; }
  button { padding: .35rem .7rem; border: 1px solid #bbb; border-radius: 6px;
           cursor: pointer; background: #fff; }
  input[type=search] { padding: .35rem .6rem; border: 1px solid #bbb;
                       border-radius: 6px; }
  .legend span { margin-right: .9rem; font-size: .88rem; }
  .dot { display:inline-block; width:.65em; height:.65em; border-radius:50%;
         margin-right:.3em; }
  .saved  { color: #1a7f37; } .partial { color: #b7791f; }
  .optin  { color: #0969da; } .out     { color: #8a8a8a; }
  .bg-saved{background:#1a7f37}.bg-partial{background:#d4a017}
  .bg-optin{background:#0969da}.bg-out{background:#9a9a9a}
  ul.tree, ul.tree ul { list-style: none; margin: 0; padding-left: 1.35rem; }
  ul.tree { padding-left: .2rem; }
  .node { padding: .14rem .35rem; border-radius: 5px; white-space: nowrap; }
  .node:hover { background: #eef1f4; }
  .toggle { cursor: pointer; display: inline-block; width: 1em; opacity:.7;
            user-select: none; }
  .name { font-family: ui-monospace, monospace; font-size: .92rem; }
  .meta { opacity: .6; font-size: .82rem; margin-left: .5rem; }
  .pill { font-size: .72rem; border: 1px solid currentColor; border-radius: 99px;
          padding: 0 .45em; margin-left: .5rem; vertical-align: middle; }
  .missing .name { text-decoration: line-through; opacity: .55; }
  code.cmd { display:block; margin-top:.8rem; padding:.6rem .8rem; background:#8882;
             border-radius:6px; font-size:.88rem; overflow-x:auto; }
</style></head><body>
<h1>System backup — what gets saved</h1>
<div class="sub">Parsed from <b>make-system-backup.sh</b> lists. Toggle nodes,
then export the selection and pass it to the backup script. Hover a node for
why it is saved / opt-in / left out.</div>
<div class="bar legend">
  <span><i class="dot bg-saved"></i>saved</span>
  <span><i class="dot bg-partial"></i>partially saved</span>
  <span><i class="dot bg-optin"></i>opt-in extra</span>
  <span><i class="dot bg-out"></i>left out</span>
</div>
<div class="bar">
  <input type="search" id="q" placeholder="filter paths…">
  <button id="expand">expand all</button>
  <button id="collapse">collapse to depth 2</button>
  <button id="reset">reset to defaults</button>
  <button id="export"><b>export selection</b></button>
  <span id="summary" class="meta"></span>
</div>
<ul class="tree" id="tree"></ul>
<code class="cmd">sudo ./make-system-backup.sh backup --selection ~/Downloads/system-backup-selection.txt</code>
<script>
const DATA = __DATA__;
const DEFAULT_OPEN_DEPTH = 2;

// state: every node gets .on (bool) for list entries; containers derive
// their state from descendants: all on -> saved, none -> out, mixed -> partial.
function init(node, depth) {
  node.depth = depth;
  node.open = depth <= DEFAULT_OPEN_DEPTH;
  if (node.leaf !== null && node.leaf !== undefined) node.on = !!node.leaf;
  node.children.forEach(c => init(c, depth + 1));
}
function leaves(node, acc) {
  acc = acc || [];
  if (node.leaf !== null && node.leaf !== undefined) acc.push(node);
  node.children.forEach(c => leaves(c, acc));
  return acc;
}
function state(node) {
  const ls = leaves(node);
  if (!ls.length) return "out";
  const on = ls.filter(l => l.on).length;
  if (on === ls.length) return node.status === "optin" && ls.length === 1 ? "optin" : "saved";
  if (on === 0) return (node.status === "optin" || node.status === "out") && ls.length === 1
                        ? node.status : "out";
  return "partial";
}
const LABEL = {saved:"saved", partial:"partially saved", optin:"opt-in", out:"left out"};
function fmtSize(n) {
  if (n === null || n === undefined) return "";
  const u = ["B","KiB","MiB","GiB","TiB"]; let i = 0;
  while (n >= 1024 && i < u.length - 1) { n /= 1024; i++; }
  return n.toFixed(i ? 1 : 0) + " " + u[i];
}
function render() {
  const q = document.getElementById("q").value.trim().toLowerCase();
  const ul = document.getElementById("tree");
  ul.innerHTML = "";
  ul.appendChild(renderNode(DATA, q));
  const ls = leaves(DATA), on = ls.filter(l => l.on).length;
  document.getElementById("summary").textContent =
    on + " / " + ls.length + " entries enabled";
}
function matches(node, q) {
  if (!q) return true;
  if (node.path.toLowerCase().includes(q)) return true;
  return node.children.some(c => matches(c, q));
}
function renderNode(node, q) {
  const li = document.createElement("li");
  const st = state(node);
  const row = document.createElement("div");
  row.className = "node" + (node.exists === false ? " missing" : "");
  row.title = node.path + " — " + LABEL[st] +
              (node.reason ? "\n" + node.reason : "") +
              (node.exists === false ? "\n(not present on this machine)" : "");
  const hasKids = node.children.length > 0;
  const tog = document.createElement("span");
  tog.className = "toggle";
  tog.textContent = hasKids ? (node.open || q ? "▾" : "▸") : "·";
  tog.onclick = () => { node.open = !node.open; render(); };
  row.appendChild(tog);
  const cb = document.createElement("input");
  cb.type = "checkbox";
  const ls = leaves(node), on = ls.filter(l => l.on).length;
  cb.checked = on === ls.length && ls.length > 0;
  cb.indeterminate = on > 0 && on < ls.length;
  cb.onchange = () => { ls.forEach(l => l.on = cb.checked); render(); };
  row.appendChild(cb);
  const dot = document.createElement("i");
  dot.className = "dot bg-" + st;
  row.appendChild(dot);
  const name = document.createElement("span");
  name.className = "name " + st;
  name.textContent = node.name;
  row.appendChild(name);
  const pill = document.createElement("span");
  pill.className = "pill " + st;
  pill.textContent = LABEL[st];
  row.appendChild(pill);
  if (node.size !== null && node.size !== undefined) {
    const m = document.createElement("span");
    m.className = "meta"; m.textContent = fmtSize(node.size);
    row.appendChild(m);
  }
  li.appendChild(row);
  if (hasKids && (node.open || q)) {
    const ul = document.createElement("ul");
    node.children.filter(c => matches(c, q))
                 .forEach(c => ul.appendChild(renderNode(c, q)));
    li.appendChild(ul);
  }
  return li;
}
function setOpen(node, depth, open) {
  node.open = open === null ? depth <= DEFAULT_OPEN_DEPTH : open;
  node.children.forEach(c => setOpen(c, depth + 1, open));
}
document.getElementById("expand").onclick = () => { setOpen(DATA, 0, true); render(); };
document.getElementById("collapse").onclick = () => { setOpen(DATA, 0, null); render(); };
document.getElementById("reset").onclick = () => { init(DATA, 0); render(); };
document.getElementById("q").oninput = render;
document.getElementById("export").onclick = () => {
  const lines = ["# system-backup selection v1",
                 "# include <path> / exclude <path>   (etc/…, var/…, home/…)"];
  leaves(DATA).forEach(l => {
    if (l.on && !l.leaf) lines.push("include " + l.path);
    if (!l.on && l.leaf) lines.push("exclude " + l.path);
    if (!l.on && !l.leaf && l.path.startsWith("home/") &&
        l.status === "optin" && l.reason.startsWith("dotfiles"))
      lines.push("exclude " + l.path);
  });
  const blob = new Blob([lines.join("\n") + "\n"], {type: "text/plain"});
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = "system-backup-selection.txt";
  a.click();
  URL.revokeObjectURL(a.href);
};
init(DATA, 0);
render();
</script></body></html>
"""


def render_html(root):
    data = json.dumps(root.to_json())
    return HTML_TEMPLATE.replace("__DATA__", data)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[1])
    here = Path(__file__).resolve()
    ap.add_argument("--script", type=Path,
                    default=here.parent.parent / "shell" / "make-system-backup.sh",
                    help="path to make-system-backup.sh")
    ap.add_argument("--out", type=Path, default=Path("backup-tree.html"),
                    help="HTML file to write (default: ./backup-tree.html)")
    ap.add_argument("--home", default=os.path.expanduser("~"),
                    help="home directory to probe for existence/sizes")
    ap.add_argument("--no-sizes", action="store_true",
                    help="skip size probing (faster on huge homes)")
    ap.add_argument("--no-open", action="store_true",
                    help="do not open the result in a browser")
    ap.add_argument("--print-selection-defaults", action="store_true",
                    help="print the default selection file and exit")
    args = ap.parse_args(argv)

    try:
        text = args.script.read_text()
    except OSError as e:
        print(f"cannot read {args.script}: {e}", file=sys.stderr)
        return 1
    try:
        etc = parse_bash_array(text, "ETC_CURATED")
        dotfiles = parse_bash_array(text, "DOTFILES_LIST")
    except ValueError as e:
        print(str(e), file=sys.stderr)
        return 1

    root = build_tree(etc, dotfiles, args.home,
                      sizes=not args.no_sizes and not args.print_selection_defaults)

    if args.print_selection_defaults:
        print("\n".join(default_selection_lines(root)))
        return 0

    args.out.write_text(render_html(root))
    print(f"wrote {args.out}  ({len(etc)} etc entries, {len(dotfiles)} dotfiles)")
    if not args.no_open:
        webbrowser.open(args.out.resolve().as_uri())
    return 0


if __name__ == "__main__":
    sys.exit(main())
