#!/usr/bin/env python3
"""
Where the chalkboard shows up (stdlib only).

  terminal   a split pane on the right of the terminal Claude Code runs in (tmux, iTerm2, WezTerm,
             kitty, Windows Terminal), or a narrow terminal window on the right (Terminal.app, others)
  app        the Claude Code desktop app: the board is served on a fixed local port and attached to the
             app's Browser pane through an entry in .claude/launch.json
"""
import json, os, re, shlex, shutil, subprocess, sys
from pathlib import Path

# ───────────────────────────── which terminal are we in ─────────────────────────────

def detect_terminal():
    e = os.environ
    if e.get("TMUX"): return "tmux"
    if e.get("TERM_PROGRAM") == "iTerm.app" or e.get("ITERM_SESSION_ID"): return "iterm"
    if e.get("WEZTERM_PANE"): return "wezterm"
    if e.get("KITTY_WINDOW_ID"): return "kitty"
    if e.get("WT_SESSION"): return "wt"
    if e.get("TERM_PROGRAM") == "Apple_Terminal": return "terminal_app"
    if e.get("TERM_PROGRAM"): return "new_window"                      # vscode, ghostty, warp, hyper ...
    if any(e.get(k) for k in ("VTE_VERSION", "KONSOLE_VERSION", "ALACRITTY_SOCKET", "ALACRITTY_LOG", "XTERM_VERSION")): return "new_window"
    return None

def _cmd(argv):
    return subprocess.list2cmdline(argv) if os.name == "nt" else " ".join(shlex.quote(a) for a in argv)

def _osa(script):
    return subprocess.run(["osascript", "-e", script], capture_output=True, text=True, timeout=20)

def _as_str(s):
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'

def _run(argv, **kw):
    return subprocess.run(argv, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=15, **kw)

# ───────────────────────────── open the board in a terminal ─────────────────────────────

