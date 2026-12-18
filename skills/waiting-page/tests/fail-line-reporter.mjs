// A node test reporter for red runs (red-run reads a red as an assert only when a suite prints a FAIL line).
//   node --test --test-reporter=./skills/waiting-page/tests/fail-line-reporter.mjs skills/waiting-page/tests/page.test.mjs
// Prints one `FAIL <case name>` line per failing case and one `SKIP <case name>` line per skipped case, and nothing else. The exit code is node's own.
// The SKIP lines are the reason a run with no Playwright cannot read as a pass: verdict counts them, so an all-skip run reads SKIP, not PASS.
export default async function* failLines(source) {
  for await (const event of source) {
    if (event.type === "test:fail") yield `FAIL ${event.data.name}\n`;
    // A case that skips reports as a pass with its skip reason set.
    else if (event.type === "test:pass" && event.data.skip) yield `SKIP ${event.data.name}\n`;
  }
}
