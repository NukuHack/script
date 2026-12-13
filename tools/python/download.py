#!/usr/bin/env python3
"""
downloader.py - Resumable file downloader (command-line only).

Downloads a file with ``wget --continue``, automatically resuming from any
existing partial download it can find, and retrying on failure.

Usage:
  downloader.py URL [-o FILE] [-r RETRIES] [-d DELAY] [--no-resume]
                    [--keep-partial] [-q]

Examples:
  downloader.py https://example.com/file.zip
  downloader.py 'https://example.com/file.zip?a=1&b=2'    # <-- quote URLs with &
  downloader.py https://example.com/file.zip -o myfile.zip -r 5 -d 10

Important - quote URLs containing '&':
  Your shell splits unquoted '&' into separate commands (and backgrounds the
  earlier ones). If you run ``downloader.py https://x/f.zip?key=K&expire=E``,
  the shell may run only ``downloader.py https://x/f.zip?key=K`` in the
  background, drop the rest, AND detach this process from the terminal so
  Ctrl+C cannot reach it. Always wrap such URLs in single quotes.

Interrupting:
  Ctrl+C stops the download *and kills wget*. wget runs in the same process
  group as this script (never detached / backgrounded), so the terminal's
  SIGINT reaches it; we additionally wait for it to exit and force-kill it
  if it hangs. Any partial file is preserved so you can re-run to resume.

Resume behavior:
  Before downloading, the script looks for the output file itself, a ".part"
  file, or any other unfinished-looking variant (*.part*, *.tmp, *.crdownload,
  *.download) matching the target filename. The largest candidate becomes
  the resume point for ``wget -c``.

  By default the winning candidate is *moved* to the target name (no wasted
  disk space). Pass ``--keep-partial`` to *copy* it instead and leave the
  original in place. Resume requires the server to support HTTP range
  requests.

Exit codes:
  0    success
  1    download failed after all retries
  2    usage error / missing dependency
  130  interrupted by Ctrl-C
"""

import argparse
import glob
import os
import shutil
import signal
import subprocess
import sys
import time
from urllib.parse import urlparse, parse_qs, unquote

PARTIAL_SUFFIXES = (".part", ".tmp", ".crdownload", ".download")
WGET_INTERNAL_TRIES = 3
WGET_TIMEOUT = 30          # seconds (dns + connect + read)
WGET_WAITRETRY = 5         # seconds wget waits between its own retries

_active_proc = None        # current wget child, for signal handlers


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------

def _say(msg, err=False):
    print(msg, file=sys.stderr if err else sys.stdout, flush=True)


def human_size(n):
    n = float(n)
    for unit in ("B", "KiB", "MiB", "GiB", "TiB", "PiB"):
        if unit == "PiB" or n < 1024.0:
            if unit == "B":
                return "{} B".format(int(n))
            return "{:.1f} {}".format(n, unit)
        n /= 1024.0


def is_valid_url(url):
    try:
        parsed = urlparse(url)
        _ = parsed.port  # may raise ValueError on a malformed port
    except ValueError:
        return False
    return parsed.scheme.lower() in ("http", "https", "ftp") and bool(parsed.netloc)


def extract_filename(url):
    """Prefer a 'filename' query param; otherwise fall back to the URL basename."""
    parsed = urlparse(url)
    params = parse_qs(parsed.query)
    if params.get("filename") and params["filename"][0]:
        name = os.path.basename(unquote(params["filename"][0]).strip())
        if name:
            return name
    name = os.path.basename(unquote(parsed.path).rstrip("/"))
    return name or "downloaded_file"


def find_partial(output):
    """Return the largest existing candidate partial file, or None."""
    esc = glob.escape(output)
    candidates = {output}
    for suffix in PARTIAL_SUFFIXES:
        candidates.add(output + suffix)
        candidates.update(glob.glob(esc + "*" + suffix))
        candidates.update(glob.glob(esc + suffix + "*"))

    best, best_size = None, -1
    for c in candidates:
        if os.path.isfile(c):
            size = os.path.getsize(c)
            if size > best_size:
                best, best_size = c, size
    return best


