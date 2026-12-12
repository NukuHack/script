#!/usr/bin/env python3
"""tailog v2: run a command, keep a ring buffer of the last N useful lines in RAM,
freeze it shortly after a trigger line (e.g. the launcher's own 'ERROR crash:'),
and write everything to a file when the command exits.

Also always keeps lines matching --keep (default: Wine +loaddll lines) in a
separate section, so module base addresses are available to map crash addresses."""
import argparse, collections, re, signal, subprocess, sys, threading, time, datetime

NOISE = re.compile(
    r"ThreadPowerThrottling|ProcessCycleTime|ReplaceFileW|WerRegisterCustomMetadata|"
    r"PerfSetCounterRefValue|PerfCreateInstance|EtwEventSetInformation|EtwRegisterTraceGuids|"
    r"RtlGetDeviceFamilyInfoEnum|info class 24|GetPackagesByPackageFamily|"
    r"TokenUserClaimAttributes|TokenSecurityAttributes|libEGL warning|pci id for fd|"
    r"crashpad|RtlRestoreContext|DBG_PRINTEXCEPTION")
# register/info lines that follow a DBG_PRINTEXCEPTION_C header
SEH_CONT = re.compile(r"trace:seh:dispatch_exception\s+(info\[|rip=|rax=|rsi=|r10=|r14=)")

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("-n", "--lines", type=int, default=1500, help="ring size (default 1500)")
    ap.add_argument("-o", "--out", default="last.log")
    ap.add_argument("--trigger", default=r"ERROR crash:|Unhandled page fault",
                    help="regex; ring freezes --after lines after the first match")
    ap.add_argument("--after", type=int, default=150, help="lines to keep after trigger")
    ap.add_argument("--keep", default=r"trace:loaddll:", help="regex of lines always kept (separate section)")
    ap.add_argument("--no-filter", action="store_true")
    ap.add_argument("cmd", nargs=argparse.REMAINDER)
    a = ap.parse_args()
    cmd = a.cmd[1:] if a.cmd[:1] == ["--"] else a.cmd
    if not cmd: ap.error("no command given")

    trig, keep = re.compile(a.trigger), re.compile(a.keep)
    ring, kept = collections.deque(maxlen=a.lines), []
    st = {"after": None, "skip": False}
    lock = threading.Lock()
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                         text=True, errors="replace", bufsize=1)

    def reader():
        for line in p.stdout:
            with lock:
                if keep.search(line) and len(kept) < 5000:
                    kept.append(line)
                    continue
                if st["after"] is not None and st["after"] <= 0:
                    continue                      # frozen
                if not a.no_filter:
                    if NOISE.search(line):
                        st["skip"] = "DBG_PRINTEXCEPTION" in line
                        continue
                    if st["skip"] and SEH_CONT.search(line):
                        continue
                    st["skip"] = False
                ring.append(line)
                if st["after"] is not None:
                    st["after"] -= 1
                elif trig.search(line):
                    st["after"] = a.after

    threading.Thread(target=reader, daemon=True).start()
    for s in (signal.SIGINT, signal.SIGTERM):
        signal.signal(s, lambda sig, _f: p.send_signal(sig))
    rc = p.wait(); time.sleep(1)

    with lock, open(a.out, "w") as f:
        f.write(f"# {datetime.datetime.now():%F %T} exit={rc} cmd={' '.join(cmd)}\n")
        f.write(f"# ---- kept ({a.keep}) ----\n"); f.writelines(kept)
        f.write("# ---- ring buffer ----\n"); f.writelines(ring)
    print(f"wrote {len(kept)} kept + {len(ring)} ring lines to {a.out} (exit {rc})", file=sys.stderr)
    sys.exit(rc if rc >= 0 else 128 - rc)
main()

