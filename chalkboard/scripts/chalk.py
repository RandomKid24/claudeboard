#!/usr/bin/env python3
"""
chalk.py - drive the Chalkboard side panel (stdlib only, Python 3.8+).

  chalk.py open [--mode auto|terminal|app|window]       show the black board: a terminal pane on the right,
                                                        or the Claude Code app's side panel (never a browser by default)
  chalk.py tui                                          run the terminal renderer in this terminal (q to leave)
  chalk.py app-setup [--dir PROJECT]                    add the 'chalkboard' entry to PROJECT/.claude/launch.json
  chalk.py heading "Login"                              big title with a chalk underline
  chalk.py text "some words"                            handwritten line
  chalk.py kv "Username=admin" "Password=Admin@123"     boxed key / value block (logins, URLs, ports)
  chalk.py list "one" "two" [--numbered]                bullet / numbered list
  chalk.py code "npm run dev"                           monospace chalk line
  chalk.py box "Important"                              text inside a chalk-drawn box
  chalk.py todo "a" "b"  /  tick 1 | tick "deploy"       checklist with chalk checkboxes, tick items off later
  chalk.py table "Name|Role" "ady|admin"                grid, first row is the header
  chalk.py undo [N]                                     erase the last N things with the duster
  chalk.py kv "User=a" "Pass=b" --secret Pass           value shown as dots on the board
  chalk.py copy [KEY]  /  export [--real]               copy a value to the clipboard / print the board as text
  chalk.py rule | gap | clear | status | close
  chalk.py batch                                        JSON-lines ops on stdin (one call, many things)

The server keeps everything in memory only. Nothing you write on the board is saved to disk.
"""
import argparse, json, os, platform, shutil, subprocess, sys, threading, time, socket
import urllib.request, urllib.error
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
ASSETS = HERE.parent / "assets"
HOME = Path(os.environ.get("CHALKBOARD_HOME", Path.home() / ".claude" / "chalkboard"))
STATE = HOME / "state.json"
LOG = HOME / "server.log"
IDLE_EXIT_SECONDS = 45 * 60
MASK = "\u2022" * 8

# ───────────────────────────── server ─────────────────────────────

class Hub:
    def __init__(self):
        self.ops, self.clients, self.next_id = [], [], 1
        self.real = {}
        self.lock = threading.Lock()
        self.last_seen = time.time()
        self.stop = threading.Event()

    def _ticked(self):
        return {(o.get("todo"), o.get("i")) for o in self.ops if o.get("t") == "tick"}

    def _resolve_tick(self, op):
        ref = str(op.get("ref", "")).strip()
        if not ref: return "tick needs the item number or some words from its text"
        todos = [o for o in self.ops if o.get("t") == "todo"]
        if not todos: return "there is no todo list on the board"
        if ref.isdigit():
            t = todos[-1]; i = int(ref) - 1
            if not 0 <= i < len(t.get("items") or []): return f"item {ref} does not exist (the list has {len(t.get('items') or [])})"
        else:
            hit = None
            for t in reversed(todos):
                for i, it in enumerate(t.get("items") or []):
                    if ref.lower() in str(it).lower(): hit = (t, i); break
                if hit: break
            if not hit: return f"no todo item matches {ref!r}"
            t, i = hit
        if (t["id"], i) in self._ticked(): return f"{ref!r} is already ticked"
        op["todo"], op["i"] = t["id"], i; op.pop("ref", None)
        return None

    def add(self, op):
        """returns (id, error)"""
        with self.lock:
            t = op.get("t")
            if t == "tick":
                err = self._resolve_tick(op)
                if err: return None, err
            if t == "undo" and not self.ops: return None, "nothing to undo"
            op["id"] = self.next_id; self.next_id += 1
            if t == "kv":                                   # secret values are masked on the board, the real value stays here
                for idx, p in enumerate(op.get("pairs") or []):
                    if isinstance(p, dict) and p.get("secret"):
                        self.real[(op["id"], idx)] = str(p.get("v", "")); p["v"] = MASK
            if t == "undo":
                gone = self.ops.pop()
                self.real = {k: v for k, v in self.real.items() if k[0] != gone["id"]}
                op = {"t": "undo", "id": op["id"], "target": gone["id"]}
            elif t == "clear":
                self.ops = []; self.real = {}
            else:
                self.ops.append(op)
            for q in list(self.clients):
                q.append(("op", op))
        return op["id"], None

    def export(self, real=False):
        with self.lock:
            out = json.loads(json.dumps(self.ops))
        if real:
            for o in out:
                if o.get("t") == "kv":
                    for idx, p in enumerate(o.get("pairs") or []):
                        if (o["id"], idx) in self.real: p["v"] = self.real[(o["id"], idx)]
        return out

