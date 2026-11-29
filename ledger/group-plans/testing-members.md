# testing: members

Source: Sonnet audit, 09:03 CST Nov 29 2026, of origin/main 97240a5c5f and origin/roadmap 38366d1a5f.

Purpose: test practices, red runs, and mutants.

Test: a member belongs here when it governs one of these things about a test:
- how it is written
- how it is isolated
- how it is proven red
- how mutants score it
- how it is timed
- how its cases are kept from being lost in a merge

Three things belong on other pages: where suites run, how browsers install, and how CI steps stop.

## Members

- record: test-practices
- record: test-strategy-reset
- record: builders-cannot-edit-tests
- record: red-run-trailer-on-test-commits
- record: red-run-copies-in-temp
- record: mutation-report-scores-suites
- record: mutation-ci-report-and-replay
- record: mutant-anchor-census
- record: mutants-one-file-per-rule
- record: zero-cases-fail
- record: standins-accept-callers-keywords
- record: tests-set-config
- record: test-temp-standard
- record: per-case-times
- record: reuse-needs-checkout-proof
- record: merge-union-reads-lost
- record: list-form-subprocess-ignores-a-path-shim-on-windows
- ruling: timed-tests-hang-guard-ok
- ruling: time-limit-is-a-hang-guard
- ruling: own-red-run-keep-refuse-a
- ruling: builder-test-comments
- ruling: r31
- ruling: mutation-harness-lane-run
