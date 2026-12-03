# section 43733
FAMILY = "browser-keychain"
# A script that spawns a Chrome or Chromium binary (spawn, execFile, Python's subprocess) with no --headless, or with
# no keychain switch. A copied launcher that dropped --headless=new and --use-mock-keychain opens a headed
# Chrome for Testing window and a "Chromium Safe Storage" keychain prompt (decision
# render-browser-no-keychain). A spawn passes only with all three: --headless and both keychain switches.
# BK_DIR, BK_REMEDY and BK_EMPTY are section 43728's constants (this file loads after it, in the same module).

SPAWN_HEAD = ("import { spawn, execFile } from 'node:child_process';\n"
              "function chromeBinary() { return '/Applications/Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing'; }\n")
SPAWN_BARE_LINE = "const p = spawn(chromeBinary(), ['--remote-debugging-port=9222', 'https://example.com']);"
SPAWN_FLAGGED_LINE = ("const p = spawn(chromeBinary(), ['--headless=new', '--use-mock-keychain', '--password-store=basic', "
                      "'--remote-debugging-port=9222', 'https://example.com']);")
PY_CHROME = "'/Applications/Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing'"

# The fixture files the Edit cases judge. The guard only reads them, so each case may share one.
SP_ADD = os.path.join(BK_DIR, "spawn-add.mjs")          # no spawn: an Edit adds one
SP_FIX = os.path.join(BK_DIR, "spawn-fix.mjs")          # one bare spawn and a note: an Edit adds the switches, or edits the note
SP_LARGE = os.path.join(BK_DIR, "spawn-large.mjs")      # full size, one bare spawn at the top: an Edit adds a second, or edits the tail
SP_LARGE_LINES = [SPAWN_BARE_LINE] + ["// filler line %d" % n for n in range(3000)] + ["// tail"]
for _path, _text in ((SP_ADD, "const n = 1;\n"), (SP_FIX, SPAWN_BARE_LINE + "\n// the note\n"),
                     (SP_LARGE, "\n".join(SP_LARGE_LINES) + "\n")):
    with open(_path, "w", encoding="utf-8") as _f:
        _f.write(_text)

# ---- Refusals: a spawn of a Chrome binary that lacks a switch, in a Write, an Edit or a Python script.
add("browser-keychain: a Write of a script that spawns a Chrome binary with no switches is refused", "deny",
    "browser-keychain", tool="Write", file_path=os.path.join(BK_DIR, "spawn-new.mjs"),
    content=SPAWN_HEAD + SPAWN_BARE_LINE + "\n", carries=BK_REMEDY)
add("browser-keychain: a Write of a script that execFiles a Chrome binary with no switches is refused", "deny",
    "browser-keychain", tool="Write", file_path=os.path.join(BK_DIR, "spawn-execfile.mjs"),
    content=SPAWN_HEAD + "execFile(chromeBinary(), ['--remote-debugging-port=9222', 'https://example.com'], () => {});\n",
    carries=BK_REMEDY)
add("browser-keychain: a Python script that Popens a Chrome binary with no switches is refused", "deny",
    "browser-keychain", tool="Write", file_path=os.path.join(BK_DIR, "spawn-popen.py"),
    content="import subprocess\np = subprocess.Popen([%s, '--remote-debugging-port=9222', 'https://example.com'])\n" % PY_CHROME,
    carries=BK_REMEDY)
add("browser-keychain: a Chrome binary held in a constant and spawned with no switches is refused", "deny",
    "browser-keychain", tool="Write", file_path=os.path.join(BK_DIR, "spawn-const.mjs"),
    content=SPAWN_HEAD + "const bin = chromeBinary();\nconst p = spawn(bin, ['--remote-debugging-port=9222']);\n",
    carries=BK_REMEDY)
add("browser-keychain: a spawn with --headless and no keychain switch is refused", "deny", "browser-keychain",
    tool="Write", file_path=os.path.join(BK_DIR, "spawn-headless.mjs"),
    content=SPAWN_HEAD + "const p = spawn(chromeBinary(), ['--headless=new', '--remote-debugging-port=9222']);\n",
    carries=BK_REMEDY)
add("browser-keychain: a spawn with both keychain switches and no --headless is refused", "deny", "browser-keychain",
    tool="Write", file_path=os.path.join(BK_DIR, "spawn-keychain.mjs"),
    content=SPAWN_HEAD + "const p = spawn(chromeBinary(), ['--use-mock-keychain', '--password-store=basic', "
            "'--remote-debugging-port=9222']);\n", carries=BK_REMEDY)
