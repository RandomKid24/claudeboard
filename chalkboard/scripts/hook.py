#!/usr/bin/env python3
"""
Claude Code UserPromptSubmit hook for the chalkboard skill (stdlib only).

When the user's message looks like "remember this" / "note this down" / "don't forget ...",
it adds a short instruction to Claude's context so the key points also go on the chalkboard.
It never blocks the prompt and never fails loudly. Set CHALKBOARD_AUTO=0 to switch it off.
"""
import json, os, re, sys

TRIGGER = re.compile(
    r"\b(remember|note\s+(this|that|down)|make\s+a\s+note|don'?t\s+forget|do\s+not\s+forget|"
    r"keep\s+(this\s+)?in\s+mind|write\s+(this|that|it)\s+down|jot\s+(this\s+)?down|save\s+this\s+for\s+later)\b",
    re.I,
)

CONTEXT = (
    "[chalkboard hook] The user's message looks like a request to remember or note something. "
    "If they want it remembered for themselves (not a coding or project instruction), also put it on the "
    "chalkboard using the chalkboard skill: open the board, write a short heading, then only the key points "
    "(at most 8 short lines; use `kv` for logins, URLs, ports and IDs). Do not put long text on the board: "
    "write a condensed version there and keep the full detail wherever you are saving it. "
    "Mention the board in one short clause, nothing more. If this is not really a request to remember "
    "something, ignore this note."
)

def main():
    if os.environ.get("CHALKBOARD_AUTO", "1") == "0":
        return
    try:
        data = json.load(sys.stdin)
        prompt = str(data.get("prompt", ""))
    except Exception:
        return
    if TRIGGER.search(prompt):
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "UserPromptSubmit", "additionalContext": CONTEXT}}))

if __name__ == "__main__":
    try:
        main()
    except Exception:
        pass
    sys.exit(0)
