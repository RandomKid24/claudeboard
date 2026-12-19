#!/usr/bin/env python3
"""
Chalkboard, text-mode renderer (stdlib only, Python 3.8+).

Draws the chalkboard inside a terminal pane: black slate, chalk that writes letter by letter,
chalk that wears down and gets swapped on the ledge, a duster that wipes the board.
It connects to the same local server as the web board and shows the same items.

Run it with:  chalk.py tui        (press q or Ctrl+C to leave)
"""
import http.client, math, os, queue as _queue, random, shutil, sys, threading, time, json

# ───────────────────────────── colours ─────────────────────────────

BOARD_BG = (16, 17, 19)
LEDGE_TOP = (62, 65, 70)
LEDGE_FACE = (26, 27, 30)
COLORS = {"white": (244, 241, 232), "yellow": (255, 226, 122), "pink": (255, 159, 194), "blue": (143, 211, 255),
          "green": (155, 232, 154), "orange": (255, 178, 107), "red": (255, 138, 128)}
DEFAULT_KEYS = [COLORS[n] for n in ("white", "yellow", "pink", "blue", "green")]
WOOD, WOOD_LIGHT, WOOD_DARK, FELT = (196, 147, 90), (226, 188, 130), (128, 86, 40), (205, 201, 188)
MAXLEN, MINLEN = 84.0, 24.0

def _truecolor():
    ct = os.environ.get("COLORTERM", "").lower()
    if ct in ("truecolor", "24bit"): return True
    if os.environ.get("TERM_PROGRAM") in ("iTerm.app", "WezTerm", "vscode", "ghostty", "Hyper"): return True
    if os.environ.get("WT_SESSION") or os.environ.get("KITTY_WINDOW_ID") or os.environ.get("WEZTERM_PANE"): return True
    return False
TRUE = _truecolor()

def _c256(rgb):
    r, g, b = rgb
    if abs(r - g) < 12 and abs(g - b) < 12:
        gr = (r + g + b) // 3
        if gr < 8: return 16
        if gr > 248: return 231
        return 232 + round((gr - 8) / 247 * 23)
    q = lambda v: 0 if v < 48 else 1 if v < 115 else (v - 35) // 40
    return 16 + 36 * q(r) + 6 * q(g) + q(b)

def sgr(fg, bg, bold):
    p = ["0"]
    if bold: p.append("1")
    if fg is not None: p.append("38;2;%d;%d;%d" % fg if TRUE else "38;5;%d" % _c256(fg))
    if bg is not None: p.append("48;2;%d;%d;%d" % bg if TRUE else "48;5;%d" % _c256(bg))
    return "\x1b[" + ";".join(p) + "m"

def clamp(v, a, b): return max(a, min(b, v))
def lerp(a, b, t): return a + (b - a) * t
def ease(t): return 2 * t * t if t < .5 else 1 - (-2 * t + 2) ** 2 / 2
def shade(rgb, f): return (int(clamp(rgb[0] * f, 0, 255)), int(clamp(rgb[1] * f, 0, 255)), int(clamp(rgb[2] * f, 0, 255)))

def col(c):
    if c in COLORS: return COLORS[c]
    if isinstance(c, str) and c.startswith("#"):
        h = c[1:]
        if len(h) in (3, 4): h = "".join(ch * 2 for ch in h)
        try: return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))
        except Exception: return None
    return None

# ───────────────────────────── state ─────────────────────────────

class State:
    W = 80; H = 24; bh = 21
    scroll = 0.0
    tip = (3.0, 3.0); down = False
    hand = None
    slots = [{"key": k, "len": MAXLEN, "held": False} for k in DEFAULT_KEYS]
    ink = {}; ghost = {}; dust = []; nubs = []
    queue = []; cur = None
    ops = []; prims = []
    duster = {"active": False, "x": 0.0, "y": 0.0, "u": 0}
    now = 0.0; dt = 0.03; last_active = 0.0; bottom = 0
    ly = 1; mx = 2
    opy = {}; opprims = {}; todo = {}
S = State()

# ───────────────────────────── layout ─────────────────────────────

def wrap(text, width):
    width = max(4, width); out = []
    for para in str(text).split("\n"):
        line = ""
        for w in para.split(" "):
            t = (line + " " + w) if line else w
            if len(t) <= width: line = t; continue
            if line: out.append(line); line = ""
            while len(w) > width: out.append(w[:width]); w = w[width:]
            line = w
        out.append(line)
    return out

