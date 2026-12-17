#!/usr/bin/env node
// Installs the chalkboard skill into Claude Code's skills folder.
//   npx github:RandomKid24/claudeboard            -> ~/.claude/skills/chalkboard
//   npx github:RandomKid24/claudeboard --project  -> ./.claude/skills/chalkboard
const fs = require("fs");
const os = require("os");
const path = require("path");

const args = process.argv.slice(2);
if (args.includes("-h") || args.includes("--help")) {
  console.log("Usage: npx github:RandomKid24/claudeboard [--project] [--uninstall]");
  process.exit(0);
}
const base = args.includes("--project")
  ? path.join(process.cwd(), ".claude", "skills")
  : path.join(process.env.CLAUDE_CONFIG_DIR || path.join(os.homedir(), ".claude"), "skills");
const dest = path.join(base, "chalkboard");

if (args.includes("--uninstall")) {
  fs.rmSync(dest, { recursive: true, force: true });
  console.log("Removed " + dest);
  process.exit(0);
}

const src = path.join(__dirname, "..", "chalkboard");
fs.mkdirSync(base, { recursive: true });
fs.rmSync(dest, { recursive: true, force: true });
fs.cpSync(src, dest, { recursive: true });
console.log("Chalkboard skill installed to " + dest);
console.log('Start Claude Code and say: "put the login and password on the board"');