hub = Hub()

def sse(event, data):
    return f"event: {event}\ndata: {json.dumps(data)}\n\n".encode()

class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    def log_message(self, *a): pass

    def _send(self, code, body=b"", ctype="application/json", extra=None):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        for k, v in (extra or {}).items(): self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = self.path.split("?")[0]
        if path == "/":
            return self._send(200, (ASSETS / "board.html").read_bytes(), "text/html; charset=utf-8")
        if path.startswith("/fonts/"):
            f = (ASSETS / "fonts" / os.path.basename(path))
            if f.is_file():
                return self._send(200, f.read_bytes(), "font/woff2", {"Cache-Control": "max-age=86400"})
            return self._send(404)
        if path == "/status":
            with hub.lock:
                return self._send(200, json.dumps({"ok": True, "clients": len(hub.clients), "ops": len(hub.ops)}).encode())
        if path == "/events":
            return self._events()
        if path == "/export":
            return self._send(200, json.dumps({"ops": hub.export("real=1" in self.path)}).encode())
        self._send(404)

    def _events(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Connection", "keep-alive")
        self.end_headers()
        q = []
        with hub.lock:
            snap = list(hub.ops)
            hub.clients.append(q)
        try:
            self.wfile.write(sse("snapshot", snap)); self.wfile.flush()
            beat = 0
            while not hub.stop.is_set():
                while q:
                    ev, data = q.pop(0)
                    self.wfile.write(sse(ev, data)); self.wfile.flush()
                time.sleep(0.04)
                beat += 1
                if beat >= 125:  # ~5s keep-alive, also detects closed windows
                    beat = 0
                    self.wfile.write(b": ping\n\n"); self.wfile.flush()
            self.wfile.write(sse("bye", {})); self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError, OSError):
            pass
        finally:
            with hub.lock:
                if q in hub.clients: hub.clients.remove(q)
            hub.last_seen = time.time()

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        try:
            body = json.loads(self.rfile.read(n) or b"{}")
        except Exception:
            return self._send(400, b'{"error":"bad json"}')
        if self.path == "/op":
            items = body if isinstance(body, list) else [body]
            ids, errors = [], []
            for o in items:
                if isinstance(o, dict) and o.get("t"):
                    i, err = hub.add(dict(o))
                    if err: errors.append(err)
                    else: ids.append(i)
            hub.last_seen = time.time()
            return self._send(200, json.dumps({"ok": True, "ids": ids, "errors": errors}).encode())
        if self.path == "/quit":
            self._send(200, b'{"ok":true}')
            hub.stop.set()
            threading.Thread(target=lambda: (time.sleep(0.6), os._exit(0)), daemon=True).start()
            return
        self._send(404)

def serve(port):
    HOME.mkdir(parents=True, exist_ok=True)
    srv = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    srv.daemon_threads = True
    STATE.write_text(json.dumps({"port": srv.server_address[1], "pid": os.getpid()}))
    def watchdog():
        while not hub.stop.is_set():
            time.sleep(30)
            with hub.lock: idle = not hub.clients
            if idle and time.time() - hub.last_seen > IDLE_EXIT_SECONDS:
                os._exit(0)
    threading.Thread(target=watchdog, daemon=True).start()
    try:
        srv.serve_forever()
    finally:
        try: STATE.unlink()
        except OSError: pass

# ───────────────────────────── client helpers ─────────────────────────────

def read_state():
    try: return json.loads(STATE.read_text())
    except Exception: return None

