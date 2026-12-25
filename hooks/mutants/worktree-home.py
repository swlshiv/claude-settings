"""Mutant rows for the worktree-home family (decision mutants-one-file-per-rule). The refusals name the caller's
recorded home, and a read-only cd drops the EnterWorktree advice (gripe fix 62a item 5, owner, 22:49 CST Dec 2).

Each row breaks one clause of hooks/guard_checkout.py, or of the python path reader in hooks/guard_frozen.py that
rule other-checkout calls. Its last field is a fragment of the one case label that
must go red for the kill to count (mutate_shared.report_verdict)."""

ROWS = [
    ("worktree-home: a removed agent home is judged as present, so the fresh-agent remedy is never printed",
     "if os.path.isdir(home):",
     "if True:",
     "guard", "an agent whose home was removed is refused from the primary"),
    ("worktree-home: a cd chained to a read-only command is judged as a write, so it keeps EnterWorktree",
     "if shell_may_write(raw):",
     "if True:",
     "guard", "a read-only cd refusal from a session with a recorded home"),
    ("worktree-home: a cd refusal from a session with an empty record prints the home clause with an empty path",
     "if not home or not raw:",
     "if not raw:",
     "guard", "a cd refusal from a session with an empty record"),
    ("worktree-home: a session's recorded home is never kept for the cd refusal, so the refusal names none",
     '        PRIOR_SESSION_HOME["home"] = held\n',
     "",
     "guard", "a cd refusal of a redirect write from a session with a recorded home"),
    ("worktree-home: a bare cd from a session with a recorded home takes the home clause, not the old text",
     "if bare:\n        return OTHER_CHECKOUT_CD_REASON",
     "if False:\n        return OTHER_CHECKOUT_CD_REASON",
     "guard", "a bare cd refusal from a session with a recorded home"),
    ("worktree-home: a python write path joined with + is not read",
     "if isinstance(node, ast.JoinedStr) or isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):",
     "if isinstance(node, ast.JoinedStr):",
     "guard", "worktree-home: a copy whose source is in another checkout"),
    ("worktree-home: a python f-string write path is not read",
     "if isinstance(node, ast.JoinedStr) or isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):",
     "if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):",
     "guard", "worktree-home: a copy whose source is in another checkout"),
    ("worktree-home: a call nested in open(...) does not pass the interpreter write check",
     " or _PY_NESTED_OPEN.search(raw)",
     "",
     "guard", "worktree-home: a copy whose source is in another checkout"),
]