add("browser-keychain: an Edit that adds a bare Chrome spawn to a file with none is refused", "deny",
    "browser-keychain", tool="Edit", file_path=SP_ADD, old_string="const n = 1;",
    new_string="const n = 1;\n" + SPAWN_BARE_LINE, carries=BK_REMEDY)
add("browser-keychain: an Edit that adds a second bare spawn to a full-size file is refused", "deny",
    "browser-keychain", tool="Edit", file_path=SP_LARGE, old_string="// tail",
    new_string="// tail\n" + SPAWN_BARE_LINE, carries=BK_REMEDY)
add("browser-keychain: a Write over an empty file with a bare Chrome spawn is refused", "deny", "browser-keychain",
    tool="Write", file_path=BK_EMPTY, content=SPAWN_HEAD + SPAWN_BARE_LINE + "\n", carries=BK_REMEDY)
# Held names: the program is a name that the script sets on another line, or a list whose first element is one. The reader
# follows a value to the end of its statement and through a few names, so each form below holds the Chrome path where a
# shallower reader would miss it.
add("browser-keychain: a Python argv list that names Chrome on the line after its `[` is refused", "deny",
    "browser-keychain", tool="Write", file_path=os.path.join(BK_DIR, "spawn-argv-next-line.py"),
    content="import subprocess\nARGV = [\n  %s,\n  '--remote-debugging-port=9222', 'https://example.com']\nsubprocess.run(ARGV)\n"
            % PY_CHROME, carries=BK_REMEDY)
add("browser-keychain: a Python argv list whose first element is a name that holds Chrome on its own line is refused",
    "deny", "browser-keychain", tool="Write", file_path=os.path.join(BK_DIR, "spawn-argv-name.py"),
    content="import subprocess\nCHROME = %s\ncmd = [\n  CHROME,\n  '--remote-debugging-port=9222', 'https://example.com']\n"
            "subprocess.run(cmd)\n" % PY_CHROME, carries=BK_REMEDY)
add("browser-keychain: a JS binary chosen by a multi-line ternary that names Chrome on the next line is refused", "deny",
    "browser-keychain", tool="Write", file_path=os.path.join(BK_DIR, "spawn-ternary.mjs"),
    content=SPAWN_HEAD + "const bin = process.env.CI\n  ? '/Applications/Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing'\n"
            "  : '/usr/bin/true';\nconst p = spawn(bin, ['--remote-debugging-port=9222', 'https://example.com']);\n",
    carries=BK_REMEDY)
# A name that says Chrome is caught by its own text, so the last held form uses a name that does not: only one hop reaches
# the path.
add("browser-keychain: a Python argv list whose first element is a name without Chrome in it, held to Chrome, is refused",
    "deny", "browser-keychain", tool="Write", file_path=os.path.join(BK_DIR, "spawn-argv-hop.py"),
    content="import subprocess\nBROWSER = %s\ncmd = [\n  BROWSER,\n  '--remote-debugging-port=9222', 'https://example.com']\n"
            "subprocess.run(cmd)\n" % PY_CHROME, carries=BK_REMEDY)
add("browser-keychain: a Python name set to a call spread over lines, with a Chrome path on the next line, is refused", "deny",
    "browser-keychain", tool="Write", file_path=os.path.join(BK_DIR, "spawn-call-next-line.py"),
    content="import subprocess\nBROWSER = os.path.join(\n  '/Applications/Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing')\n"
            "subprocess.run([BROWSER, '--remote-debugging-port=9222', 'https://example.com'])\n", carries=BK_REMEDY)
CHAIN_SPAWN = ("import { spawn } from 'node:child_process';\n"
               "const launcher = bundleBinary;\nconst bundleBinary = relayBinary;\n"
               "const relayBinary = '/Applications/Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing';\n")
add("browser-keychain: a spawn of a name held three names deep to a Chrome path, with no switches, is refused", "deny",
    "browser-keychain", tool="Write", file_path=os.path.join(BK_DIR, "spawn-chain.mjs"),
    content=CHAIN_SPAWN + "spawn(launcher, ['--remote-debugging-port=9222', 'https://example.com']);\n", carries=BK_REMEDY)