def text_prim(x, y, s, rgb, rnd, bold=False, rate=32.0):
    cells = []
    for i, ch in enumerate(s):
        f = .8 + .2 * rnd.random()
        cells.append((x + i, y, ch, shade(rgb, f), bold))
    return {"cells": cells, "rate": rate, "key": rgb, "wear": .2}

def stroke_prim(path, rgb, rnd, rate=85.0):
    cells = [(x, y, ch, shade(rgb, .86 + .14 * rnd.random()), True) for (x, y, ch) in path]
    return {"cells": cells, "rate": rate, "key": rgb, "wear": .1}

def box_path(x, y, w, h):
    p = [(x, y, "╭")] + [(x + i, y, "─") for i in range(1, w - 1)] + [(x + w - 1, y, "╮")]
    p += [(x + w - 1, y + j, "│") for j in range(1, h - 1)]
    p += [(x + w - 1, y + h - 1, "╯")] + [(x + i, y + h - 1, "─") for i in range(w - 2, 0, -1)] + [(x, y + h - 1, "╰")]
    p += [(x, y + j, "│") for j in range(h - 2, 0, -1)]
    return p

def layout_op(op):
    oid = op.get("id"); S.opy[oid] = S.ly
    out = _layout_op(op); S.opprims[oid] = out
    return out

