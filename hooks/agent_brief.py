#!/usr/bin/env python3
"""At SubagentStart, gives each spawned agent the standing rules, so a brief need not retype them. The scope line depends on the agent type.

Decision agents-get-standing-rules. Prints `hookSpecificOutput` with `hookEventName` "SubagentStart" and
`additionalContext` (Claude Code hooks reference). The scope line varies by `agent_type` from
the hook input; an unknown or missing type gets the general scope text.
The brief ends with the time line `local_time.agent_context` gives, so SubagentStart starts this one hook. A failure
here still prints that line alone, as the separate hook did; a local_time that fails drops only that line.
Every type's brief also holds one principle line, read at each start from the CLAUDE.md that holds its anchor (principle_line).
An agent type the brief printer serves, in a repo with a record branch, gets one line that tells it to print its step's
brief, since this hook does not see the prompt (step_brief_line).
Advisory, fail-open by design: on any error it prints one stderr line and exits 0, so a defect here never
stops an agent from starting.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))  # a runner other than `python agent_brief.py` still finds guard_core
try:
    from local_time import agent_context  # noqa: E402  the one home of the time line
except Exception as e:  # the brief goes out without the time line
    print(f"agent_brief: time line not loaded: {e}", file=sys.stderr)
    agent_context = None


def time_line():
    """The time line for the brief, or None when local_time did not load or its clock fails."""
    if agent_context is None:
        return None
    try:
        return agent_context()
    except Exception as e:
        print(f"agent_brief: time line not built: {e}", file=sys.stderr)
        return None


def time_only():
    """The failure path: prints the time line alone, as the separate local_time hook did when this one failed.
    Silent when that fails too: the caller's stderr line already named the failure."""
    try:
        text = agent_context()
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "SubagentStart", "additionalContext": text}}))
    except Exception:
        pass


try:
    from guard_core import AUTHOR_ROLE, MARK_START, REFUTER_ROLE, mark_role  # noqa: E402  the one home of the role names and the role mark
except Exception as e:  # fail open, as the docstring says: READ_ONLY and SCOPE need the name, so stop here with exit 0
    print(f"agent_brief: {e}", file=sys.stderr)
    time_only()
    sys.exit(0)

# The reset ban names the flags the guard refuses, read from its constant at load, so the brief and the guard agree.
# Its own try block: when guard_shared_tree fails to load, the brief drops only this line (RESET_BAN is None).
try:
    from guard_shared_tree import RESET_DISCARD_FLAGS  # noqa: E402  the one home of the reset flags that discard work
    RESET_BAN = ("- Outside your own agent worktree (a folder under .claude/worktrees), never run git reset with one of the flags %s, "
                 "git checkout of a path, or git restore." % "/".join(RESET_DISCARD_FLAGS))
except Exception as e:
    print(f"agent_brief: reset line not built: {e}", file=sys.stderr)
    RESET_BAN = None

# One line for every agent type: the shapes the harness's worktree check has refused as too complex to verify. It holds
# no braces, since the head of the brief goes through format().
SPLIT_RULE = ("- When worktree isolation refuses a shell call as too complex, split it. In a shell call whose text holds git, avoid a loop, "
              "heredoc, $(...), backticks, a subshell or $VAR in git arguments. Prefer one plain command per call "
              "with literal absolute paths, and put each git command in its own shell call. "
              "Never hide git in a string. A step that none of these can do is a need to report.")

# Every agent of a session shares one scratchpad, so each is told to keep its files in a folder named by its agent id
# (decision scratchpad-owner). Its own try block: when guard_checkout fails to load, the brief drops only this line.
try:
    from guard_checkout import AGENT_ID  # noqa: E402  the one home of the shape of an agent id
except Exception as e:
    print(f"agent_brief: scratchpad folder line not built: {e}", file=sys.stderr)
    AGENT_ID = None

FOLDER_LINE = ("- Every agent of this session shares the scratchpad. Keep your own files in a folder of your own there, "
               "named %s; make it with mkdir -p.")

