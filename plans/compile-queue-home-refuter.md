# Compile queue home: refuter verdict (02:42 CST Nov 29)

## Task brief (word for word)
Question: where does the compile queue (a cap on compiles and simulator runs at once on one machine) keep its slot records?
Options: (a) a Mac-local store: a file lock folder under ~/.claude/state, compile kind only; (b) the shared git lease family on the claude-settings remote (a public repo); (c) git on the machine, never pushed: a bare repo under ~/.claude/state using the existing lease code.
The session's lean: (a). Its stated reasons: a compile slot belongs to one machine so nothing off the machine reads it; cost per take-and-give counted by an earlier refuter as (b) about 21 git starts, 3 to 5 network trips, 2 public commits, (c) about 15 local git starts, (a) one file lock and one process read; (b) writes public activity records; compiles happen often (63 compile and simulator runs in 3.5 hours last night).
The owner's challenge, word for word (02:39 CST Nov 29): "ill allow this for now if this is faster/easier -- but i'd like for the git path to still be investigated (send a refuter to see if it would advocate that git is not as hard as u make it sound)". Earlier: "I don't see why this is any different from any other sort of resource aspect that needs a lease -- why would we address it differently?" and "mac, windows, cloud, will all need their own and some ways are just easier than others."
Your job: argue the git path as hard as the facts allow. Is (c), or a cheaper git form, really about 15 git starts per compile, or can the existing lease code do a take and give in far fewer (plumbing commands, one update-ref with a compare-and-swap, no working tree)? Does one lease system (rule building-one-home-per-capability; decision lease: "Every lease lives in git ... There is no local-file carve-out") buy dead-holder recovery, status reads and tests that (a) must rebuild? What does Windows need, where file locks differ? Measure where you can: time a take and give with the lease tool in a scratch bare repo under the scratchpad /private/tmp/claude-501/-Users-shivinate-Developer-claude-settings/832d4fa2-05ac-4d6f-94e9-28140861f7e3/scratchpad (read and run only; change nothing in the repo; create nothing outside that scratchpad).
Files, in /Users/shivinate/Developer/claude-settings on main: docs/decisions/lease.md, bin/lease, the lease module (find lease.py), bin/sim-lease, docs/decisions/sim-lease-tool.md, docs/decisions/machine-load-brake.md. Design under review: /Users/shivinate/Developer/claude-settings-group-plans/compile-queue-design.md.
Give one verdict: (a) stands, or git is the better home, with the measured cost per take and give for each form you timed, what each form must build new, and the one strongest point against your own verdict. 25 lines or fewer.

## Plan (word for word)
**Verdict: revise.** Keep (a), but the cost is not the reason, and it should not be a new store. Git is not as hard as the lean says, and it is not slow enough to matter.

**Extra parts in the brief:** the owner's challenge, and the "argue the git path" stance. I judged the pick as if both were absent.

**Measured on this Mac** (git 2.56.1, scratch bare repo in the scratchpad `leasebench` folder, three runs each):

| Form | Git starts per take and give | Time per take and give |
|---|---|---|
| Existing tool, `bin/lease`, against a local bare repo | 19 (take 10, give 9; a first take on an empty ref is 8) | about 0.8 s |
| Plumbing compare-and-swap (`hash-object` then `update-ref` with the old value; give is `update-ref -d` with its own sha) | 3 | 229 ms |
| File lock (`flock` + json + one `ps`) | none | 23 ms |

- Each held slot that a scan or re-check reads costs 3 more starts with the tool (`ls-remote`, `fetch`, `log`), and 1 start with plumbing (`for-each-ref` reads every slot, 69 ms).
- In the plumbing test, the second taker lost all 20 times, so the swap is correct.
- So the earlier count of about 15 starts was low for the existing code, not high. A cheaper git form does exist, but it is new code: `hooks/lease.py` has no `update-ref` swap path. It only pushes (`_push_record`, lines 159-180).
- At 63 runs in 3.5 hours, the tool costs about 50 s, against compiles that take minutes. Speed does not decide this pick.

**Premises:**
- "One lease system gives dead-holder recovery for free": **fails.** The git lease has no expiry. It ends only on give back or the owner's lift (`docs/decisions/lease.md:9`, `:11`). The holder is a session id, with no pid or start time (`hooks/lease.py:222-228`). The design has to build takeover itself (`compile-queue-design.md:17`). `bin/sim-lease` already has it: it reaps by dead pid and by changed start time (`docs/decisions/sim-lease-tool.md:11`), with tests in `lint/test_sim_lease.py`.
- "Nothing off the machine reads it": **holds** for this pick. A slot names its host, so no other host can hold it (design:17).
- "Git status reads and tests come built": **holds in part.** `lease show` reads one name only. Git reads also fail under concurrent readers: debt `lease-read-shared-ref` (concurrent lease reads in one clone share a ref) measured 18 of 160 reads failing with 8 readers. Under ruling Q12 (a compile take is granted when git cannot be read), each failed read grants a compile over the cap. Many agents compiling at once is exactly that load. A file lock has no such failure.
- Decision `lease` says "There is no local-file carve-out" (`lease.md:7`): **its argument does not reach this case.** The owner's reason was "you think a duo only exists on this mac", which is about devices that span machines. A CPU slot cannot span machines. Still, under rule `outcomes-stale-decision-protocol` the record needs his grant to change. "ill allow this for now" covers the pick, but the record must be rewritten in place.

**Simpler route:** add compile slots as a kind inside `bin/sim-lease`, not as a new lock folder. It already has flock state (`bin/sim-lease:181`), FIFO order, a wait limit, `status`, the `live_leases` reader, the off-Mac no-op and tests. A new folder would make a third lease home, against rule `building-one-home-per-capability`. This route gives up the shared git record and the owner's lift by deleting a GitHub branch. Option (c) gives those up too: its bare repo is never pushed, so it loses the one thing git adds over (a) and keeps the cost and the read failures.

**What each form must build new:**
- (c) with the existing tool: the bare repo, a scan over the slots, takeover with pid and start time, the read-ref fix, and the waits.
- Plumbing swap: all of that plus a new module.
- (a) inside `bin/sim-lease`: a slot count, a kind, and a Windows lock.

**Strongest point against my verdict:** Windows. Python's `fcntl` does not exist there, and `bin/sim-lease` does nothing off a Mac (`sim-lease-tool.md:13`). `git update-ref` takes the same lock file on Mac, Linux, Windows and cloud. So the plumbing swap is the one primitive that would serve every platform in one code path. That is what the owner's "why would we address it differently?" asks for, at 229 ms per take and give. I did not measure that git lock on Windows.

I changed nothing in the repo, and nothing is left running.
