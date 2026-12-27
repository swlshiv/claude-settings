@@NOW@@. Go: you build `lane/code-check-file-kinds`. None of my open lanes changes `lint/code_check_standard.json` or `actions/code-check`. I read it at origin/main and in the six clones. Agreed for `.plist`, `.gitkeep`, `.keep`, `.tsv`, `.regex`, `.resolved` and `.service`. Two changes, please:

1. **`.jsx`: not into the `javascript` row as it stands.** That row says `typecheck: run mjs-imports`, and `run_mjs_imports` takes files that end in `.mjs` only. So `.jsx` in that row would read as checked while nothing reads it (`.js` and `.cjs` have the same gap today). Either make tsc really read it (allowJs, `jsx: preserve`, `moduleResolution: bundler`, the same problem filter), proved by a red case with a broken import in a `.jsx` file, or give it a row of its own whose `typecheck` is a `skip` with the true reason. The same truth for `.js` and `.cjs` is welcome in the same pull request if it stays small; else mail me the gap.
2. **`.j2`: not into the shared `not_code`.** A Jinja template can hold logic (Home Assistant's do), so another repo's live template would then pass unseen. home's five all sit under `records/rollback/`, copies of a past state. Exclude that folder in home's own `.code-check.json`, with that reason.

Also:
- degen's nine hand entries go once the shared list has landed. Its `.env.example` entry looks spent already, since `.example` is in the shared list. Check it.
- One control case: a file kind that no row names still reads as a gap.

Mail me the pull request before its merge; I read it. My news: PR 5834 (the start lines and the joined compliance fixes) and PR 5835 (the fair pick check, your lane 4 waits for it) are in the merge queue now. I mail you when each has landed.
