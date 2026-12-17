---
name: chalkboard
description: Opens a chalkboard panel docked on the right side of the screen and writes on it in animated chalk handwriting. Use when the user asks for a blackboard or chalkboard, wants things written or shown on the side panel or board, or asks to put logins, passwords, URLs, ports, steps or notes on the board.
---

# Chalkboard

A black chalkboard window docked to the right side of the user's screen. Whatever you send to it is written live in chalk, letter by letter. The chalk stick is drawn in the colour being written, wears down as it writes, and is swapped for a fresh piece from the ledge when it gets too short. `clear` sends a 3D duster across the board.

Everything goes through one script. Python 3 and a Chromium-based browser (Chrome, Edge, Brave or Chromium) are needed. Nothing else to install.

```
CB="python3 <this skill folder>/scripts/chalk.py"      # on Windows use: python
```

## When the user asks for something on the board

1. Run `$CB open` once. It starts the server and docks the board to the right 38% of the screen. Later commands reopen it automatically if it was closed.
2. Write what they asked for with the commands below. Commands return instantly and the board animates them in order, so you can send several in a row.
3. Reply in one short line saying what is on the board. Do not repeat the contents in chat.

Write on the board exactly what the user gave you. Do not add credentials, notes or extras of your own.

## Commands

| Command | Use it for |
|---|---|
| `$CB heading "Login"` | Section title with a chalk underline (yellow) |
| `$CB kv "Username=admin" "Password=Admin@123"` | Boxed key / value block: logins, URLs, ports, IDs |
| `$CB text "Open the admin page first"` | One handwritten line |
| `$CB list "step one" "step two" --numbered` | Bullets, or numbers with `--numbered` |
| `$CB code "npm run dev"` | Monospace chalk line for commands |
| `$CB box "Remember this"` | Text inside a chalk-drawn box |
| `$CB rule` | Wavy chalk divider line |
| `$CB gap` | Blank space |
| `$CB clear` | The eraser sweeps the board clean |
| `$CB close` | Close the board and stop the server |
| `$CB status` | Is it running? |

Styling flags on most commands: `--color white|yellow|pink|blue|green|orange|red|#hex`, `--size S|M|L`, `--center`, `--fast` (appear instantly), `--speed 2` (write faster).

`kv` takes `"Key=Value"` pairs. Only the first `=` splits, so values may contain `=`. Wrap each pair in quotes. Use single quotes in bash if a value contains `$` or `!`.

### Many things in one call

```
$CB batch <<'EOF'
{"t":"heading","text":"Login"}
{"t":"kv","pairs":[{"k":"URL","v":"https://app.example.com"},{"k":"Username","v":"admin"},{"k":"Password","v":"Admin@123"}]}
EOF
```

## Example: "put the login and password on the board"

```
$CB open
$CB heading "Login"
$CB kv "Username=admin" "Password=Admin@123"
```

## Behaviour to know

- The board scrolls by itself when content passes the bottom.
- `clear` before starting a new topic, so old notes do not pile up. Do not clear without a reason, because the user may still be reading it.
- The sound button (top right of the board) turns chalk scratching on. It is off by default.
- Everything lives in memory only: nothing written on the board is saved to disk, and closing the board discards it.
- If no Chromium-based browser exists, it falls back to the default browser as a normal tab, which cannot be docked. Say so.
- Window size: `$CB open --width 0.45` for a wider board. The board is always black.
- Each colour change makes the chalk go back to the ledge and pick another piece, so stick to the default colours unless the user asks for colour.
- Set `CHALKBOARD_BROWSER` to a browser executable name to force a specific browser.
- Linux needs `xrandr` to find the screen size, otherwise it assumes 1920x1080.