def _layout_op(op):
    W, mx = S.W, S.mx
    rnd = random.Random((op.get("id") or 1) * 7919)
    c = col(op.get("color")); out = []; t = op.get("t")
    if t == "heading":
        rgb = c or COLORS["yellow"]
        lines = wrap(op["text"], W - 2 * mx)
        for i, ln in enumerate(lines):
            x = (W - len(ln)) // 2 if op.get("center") else mx
            out.append(text_prim(x, S.ly, ln, rgb, rnd, bold=True, rate=26.0)); S.ly += 1
            if i == len(lines) - 1 and op.get("underline") is not False:
                u = min(len(ln) + 2, W - mx - x + 1)
                out.append(stroke_prim([(x - 1 + k, S.ly, "~") for k in range(u)], rgb, rnd)); S.ly += 1
        S.ly += 1
    elif t == "text":
        rgb = c or COLORS["white"]
        for i, ln in enumerate(wrap(op["text"], W - 2 * mx)):
            x = (W - len(ln)) // 2 if op.get("center") else mx
            out.append(text_prim(x, S.ly, ln, rgb, rnd)); S.ly += 1
            if op.get("underline") and ln:
                out.append(stroke_prim([(x + k, S.ly, "~") for k in range(len(ln))], rgb, rnd)); S.ly += 1
    elif t == "code":
        rgb = c or COLORS["green"]
        for ln in wrap(op["text"], W - 2 * mx - 2):
            out.append(text_prim(mx + 2, S.ly, ln, rgb, rnd, rate=40.0)); S.ly += 1
        S.ly += 1
    elif t == "list":
        rgb = c or COLORS["white"]; bc = col(op.get("bulletColor")) or COLORS["yellow"]
        for i, it in enumerate(op.get("items") or []):
            mark = ("%d." % (i + 1)) if op.get("numbered") else "•"; ind = len(mark) + 1
            for j, ln in enumerate(wrap(it, W - 2 * mx - ind)):
                if j == 0: out.append(text_prim(mx, S.ly, mark, bc, rnd, bold=True))
                out.append(text_prim(mx + ind, S.ly, ln, rgb, rnd)); S.ly += 1
        S.ly += 1
    elif t == "box":
        rgb = c or COLORS["white"]; bc = col(op.get("boxColor")) or c or COLORS["yellow"]
        lines = wrap(op["text"], W - 2 * mx - 6); tw = max(len(l) for l in lines)
        bw = min(W - 2 * mx, tw + 6); bx = (W - bw) // 2 if op.get("center") else mx; by = S.ly; bh = len(lines) + 2
        out.append(stroke_prim(box_path(bx, by, bw, bh), bc, rnd))
        for i, ln in enumerate(lines):
            x = bx + (bw - len(ln)) // 2 if op.get("center") else bx + 3
            out.append(text_prim(x, by + 1 + i, ln, rgb, rnd))
        S.ly += bh + 1
    elif t == "kv":
        pairs = [p for p in (op.get("pairs") or []) if p and p.get("k") is not None]
        box = op.get("box") is not False
        kc = col(op.get("keyColor")) or COLORS["yellow"]; vc = c or COLORS["white"]; bc = col(op.get("boxColor")) or COLORS["blue"]
        kw = max([len(str(p["k"])) + 1 for p in pairs] or [1]); x0 = mx + (3 if box else 0); vx = x0 + kw + 2
        avail = max(8, W - mx - (3 if box else 0) - vx); y = S.ly + (1 if box else 0); body = []; maxv = 0
        for p in pairs:
            vl = wrap(str(p.get("v") if p.get("v") is not None else ""), avail); maxv = max([maxv] + [len(l) for l in vl])
            body.append(text_prim(x0, y, str(p["k"]) + ":", kc, rnd, bold=True))
            pc = shade(vc, .62) if p.get("secret") else vc
            for j, ln in enumerate(vl):
                tp = text_prim(vx, y + j, ln, pc, rnd, rate=40.0); tp["key"] = vc; body.append(tp)
            y += max(1, len(vl))
        if box:
            bw = min(W - 2 * mx, vx + maxv + 3 - mx); out.append(stroke_prim(box_path(mx, S.ly, bw, y - S.ly + 1), bc, rnd))
        out.extend(body); S.ly = y + (2 if box else 1)
    elif t == "todo":
        rgb = c or COLORS["white"]; bc = COLORS["blue"]; pos = []
        for it in op.get("items") or []:
            out.append(text_prim(mx, S.ly, "[ ]", bc, rnd, bold=True)); pos.append((mx + 1, S.ly))
            for ln in wrap(it, W - 2 * mx - 4): out.append(text_prim(mx + 4, S.ly, ln, rgb, rnd)); S.ly += 1
        S.todo[op.get("id")] = pos; S.ly += 1
    elif t == "tick":
        pos = S.todo.get(op.get("todo")) or []; i = op.get("i", 0)
        if 0 <= i < len(pos): out.append(text_prim(pos[i][0], pos[i][1], "\u2713", COLORS["green"], rnd, bold=True, rate=10.0))
    elif t == "table":
        rows = [[str(x) for x in r] for r in (op.get("rows") or []) if r]
        if rows:
            n = max(len(r) for r in rows); rows = [r + [""] * (n - len(r)) for r in rows]
            header = op.get("header") is not False and len(rows) > 1
            hc = col(op.get("headerColor")) or COLORS["yellow"]; bc = col(op.get("boxColor")) or COLORS["blue"]; tc = c or COLORS["white"]
            widths = [max(len(r[i]) for r in rows) + 2 for i in range(n)]
            while sum(widths) + n + 1 > W - 2 * mx and max(widths) > 5: widths[widths.index(max(widths))] -= 1
            xs = [mx]
            for w in widths: xs.append(xs[-1] + w + 1)
            y0 = S.ly; ys = []; hl = [y0]; y = y0 + 1
            for i in range(len(rows)):
                ys.append(y); y += 1
                if i == 0 and header: hl.append(y); y += 1
            bottom = y; hl.append(bottom)
            def joint(x, yy):
                if yy == y0: return "\u256d" if x == mx else "\u256e" if x == xs[-1] else "\u252c"
                if yy == bottom: return "\u2570" if x == mx else "\u256f" if x == xs[-1] else "\u2534"
                return "\u251c" if x == mx else "\u2524" if x == xs[-1] else "\u253c"
            path = []; seen = set()
            for hy in hl:
                for x in range(mx, xs[-1] + 1): path.append((x, hy, joint(x, hy) if x in xs else "\u2500")); seen.add((x, hy))
            for vx in xs:
                for yy in range(y0, bottom + 1):
                    if (vx, yy) not in seen: path.append((vx, yy, "\u2502"))
            out.append(stroke_prim(path, bc, rnd))
            for ri, r in enumerate(rows):
                for ci, cell in enumerate(r):
                    inner = widths[ci] - 2
                    if len(cell) > inner: cell = cell[:max(1, inner - 1)] + "\u2026"
                    if cell: out.append(text_prim(xs[ci] + 2, ys[ri], cell, hc if (header and ri == 0) else tc, rnd, bold=(header and ri == 0)))
            S.ly = bottom + 2
    elif t == "rule":
        out.append(stroke_prim([(mx + k, S.ly, "─" if k % 11 else "╌") for k in range(W - 2 * mx)], c or COLORS["white"], rnd, rate=140.0)); S.ly += 2
    elif t == "gap":
        S.ly += max(1, int(round(float(op.get("n") or 1))))
    return out

def group_by_color(ps):
    order, m = [], {}
    for p in ps:
        if p["key"] not in m: m[p["key"]] = []; order.append(p["key"])
        m[p["key"]].append(p)
    return [p for k in order for p in m[k]]