# Each line carries a flag: True = every type, False = only writing types (every type not in READ_ONLY).
COMMON = [
    (True, "Standing rules for this agent:"),
    (True, "- Never run git stash."),
    (True, RESET_BAN),
    (True, SPLIT_RULE),
    (True, "- Never pipe a git write: run it alone, then the next command (guard rule pipe-hides-git-failure)."),
    (False, "- Start from the brief's branch head with git checkout --detach origin/<branch>, never git checkout -B <lane branch>: two worktrees never hold one branch (guard rule two-worktrees-one-branch)."),
    (False, "- Push only with: git push origin HEAD:<branch>."),
    (True, "- Make no gh call unless your brief names it."),
    (True, "- {scope}"),
    (True, "- Keep the report succinct and to the big rocks; the brief may name a size for it. Order: Done, Deviations, Input Needed, Next."),
    (False, "- End each commit message with: Co-Authored-By: <model> <noreply@anthropic.com>"),
    (False, "- Name no record path in a commit message. The only exception is the Drops-lines: trailer."),
    (False, "- Before each commit, run `git diff --cached --stat`; if it names a file you did not change this round, commit nothing and report it (decision `lanes-start-in-tool-worktrees`: lanes start only in the tool's own worktrees)."),
    (False, "- Commit the test evidence your work made this round (a test-result bundle) in your worktree. Never leave it untracked there. If your scope does not cover the file, report its path instead."),
    (False, "- Before you end, stop each server you started, by the $! from the same call or through the harness."),
]
READ_ONLY = {"reviewer", "Explore", "Plan", "claude-code-guide", "design-reviewer", REFUTER_ROLE}

SCOPE = {
    "builder": "Scope: builder. Never edit tests or test config. A mutant goes to a test-author. Report a test change you need.",
    "test-author": "Scope: test-author. Edit tests and test config only. Never edit product code.",
    "reviewer": "Scope: reviewer. Never edit, write, stage, commit, or push. Read and run checks only.",
    "Explore": "Scope: Explore. Never edit. Read and search only.",
    "record-writer": "Scope: record-writer. Edit Markdown (*.md) files only. Report any other change needed.",
    "designer": ("Scope: designer. Edit files in the repo's design folder only. Report any other change needed. "
                 "Your brief names your designer kind: blind, informed or directed. In a blind designer, never read "
                 "the current screen, its code, its screenshots, its mockups, or the repo's design spec and tokens."),
    "design-reviewer": "Scope: design-reviewer. Never edit, write, stage, commit, or push. Read and render only.",
    REFUTER_ROLE: "Scope: refuter. Never edit, write, stage, commit, or push. Read only.",
}
# The one line for the read-only roles that read code to decide. The reviewer and design-reviewer already read a named ref
# (agents/reviewer.md), and claude-code-guide reads docs, so none of them gets it. The hook starts no git to print it.
CODE_READ_ROLES = {"Explore", "Plan", REFUTER_ROLE}
CODE_READ_LINE = (
    "- Read code from a ref, not from your cwd, which may be behind: for how code works now, run git fetch origin once, then read "
    "origin's default branch (origin/main) with git show <ref>:<path> and git grep <pattern> <ref>; for what a session runs, read "
    "origin/stable; for a change under review, read its head and git diff origin/main...<head>. Name the SHA you read.")
# The one line for every read-only role: the guard's refusal, named by its rule id (guard_readonly.READONLY_SHELL_WRITE_REASON).
READONLY_WRITE_LINE = ("- Your shell writes no file outside your session's scratchpad folder: the guard refuses it "
                       "(guard rule readonly-shell-write). Put any other finding in your report.")
# The one line for every read-only role: a shared checkout's branch stays where its owner left it.
READONLY_SWITCH_LINE = ("- Never run git switch, git checkout of a branch or gh pr checkout in a shared checkout; read another "
                        "branch with git show or git diff by its ref (decision readonly-agent-moves-no-checkout).")
GENERAL = ("Scope: do only what your brief names. A builder never edits tests; "
           "a test-author never edits product code; a reviewer and Explore never edit; "
           "a record-writer edits Markdown only.")


def cite_form(cwd):
    """The repo's cite form from <cwd>/.github/stamp.json: cite.form, filled per kind ({prefix} is the
    kind's prefix, {slug} reads as "slug"), joined in kind order with repeats dropped. None when the
    file or the field is missing or unreadable."""
    try:
        with open(os.path.join(cwd, ".github", "stamp.json"), encoding="utf-8") as fh:
            cfg = json.load(fh)
        form = cfg["cite"]["form"]
        if not isinstance(form, str) or not form:
            return None
        prefixes = [k.get("prefix") for k in cfg.get("kinds", []) if isinstance(k, dict)]
        forms = [form.replace("{prefix}", p).replace("{slug}", "slug") for p in prefixes if isinstance(p, str)]
        return ", ".join(dict.fromkeys(forms or [form.replace("{prefix}", "").replace("{slug}", "slug")]))
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return None