def http(port, path, data=None, timeout=3):
    req = urllib.request.Request(f"http://127.0.0.1:{port}{path}",
                                 data=None if data is None else json.dumps(data).encode(),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read() or b"{}")

def alive(st):
    if not st: return False
    try: return http(st["port"], "/status", timeout=1).get("ok", False)
    except Exception: return False

def free_port():
    s = socket.socket(); s.bind(("127.0.0.1", 0)); p = s.getsockname()[1]; s.close(); return p

FIXED_PORT = int(os.environ.get("CHALKBOARD_PORT") or 47830)   # fixed so the Claude Code app can attach to it

def pick_port():
    s = socket.socket()
    if os.name != "nt": s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)   # a just-closed board leaves the port in TIME_WAIT
    try: s.bind(("127.0.0.1", FIXED_PORT)); return FIXED_PORT
    except OSError: return free_port()
    finally: s.close()

def start_server():
    st = read_state()
    if alive(st): return st
    HOME.mkdir(parents=True, exist_ok=True)
    port = pick_port()
    log = open(LOG, "ab")
    kw = {}
    if os.name == "nt":
        kw["creationflags"] = 0x00000008 | 0x00000200   # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP
    else:
        kw["start_new_session"] = True
    subprocess.Popen([sys.executable, str(Path(__file__).resolve()), "--serve", str(port)],
                     stdin=subprocess.DEVNULL, stdout=log, stderr=log, **kw)
    for _ in range(60):
        time.sleep(0.1)
        st = read_state()
        if alive(st): return st
    sys.exit("chalkboard: server failed to start, see " + str(LOG))

# ───────────────────────────── window placement ─────────────────────────────

def screen_size():
    """Usable screen size in points/pixels as the browser sees them: (x, y, w, h)."""
    sysname = platform.system()
    try:
        if sysname == "Windows":
            import ctypes
            from ctypes import wintypes
            try: ctypes.windll.user32.SetProcessDPIAware()
            except Exception: pass
            r = wintypes.RECT()
            ctypes.windll.user32.SystemParametersInfoW(0x0030, 0, ctypes.byref(r), 0)  # SPI_GETWORKAREA
            return r.left, r.top, r.right - r.left, r.bottom - r.top
        if sysname == "Darwin":
            out = subprocess.run(["osascript", "-e", 'tell application "Finder" to get bounds of window of desktop'],
                                 capture_output=True, text=True, timeout=5).stdout.strip()
            x0, y0, x1, y1 = [int(v) for v in out.replace(" ", "").split(",")]
            return x0, 25, x1 - x0, y1 - y0 - 25 - 70   # menu bar + dock allowance
        out = subprocess.run(["xrandr", "--current"], capture_output=True, text=True, timeout=3).stdout
        for ln in out.splitlines():
            if " connected" in ln and "x" in ln:
                geo = [t for t in ln.split() if "+" in t and "x" in t.split("+")[0]]
                if geo:
                    wh, x, y = geo[0].split("+"); w, h = wh.split("x")
                    return int(x), int(y), int(w), int(h) - 40
    except Exception:
        pass
    return 0, 0, 1920, 1040

def find_browser():
    env = os.environ.get("CHALKBOARD_BROWSER")
    if env and shutil.which(env): return shutil.which(env)
    s = platform.system()
    if s == "Darwin":
        cands = ["/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
                 "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
                 "/Applications/Brave Browser.app/Contents/MacOS/Brave Browser",
                 "/Applications/Chromium.app/Contents/MacOS/Chromium"]
    elif s == "Windows":
        pf = [os.environ.get(k, "") for k in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA")]
        cands = [os.path.join(p, sub) for p in pf if p for sub in (
            r"Google\Chrome\Application\chrome.exe", r"Microsoft\Edge\Application\msedge.exe",
            r"BraveSoftware\Brave-Browser\Application\brave.exe")]
    else:
        cands = [shutil.which(n) or "" for n in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "microsoft-edge", "brave-browser")]
    for c in cands:
        if c and os.path.exists(c): return c
    return None

