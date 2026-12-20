# The picks commit, after the merge commit: run from the repo root.
import io
def edit(path, pairs):
    t = open(path, encoding="utf-8", newline="").read()
    for old, new in pairs:
        assert t.count(old) == 1, (path, old[:60], t.count(old))
        t = t.replace(old, new)
    open(path, "w", encoding="utf-8", newline="").write(t)
R = "docs/decisions/agent-model-cap.md"
def line(start, new):
    lines = open(R, encoding="utf-8", newline="").read().split("\n")
    hit = [i for i, l in enumerate(lines) if l.startswith(start)]
    assert len(hit) == 1, (start, len(hit))
    lines[hit[0]] = new(lines[hit[0]]) if callable(new) else new
    open(R, "w", encoding="utf-8", newline="").write("\n".join(lines))
line("| Explore, claude-code-guide |", "| Explore | haiku | xhigh |\n| claude-code-guide | sonnet | low |")
line("| Explore that audits or judges meaning", "| Explore that audits or judges meaning, not a plain search | sonnet, when its brief's first non-blank line carries the `Audit:` marker (owner, 2026-11-01 18:38 CST, item 137, pick a; Sonnet only, typed 22:29 CST Dec 13, 2026); filled per spawn by the hook, over the frontmatter `haiku` | high |")
line("| test-author |", "| test-author | sonnet | low |")
line("| reviewer, per round", "| reviewer, per round (the round rows below) | the round rows: sonnet at medium on rounds 1 and 2, at high on round 3, at xhigh on a fix verifier and a granted round 4; filled per spawn by the hook | the round rows |")
line("| record-writer (`agents/record-writer.md`)", "| record-writer (`agents/record-writer.md`) | haiku | high |")
line("| builder | sonnet |", "| builder | sonnet | medium |")
line("| Plan (`agents/plan.md`)", "| Plan (`agents/plan.md`) | opus | medium |")
edit(R, [
 ("| reviewer | haiku | xhigh |\n| reviewer, per round", "| reviewer | sonnet | medium |\n| reviewer, per round"),
 ("or none on a brief with no `Audit:` first-line marker, or a brief that names the page", "or none on a brief with no `Audit:` first-line marker, an `Audit:` Explore on Opus, or a brief that names the page"),
 ("except an Explore spawn whose model is neither sonnet nor opus, which no override lifts;", "except an Explore spawn whose model is neither sonnet nor opus, which no override lifts; its no on an `Audit:` Explore on Opus is liftable;"),
 ("so the role row (haiku) applies, and none for round 4", "so the role row (sonnet) applies, and none for round 4"),
 ("| reviewer | 1 | haiku | xhigh |\n| reviewer | 2 | sonnet | high |\n| reviewer | 3 | sonnet | xhigh |", "| reviewer | 1 | sonnet | medium |\n| reviewer | 2 | sonnet | medium |\n| reviewer | 3 | sonnet | high |"),
 ("Round 1 reviewers run Haiku at xhigh on every change (owner ruling, 2026-11-17 19:45 CST). The reviewer file pins Haiku, so the spawn hook fills Sonnet on a round 2 or round 3 spawn (The fill, below; owner, item 444 a, 2026-11-08 15:04 CST). A fix verifier", "Round 1 reviewers run Sonnet at medium on every change (owner, typed 22:18 CST Dec 13, 2026: \"reviewer sonnet medium 500k\"). The reviewer file pins Sonnet at medium. Round 2 is medium and round 3 is high (owner, typed 22:39 CST Dec 13, 2026: \"sonnet reviewer round 3 high / sonnet reviewer round 2 medium\"). The fix verifier stays on Sonnet at xhigh (owner, typed 22:42 CST the same day: \"then just keep it to sonnet, xhigh please / 500k\"). A fix verifier"),
 ("An audit Explore on Opus carries the same marker\n(owner, 2026-11-01 18:38 CST, item 137, pick a), or guard rule `agent-model-cap` refuses it, and an override lifts that; the judge passes it. A plain search passes on the Haiku default.", "An audit Explore is Sonnet only. Guard rule `agent-model-cap` refuses one on Opus, as it does any Explore on Opus, and so does the judge; his words or an override lift both. A plain search passes on the Haiku default."),
])
edit("agents/reviewer.md", [
 ("The spawn hook lifts the reviewer from its haiku row to Sonnet and refuses a haiku spawn on that brief.", "The spawn hook refuses a haiku spawn on that brief."),
 ("Round 2 runs at effort high.", "Round 2 runs at effort medium and round 3 at effort high."),
])
