# A skill can allow what the compliance probe refuses

**What.** No check compares what a skill tells a child repo to do with what the compliance probe grades. On 2026-12-24 one session merged a sentence in skill `ios-apps` that lets a repo use an `xcode-<N>` runner, and a probe change that calls the same label a gap. home, degen and mailaudit followed the skill and could not pass a strict run. A review the same day found four more rows of this kind.

**Where.** `lint/compliance_probes.py` (the probe groups), against `skills/ios-apps`, `skills/ci-hygiene/snippets.md` and `skills/compliance-check/probes.md`.

**Decision.** `strict-run` (what a strict run checks, and what it may excuse).

**Retire.** A test builds a repo from our own templates: the starter app of skill `ios-apps`, the child workflow form of skill `ci-hygiene`, and an `xcode-<N>` runner with its reason beside it. It runs each mechanical probe group on that repo and expects no gap. It goes red on the probe of commit eda00eb0646. No test file yet.