def open_terminal_pane(kind, tui_argv, width_frac, screen_geom):
    """Returns a short message on success; raises RuntimeError with the reason on failure."""
    pct = max(20, min(60, int(round(width_frac * 100))))
    cmd = _cmd(tui_argv)

    if kind == "tmux":
        target = ["-t", os.environ["TMUX_PANE"]] if os.environ.get("TMUX_PANE") else []
        r = _run(["tmux", "split-window", "-d", "-h", "-l", f"{pct}%", *target, "-c", os.getcwd(), cmd])
        if r.returncode != 0:
            r = _run(["tmux", "split-window", "-d", "-h", "-p", str(pct), *target, "-c", os.getcwd(), cmd])
        if r.returncode != 0: raise RuntimeError("tmux: " + (r.stderr or "split-window failed").strip())
        return "opened in a tmux pane on the right"

    if kind == "iterm":
        script = ('tell application "iTerm2"\n set origS to current session of current tab of current window\n'
                  ' tell origS to split vertically with default profile command %s\n select origS\nend tell' % _as_str(cmd))
        r = _osa(script)
        if r.returncode != 0: raise RuntimeError("iTerm2: " + (r.stderr or "AppleScript failed").strip())
        return "opened in an iTerm2 pane on the right (it is split 50/50; drag the divider to resize)"

    if kind == "wezterm" and shutil.which("wezterm"):
        pane = os.environ.get("WEZTERM_PANE", "")
        r = _run(["wezterm", "cli", "split-pane", "--right", "--percent", str(pct), *(["--pane-id", pane] if pane else []), "--", *tui_argv])
        if r.returncode != 0: raise RuntimeError("wezterm: " + (r.stderr or "split-pane failed").strip())
        if pane: _run(["wezterm", "cli", "activate-pane", "--pane-id", pane])
        return "opened in a WezTerm pane on the right"

    if kind == "kitty" and shutil.which("kitty"):
        r = _run(["kitty", "@", "launch", "--type=window", "--location=vsplit", "--keep-focus", "--cwd=current", *tui_argv])
        if r.returncode == 0: return "opened in a kitty split on the right"
        kind = "new_window"                                              # remote control is off, use a separate window

    if kind == "wt":
        exe = shutil.which("wt") or shutil.which("wt.exe")
        if exe:
            r = _run([exe, "-w", "0", "split-pane", "-V", "-s", str(width_frac), "--title", "Chalkboard", *tui_argv, ";", "move-focus", "left"])
            if r.returncode == 0: return "opened in a Windows Terminal pane on the right"
        kind = "new_window"

    if kind in ("terminal_app", "new_window"):
        x, y, w, h = screen_geom(); ww = int(w * width_frac)
        if sys.platform == "darwin":
            keep = "set index of origW to 1\n" if kind == "terminal_app" else ""
            script = ('tell application "Terminal"\n %s do script %s\n set w to front window\n set bounds of w to {%d, %d, %d, %d}\n %s'
                      'end tell' % ("set origW to front window\n" if kind == "terminal_app" else "", _as_str(cmd), x + w - ww, y, x + w, y + h, keep))
            r = _osa(script)
            if r.returncode != 0: raise RuntimeError("Terminal.app: " + (r.stderr or "AppleScript failed").strip())
            return "opened in a narrow Terminal window on the right (Terminal.app cannot split its window)"
        if os.name == "nt":
            subprocess.Popen(["cmd", "/c", "start", "Chalkboard", *tui_argv], creationflags=0x00000010)
            return "opened in a new console window"
        for name, args in (("gnome-terminal", ["--geometry=64x40-0+0", "--"]), ("konsole", ["-e"]), ("xterm", ["-geometry", "64x40-0+0", "-e"]),
                           ("alacritty", ["-e"]), ("x-terminal-emulator", ["-e"])):
            if shutil.which(name):
                subprocess.Popen([name, *args, *tui_argv], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
                return f"opened in a new {name} window"
    raise RuntimeError("no way found to open a terminal pane here")

# ───────────────────────────── Claude Code desktop app ─────────────────────────────

def _strip_jsonc(text):
    out, i, n, in_str = [], 0, len(text), False
    while i < n:
        c = text[i]
        if in_str:
            out.append(c)
            if c == "\\" and i + 1 < n: out.append(text[i + 1]); i += 1
            elif c == '"': in_str = False
        elif c == '"': in_str = True; out.append(c)
        elif text.startswith("//", i):
            while i < n and text[i] != "\n": i += 1
            continue
        elif text.startswith("/*", i):
            j = text.find("*/", i + 2); i = n if j < 0 else j + 2; continue
        else: out.append(c)
        i += 1
    return re.sub(r",(\s*[}\]])", r"\1", "".join(out))

def setup_app(project_dir, port):
    """Make sure <project>/.claude/launch.json has a 'chalkboard' entry that attaches to the running board.
    Returns a one-line description of what happened."""
    path = Path(project_dir) / ".claude" / "launch.json"
    url = f"http://127.0.0.1:{port}"
    entry = {"name": "chalkboard", "url": url, "port": port}
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"version": "0.0.1", "autoVerify": False, "configurations": [entry]}, indent=2) + "\n")
        return f"created {path} with a 'chalkboard' entry (autoVerify off)"
    raw = path.read_text()
    try: data = json.loads(_strip_jsonc(raw))
    except Exception: return f"could not read {path}; add this entry to its configurations by hand: {json.dumps(entry)}"
    confs = data.setdefault("configurations", [])
    for c in confs:
        if c.get("name") == "chalkboard":
            if c.get("url") == url and c.get("port") == port: return f"{path} already has the 'chalkboard' entry"
            break
    if not _plain_json(raw):
        return f"{path} has comments, so it was left alone; add this entry to its configurations by hand: {json.dumps(entry)}"
    confs[:] = [c for c in confs if c.get("name") != "chalkboard"] + [entry]
    path.write_text(json.dumps(data, indent=2) + "\n")
    return f"added a 'chalkboard' entry to {path}"

def _plain_json(raw):
    try: json.loads(raw); return True
    except Exception: return False
