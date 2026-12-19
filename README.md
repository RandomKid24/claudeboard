# Claudeboard

A [Claude Code](https://claude.com/claude-code) skill that opens a **black chalkboard** on the right side of your screen and **writes on it in chalk**, letter by letter, while Claude works.

Ask for "put the login and password on the board" and a pane opens to the right of your terminal, **in the terminal itself, no browser**. A chalk stick writes each letter, the stick wears down as it writes, and when you are done a duster wipes the board clean. In the Claude Code app it shows in the side panel.

<p align="center">
  <img src="docs/img/demo-terminal.gif" alt="The terminal board: chalk writing a login, swapping a worn stub for a fresh piece, then the duster wiping the board" width="360">
</p>

## Where it shows up

| You are in | What happens |
|---|---|
| **tmux** | A pane splits off on the right (about 38%) and focus stays with Claude |
| **iTerm2** | A vertical split on the right (50/50) |
| **WezTerm** | `wezterm cli split-pane` on the right |
| **kitty** | A vertical split (needs `allow_remote_control` on, otherwise a small window) |
| **Windows Terminal** | `split-pane -V` on the right |
| **macOS Terminal.app and other terminals** | A narrow terminal window placed on the right edge of the screen |
| **Claude Code desktop app** | Claude is told to open the board in the app's Browser pane. `chalk.py app-setup` adds a `chalkboard` entry to `.claude/launch.json` (auto-verify off) |

It never opens a browser window by default. `open --mode window` gives the old Chromium window if you want it. Other options: `--mode terminal`, `--mode app`, and `CHALKBOARD_MODE` to set one for good. You can also run the board yourself in any terminal with `python3 chalk.py tui`.

<table>
  <tr>
    <td width="33%"><img src="docs/img/terminal-writing.jpg" alt="Pink chalk writing a line in the terminal board"></td>
    <td width="33%"><img src="docs/img/terminal-login.jpg" alt="A login box on the terminal board with chalk on the ledge"></td>
    <td width="33%"><img src="docs/img/terminal-duster.jpg" alt="The duster wiping the terminal board"></td>
  </tr>
  <tr>
    <td align="center"><sub>The stick writes live</sub></td>
    <td align="center"><sub>Logins in a chalk box</sub></td>
    <td align="center"><sub>The duster wipes it clean</sub></td>
  </tr>
</table>

> **Tested:** tmux, and the app flow up to writing the `launch.json` entry. The iTerm2, WezTerm, kitty, Windows Terminal and Terminal.app launchers follow each terminal's documented commands but have not been run on those terminals yet. The Claude Code app's Browser pane attach follows the app docs. If something does not open, please file an issue with your terminal name.

## What makes it feel real

The same server also renders a hand-drawn web version (used by the app's Browser pane and by `--mode window`). Screenshots below are from that one; the terminal board has the same behaviour in text.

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

**Requirements:** Python 3.8 or newer. A Chromium-based browser is only needed for `--mode window`. There is nothing to `pip install`.

To remove it: `npx github:RandomKid24/claudeboard --uninstall` (this also removes the hook).

## Use it

Start Claude Code and just ask:

> put the login and password on the board
>
> write the deploy steps on the blackboard
>
> show the server IP, user and port on the board, then clear it when I say so

Claude opens the board, writes what you asked for and says what is on it. It only writes what you gave it.

## Automatic mode

By default the board appears when you ask for it. To make it happen by itself when you tell Claude to remember something, install with `--auto`:

```bash
npx github:RandomKid24/claudeboard --auto
```

This adds a small [Claude Code hook](https://code.claude.com/docs/en/hooks) to `~/.claude/settings.json` (`--project` uses `./.claude/settings.json`). The hook watches your message for phrases like "remember", "note this down", "don't forget" and "keep in mind". When one matches, it tells Claude to also put the key points on the chalkboard.

- **It only adds a note for Claude.** The hook never writes to the board itself, never blocks your message and never changes it. Claude decides whether the message really is something to remember. "Remember to run the tests" in a coding task is ignored.
- **Big things:** Claude writes a short version on the board (at most 8 lines, `kv` boxes for logins, URLs and ports) and keeps the full detail in its memory or notes. To get the whole text on the board anyway, ask for it. It is sent with `--fast` so it appears at once instead of being written letter by letter.
- **Turn it off:** `npx github:RandomKid24/claudeboard --no-auto`, or set `CHALKBOARD_AUTO=0` in your environment. The skill keeps working when you ask for the board.
- **Safe to run:** your existing settings and hooks are kept. If `settings.json` is not valid JSON the installer leaves it alone, and it saves a one-time `settings.json.bak-chalkboard` backup before the first change.

## What it can write

| Command | Result |
|---|---|
| `heading "Login"` | Yellow title with a chalk underline |
| `kv "Username=admin" "Password=Admin@123"` | Chalk-drawn box with keys and values, for logins, URLs, ports and IDs |
| `text "Open the admin page first"` | A handwritten line |
| `list "one" "two" --numbered` | Bullets, or numbers with `--numbered` |
| `todo "Deploy" "Run tests"` | A checklist with chalk checkboxes |
| `tick 2` / `tick "deploy"` | Chalk draws a green tick in the box (by number, or by words from the item) |
| `table "Name\|Role" "ady\|admin"` | A chalk grid, the first row is the header |
| `code "npm run dev"` | A monospace chalk line for commands |
| `box "Remember this"` | Text inside a hand-drawn box |
| `rule` / `gap` | A wavy divider / blank space |
| `undo` / `undo 3` | The duster rubs out just the last thing(s), the rest stays |
| `clear` | The duster wipes the whole board clean |
| `export` | Print the board as plain text / markdown |
| `copy Password` | Copy a value from the board to your clipboard |
| `open` / `close` / `status` | Show the board, shut it down, check it |

Most commands accept `--color white|yellow|pink|blue|green|orange|red|#hex`, `--size S|M|L`, `--center`, `--fast` (appear instantly, no chalk animation) and `--speed 2` (write faster).

<table>
  <tr>
    <td width="50%"><img src="docs/img/board-features.jpg" alt="A todo list with ticks, a table and a login box with a hidden token on the black board"></td>
    <td width="50%"><img src="docs/img/board-undo.jpg" alt="The duster rubbing out one tick while the rest of the board stays"></td>
  </tr>
  <tr>
    <td align="center"><sub>Todo with ticks, a table and a hidden value</sub></td>
    <td align="center"><sub><code>undo</code> rubs out only the last item</sub></td>
  </tr>
</table>

### Todo lists

```bash
chalk.py todo "Back up the database" "Run migrations" "Restart the server"
chalk.py tick 1                 # item number in the last list
chalk.py tick migrations        # or some words from the item
```

Each tick is drawn by the chalk, in green, inside the box. Ticks come back after a restart of the board because they are part of what is on it.

### Hide a secret, copy it, export it

```bash
chalk.py kv "URL=app.beforth.in" "Token=s3cret-token-9" --secret Token   # the board shows ••••••••
chalk.py copy Token      # puts the real value on your clipboard, never prints it
chalk.py export          # the board as markdown, secrets stay masked
chalk.py export --real   # the same with the real values
```

This is for screen sharing. The real value only lives in the local server's memory, like everything else on the board. `copy` uses `pbcopy` (macOS), `clip` (Windows), or `wl-copy` / `xclip` / `xsel` (Linux).

### Fix mistakes without wiping everything

`undo` sends the duster to just the last item (a tick, a table, a login box) and rubs it out. `undo 3` does three. `clear` is still the whole board.

### In the terminal board

<p align="center"><img src="docs/img/terminal-features.jpg" alt="The terminal board with a todo list, a table and a login box with a hidden token" width="420"></p>

The board has `q` to quit and `j` / `k`, the arrow keys, PgUp / PgDn or `g` / `G` to scroll back through a long board. A small arrow at the top or bottom right shows there is more. Resize the pane and it re-lays out.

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
Claude Code ──► chalk.py (CLI) ──► tiny local server ──► tui.py in a terminal pane (default)
                                     127.0.0.1 only    └──► board.html in the app's Browser pane / a window
```

- `chalk.py open` starts a small Python server on `127.0.0.1` (port 47830, or another if busy; set `CHALKBOARD_PORT`), then splits a pane in your terminal that runs `tui.py`, the text renderer. Use `open --width 0.45` for a wider board.
- Each command sends one item to the server. The board receives it over a live connection and animates it: chalk typing, wear, stub tossing, duster sweep with ghost smudge and dust, and it scrolls when the board fills up.
- The web board adds a sound button for chalk scratching. It is off by default.
- Fonts (Caveat and JetBrains Mono, both SIL OFL) are bundled, so the board works offline.

## Privacy

- The server listens on `127.0.0.1` only, so nothing outside your machine can reach it.
- Everything on the board lives in memory. Nothing you write is saved to disk, and closing the board discards it.
- The board is a pane on your screen. If you are sharing your screen, it will be visible, so clear it first.

## Good to know

- **Pane did not open?** Run `python3 chalk.py tui` in a second terminal, or `open --mode window`.
- **Colours look flat?** Terminals without truecolor get a 256-colour board. iTerm2, WezTerm, kitty, Windows Terminal and tmux (with RGB on) are best.
- **App panel:** `.claude/launch.json` is added to your project. Commit or ignore it as you like.
- **macOS** window placement (Terminal.app) uses AppleScript, so the first run may ask for permission.
- The server shuts itself down after 45 minutes with no window connected. `chalk.py close` stops it right away.

## Repo layout

```
chalkboard/          the skill (this folder is what gets installed)
  SKILL.md           instructions Claude reads
  scripts/chalk.py   server, CLI and mode selection
  scripts/tui.py     terminal renderer (chalk, ledge, duster)
  scripts/launch.py  splits the terminal pane / sets up the app panel
  scripts/hook.py    the optional hook for automatic mode
  assets/            board.html and bundled fonts
bin/install.js       the npx installer
docs/img/            screenshots and demo GIF
```

## License

MIT. See [LICENSE](LICENSE).
