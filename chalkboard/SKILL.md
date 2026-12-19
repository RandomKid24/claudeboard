---
name: chalkboard
description: Opens a black chalkboard side panel (a split terminal pane on the right, or the Claude Code app's side panel) and writes on it in animated chalk handwriting. Use when the user asks for a blackboard or chalkboard, wants things written or shown on the side panel or board, or asks to put logins, passwords, URLs, ports, steps or notes on the board, or asks you to remember, note down or not forget something and the board is available.
---

# Chalkboard

A black chalkboard on the right side of the user's screen. It lives in the terminal: a split pane drawn in text, or the Claude Code app's side panel. It never opens a browser window unless asked. Whatever you send to it is written live in chalk, letter by letter. The chalk stick is drawn in the colour being written, wears down as it writes, and is swapped for a fresh piece from the ledge when it gets too short. `clear` sends a duster across the board.

Everything goes through one script. Python 3 is needed. Nothing else to install.

```
CB="python3 <this skill folder>/scripts/chalk.py"      # on Windows use: python
```

## When the user asks for something on the board

1. Run `$CB open` once. It starts the server and shows the board on the right:
   - Run from a terminal (tmux, iTerm2, WezTerm, kitty, Windows Terminal, Terminal.app or another terminal): a pane or window with the text board opens on the right and focus stays on the chat.
   - If the output starts with `APP MODE`, you are inside the Claude Code app and no pane was opened. Show the board in its Browser pane: start the preview entry named `chalkboard` (it is in `.claude/launch.json`, `$CB app-setup` adds it) or open the URL printed in the message in the Browser pane. If you have no way to open it, run `$CB open --mode terminal` instead, or tell the user to press Cmd+Shift+B (Ctrl+Shift+B on Windows) and open that URL.
   - If the output starts with `TERMINAL PANE FAILED`, follow the instructions in it.
   Later commands reopen the board automatically if it was closed.
2. Write what they asked for with the commands below. Commands return instantly and the board animates them in order, so you can send several in a row.
3. Reply in one short line saying what is on the board. Do not repeat the contents in chat.

Write on the board exactly what the user gave you. Do not add credentials, notes or extras of your own.

## Remember and note requests

If the user says "remember this", "note this down" or "don't forget ..." for themselves, also put a short version on the board. A hook may add a note to the conversation saying so (see the repo README, "Automatic mode"), but do it even without that note when the request is clear.

- Open the board, write a heading, then only the key points. Use `kv` for logins, URLs, ports and IDs.
- Keep it short: at most 8 lines. Never paste long text onto the board. It is written at about 15 to 20 characters a second, so a paragraph takes a long time.
- For a big thing to remember, write the condensed version on the board and keep the full detail wherever you save it (memory, a notes file).
- If the user wants the whole text on the board, send it with `--fast` so it appears at once.
- Do not use the board for coding or project instructions ("remember to run tests"). Those are for you, not for the board.
- Mention the board in one short clause. Do not repeat the contents in chat.

## Commands

| Command | Use it for |
|---|---|
| `$CB heading "Login"` | Section title with a chalk underline (yellow) |
| `$CB kv "Username=admin" "Password=Admin@123"` | Boxed key / value block: logins, URLs, ports, IDs |
| `$CB text "Open the admin page first"` | One handwritten line |
| `$CB list "step one" "step two" --numbered` | Bullets, or numbers with `--numbered` |
| `$CB code "npm run dev"` | Monospace chalk line for commands |
| `$CB box "Remember this"` | Text inside a chalk-drawn box |
| `$CB todo "Deploy" "Run tests"` | Checklist with chalk checkboxes |
| `$CB tick 2` or `$CB tick "deploy"` | Chalk tick in a todo box: by item number (last list) or words from its text |
| `$CB table "Name\|Role\|Pass" "ady\|admin\|x1"` | Chalk grid, first row is the header (`--no-header`, `--sep ";"`) |
| `$CB undo` / `$CB undo 3` | The duster rubs out just the last thing(s) written |
| `$CB export` | Print the board as plain text / markdown (to save it or paste it somewhere) |
| `$CB copy Password` | Copy a value from a `kv` block to the user's clipboard |
| `$CB rule` | Wavy chalk divider line |
| `$CB gap` | Blank space |
| `$CB clear` | The eraser sweeps the board clean |
| `$CB open --mode terminal|app|window` | Force where it shows: terminal pane, Claude Code app panel, or the old Chromium window |
| `$CB app-setup` | Add the `chalkboard` entry to `.claude/launch.json` for the Claude Code app |
| `$CB close` | Close the board and stop the server |
| `$CB status` | Is it running? |

Styling flags on most commands: `--color white|yellow|pink|blue|green|orange|red|#hex`, `--size S|M|L`, `--center`, `--fast` (appear instantly), `--speed 2` (write faster).

Hiding values: `kv ... --secret Password` shows that value as dots on the board, while `copy Password` still copies the real one and `export` keeps it masked (`export --real` shows it). Only do this when the user asks to hide something, for example because they are sharing their screen. Otherwise write exactly what they gave you.

`kv` takes `"Key=Value"` pairs. Only the first `=` splits, so values may contain `=`. Wrap each pair in quotes. Use single quotes in bash if a value contains `$` or `!`.

### Many things in one call

```
$CB batch <<'EOF'
{"t":"heading","text":"Login"}
{"t":"kv","pairs":[{"k":"URL","v":"https://app.example.com"},{"k":"Username","v":"admin"},{"k":"Password","v":"Admin@123"}]}
EOF
```

## Working with the board

- Wrong thing on the board? `undo` instead of `clear`, so the rest stays.
- Steps the user will do one by one: write a `todo`, then `tick` each one as it is done. Keep going on the same list instead of writing a new one.
- Rows of data (users, servers, ports): use `table`, not many `text` lines.
- The terminal board scrolls with j/k or the arrow keys when the user wants to look back.

## Example: "put the login and password on the board"

```
$CB open
$CB heading "Login"
$CB kv "Username=admin" "Password=Admin@123"
```

## Behaviour to know

- The board scrolls by itself when content passes the bottom.
- `clear` before starting a new topic, so old notes do not pile up. Do not clear without a reason, because the user may still be reading it.
- The sound button exists only in the browser version (`window` or the app panel). It is off by default.
- Everything lives in memory only: nothing written on the board is saved to disk, and closing the board discards it.
- The terminal board is plain text: truecolor where the terminal supports it, 256 colours otherwise. A pane shows `q` or Ctrl+C to leave.
- Where it shows is `--mode auto` by default. Set `CHALKBOARD_MODE` to change it for good. `window` opens a Chromium app window (needs Chrome, Edge, Brave or Chromium) and is only for when the user asks for that.
- Terminal.app cannot split a window, so it gets a narrow window on the right. iTerm2 splits 50/50.
- Panel width: `$CB open --width 0.45` for a wider board. The board is always black.
- Each colour change makes the chalk go back to the ledge and pick another piece, so stick to the default colours unless the user asks for colour.
- The board is on a fixed local port (47830, change with `CHALKBOARD_PORT`) so the Claude Code app can attach to it.