# Scanner cases (building-scanner-respects-strings): a live bare spawn after each construct that could hide it.
add("browser-keychain: a comment opener inside a string does not hide a bare Chrome spawn after it", "deny",
    "browser-keychain", tool="Write", file_path=os.path.join(BK_DIR, "spawn-scanner.mjs"),
    content=SPAWN_HEAD + 'const url = "http://example.com/*";\n' + SPAWN_BARE_LINE + "\n", carries=BK_REMEDY)
add("browser-keychain: a bare Chrome spawn after a multi-line template literal that names one is refused", "deny",
    "browser-keychain", tool="Write", file_path=os.path.join(BK_DIR, "spawn-template.mjs"),
    content=SPAWN_HEAD + "const page = `\n  <p>spawn(chromeBinary(), ['--remote-debugging-port=9222'])</p>\n`;\n"
            + SPAWN_BARE_LINE + "\n", carries=BK_REMEDY)
add("browser-keychain: a lone apostrophe in JSX text does not hide a bare Chrome spawn on the next line", "deny",
    "browser-keychain", tool="Write", file_path=os.path.join(BK_DIR, "note-spawn.jsx"),
    content=SPAWN_HEAD + "export const Note = () => <p>Don't stop</p>;\n" + SPAWN_BARE_LINE + "\n", carries=BK_REMEDY)
add("browser-keychain: a # inside a Python string does not hide a bare Chrome Popen after it", "deny",
    "browser-keychain", tool="Write", file_path=os.path.join(BK_DIR, "spawn-hash.py"),
    content='url = "http://x/#a"\nimport subprocess\np = subprocess.Popen([%s, \'--remote-debugging-port=9222\'])\n' % PY_CHROME,
    carries=BK_REMEDY)

# ---- Passes: the same spawn with the three switches, a name the switches come through, the text that only names
# Chrome, --version, and the Edits that leave a bare spawn's text as it was or give it the switches.
add("browser-keychain: a Write of the same spawn with --headless and both keychain switches is allowed", "allow",
    tool="Write", file_path=os.path.join(BK_DIR, "spawn-flagged.mjs"), content=SPAWN_HEAD + SPAWN_FLAGGED_LINE + "\n")
add("browser-keychain: a spawn whose args name a constant with all three switches is allowed", "allow",
    tool="Write", file_path=os.path.join(BK_DIR, "spawn-named.mjs"),
    content=SPAWN_HEAD + "const FLAGS = ['--headless=new', '--use-mock-keychain', '--password-store=basic'];\n"
            "const p = spawn(chromeBinary(), FLAGS);\n")
add("browser-keychain: a Python Popen of a Chrome binary with all three switches is allowed", "allow",
    tool="Write", file_path=os.path.join(BK_DIR, "spawn-flagged.py"),
    content="import subprocess\np = subprocess.Popen([%s, '--headless=new', '--use-mock-keychain', "
            "'--password-store=basic'])\n" % PY_CHROME)
# The held-name forms above, each with --headless and both switches in the text: the same program, so each passes.
add("browser-keychain: a Python argv list that names Chrome on the next line, with --headless and both switches, is allowed",
    "allow", tool="Write", file_path=os.path.join(BK_DIR, "spawn-argv-next-line-flagged.py"),
    content="import subprocess\nARGV = [\n  %s,\n  '--headless=new', '--use-mock-keychain', '--password-store=basic',\n"
            "  '--remote-debugging-port=9222', 'https://example.com']\nsubprocess.run(ARGV)\n" % PY_CHROME)
add("browser-keychain: a Python argv list held to Chrome on its own line, with --headless and both switches, is allowed",
    "allow", tool="Write", file_path=os.path.join(BK_DIR, "spawn-argv-name-flagged.py"),
    content="import subprocess\nCHROME = %s\ncmd = [\n  CHROME,\n  '--headless=new', '--use-mock-keychain', '--password-store=basic',\n"
            "  '--remote-debugging-port=9222', 'https://example.com']\nsubprocess.run(cmd)\n" % PY_CHROME)
add("browser-keychain: a JS binary from a multi-line ternary, with --headless and both switches, is allowed", "allow",
    tool="Write", file_path=os.path.join(BK_DIR, "spawn-ternary-flagged.mjs"),
    content=SPAWN_HEAD + "const bin = process.env.CI\n  ? '/Applications/Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing'\n"
            "  : '/usr/bin/true';\nconst p = spawn(bin, ['--headless=new', '--use-mock-keychain', '--password-store=basic', "
            "'--remote-debugging-port=9222']);\n")
