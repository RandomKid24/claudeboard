# Claudeboard

A [Claude Code](https://claude.com/claude-code) skill that opens a **real blackboard** on the right side of your screen and **writes on it in chalk**, letter by letter, while Claude works.

Ask for "put the login and password on the board" and a chalkboard window docks to the right of your screen. A chalk stick moves across it, writes each letter by hand, leaves dust, and an eraser wipes it clean when you are done.

<p align="center">
  <img src="docs/img/demo.gif" alt="Claude writing a login on the chalkboard" width="420">
</p>

## Screenshots

<table>
  <tr>
    <td width="50%"><img src="docs/img/board-login.jpg" alt="Login details, a command, a numbered list and a box on the green board"></td>
    <td width="50%"><img src="docs/img/board-writing.jpg" alt="The chalk stick writing a password on the board"></td>
  </tr>
  <tr>
    <td align="center"><sub>Logins, commands, lists and boxes, all in chalk</sub></td>
    <td align="center"><sub>The stick writes live, with a chalk-drawn frame</sub></td>
  </tr>
  <tr>
    <td><img src="docs/img/board-eraser.jpg" alt="The eraser sweeping the board clean"></td>
    <td><img src="docs/img/board-black.jpg" alt="The black board theme"></td>
  </tr>
  <tr>
    <td align="center"><sub>The eraser leaves a faint smudge behind, like a real board</sub></td>
    <td align="center"><sub>Black board theme: <code>open --theme black</code></sub></td>
  </tr>
</table>

## Install

**One command** (needs Node 16.7 or newer):

```bash
npx github:RandomKid24/claudeboard
```

This copies the skill to `~/.claude/skills/chalkboard`. To install it for a single project instead:

```bash
npx github:RandomKid24/claudeboard --project
```

**Or by hand:** copy the `chalkboard/` folder into `~/.claude/skills/`.

```bash
git clone https://github.com/RandomKid24/claudeboard.git
cp -r claudeboard/chalkboard ~/.claude/skills/
```

**Requirements:** Python 3.8 or newer and a Chromium-based browser (Chrome, Edge, Brave or Chromium). There is nothing to `pip install`.

To remove it: `npx github:RandomKid24/claudeboard --uninstall`.

## Use it

Start Claude Code and just ask:

> put the login and password on the board
>
> write the deploy steps on the blackboard
>
> show the server IP, user and port on the board, then clear it when I say so

Claude opens the board, writes what you asked for and says what is on it. It only writes what you gave it.

## What it can write

| Command | Result |
|---|---|
| `heading "Login"` | Yellow title with a chalk underline |
| `kv "Username=admin" "Password=Admin@123"` | Chalk-drawn box with keys and values, for logins, URLs, ports and IDs |
| `text "Open the admin page first"` | A handwritten line |
| `list "one" "two" --numbered` | Bullets, or numbers with `--numbered` |
| `code "npm run dev"` | A monospace chalk line for commands |
| `box "Remember this"` | Text inside a hand-drawn box |
| `rule` / `gap` | A wavy divider / blank space |
| `clear` | The eraser sweeps the board clean |
| `open` / `close` / `status` | Open the window, shut it down, check it |

Most commands accept `--color white|yellow|pink|blue|green|orange|red|#hex`, `--size S|M|L`, `--center`, `--fast` (appear instantly) and `--speed 2` (write faster).

You can also drive it yourself from a terminal:

```bash
python3 ~/.claude/skills/chalkboard/scripts/chalk.py open
python3 ~/.claude/skills/chalkboard/scripts/chalk.py heading "Login"
python3 ~/.claude/skills/chalkboard/scripts/chalk.py kv "Username=admin" "Password=Admin@123"
```

On Windows use `python` in place of `python3`.

Several items in one call:

```bash
python3 chalk.py batch <<'EOF'
{"t":"heading","text":"Login"}
{"t":"kv","pairs":[{"k":"URL","v":"https://app.example.com"},{"k":"Username","v":"admin"},{"k":"Password","v":"Admin@123"}]}
EOF
```

## How it works

```
Claude Code ──► chalk.py (CLI) ──► tiny local server ──► board.html in a docked browser window
                                     127.0.0.1 only        chalk stick, dust, eraser
```

- `chalk.py open` starts a small Python server on a random port on `127.0.0.1`, then opens the board with your Chromium browser in app mode. The window is sized to 38% of your screen width and placed on the right edge. Use `open --width 0.45` for a wider board.
- Each command sends one item to the server. The board page receives it over a live connection and animates it: glyphs are revealed along the stroke, the chalk stick follows the pen, dust falls, and the page scrolls by itself when the board fills up.
- The sound button at the top right of the board turns on chalk scratching. It is off by default.
- Fonts (Caveat and JetBrains Mono, both SIL OFL) are bundled, so the board works offline.

## Privacy

- The server listens on `127.0.0.1` only, so nothing outside your machine can reach it.
- Everything on the board lives in memory. Nothing you write is saved to disk, and closing the board discards it.
- The board is a window on your screen. If you are sharing your screen, it will be visible, so clear it first.

## Good to know

- **No Chromium browser found?** The board opens as a normal tab in your default browser and cannot be docked. Set `CHALKBOARD_BROWSER` to a browser executable to force a specific one.
- **Linux** uses `xrandr` to find your screen size and falls back to 1920x1080 without it.
- **macOS** positions the window using the Finder desktop bounds, so the first run may ask for permission to control Finder.
- The server shuts itself down after 45 minutes with no window connected. `chalk.py close` stops it right away.

## Repo layout

```
chalkboard/          the skill (this folder is what gets installed)
  SKILL.md           instructions Claude reads
  scripts/chalk.py   server, CLI and window launcher
  assets/            board.html and bundled fonts
bin/install.js       the npx installer
docs/img/            screenshots and demo GIF
```

## License

MIT. See [LICENSE](LICENSE).
