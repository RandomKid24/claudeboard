# Claudeboard

A [Claude Code](https://claude.com/claude-code) skill that opens a **black chalkboard** on the right side of your screen and **writes on it in chalk**, letter by letter, while Claude works.

Ask for "put the login and password on the board" and the board docks to the right of your screen. A chalk stick writes each letter by hand, the stick wears down as it writes, and when you are done a duster wipes the board clean.

<p align="center">
  <img src="docs/img/demo.gif" alt="Claude writing a login on the chalkboard, swapping chalk, then wiping the board with the duster" width="420">
</p>

## What makes it feel real

- **Black slate, no chrome.** The whole window is the board. A slim ledge at the bottom holds the chalk and the duster.
- **Chalk that gets used up.** The stick is drawn in the colour it is writing, and it gets shorter with every letter and line. The pieces on the ledge show how much is left of each.
- **New chalk when it runs out.** A worn stub is tossed, and Claude walks back to the ledge for a fresh piece. Changing colour works the same way: the current chalk goes back and another is picked up.
- **A 3D duster.** A wooden block with a felt pad rests on the ledge. On `clear` it is lifted off, wipes the board in rows, leaves a faint smudge and a cloud of chalk dust, and goes back to the ledge.
- **Chalk texture.** Letters are grainy and slightly uneven, and underlines and boxes are drawn as rough chalk strokes.

<table>
  <tr>
    <td width="50%"><img src="docs/img/board-login.jpg" alt="A login, a command, a numbered list and a box on the black board, with chalk and the duster on the ledge"></td>
    <td width="50%"><img src="docs/img/board-writing.jpg" alt="The chalk stick writing a password"></td>
  </tr>
  <tr>
    <td align="center"><sub>Logins, commands, lists and boxes, all in chalk</sub></td>
    <td align="center"><sub>The stick writes live</sub></td>
  </tr>
  <tr>
    <td><img src="docs/img/board-chalk-worn.jpg" alt="A short worn piece of chalk writing"></td>
    <td><img src="docs/img/board-chalk-new.jpg" alt="A fresh long piece of chalk writing"></td>
  </tr>
  <tr>
    <td align="center"><sub>Worn down to a stub...</sub></td>
    <td align="center"><sub>...so a fresh piece comes off the ledge</sub></td>
  </tr>
  <tr>
    <td colspan="2"><img src="docs/img/board-duster.jpg" alt="The duster wiping the board"></td>
  </tr>
  <tr>
    <td colspan="2" align="center"><sub>The duster wipes the board in rows, leaving a faint smudge and chalk dust</sub></td>
  </tr>
</table>

The ledge, with a different amount of chalk left in each piece:

<p align="center"><img src="docs/img/board-ledge.jpg" alt="Chalk pieces of different lengths and the duster on the ledge" width="720"></p>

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
| `clear` | The duster wipes the board clean |
| `open` / `close` / `status` | Open the window, shut it down, check it |

Most commands accept `--color white|yellow|pink|blue|green|orange|red|#hex`, `--size S|M|L`, `--center`, `--fast` (appear instantly, no chalk animation) and `--speed 2` (write faster).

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

Within one item, the board writes one colour at a time (for example all the keys in a login box, then all the values), so the chalk is only swapped when it has to be.

## How it works

```
Claude Code ──► chalk.py (CLI) ──► tiny local server ──► board.html in a docked browser window
                                     127.0.0.1 only        chalk, ledge, duster, dust
```

- `chalk.py open` starts a small Python server on a random port on `127.0.0.1`, then opens the board with your Chromium browser in app mode. The window is sized to 38% of your screen width and placed on the right edge. Use `open --width 0.45` for a wider board.
- Each command sends one item to the server. The board page receives it over a live connection and animates it: letters are revealed along the stroke, the chalk follows the pen, dust falls, and the page scrolls by itself when the board fills up.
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