add("browser-keychain: a Python argv list held to a name without Chrome in it, with --headless and both switches, is allowed",
    "allow", tool="Write", file_path=os.path.join(BK_DIR, "spawn-argv-hop-flagged.py"),
    content="import subprocess\nBROWSER = %s\ncmd = [\n  BROWSER,\n  '--headless=new', '--use-mock-keychain', '--password-store=basic',\n"
            "  '--remote-debugging-port=9222', 'https://example.com']\nsubprocess.run(cmd)\n" % PY_CHROME)
add("browser-keychain: a spawn of a name held three names deep to a Chrome path, with --headless and both switches, is allowed",
    "allow", tool="Write", file_path=os.path.join(BK_DIR, "spawn-chain-flagged.mjs"),
    content=CHAIN_SPAWN + "spawn(launcher, ['--headless=new', '--use-mock-keychain', '--password-store=basic', "
            "'--remote-debugging-port=9222', 'https://example.com']);\n")
add("browser-keychain: a Python name set to a call spread over lines, with --headless and both switches, is allowed", "allow",
    tool="Write", file_path=os.path.join(BK_DIR, "spawn-call-next-line-flagged.py"),
    content="import subprocess\nBROWSER = os.path.join(\n  '/Applications/Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing')\n"
            "subprocess.run([BROWSER, '--headless=new', '--use-mock-keychain', '--password-store=basic', "
            "'--remote-debugging-port=9222', 'https://example.com'])\n")
add("browser-keychain: a Python argv list that holds Chrome only in a later element is allowed", "allow", tool="Write",
    file_path=os.path.join(BK_DIR, "spawn-argv-later-element.py"),
    content="import subprocess\ncmd = ['git',\n  %s]\nsubprocess.run(cmd)\n" % PY_CHROME)
# The Chrome name sits after the bin value's `;` on the same line: that value ends at the `;`, so the later name is no part of it.
add("browser-keychain: a later unrelated Chrome name after a spawn's own statement does not refuse the spawn", "allow",
    tool="Write", file_path=os.path.join(BK_DIR, "spawn-later-name.mjs"),
    content="import { spawn } from 'node:child_process';\nconst bin = '/usr/bin/true'; const later = "
            "'/Applications/Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing';\nspawn(bin, ['a']);\n")
add("browser-keychain: a spawn of a Chrome binary with --version is allowed", "allow", tool="Write",
    file_path=os.path.join(BK_DIR, "spawn-version.mjs"),
    content=SPAWN_HEAD + "const v = spawn(chromeBinary(), ['--version']);\n")
add("browser-keychain: a Chrome spawn named only in a comment is allowed", "allow", tool="Write",
    file_path=os.path.join(BK_DIR, "spawn-comment.mjs"), content="// " + SPAWN_BARE_LINE + "\nexport const x = 1;\n")
add("browser-keychain: a spawn of git with chrome named only in a string is allowed", "allow", tool="Write",
    file_path=os.path.join(BK_DIR, "spawn-string.mjs"),
    content="const label = \"open chrome://settings\";\nspawn('git', ['status']);\n")
add("browser-keychain: a multi-line template literal that names a Chrome spawn is allowed", "allow", tool="Write",
    file_path=os.path.join(BK_DIR, "spawn-doc.mjs"), content="const doc = `\n  " + SPAWN_BARE_LINE + "\n`;\nexport default doc;\n")
add("browser-keychain: an Edit elsewhere in a file that holds a bare Chrome spawn is allowed", "allow", tool="Edit",
    file_path=SP_FIX, old_string="// the note", new_string="// the note, edited")
add("browser-keychain: an Edit elsewhere in a full-size file that holds a bare Chrome spawn is allowed", "allow",
    tool="Edit", file_path=SP_LARGE, old_string="// tail", new_string="// tail, edited")
add("browser-keychain: an Edit that adds the three switches to a bare Chrome spawn is allowed", "allow", tool="Edit",
    file_path=SP_FIX, old_string="spawn(chromeBinary(), ['--remote-debugging-port=9222'",
    new_string="spawn(chromeBinary(), ['--headless=new', '--use-mock-keychain', '--password-store=basic', "
               "'--remote-debugging-port=9222'")