def commit(p):
    for (x, y, ch, rgb, bold) in p["cells"]:
        if ch != " ": S.ink[(x, y)] = (ch, rgb, bold)
    if p["cells"]: S.bottom = max(S.bottom, max(c[1] for c in p["cells"]) + 1)

def relayout():
    S.ly = 1; S.ink = {}; S.bottom = 0; S.prims = []; S.opy = {}; S.opprims = {}; S.todo = {}
    for op in S.ops:
        for p in layout_op(op): S.prims.append(p); commit(p)

# ───────────────────────────── ledge geometry ─────────────────────────────

def geom():
    n = max(len(S.slots), 5); dw = 14 if S.W >= 58 else 9
    region = S.W - 3 - dw - 3
    sp = max(4, min(11, region // n)); return dw, sp, max(2, sp - 2)

def slot_x(key):
    dw, sp, fw = geom()
    for i, s in enumerate(S.slots):
        if s["key"] == key: return 3 + i * sp
    return 3

def slot_of(key):
    for s in S.slots:
        if s["key"] == key: return s
    s = {"key": key, "len": MAXLEN, "held": False}; S.slots.append(s); return s

def ledge_target(key): return (slot_x(key) + 0.0, S.bh + S.scroll)
def duster_rest():
    dw, sp, fw = geom(); return (S.W - dw - 2.0, S.H - 4.0)

def pick(key):
    s = slot_of(key)
    if s["len"] < MINLEN: s["len"] = MAXLEN
    s["held"] = True; S.hand = {"key": key, "len": s["len"], "flat": True}
    spawn_dust(S.tip[0], S.tip[1] - 1, 4)

def release():
    h = S.hand
    if not h: return
    s = slot_of(h["key"])
    if h["len"] < MINLEN:
        S.nubs.append({"x": S.tip[0], "y": S.tip[1] - S.scroll, "vy": -4.0, "age": 0.0, "len": h["len"], "key": h["key"]}); s["len"] = MAXLEN
    else: s["len"] = h["len"]
    s["held"] = False; S.hand = None; spawn_dust(S.tip[0], S.tip[1] - 1, 3)

def spawn_dust(x, y, n):
    for _ in range(n):
        S.dust.append({"x": x + random.uniform(-.6, 1.2), "y": y + 1, "vy": random.uniform(2, 5), "vx": random.uniform(-.5, .5),
                       "age": 0.0, "life": random.uniform(.35, .9), "ch": random.choice("·.˙")})

# ───────────────────────────── animation (generators, one yield per frame) ─────────────────────────────

def g_wait(sec):
    t0 = S.now
    while S.now - t0 < sec: yield

def g_travel(to_fn, sp=1.0):
    sx, sy = S.tip; tx, ty = to_fn()
    dist = math.hypot(tx - sx, (ty - sy) * 2.0); dur = clamp(dist / (70.0 * sp), .07, .42); t0 = S.now
    while True:
        tx, ty = to_fn(); f = clamp((S.now - t0) / dur, 0, 1); e = ease(f)
        S.tip = (sx + (tx - sx) * e, sy + (ty - sy) * e); S.down = False
        if f >= 1: return
        yield

def follow(y):
    ty = y - S.scroll; target = None
    if ty > S.bh - 4: target = y - (S.bh - 7)
    elif ty < 2: target = max(0.0, y - 3)
    if target is not None: S.scroll = max(0.0, S.scroll + (target - S.scroll) * .25)

def g_write(p, sp):
    cells = p["cells"]; n = len(cells); rate = p["rate"] * sp; t0 = S.now; shown = 0
    while shown < n:
        want = min(n, int((S.now - t0) * rate) + 1)
        while shown < want:
            x, y, ch, rgb, bold = cells[shown]; shown += 1
            if ch != " ": S.ink[(x, y)] = (ch, rgb, bold)
            S.tip = (float(x), float(y)); S.down = True
            if S.hand: S.hand["len"] = max(6.0, S.hand["len"] - p["wear"])
            if ch != " " and random.random() < .5: spawn_dust(x, y, 1)
        follow(S.tip[1]); yield
    S.down = False; S.bottom = max(S.bottom, max(c[1] for c in cells) + 1)

def g_stow():
    k = S.hand["key"]
    yield from g_travel(lambda: ledge_target(k))
    S.hand["flat"] = True
    yield from g_wait(.2); release()

def g_get(key, sp):
    yield from g_travel(lambda: ledge_target(key), sp); pick(key)
    yield from g_wait(.12)
    S.hand["flat"] = False
    yield from g_wait(.1)

def g_prim(p, sp):
    key = p["key"]
    if S.hand is None or S.hand["key"] != key or S.hand["len"] < MINLEN:
        if S.hand: yield from g_stow()
        yield from g_get(key, sp)
    c0 = p["cells"][0]
    yield from g_travel(lambda: (float(c0[0]), float(c0[1])), sp)
    yield from g_write(p, sp)

def g_clear(sp):
    if S.hand: yield from g_stow()
    ew = int(clamp(S.W // 3, 14, 26)); eh = 4; step = 3; W = S.W
    used = clamp(S.bottom + 2, 8, S.bh); rows = max(1, int(math.ceil((used - 1) / step)))
    S.scroll = 0.0; d = S.duster; rx, ry = duster_rest()
    # fetch
    t0 = S.now; dur = .5 / sp
    while True:
        f = clamp((S.now - t0) / dur, 0, 1); e = ease(f)
        d["active"] = True; d["u"] = 1 if f > .3 else 0
        d["x"] = lerp(rx, 0, e); d["y"] = lerp(ry, 0, e) - math.sin(f * math.pi) * 3
        if f >= 1: break
        yield
    rate = 70.0 * sp; last = None
    for row in range(rows):
        ey = row * step; dr = 1 if row % 2 == 0 else -1; span = max(1, W - ew); t0 = S.now; dur = span / rate + .05
        while True:
            f = clamp((S.now - t0) / dur, 0, 1); ex = (f if dr == 1 else 1 - f) * span
            d["x"] = ex; d["y"] = float(ey); d["u"] = 1
            pv = last if last is not None else ex
            lo, hi = int(min(ex, pv)), int(max(ex, pv)) + ew + 1
            for yy in range(ey, ey + eh):
                for xx in range(lo, min(hi, W)):
                    if (xx, yy) in S.ink:
                        if random.random() < .3: S.ghost[(xx, yy)] = 0.0
                        del S.ink[(xx, yy)]
            last = ex
            if random.random() < .9: spawn_dust(ex + random.uniform(0, ew), ey + eh - 1 + random.random() * 2, 2)
            if f >= 1: break
            yield
        last = None
    # return
    sx, sy = d["x"], d["y"]; t0 = S.now; dur = .55 / sp
    while True:
        f = clamp((S.now - t0) / dur, 0, 1); e = ease(f)
        d["u"] = 1 if f < .7 else 0; d["x"] = lerp(sx, rx, e); d["y"] = lerp(sy, ry, e) - math.sin(f * math.pi) * 3
        if f >= 1: break
        yield
    d["active"] = False; S.ink = {}; S.bottom = 0

def g_dmove(tx, ty, dur, u0, u1):
    d = S.duster; sx, sy = d["x"], d["y"]; t0 = S.now
    while True:
        f = clamp((S.now - t0) / dur, 0, 1); e = ease(f)
        d["active"] = True; d["u"] = u1 if f > .3 else u0
        d["x"] = lerp(sx, tx, e); d["y"] = lerp(sy, ty, e) - math.sin(f * math.pi) * 3
        if f >= 1: return
        yield

def g_erase(prims, sp):
    """undo: the duster rubs out just the cells of the last item"""
    cells = {(x, y): (ch, rgb, bold) for p in prims for (x, y, ch, rgb, bold) in p["cells"] if ch != " "}
    if not cells: return
    if S.hand: yield from g_stow()
    xs = [k[0] for k in cells]; ys = [k[1] for k in cells]; x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    ew = int(clamp(S.W // 3, 14, 26)); eh = 4; step = 3; W = S.W
    tgt = S.scroll
    if y1 - tgt > S.bh - 3: tgt = y1 - (S.bh - 4)
    if y0 - 1 < tgt: tgt = max(0, y0 - 1)
    S.scroll = float(max(0, int(tgt))); sc = int(S.scroll); d = S.duster; rx, ry = duster_rest()
    lo = max(0, x0 - 2); hi = max(lo, min(W - ew, x1 + 1)); rows = max(1, int(math.ceil((y1 - y0 + 2) / step)))
    d["x"], d["y"] = rx, ry
    yield from g_dmove(float(lo), float(y0 - 1 - sc), .45 / sp, 0, 1)
    rate = 70.0 * sp; last = None
    for row in range(rows):
        ey = y0 - 1 + row * step; dr = 1 if row % 2 == 0 else -1; span = max(1, hi - lo); t0 = S.now; dur = span / rate + .05
        while True:
            f = clamp((S.now - t0) / dur, 0, 1); ex = lo + (f if dr == 1 else 1 - f) * span
            d["x"] = ex; d["y"] = float(ey - sc); d["u"] = 1
            pv = last if last is not None else ex
            a, b = int(min(ex, pv)), int(max(ex, pv)) + ew + 1
            for yy in range(ey, ey + eh):
                for xx in range(a, min(b, W)):
                    v = cells.get((xx, yy))
                    if v is not None and S.ink.get((xx, yy)) == v:
                        if random.random() < .3: S.ghost[(xx, yy)] = 0.0
                        del S.ink[(xx, yy)]
            last = ex
            if random.random() < .9: spawn_dust(ex + random.uniform(0, ew), ey + eh - 1 + random.random() * 2, 2)
            if f >= 1: break
            yield
        last = None
    yield from g_dmove(rx, ry, .5 / sp, 1, 0)
    d["active"] = False; S.bottom = max([k[1] for k in S.ink] or [-1]) + 1

# ───────────────────────────── drawing ─────────────────────────────

BLANK = (" ", None, BOARD_BG, False)

def put(fr, x, y, ch, fg, bg=None, bold=False):
    if 0 <= y < S.H and 0 <= x < S.W:
        old = fr[y][x]; fr[y][x] = (ch, fg, bg if bg is not None else old[2], bold)

def draw_chalk_flat(fr, x, y, key, length):
    dw, sp, fw = geom(); n = max(1, int(round(length / MAXLEN * fw)))
    for i in range(n): put(fr, x + i, y, "▃", shade(key, .78 if i % 3 == 2 else 1.0), None, False)

def draw_duster(fr, x, y, u):
    x = int(round(x)); y = int(round(y))
    if not u:
        dw, sp, fw = geom()
        for i in range(dw):
            put(fr, x + i, y, "▗" if i == 0 else "▖" if i == dw - 1 else "▄", WOOD_LIGHT, None)
            ch = "▐" if i == dw - 1 else "▌" if i == 0 else "▀"
            fg = WOOD_DARK if dw * .25 <= i <= dw * .75 else WOOD
            put(fr, x + i, y + 1, ch, fg, FELT)
        return
    ew = int(clamp(S.W // 3, 14, 26)); eh = 4
    for j in range(eh):                       # felt peeking out behind the block
        for i in range(ew): put(fr, x + i + 1, y + j + 1, " ", None, shade(FELT, .88))
    for j in range(eh):
        for i in range(ew):
            bg = WOOD_LIGHT if j == 0 else shade(WOOD, .86) if j == eh - 1 else WOOD
            if 1 <= j <= eh - 2 and ew * .22 <= i < ew * .78: bg = (150, 104, 54) if j == 1 else (232, 198, 146)
            put(fr, x + i, y + j, " ", None, bg)

def compose():
    W, H, bh = S.W, S.H, S.bh; sc = int(S.scroll)
    fr = [[BLANK for _ in range(W)] for _ in range(H)]
    for x in range(W):
        fr[H - 2][x] = ("▀", (96, 100, 107), LEDGE_TOP, False); fr[H - 1][x] = (" ", None, LEDGE_FACE, False)
    for (x, y), (ch, rgb, bold) in S.ink.items():
        sy = y - sc
        if 0 <= sy < bh and 0 <= x < W: fr[sy][x] = (ch, rgb, BOARD_BG, bold)
    for (x, y), age in S.ghost.items():
        sy = y - sc
        if 0 <= sy < bh and 0 <= x < W and fr[sy][x][0] == " ":
            fr[sy][x] = ("·", shade((150, 150, 150), 1 - age / 2.4), BOARD_BG, False)
    hint = " q quit   j/k scroll "
    if W >= 44:
        for i, ch in enumerate(hint): fr[H - 1][W - len(hint) - 1 + i] = (ch, (92, 96, 104), LEDGE_FACE, False)
    if sc > 0: fr[0][W - 2] = ("\u25b2", (120, 124, 130), BOARD_BG, False)
    if S.bottom - sc > bh: fr[bh - 1][W - 2] = ("\u25bc", (120, 124, 130), BOARD_BG, False)
    # shelf: chalk lying on the ledge, tossed stubs, duster
    dw, sp, fw = geom()
    for s in S.slots:
        if not s["held"]: draw_chalk_flat(fr, slot_x(s["key"]), H - 3, s["key"], s["len"])
    for n in S.nubs:
        draw_chalk_flat(fr, int(n["x"]), int(min(n["y"], H - 3)), n["key"], n["len"])
    d = S.duster
    if d["active"]: draw_duster(fr, d["x"], d["y"] - 0 * sc, d["u"])
    else: draw_duster(fr, *duster_rest(), 0)
    for p in S.dust:
        sy = int(p["y"] - S.scroll); x = int(p["x"])
        if 0 <= sy < bh and 0 <= x < W and fr[sy][x][0] == " " and fr[sy][x][2] == BOARD_BG:
            fr[sy][x] = (p["ch"], shade((190, 190, 190), 1 - p["age"] / p["life"]), BOARD_BG, False)
    h = S.hand
    if h:
        tx, ty = S.tip; sx = int(round(tx)); sy = int(round(ty - S.scroll))
        if h["flat"]: draw_chalk_flat(fr, sx, sy, h["key"], h["len"])
        else:
            n = max(1, int(math.ceil(h["len"] / MAXLEN * 4)))
            o = 1 if S.down else 0
            for i in range(n): put(fr, sx + o + i, sy + o + i, "╲", shade(h["key"], 1.0), None, True)
    return fr

def paint(fr, prev):
    out = []
    for y in range(S.H):
        row = fr[y]; prow = prev[y] if prev else None; x = 0
        while x < S.W:
            if prow is not None and row[x] == prow[x]: x += 1; continue
            out.append("\x1b[%d;%dH" % (y + 1, x + 1)); last = None
            while x < S.W and (prow is None or row[x] != prow[x]):
                ch, fg, bg, bold = row[x]; st = (fg, bg, bold)
                if st != last: out.append(sgr(fg, bg, bold)); last = st
                out.append(ch); x += 1
    return "".join(out)

# ───────────────────────────── main loop ─────────────────────────────

def sse_reader(port, q, stop):
    fails = 0
    while not stop.is_set():
        try:
            conn = http.client.HTTPConnection("127.0.0.1", port, timeout=40)
            conn.request("GET", "/events"); resp = conn.getresponse(); ev = None; data = []; fails = 0
            while not stop.is_set():
                line = resp.fp.readline()
                if not line: break
                line = line.decode("utf-8", "replace").rstrip("\r\n")
                if line.startswith("event:"): ev = line[6:].strip()
                elif line.startswith("data:"): data.append(line[5:].lstrip())
                elif line == "":
                    if ev: q.put((ev, "\n".join(data)))
                    ev = None; data = []
        except Exception:
            fails += 1
        if fails > 6: q.put(("bye", "")); return
        time.sleep(1)

def speed_now():
    base = float(os.environ.get("CHALKBOARD_SPEED") or 1)
    return base * (4.0 if len(S.queue) > 14 else 2.2 if len(S.queue) > 6 else 1.0)

def handle_event(ev, data):
    if ev == "snapshot":
        S.ops = json.loads(data); S.queue = []; S.cur = None; S.dust = []; S.nubs = []; S.duster["active"] = False
        if S.hand: s = slot_of(S.hand["key"]); s["held"] = False; s["len"] = S.hand["len"]; S.hand = None
        relayout()
    elif ev == "op":
        op = json.loads(data)
        if op.get("t") == "clear":
            S.queue.append({"clear": True}); S.ops = []; S.ly = 1; return
        if op.get("t") == "undo":
            tid = op.get("target"); ps = S.opprims.pop(tid, [])
            S.ops = [o for o in S.ops if o.get("id") != tid]; S.ly = S.opy.pop(tid, S.ly)
            S.queue.append({"erase": ps}); return
        S.ops.append(op); ps = layout_op(op); S.prims.extend(ps)
        if op.get("fast"):
            for p in ps: commit(p)
        else: S.queue.extend(group_by_color(ps))
    elif ev == "bye":
        raise SystemExit

def term_size():
    try:
        sz = os.get_terminal_size(sys.stdout.fileno()); return sz.columns, sz.lines
    except Exception:
        sz = shutil.get_terminal_size((80, 24)); return sz.columns, sz.lines

def resize():
    c, l = term_size(); S.W, S.H = max(30, c), max(10, l); S.bh = S.H - 3
    S.mx = 2 if S.W < 90 else 3; S.queue = []; S.cur = None; S.duster["active"] = False; S.scroll = 0.0
    if S.hand: s = slot_of(S.hand["key"]); s["held"] = False; s["len"] = S.hand["len"]; S.hand = None
    relayout()

def step_frame(now, dt):
    S.now, S.dt = now, dt
    if S.cur is None and S.queue:
        p = S.queue.pop(0)
        S.cur = (g_clear(speed_now()) if p.get("clear") else g_erase(p["erase"], speed_now()) if "erase" in p
                 else g_prim(p, speed_now()) if p.get("cells") else None)
    elif S.cur is None and S.hand and now - S.last_active > 1.8:
        S.cur = g_stow()
    if S.cur is not None:
        try: next(S.cur)
        except StopIteration: S.cur = None
    if S.cur is not None or S.queue: S.last_active = now
    for p in S.dust:
        p["age"] += dt; p["y"] += p["vy"] * dt; p["x"] += p["vx"] * dt
    S.dust = [p for p in S.dust if p["age"] < p["life"]]
    for n in S.nubs:
        n["age"] += dt; n["vy"] += 28.0 * dt; n["y"] = min(S.H - 3, n["y"] + n["vy"] * dt)
    S.nubs = [n for n in S.nubs if n["age"] < 2.2]
    for k in list(S.ghost):
        S.ghost[k] += dt
        if S.ghost[k] > 2.4: del S.ghost[k]

def _apply_start_len():
    for part in (os.environ.get("CHALKBOARD_START_LEN") or "").split(","):
        if "=" in part:
            n, v = part.split("=", 1)
            if n.strip() in COLORS:
                try: slot_of(COLORS[n.strip()])["len"] = float(v)
                except ValueError: pass

def run(port):
    _apply_start_len()
    if os.name == "nt":
        try:
            import ctypes; k = ctypes.windll.kernel32; k.SetConsoleMode(k.GetStdHandle(-11), 7)
        except Exception: pass
    out = sys.stdout; fd = None; old = None
    try:
        import termios, tty, select
        fd = sys.stdin.fileno(); old = termios.tcgetattr(fd); tty.setcbreak(fd)
    except Exception: select = None
    q = _queue.Queue(); stop = threading.Event()
    threading.Thread(target=sse_reader, args=(port, q, stop), daemon=True).start()
    out.write("\x1b[?1049h\x1b[?25l\x1b[?7l\x1b[2J"); out.flush()
    prev = None; size = None; t_prev = time.time(); t0 = t_prev
    try:
        while True:
            now = time.time(); dt = min(.1, now - t_prev); t_prev = now
            sz = term_size()
            if sz != size:
                size = sz; resize(); prev = None; out.write("\x1b[0m\x1b[2J")
            while True:
                try: ev, data = q.get_nowait()
                except _queue.Empty: break
                handle_event(ev, data)
            if fd is not None and select is not None and select.select([sys.stdin], [], [], 0)[0]:
                ch = sys.stdin.read(1)
                if ch in ("q", "Q", "\x03"): break
                if ch == "\x1b" and select.select([sys.stdin], [], [], 0.02)[0]:
                    seq = sys.stdin.read(1)
                    if seq in ("[", "O"):
                        seq += sys.stdin.read(1) if select.select([sys.stdin], [], [], 0.02)[0] else ""
                        if seq[-1] in "56" and select.select([sys.stdin], [], [], 0.02)[0]: sys.stdin.read(1)
                    ch = {"[A": "k", "[B": "j", "[5": "\x15", "[6": "\x04"}.get(seq, "")
                top = max(0, S.bottom - (S.bh - 2))
                if ch == "k": S.scroll = max(0.0, S.scroll - 3)
                elif ch == "j": S.scroll = min(float(top), S.scroll + 3)
                elif ch == "\x15": S.scroll = max(0.0, S.scroll - (S.bh - 2))
                elif ch == "\x04": S.scroll = min(float(top), S.scroll + (S.bh - 2))
                elif ch == "g": S.scroll = 0.0
                elif ch == "G": S.scroll = float(top)
            step_frame(now - t0, dt)
            fr = compose(); out.write(paint(fr, prev)); out.flush(); prev = fr
            time.sleep(max(0, 1 / 30 - (time.time() - now)))
    except (KeyboardInterrupt, SystemExit):
        pass
    finally:
        stop.set()
        out.write("\x1b[0m\x1b[?7h\x1b[?25h\x1b[?1049l"); out.flush()
        if fd is not None and old is not None:
            try: termios.tcsetattr(fd, termios.TCSADRAIN, old)
            except Exception: pass

if __name__ == "__main__":
    run(int(sys.argv[1]))