def open_window(port, width_frac):
    url = f"http://127.0.0.1:{port}/"
    x, y, w, h = screen_size()
    ww = max(380, int(w * width_frac)); wh = h
    wx = x + w - ww
    exe = find_browser()
    if not exe:
        import webbrowser
        webbrowser.open(url)
        return "opened in default browser (no Chromium-based browser found, so it can't be docked to the right)"
    prof = HOME / "profile"; prof.mkdir(parents=True, exist_ok=True)
    args = [exe, f"--app={url}", f"--user-data-dir={prof}", f"--window-size={ww},{wh}", f"--window-position={wx},{y}",
            "--no-first-run", "--no-default-browser-check", "--disable-features=Translate", "--autoplay-policy=no-user-gesture-required"]
    if os.name == "nt":
        subprocess.Popen(args, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=0x00000008)
    else:
        subprocess.Popen(args, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    return f"docked right: {ww}x{wh} at {wx},{y}"

def open_board(st, mode, width):
    """Show the board somewhere. Returns (message, waits_for_a_window)."""
    mode = mode or os.environ.get("CHALKBOARD_MODE") or "auto"
    if mode == "window":
        return open_window(st["port"], width), True
    import launch
    kind = None
    if mode in ("auto", "terminal"):
        kind = launch.detect_terminal()
        if mode == "terminal" and not kind: kind = "new_window"
    if kind:
        argv = [sys.executable, str(Path(__file__).resolve()), "tui"]
        try:
            return launch.open_terminal_pane(kind, argv, width, screen_size), True
        except Exception as e:
            return (f"TERMINAL PANE FAILED ({e}). Ask the user to run this in a second terminal pane: "
                    f"{sys.executable} {Path(__file__).resolve()} tui"), False
    note = launch.setup_app(Path.cwd(), st["port"])
    url = f"http://127.0.0.1:{st['port']}/"
    return (f"APP MODE: no terminal was detected, so no window was opened. The board is served at {url} . "
            f"Show it in the Claude Code app's side panel: use your preview tools to start the 'chalkboard' entry "
            f"({note}), or open {url} in the Browser pane. If you have no preview or Browser pane tool, run: "
            f"chalk.py open --mode terminal"), False

def ensure_board(width=0.38, mode=None, quiet=False):
    st = start_server()
    info = http(st["port"], "/status")
    if info["clients"] == 0:
        msg, waits = open_board(st, mode, width)
        if waits:
            for _ in range(80):
                time.sleep(0.15)
                if http(st["port"], "/status")["clients"] > 0: break
            else:
                msg += f" (nothing connected yet; if no board appears run: {sys.executable} {Path(__file__).resolve()} tui)"
        return st, msg
    return st, None

def to_text(ops):
    """the board as plain text / markdown"""
    ticked = {(o.get("todo"), o.get("i")) for o in ops if o.get("t") == "tick"}
    out = []
    for o in ops:
        t = o.get("t")
        if t == "heading": out += [f"# {o.get('text', '')}", ""]
        elif t == "text": out.append(str(o.get("text", "")))
        elif t == "code": out.append("    " + str(o.get("text", "")))
        elif t == "box": out += ["> " + l for l in str(o.get("text", "")).splitlines()] + [""]
        elif t == "list":
            out += [(f"{i + 1}. " if o.get("numbered") else "- ") + str(it) for i, it in enumerate(o.get("items") or [])] + [""]
        elif t == "todo":
            out += [f"- [{'x' if (o['id'], i) in ticked else ' '}] {it}" for i, it in enumerate(o.get("items") or [])] + [""]
        elif t == "kv":
            out += [f"{p.get('k')}: {p.get('v')}" for p in (o.get("pairs") or []) if p] + [""]
        elif t == "table":
            rows = o.get("rows") or []
            if rows:
                n = max(len(r) for r in rows); rows = [list(r) + [""] * (n - len(r)) for r in rows]
                out.append("| " + " | ".join(rows[0]) + " |"); out.append("|" + "---|" * n)
                out += ["| " + " | ".join(r) + " |" for r in rows[1:]]; out.append("")
        elif t == "rule": out += ["---", ""]
        elif t == "gap": out.append("")
    while out and out[-1] == "": out.pop()
    return "\n".join(out) + ("\n" if out else "")

def copy_to_clipboard(text):
    if sys.platform == "darwin": cmds = [["pbcopy"]]
    elif os.name == "nt": cmds = [["clip"]]
    else: cmds = [["wl-copy"], ["xclip", "-selection", "clipboard"], ["xsel", "--clipboard", "--input"]]
    for c in cmds:
        if shutil.which(c[0]):
            try: subprocess.run(c, input=text.encode("utf-8"), check=True, timeout=5); return True
            except Exception: pass
    return False

# ───────────────────────────── CLI ─────────────────────────────

def add_style(p, center=True):
    p.add_argument("--color", help="white|yellow|pink|blue|green|orange|red or #hex")
    p.add_argument("--size", help="S|M|L or a number like 1.4")
    if center: p.add_argument("--center", action="store_true")
    p.add_argument("--fast", action="store_true", help="appear instantly, no writing animation")
    p.add_argument("--speed", type=float, help="writing speed multiplier (default 1)")

def parse_size(s):
    if s is None: return None
    try: return float(s)
    except ValueError: return s.upper()

def build_ops(a):
    c = a.cmd
    if c == "tick": return [{"t": "tick", "ref": r} for r in a.refs]
    if c == "undo": return [{"t": "undo"} for _ in range(a.n)]
    op = {"t": c}
    if c == "todo": op["items"] = a.items
    if c == "table":
        op["rows"] = [[x.strip() for x in r.split(a.sep)] for r in a.rows]; op["header"] = not a.no_header
        if a.header_color: op["headerColor"] = a.header_color
        if a.box_color: op["boxColor"] = a.box_color
    if c in ("heading", "text", "code", "box"): op["text"] = " ".join(a.text)
    if c == "list": op["items"] = a.items; op["numbered"] = a.numbered
    if c == "kv":
        pairs = []
        for it in a.pairs:
            if "=" not in it: sys.exit(f'kv items must look like "Key=Value", got: {it!r}')
            k, v = it.split("=", 1); pairs.append({"k": k.strip(), "v": v})
        secret = {x.strip().lower() for x in (a.secret or [])}
        for p in pairs:
            if p["k"].lower() in secret: p["secret"] = True
        miss = secret - {p["k"].lower() for p in pairs}
        if miss: sys.exit("--secret names a key that is not in the list: " + ", ".join(sorted(miss)))
        op["pairs"] = pairs; op["box"] = not a.no_box
        if a.key_color: op["keyColor"] = a.key_color
        if a.box_color: op["boxColor"] = a.box_color
    if c == "gap": op["n"] = a.n
    if c == "heading" and a.no_underline: op["underline"] = False
    if c == "text" and a.underline: op["underline"] = True
    if c == "box" and a.box_color: op["boxColor"] = a.box_color
    for k in ("color", "center", "fast", "speed"):
        v = getattr(a, k, None)
        if v: op[k] = v
    sz = parse_size(getattr(a, "size", None))
    if sz: op["size"] = sz
    return [op]

def main():
    if len(sys.argv) >= 3 and sys.argv[1] == "--serve":
        return serve(int(sys.argv[2]))
    ap = argparse.ArgumentParser(prog="chalk.py", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    o = sub.add_parser("open"); o.add_argument("--width", type=float, default=0.38)
    o.add_argument("--mode", choices=["auto", "terminal", "app", "window"], default=None, help="auto (default): terminal pane if run from a terminal, else the Claude Code app panel; window: a Chromium app window")
    sub.add_parser("tui")
    sa = sub.add_parser("app-setup"); sa.add_argument("--dir", default=".")
    for name in ("heading", "text", "code", "box"):
        p = sub.add_parser(name); p.add_argument("text", nargs="+"); add_style(p)
        if name == "heading": p.add_argument("--no-underline", action="store_true")
        if name == "text": p.add_argument("--underline", action="store_true")
        if name == "box": p.add_argument("--box-color")
    p = sub.add_parser("list"); p.add_argument("items", nargs="+"); p.add_argument("--numbered", action="store_true"); add_style(p, center=False)
    p = sub.add_parser("kv"); p.add_argument("pairs", nargs="+"); p.add_argument("--no-box", action="store_true")
    p.add_argument("--key-color"); p.add_argument("--box-color"); p.add_argument("--secret", action="append", metavar="KEY", help="show this key's value as dots on the board (repeat for several); `copy` still copies it")
    add_style(p, center=False)
    p = sub.add_parser("todo"); p.add_argument("items", nargs="+"); add_style(p, center=False)
    p = sub.add_parser("tick", help="tick a todo item by number (last list) or by words from its text"); p.add_argument("refs", nargs="+")
    p = sub.add_parser("undo", help="erase the last thing written"); p.add_argument("n", nargs="?", type=int, default=1)
    p = sub.add_parser("table"); p.add_argument("rows", nargs="+", help='each row like "Name|Role|Password", the first row is the header')
    p.add_argument("--sep", default="|"); p.add_argument("--no-header", action="store_true"); p.add_argument("--header-color"); p.add_argument("--box-color"); add_style(p, center=False)
    p = sub.add_parser("export", help="print the board as plain text (secrets stay masked)"); p.add_argument("--real", action="store_true", help="include secret values")
    p = sub.add_parser("copy", help="copy a value from the board to the clipboard"); p.add_argument("key", nargs="?")
    sub.add_parser("rule").add_argument("--color")
    g = sub.add_parser("gap"); g.add_argument("n", nargs="?", type=float, default=1)
    sub.add_parser("clear"); sub.add_parser("status"); sub.add_parser("close"); sub.add_parser("batch")
    a = ap.parse_args()

    if a.cmd == "tui":
        st = start_server(); sys.path.insert(0, str(HERE)); import tui; tui.run(st["port"]); return
    if a.cmd == "app-setup":
        st = start_server(); import launch; print(launch.setup_app(a.dir, st["port"])); return
    if a.cmd == "open":
        st, msg = ensure_board(a.width, a.mode)
        print(f"chalkboard ready on port {st['port']}: " + (msg if msg else "already open")); return
    if a.cmd == "status":
        st = read_state()
        if not alive(st): print("chalkboard: not running"); return
        i = http(st["port"], "/status"); print(f"chalkboard: running, {i['clients']} window(s), {i['ops']} items on board"); return
    if a.cmd == "close":
        st = read_state()
        if alive(st): http(st["port"], "/quit", {}); print("chalkboard closed")
        else: print("chalkboard: not running")
        return

    if a.cmd in ("export", "copy"):
        st = read_state()
        if not alive(st): sys.exit("chalkboard: not running, nothing on the board")
        ops = http(st["port"], "/export?real=1")["ops"]
        if a.cmd == "export":
            if not a.real:
                for o in ops:
                    for p in (o.get("pairs") or []):
                        if isinstance(p, dict) and p.get("secret"): p["v"] = MASK
            sys.stdout.write(to_text(ops)); return
        pairs = [p for o in ops if o.get("t") == "kv" for p in (o.get("pairs") or []) if isinstance(p, dict)]
        if a.key:
            hits = [p for p in pairs if p["k"].lower() == a.key.lower()] or [p for p in pairs if a.key.lower() in p["k"].lower()]
        else:
            hits = [p for p in pairs if p.get("secret")] or pairs
        if not hits: sys.exit("nothing to copy" + (f": no key {a.key!r} on the board" if a.key else ""))
        p = hits[-1]
        if not copy_to_clipboard(str(p["v"])): sys.exit("no clipboard tool found (pbcopy, clip, wl-copy, xclip or xsel)")
        print(f"copied {p['k']} to the clipboard"); return

    st, msg = ensure_board()
    if msg and msg.startswith(("APP MODE", "TERMINAL PANE FAILED")): print(msg)
    if a.cmd == "batch":
        ops = [json.loads(l) for l in sys.stdin.read().splitlines() if l.strip()]
    else:
        ops = build_ops(a)
    r = http(st["port"], "/op", ops)
    for e in r.get("errors") or []: print("chalkboard: " + e, file=sys.stderr)
    if a.cmd == "undo": print(f"erased {len(r['ids'])} item(s)")
    else: print(f"chalked {len(r['ids'])} item(s)")
    if r.get("errors") and not r["ids"]: sys.exit(1)

if __name__ == "__main__":
    main()
