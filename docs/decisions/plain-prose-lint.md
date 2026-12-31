# The STE lint is a plain-prose lint

## The ruling

The STE lint is a plain-prose lint. The writer gets a rewrite only where the rewrite keeps the meaning.
Where the lint cannot judge meaning, it nudges and never refuses.

Owner, 2026-12-12 14:31 CST: STE is named again, as a nudge. His words: "i agree with with write plainly only, but i do think just leaving hte words ASD-STE100 at roughly 80% intensity also helps nudge in the right direction with write plainly ... may as well?" The home is rule `output-write-in-ste` (anchor `rule:output-write-in-ste`) in `CLAUDE.md`. The words are a nudge: no check refuses on them. This supersedes the owner's 2026-11-02 13:22 CST drop of STE as a named standard. For that rule, it also supersedes one part of restart plan R37 (no fixed word cap): the part that says no "STE" name. The rest of R37 stands. Owner, 2026-12-12 14:39 CST, answered "Yes, switch" to "Switch the rule's wording to 'in the spirit of ASD-STE100'?". The lint's refusals do not change: STE011 and STE013 stay the only errors. Owner, 2026-12-11 21:50 CST: approved dropping the one-to-three-sentence limit on a simple answer for a proportion wording (rule `style-simple-answer-short`, `output-styles/shiv-stylisms.md`; commit d35d5bc8ac, the decision commit on `build/page-strip-polish`). The lint keeps its current checks and names for now. Renaming the lint, its CI step and its shared action is a separate follow-up.

Owner: a lint rule either refuses or does not exist. A rule nobody can see is not a rule. The six advisory codes below are the one exception. `RULES` in `lint/ste_lint.py` is the home.

STE018 (a gendered pronoun) is deleted outright. STE006 (a semicolon) is prose-only and has no mechanism. Neither raises a finding (owner ruling 2026-09-23).

- A lookup rule (a fixed phrase, a fixed pronoun set, a missing conjunction, a word order) may refuse. A judgment rule (a style call that settles differently each time a reader looks) must not be an `error`.
- Errors stay for two codes: STE011 (bloat) and STE013 (double negative). CI's STE lint fails the
  CI step on these two codes on changed lines. The lint never refuses on
  word count: STE001 and the 30-word budget are dropped (owner, 2026-11-11 12:54 and 12:56 CST;
  restart plan R37). `count_words` stays: `--stats` measures and never caps. No hook runs the lint
  on a write (owner, 2026-10-22 10:10 CDT; `ste-guard-fixes-not-nags`).
- STE020 (label length) and STE021 (bad UI escape) are dropped (owner, 2026-10-22 10:10 CDT). The
  icon-and-label rule and design review carry label length. A UI escape is `ste-disable-line CODE: reason`
  or `ste-disable-next-line CODE: reason` in a comment. Any other escape suppresses nothing.
- **One checker for screen text.** One shared checker must read the text of every front end, web, Swift and others. Svelte has no reader yet (`lint/ui_suffixes.py`). The checker's rules are one trunk (`lint/ste_lint.py`). What one language needs to be read is a branch on it, such as `lint/swift_scan.py`, and never a second checker. Owner, on waiting-page item 1338, 2026-12-24 13:42 CST: "we realistically do need some osrt of shared front end screen checker conceptually". Typed again 16:49 CST: "there needs to be one overall shared checker for general front end text screens/web/otherwise" and "atop of that shared helper if there needs to be specific stuff built like branches on a trunk that may make sense like swift and such in certain instances".
- The lint reads Markdown, and screen text: `.tsx`, `.jsx`, `.html`, `.vue`, `.astro`, Swift string literals of two or more words, `.strings` values, `.xcstrings` values and keys with no English value, and the usage texts of an `Info.plist`. It does not read strings in `.tsx` or `.jsx` variables, Vue `<script>` strings, one-word Swift strings, storyboard or `.xib` text, text that `.js` or `.ts` code builds, text in braces, or the front matter of an `.astro` file. A Swift log call and a `systemImage`, `comment` or `tableName` argument are not screen text.
- CI's STE step (`actions/ste-lint`) reads the changed Markdown and app screen files (`lint/ui_suffixes.py` `screen_files`). Only an added or changed line fails it. A changed screen file with no reader prints one line and fails nothing. A caller that sets `changed_paths` picks the files itself. Scope `all` reads its `paths` input.
- Screen text skips STE008, STE009 and STE015, and the "not un…" pattern of STE013. Markdown keeps them.
- Six codes are advisory and never refuse: STE003 (nominalization), STE007 (Latin abbreviation), STE008
  (contraction), STE009 (phrasal verb), STE015 (condition order) and STE017 (omitted "that").
- Autofix covers STE011 only, and only a fixed bloat phrase. A borderline STE011 row has no fix and still
  errors, as does a bloat phrase in ALL CAPS.
- Config key `max_words` is a removed key. The lint ignores it and says so on stderr. Mode decides only whether STE015 runs.
- `actions/ste-lint` reports an advisory finding as a `::warning` and never fails the step.
- Rule `output-write-in-ste` has a `ci` row in `lint/rule_mechanisms.json`, at the `STE lint` CI step of `checks.yml`.
- No renames yet. Child repos pin `actions/ste-lint` at `@stable` (decision `action-pins-follow-sessions`), so a rename reaches them all at once.

Reason: safer outcome first, smaller diff second. A rewrite that changes meaning costs more than a nudge.
A guard that goes red on prose the project already lives with finds no defect and is spent (`verification-cry-wolf-guard-is-spent`).

Kind: process
Home: lint/ste_lint.py