def prepare_resume(output, use_resume=True, keep_partial=False):
    """Pick the best partial file and make it the resume point for ``output``."""
    if not use_resume:
        if os.path.exists(output):
            _say("--no-resume: removing existing '{}'".format(output))
            os.remove(output)
        return

    partial = find_partial(output)
    if partial is None:
        _say("No partial file found; starting fresh download.")
        return

    size = os.path.getsize(partial)

    if partial == output:
        _say("Resuming from existing '{}' ({}).".format(output, human_size(size)))
        return

    if os.path.exists(output) and os.path.getsize(output) >= size:
        _say("Keeping existing '{}' ({}); it is at least as large as '{}'.".format(
            output, human_size(os.path.getsize(output)), partial))
        return

    if os.path.exists(output):
        os.remove(output)

    try:
        if keep_partial:
            shutil.copy2(partial, output)
            _say("Copied partial '{}' -> '{}' ({}); original kept.".format(
                partial, output, human_size(size)))
        else:
            shutil.move(partial, output)
            _say("Moved partial '{}' -> '{}' ({}).".format(
                partial, output, human_size(size)))
    except OSError as e:
        _say("Could not prepare partial '{}': {}. Starting fresh.".format(partial, e),
             err=True)


def build_wget_cmd(url, output, quiet=False):
    cmd = ["wget"]
    if quiet:
        cmd.append("--quiet")
    else:
        cmd.extend(["--no-verbose", "--progress=bar:force"])
    cmd.extend([
        "--continue",
        "--tries={}".format(WGET_INTERNAL_TRIES),
        "--timeout={}".format(WGET_TIMEOUT),
        "--waitretry={}".format(WGET_WAITRETRY),
        "--retry-connrefused",
        "-O", output,
        url,
    ])
    return cmd


# ---------------------------------------------------------------------------
# Running wget in the foreground (interruptible)
# ---------------------------------------------------------------------------

def _kill(proc, grace=3):
    """Terminate then (if needed) force-kill a child process."""
    if proc.poll() is not None:
        return
    try:
        proc.terminate()
    except OSError:
        return
    try:
        proc.wait(timeout=grace)
        return
    except subprocess.TimeoutExpired:
        pass
    try:
        proc.kill()
    except OSError:
        return
    try:
        proc.wait(timeout=grace)
    except subprocess.TimeoutExpired:
        pass


def run_wget(cmd):
    """Run wget in the foreground. Ctrl+C interrupts *and kills* wget.

    wget is launched WITHOUT ``start_new_session`` / ``setsid`` / a custom
    ``preexec_fn``, so it stays in the same process group as this script.
    The terminal's Ctrl+C (SIGINT) therefore reaches wget directly. If wget
    somehow doesn't exit, we force-kill it, then re-raise so the script
    also exits. No orphan wget can survive Ctrl+C.
    """
    global _active_proc
    proc = subprocess.Popen(cmd)  # same process group on purpose
    _active_proc = proc
    try:
        return proc.wait()
    except KeyboardInterrupt:
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            _kill(proc)
        raise
    except BaseException:
        _kill(proc)
        raise
    finally:
        _active_proc = None


def _install_signal_handlers():
    """Kill an in-flight wget child if the script is terminated via SIGTERM."""
    if not hasattr(signal, "SIGTERM"):
        return

    def _sigterm(signum, frame):
        if _active_proc is not None:
            _kill(_active_proc)
        sys.exit(128 + signum)

    try:
        signal.signal(signal.SIGTERM, _sigterm)
    except (ValueError, OSError):
        pass


