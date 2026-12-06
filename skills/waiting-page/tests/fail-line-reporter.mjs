// A node test reporter for red runs (red-run reads a red as an assert only when a suite prints a FAIL line).
//   node --test --test-reporter=./skills/waiting-page/tests/fail-line-reporter.mjs skills/waiting-page/tests/page.test.mjs
// Prints one `FAIL <case name>` line per failing case and nothing else. The exit code is node's own.
export default async function* failLines(source) {
  for await (const event of source) {
    if (event.type === "test:fail") yield `FAIL ${event.data.name}\n`;
  }
}
