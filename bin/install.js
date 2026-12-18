#!/usr/bin/env node
// Installs the chalkboard skill into Claude Code's skills folder.
//   npx github:RandomKid24/claudeboard                  skill only
//   npx github:RandomKid24/claudeboard --auto           skill + hook: "remember this" also goes on the board
//   npx github:RandomKid24/claudeboard --no-auto        turn the hook off, keep the skill
//   npx github:RandomKid24/claudeboard --uninstall      remove the skill and the hook
//   add --project to work on ./.claude instead of ~/.claude
const fs = require("fs");
const os = require("os");
const path = require("path");

const args = process.argv.slice(2);
const has = f => args.includes(f);
if (has("-h") || has("--help")) {
  console.log("Usage: npx github:RandomKid24/claudeboard [--auto | --no-auto | --uninstall] [--project]");
  process.exit(0);
}

const configDir = has("--project")
  ? path.join(process.cwd(), ".claude")
  : (process.env.CLAUDE_CONFIG_DIR || path.join(os.homedir(), ".claude"));
const skillsDir = path.join(configDir, "skills");
const dest = path.join(skillsDir, "chalkboard");
const settingsPath = path.join(configDir, "settings.json");
const hookScript = path.join(dest, "scripts", "hook.py");
const py = process.platform === "win32" ? "python" : "python3";
const command = `${py} "${hookScript}"`;
const isOurs = h => h && typeof h.command === "string" && /chalkboard[\\/]+scripts[\\/]+hook\.py/.test(h.command);

function readSettings() {
  if (!fs.existsSync(settingsPath)) return {};
  try { return JSON.parse(fs.readFileSync(settingsPath, "utf8") || "{}"); }
  catch (e) { console.error(`Could not read ${settingsPath} (not valid JSON). Left it untouched.`); process.exit(1); }
}
function writeSettings(s) {
  fs.mkdirSync(path.dirname(settingsPath), { recursive: true });
  if (fs.existsSync(settingsPath) && !fs.existsSync(settingsPath + ".bak-chalkboard")) fs.copyFileSync(settingsPath, settingsPath + ".bak-chalkboard");
  fs.writeFileSync(settingsPath, JSON.stringify(s, null, 2) + "\n");
}
function removeHook(s) {
  const groups = (s.hooks && s.hooks.UserPromptSubmit) || [];
  const kept = groups.map(g => ({ ...g, hooks: (g.hooks || []).filter(h => !isOurs(h)) })).filter(g => g.hooks.length);
  if (s.hooks) { if (kept.length) s.hooks.UserPromptSubmit = kept; else delete s.hooks.UserPromptSubmit; if (!Object.keys(s.hooks).length) delete s.hooks; }
  return s;
}
function addHook(s) {
  s = removeHook(s);
  s.hooks = s.hooks || {};
  s.hooks.UserPromptSubmit = (s.hooks.UserPromptSubmit || []).concat([{ hooks: [{ type: "command", command }] }]);
  return s;
}

if (has("--uninstall")) {
  fs.rmSync(dest, { recursive: true, force: true });
  if (fs.existsSync(settingsPath)) writeSettings(removeHook(readSettings()));
  console.log("Removed the chalkboard skill and its hook from " + configDir);
  process.exit(0);
}
if (has("--no-auto")) {
  if (fs.existsSync(settingsPath)) writeSettings(removeHook(readSettings()));
  console.log("Automatic mode is off. The skill still works when you ask for the board.");
  process.exit(0);
}

const src = path.join(__dirname, "..", "chalkboard");
fs.mkdirSync(skillsDir, { recursive: true });
fs.rmSync(dest, { recursive: true, force: true });
fs.cpSync(src, dest, { recursive: true });
console.log("Chalkboard skill installed to " + dest);

if (has("--auto")) {
  writeSettings(addHook(readSettings()));
  console.log("Automatic mode is ON: when you tell Claude to remember or note something, it also goes on the board.");
  console.log("Hook added to " + settingsPath + " (turn off with --no-auto, or set CHALKBOARD_AUTO=0).");
} else {
  console.log("Tip: add --auto so \"remember this\" also goes on the board by itself.");
}
console.log('Start Claude Code and say: "put the login and password on the board"');