def _warn_if_backgrounded():
    """Warn if Ctrl+C won't reach us (process not in the terminal's fg pgroup).

    This is the classic symptom of an unquoted '&' in the URL: the shell
    splits the line, backgrounds our process, and then Ctrl+C (SIGINT) is
    delivered only to the shell's *foreground* process group.
    """
    try:
        fd = sys.stdin.fileno()
        if not os.isatty(fd):
            return
        fg_pgrp = os.tcgetpgrp(fd)
    except (OSError, AttributeError, ValueError):
        return
    if fg_pgrp != os.getpgrp():
        _say(
            "WARNING: this process is running in the BACKGROUND, not the\n"
            "         terminal's foreground process group. Ctrl+C will NOT\n"
            "         interrupt it.\n"
            "\n"
            "         Most likely your shell split the URL because it\n"
            "         contains an unquoted '&'. Press Ctrl+Z, run 'kill %1',\n"
            "         then re-run with the URL wrapped in single quotes:\n"
            "\n"
            "             download 'https://.../file.zip?a=1&b=2'",
            err=True,
        )


def _show_error_page(output, max_bytes=1024, max_lines=25):
    """If a failed download left a tiny file, dump it (usually an error page).

    Returns True if something was printed.
    """
    try:
        if not os.path.isfile(output):
            return False
        size = os.path.getsize(output)
        if size == 0 or size > 4096:
            return False
        with open(output, "rb") as f:
            data = f.read(max_bytes)
    except OSError:
        return False

    text = data.decode("utf-8", "replace").strip()
    if not text:
        return False

    _say("Server response ({} in '{}'):".format(human_size(size), output), err=True)
    lines = text.splitlines()
    for line in lines[:max_lines]:
        _say("  " + line, err=True)
    if len(lines) > max_lines:
        _say("  ...", err=True)
    return True


# ---------------------------------------------------------------------------
# Download loop
# ---------------------------------------------------------------------------

def download(url, output, max_retries, delay,
             use_resume=True, keep_partial=False, quiet=False):
    """Run the retry loop.

    Returns ``(success, saw_tiny_error_response)``.  The second element is
    used to decide whether to print the "quote your URL" hint at the end.
    """
    prepare_resume(output, use_resume=use_resume, keep_partial=keep_partial)

    first_fail = True
    tiny_response = False

    for attempt in range(1, max_retries + 1):
        _say("Attempt {}/{}: downloading '{}'".format(attempt, max_retries, output))
        rc = run_wget(build_wget_cmd(url, output, quiet=quiet))
        if rc == 0:
            return True, False

        if first_fail:
            first_fail = False
            _say("URL requested: {}".format(url), err=True)
            tiny_response = _show_error_page(output)

        if rc < 0:
            _say("wget was terminated by signal {}.".format(-rc), err=True)
        else:
            _say("Attempt {} failed (wget exit code {}).".format(attempt, rc), err=True)
        if attempt < max_retries:
            _say("Waiting {}s before retrying...".format(delay), err=True)
            time.sleep(delay)

    return False, tiny_response


# ---------------------------------------------------------------------------
# Argument parsing / entry point
# ---------------------------------------------------------------------------