def note_rules(cwd):
    """The note rules for the brief, each filled from the layout of the session's repo at `cwd`. They come from
    check_record_slugs.AGENT_FORM_RULES, the list that check prints on a refusal: the brief holds no copy of the text.
    Empty when that repo's layout cannot be read. Raises when the list cannot be read."""
    from guard_core import lint_dir  # noqa: E402  the one home of where lint/ is
    sys.path.append(lint_dir())  # appended: a module already in sys.modules wins
    import check_record_slugs  # noqa: E402
    import layout  # noqa: E402  the one home of where records live
    try:
        return [layout.fill_note_paths(cwd, rule) for rule in check_record_slugs.AGENT_FORM_RULES]
    except layout.LayoutError:  # a repo whose layout does not read gets no note line, never the hook's own paths
        return []


NOTES_POINTER = "AGENT_FORM_RULES in lint/check_record_slugs.py"  # where the note rules live in full


PRINCIPLE_ID = "outcomes-decision-is-argument"  # the anchor every brief reiterates
PRINCIPLE_GLOSS = "a decision is an argument, not law"  # printed when the anchor's home cannot be read


def principle_line():
    """The principle line, its sentences read from the CLAUDE.md beside the hook's own lint/ folder or, when that one
    lacks the anchor (an `@` pointer in a copy install, no file in a cloud generation), from the repo CLAUDE.md that the
    config dir's pointer names. The gloss when neither has it. Never raises."""
    prose, failed = "", []
    try:
        from guard_core import lint_dir  # noqa: E402  the one home of where lint/ is
        sys.path.append(lint_dir())
        import rule_audit  # noqa: E402  the one reader of anchored sentences
        from guard_pointer import pointer_checkout  # noqa: E402  the one reader of the pointer line

        for home in (lambda: rule_audit.ROOT, pointer_checkout):  # the pointer is read only on a miss
            try:
                root = home()
                if not root:  # no readable pointer; "" would read the cwd's CLAUDE.md
                    continue
                text = rule_audit.read(os.path.join(root, "CLAUDE.md"))
                prose = rule_audit.anchor_sentences(text, None).get(PRINCIPLE_ID, "").removeprefix("- ")
            except Exception as e:  # the next home may still hold it
                failed.append(str(e))
            if prose:
                break
    except Exception as e:  # the rest of the brief still goes out
        failed.append(str(e))
    if not prose:
        print("agent_brief: principle not read: %s" % ("; ".join(failed) or "no home holds the anchor"), file=sys.stderr)
        prose = PRINCIPLE_GLOSS
    return "- Principle (rule:%s): %s" % (PRINCIPLE_ID, prose)


STEP_BRIEF_LINE = ("- If your task has a `Step: <slug>` line and holds no `## Rulings` part, first run "
                   "`~/.claude/bin/brief <slug> --role %s` and follow the rulings it prints. If the command fails, "
                   "say so in your report.")
BLIND_ROLES = ("designer", "reviewer", "design-reviewer")  # the roles a brief may spawn blind
BLIND_SKIP = " A blind %s does not run it."  # a blind brief holds nothing extra (decision blind-briefs-use-a-template)


def step_brief_line(agent_type, cwd):
    """The line that tells an agent to print its step's brief, or None: a type the printer serves no role for, or a
    repo whose record branch has no ref. The roles and the ref come from the printer itself. Reads files, starts no git.
    Never raises."""
    try:
        key = agent_type.strip().lower()
        sys.path.append(os.path.join(os.path.dirname(os.path.realpath(__file__)), "..", "skills", "project-ops", "scripts"))
        import brief_from_step  # noqa: E402  the one home of the printed roles; the refuter has no row in ROLE_AGENT
        role = next((r for r, agent in brief_from_step.ROLE_AGENT.items() if agent.lower() == key), None)
        if role is None:
            return None
        from git_reads import ref_from_files  # noqa: E402  the one reader of a ref from files
        if ref_from_files(cwd, "refs/remotes/" + brief_from_step.default_ref(cwd)) is None:
            return None
        return STEP_BRIEF_LINE % role + (BLIND_SKIP % role if role in BLIND_ROLES else "")
    except Exception as e:  # the rest of the brief still goes out
        print(f"agent_brief: step brief line not built: {e}", file=sys.stderr)
        return None


