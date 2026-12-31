# A test browser never asks for the owner's keychain

## The question

How does a lane agent render a mockup or a page without a macOS dialog that asks for the owner's keychain password?

## The ruling

Two parts. Part 1 is not an owner ruling yet: it came from the incident below, and the owner may change it. Part 2 holds the owner-approved spawn rule (62a item 3, 22:49 CST, 2026-12-02); its other lines came from the incident below.

1. The shared tool is `bin/shoot` (decision `shoot-is-one-shared-command`). Its single-target mode, `shoot --file HTML` or `shoot --url URL`, takes one PNG of one page with no config. `shoot` launches Chromium with `--use-mock-keychain` and `--password-store=basic`, and so does `skills/waiting-page/check_designs.mjs`. A mockup is looked at in the built-in browser pane or with `shoot`, never with a bare browser launch (`agents/designer.md`, skill `design-explore`).
2. Guard rule `browser-keychain` in `hooks/guard_browser.py` refuses a launch that lacks either switch:
   - A Bash or PowerShell command that holds a script which calls `chromium.launch(`, `chromium.launchPersistentContext(`, `launch_persistent_context(` or `puppeteer.launch(`. The script is an interpreter's inline text (`node -e`, `python3 -c`, `bash -c`), a heredoc fed to an interpreter, or a script file the command writes (`cat > a.mjs <<EOF`, `echo ... > a.py`).
   - A Bash command that runs the Playwright CLI for Chromium (`playwright screenshot`, `pdf`, `open`, `codegen`, `cr`; `-b firefox` or `-b webkit` passes) or `@puppeteer/browsers launch`. The CLI takes no Chromium switch, so it is always refused.
   - A Bash command that runs a Chromium or Chrome binary (Chrome for Testing, Playwright's cached build, a system Chromium) that does not pass both switches. `--version` and `--help` pass.
   - A Write, Edit or MultiEdit of a script file (`.js .mjs .cjs .jsx .ts .mts .cts .tsx .py .sh`, or a file with no extension that starts with a shebang). The rule judges the launches the write adds: text the file held before, spelled the same, is no addition, so an edit elsewhere in a file passes, and so does an edit that adds the switches.
   - A Write, Edit or MultiEdit of a script file that spawns a Chrome or Chromium binary itself: JS `spawn`, `spawnSync`, `execFile`, `execFileSync`; Python `subprocess.Popen`, `run`, `call`, `check_call`, `check_output`, `Popen`, `create_subprocess_exec`. A spawn counts when its program argument names Chrome or Chromium (`chromeBinary()`, a path with "Chrome"), or is a name the script sets to such text (`const bin = chromeBinary()`). A name's value runs to the end of its statement, so a list, a call or a ternary set over several lines is read whole; a list is read at its first element, and a name that holds a name is followed up to four hops. The wrapped forms are refused: a list that names Chrome on the line after its `[`, a list whose first element is a name that holds the path, a multi-line ternary, and a name with no "chrom" text that holds the path. It passes only with `--headless` and both keychain switches. `--version` and `--help` pass. The same reader runs on the inline script text of `node -e` and `python3 -c` and on a heredoc fed to an interpreter. A spawn that passes a name or a spread instead of a literal list passes when all three appear elsewhere in the same text.
   - A launch whose `args` is a name or a spread passes when both switches appear anywhere else in the same text.
   - The scan blanks comments and string contents before it looks for a call, so `grep 'chromium.launch('`, an `echo`, a commit message and a commented-out call pass. The switches are read in the strings.
   - The rule runs on every host. The switches do nothing harmful off macOS.

The remedy names both switches, `--headless=new` for a spawn, and `shoot`. It does not name any other launch route.

Outcome protected: the owner's stored secrets. Choosing Allow in the dialog gives a test browser the keychain's "Chromium Safe Storage" key.

## The incident

Owner gripe "Test browser asked for the owner's keychain password" (2026-11-21, session degen). A lane agent launched a Playwright or Puppeteer Chromium ("Google Chrome for Testing") to render mockups on macOS, and a dialog asked for the owner's keychain password for "Chromium Safe Storage".

Unmeasured: that a bare launch always raises the dialog (a headless build may not), and that the two switches stop it on every Chromium build. The switches are Chromium's own documented ones.

Owner gripe 62a item 3, "a script that spawns a Chrome binary with no switches": the owner approved the fix at 22:49 CST on 2026-12-02. The first rule read only Playwright and Puppeteer launch calls, so a script that spawns the Chrome for Testing binary itself (`spawn(chromeBinary(), [...])`) passed. A copied launcher that drops `--headless=new` and the keychain switches opens a headed Chrome window and raises the "Chromium Safe Storage" prompt (the case file `tests/guard/s43733-browser-keychain-spawn.py` states this risk; it is not measured here). The mistake is a spawn that skips the shared switches. The harm is the owner's keychain secrets, and a window on the owner's screen.

## Named limits

- A script file that the command only runs (`node look.mjs`) is not read. The Write or Edit that made it was judged. A script written by a tool the guard does not judge is not.
- A launch through a binding the scan cannot name (`const b = pw.chromium; b.launch()`, `pw['chromium'].launch()`), Selenium, and a launch in an `-e` script of a form it does not tokenize (`(await import('puppeteer')).launch()`) are not seen.
- A regex literal that holds a quote can hide a launch on the same line from the scan. A lone apostrophe in JSX text spoils that line only.
- A launch whose `args` is a name passes when both switches appear anywhere in the text, even if the named list is another one.
- A spawn through a shell string (`exec('chrome ...')`, `execa`, `open -a "Google Chrome"`), through a name set from an expression that does not say Chrome (`process.env.BROWSER`), or through a binding the scan cannot follow (a destructured name, a function argument) is not seen. A program argument that names Chrome for a non-browser reason (`spawn(chromeVersionTool, ...)`) is refused, and `--version` is its remedy.
- A spawn through an import alias or a rename (`import { spawn as run } from 'node:child_process'`, `const sp = subprocess.run`), through chromedriver, or of Microsoft Edge (`msedge`, `Microsoft Edge`) is not seen. Edge and chromedriver carry no "chrom" text the reader looks for, and the reader names the spawn calls above by their own names only.
- A name's value is read to the end of its statement and followed up to four hops, 24 names in all. A chain longer than that and a name set in another file are not seen.
- The rule does not refuse a write that leaves an old launch with no switches as it is. The strict row `scripts` (`lint/compliance_probes.py`) names each such launch in a tracked JavaScript or Python script of a child repo and of this one; here none is left. It reads no launch in a shell script, a recipe, a `package.json` script or a `run:` block.

Kind: process
Home: hooks/guard_browser.py