def build_parser():
    parser = argparse.ArgumentParser(
        prog=os.path.basename(sys.argv[0]) or "downloader.py",
        description="Resumable file downloader (uses wget under the hood).",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "examples:\n"
            "  %(prog)s https://example.com/file.zip\n"
            "  %(prog)s 'https://example.com/file.zip?a=1&b=2'   "
            "# <- QUOTE URLs with &\n"
            "  %(prog)s https://example.com/file.zip?filename=movie.mp4\n"
            "  %(prog)s https://example.com/file.zip -o myfile.zip -r 5 -d 10\n"
            "\n"
            "important:\n"
            "  URLs containing '&', ';', '$', or other shell metacharacters\n"
            "  MUST be wrapped in single quotes, otherwise your shell will\n"
            "  split the command (often into background jobs - which also\n"
            "  means Ctrl+C will not reach this script).\n"
            "\n"
            "interrupting:\n"
            "  Ctrl+C stops the download and kills wget. The partial file\n"
            "  is kept, so you can re-run the same command to resume.\n"
            "\n"
            "resume behavior:\n"
            "  Looks for the output file, a '.part' file, or any unfinished-\n"
            "  looking variant (*.part*, *.tmp, *.crdownload, *.download)\n"
            "  matching the target filename. The largest candidate becomes the\n"
            "  resume point for wget -c. Requires server HTTP range support.\n"
        ),
    )
    parser.add_argument("url", help="URL to download (http, https, or ftp)")
    parser.add_argument("-o", "--output",
                        help="output filename (default: derived from the URL)")
    parser.add_argument("-r", "--retries", type=int, default=10, metavar="N",
                        help="maximum number of attempts (default: 10)")
    parser.add_argument("-d", "--delay", type=int, default=5, metavar="SEC",
                        help="seconds to wait between attempts (default: 5)")
    parser.add_argument("--no-resume", action="store_true",
                        help="delete any existing output file and start from scratch")
    parser.add_argument("--keep-partial", action="store_true",
                        help="copy (rather than move) a found partial file to the "
                             "output name, preserving the original")
    parser.add_argument("-q", "--quiet", action="store_true",
                        help="run wget quietly (no progress output)")
    parser.add_argument("-V", "--version", action="version",
                        version="%(prog)s 2.2")
    return parser


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)

    if not is_valid_url(args.url):
        parser.error("not a valid http(s)/ftp URL: {!r}".format(args.url))
    if args.retries < 1:
        parser.error("--retries must be >= 1")
    if args.delay < 0:
        parser.error("--delay must be >= 0")

    if shutil.which("wget") is None:
        _say("Error: 'wget' was not found in PATH. Please install wget.", err=True)
        return 2

    output = args.output or extract_filename(args.url)
    parent = os.path.dirname(os.path.abspath(output))
    if parent and not os.path.isdir(parent):
        _say("Creating directory '{}'.".format(parent))
        os.makedirs(parent, exist_ok=True)
    if os.path.isdir(output):
        parser.error("output path is a directory: {!r}".format(output))

    _install_signal_handlers()
    _warn_if_backgrounded()

    try:
        ok, tiny_response = download(
            args.url, output, args.retries, args.delay,
            use_resume=not args.no_resume,
            keep_partial=args.keep_partial,
            quiet=args.quiet,
        )
    except KeyboardInterrupt:
        have = os.path.isfile(output) and os.path.getsize(output) > 0
        _say("", err=True)
        if have:
            _say("Interrupted (Ctrl+C). Partial file '{}' kept ({}); "
                 "re-run the same command to resume.".format(
                     output, human_size(os.path.getsize(output))), err=True)
        else:
            _say("Interrupted (Ctrl+C).", err=True)
        return 130

    if ok:
        _say("Download complete: {} ({})".format(
            output, human_size(os.path.getsize(output))))
        return 0

    _say("Download failed after {} attempt(s). Re-run to resume.".format(
        args.retries), err=True)
    _say("URL used: {}".format(args.url), err=True)

    # If the server sent a small error response, the most likely cause is a
    # truncated URL - which happens when the user forgot to quote a URL with
    # '&'. Point this out explicitly; it is almost certainly what went wrong.
    if tiny_response:
        _say(
            "\nHint: the server sent a small error page instead of the file.\n"
            "      If your original URL contained '&', the shell probably\n"
            "      split it into pieces and backgrounded this command (which\n"
            "      is also why Ctrl+C didn't stop it). Always quote the URL:\n"
            "\n"
            "          {} 'https://.../file.zip?a=1&b=2'".format(
                os.path.basename(sys.argv[0]) or "download"),
            err=True,
        )

    return 1


if __name__ == "__main__":
    sys.exit(main())