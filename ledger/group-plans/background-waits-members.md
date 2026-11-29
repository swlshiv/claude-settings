# background-waits: members

Source: Sonnet audit, 09:03 CST Nov 29 2026, of origin/main 97240a5c5f and origin/roadmap 38366d1a5f.

Purpose: background commands, Monitor, stalls, and CI waits and check-ins.

Test: a ruling belongs here when its subject is how a session starts, watches, waits on or stops a background command, an agent or a CI run. That covers:
- background-end notes, and the foreground ban
- Monitor and the waiter
- stall and hang rules
- the CI wake and the check-in caps
- wait timers

## Members

- record: stall-watch
- record: background-needs-end-note
- record: fg-bash-while-bg
- record: agents-wait-with-monitor
- record: ci-wait-reads-run-status
- record: ci-wait-cap-guard
- record: background-check-through-verdict
- record: hang-stop
- record: detached-launch-refused
- record: agent-end-reap-stops-what-a-finished-agent-left
- record: session-messages
- ruling: stall-log-kept-405a
- ruling: own-stall-beat-and-cpu-b
- ruling: stall-watch-exceptions-180a
- ruling: hung-job-twice
- ruling: r3
- ruling: timer-allowed-when-cheaper
- ruling: own-ci-wait-subscribe-guard
- ruling: own-cry-wolf-gate-waived
- ruling: coord-836-b-one-wait-per-ready-pr
- ruling: own-853-a-keep-836-b-one-wait
- ruling: coord-837-d-send-later-session-waits
- ruling: own-854-consultant-pick-keep
- ruling: own-584-b-second-300s-cap
- ruling: r57
- ruling: ow-30-q-max-past-rates-a
- ruling: own-agent-owned-processes
- ruling: r32