def fit_brief(head, items, tail):
    """The brief: the standing rules (head), the note rules (items), the cite line (tail). hook_text cuts the
    notes when the text passes the enforced additionalContext cap. A helper that will not load must not silence the
    brief, so it falls back to the plain join."""
    try:
        import hook_text  # noqa: E402  the one home of the cut
        return hook_text.fit(head, items, tail, NOTES_POINTER, "additionalContext")
    except Exception as e:
        print(f"agent_brief: hook_text not used: {e}", file=sys.stderr)
        return "\n".join([head] + list(items) + ([tail] if tail else []))


def folder_line(agent_id):
    """The scratchpad folder line for this agent, or None with no valid id."""
    if AGENT_ID is None or not isinstance(agent_id, str) or not AGENT_ID.fullmatch(agent_id):
        return None
    return FOLDER_LINE % agent_id


def build(agent_type, form=None, notes=(), when=None, folder=None, step_line=None):
    key = agent_type.lower() if isinstance(agent_type, str) else agent_type  # the match ignores case
    writes = key not in {t.lower() for t in READ_ONLY}
    lines = [t for always, t in COMMON if (always or writes) and t is not None]  # a reset line that did not load is None
    if key in {r.lower() for r in CODE_READ_ROLES}:
        lines.append(CODE_READ_LINE)
    if not writes:
        lines.append(READONLY_WRITE_LINE)
        lines.append(READONLY_SWITCH_LINE)
    head = "\n".join(lines).format(scope=next((v for k, v in SCOPE.items() if k.lower() == key), GENERAL))
    if folder:
        head += "\n" + folder
    if step_line:  # in the head, so a cut takes notes and never this line
        head += "\n" + step_line
    head += "\n" + principle_line()  # after format(): the home text may hold braces
    items = ["- " + rule for rule in notes]  # a rule may hold braces: none of it goes through format()
    # a form may hold braces, so it stays out of format()
    cite = ("- Cite a record in this repo's form: %s. Any other wrapper around a slug stays dead text." % form) if form else ""
    tail = "\n".join(part for part in (cite, when) if part)  # the time line sits in the tail, so a cut keeps it whole
    return fit_brief(head, items, tail)


def main():
    try:
        data = json.loads(sys.stdin.read())
        agent_type = data.get("agent_type") if isinstance(data, dict) else None
        if not isinstance(agent_type, str):
            agent_type = None
        else:
            agent_type = agent_type.rsplit(":", 1)[-1]  # plugin prefix: my-plugin:builder
        cwd = data.get("cwd") if isinstance(data, dict) else None
        if isinstance(cwd, str) and agent_type and agent_type.strip().lower() == AUTHOR_ROLE:
            try:  # once per test-author spawn: the guard skips its commits for a later builder; the brief still goes out when this fails
                mark_role(cwd, MARK_START, data.get("agent_id"))
            except Exception as e:
                print(f"agent_brief: role mark not written: {e}", file=sys.stderr)
        form = cite_form(cwd) if isinstance(cwd, str) and cwd else None
        try:
            notes = note_rules(cwd) if isinstance(cwd, str) and cwd else ()
        except Exception as e:  # the rest of the brief still goes out; one stderr line says the note rules did not
            notes = ()
            print(f"agent_brief: note rules not read: {e}", file=sys.stderr)
        folder = folder_line(data.get("agent_id") if isinstance(data, dict) else None)
        step_line = step_brief_line(agent_type, cwd) if agent_type and isinstance(cwd, str) and cwd else None
        out = {"hookSpecificOutput": {"hookEventName": "SubagentStart",
                                      "additionalContext": build(agent_type, form, notes, time_line(), folder, step_line)}}
        print(json.dumps(out))
    except Exception as e:  # advisory hook: fail open; one stderr line shows in --debug
        print(f"agent_brief: {e}", file=sys.stderr)
        time_only()
    return 0


if __name__ == "__main__":
    import utf8_streams  # noqa: E402  the one home of the UTF-8 stream switch (hooks/utf8_streams.py)
    utf8_streams.force_utf8_streams()
    sys.exit(main())
