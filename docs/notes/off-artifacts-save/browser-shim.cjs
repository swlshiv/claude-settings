// Loaded by NODE_OPTIONS: points the suite's Playwright at the browser this container has.
const { createRequire } = require("module");
const from = createRequire("/home/user/claude-settings/.claude/worktrees/off-artifacts/skills/waiting-page/tests/page.test.mjs");
const { chromium } = from("playwright");
const launch = chromium.launch.bind(chromium);
chromium.launch = (o = {}) => launch({ ...o, executablePath: "/opt/pw-browsers/chromium_headless_shell",
  args: [...(o.args || []), "--use-mock-keychain", "--password-store=basic"] });
