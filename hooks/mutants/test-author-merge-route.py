"""Mutant rows for the test-author's merge route for a workflow (decision builders-cannot-edit-tests, "Merge route";
ruling B, owner, 19:48 CST Dec 16, 2026). Each row breaks one clause of hooks/guard_paths.py. Its last field is a
fragment of the one case label that must go red for the kill to count (mutate_shared.report_verdict)."""

ROWS = [
    ("test-author merge route: a workflow is a route path too (naive B), so a conflicted workflow write is allowed",
     "not (is_workflow_rel(path) or author_path_ok(path))",
     "not author_path_ok(path)",
     "guard", "a Write that resolves a conflicted workflow to the lane side"),
    ("test-author merge route: a manifest leaves the route, so its conflicted build script change is no route path",
     "not (is_workflow_rel(path) or author_path_ok(path))",
     "not is_workflow_rel(path)",
     "guard", "changes a conflicted package.json build script"),
    ("test-author merge commit: the raw conflict list is the route, so a conflicted workflow commit is never logged",
     "if role == AUTHOR_ROLE and all(norm(n) in merge_route_paths(conflicts) for n in names):",
     "if role == AUTHOR_ROLE and all(norm(n) in conflicts for n in names):",
     "guard", "drops the test step the lane added logs author-diff"),
    ("test-author write check: any workflow in a merge is the author's, so a lint edit in a clean-merged workflow is allowed",
     'if where and norm(rel).lstrip("/") in merge_route_paths(merge_conflicts(where) or ()):',
     'if where and (is_workflow_rel(rel) or norm(rel).lstrip("/") in merge_route_paths(merge_conflicts(where) or ())):',
     "guard", "a workflow that git merged clean is refused in a test-conflict merge"),
    ("test-author write check: a workflow write is always the author's, so a deselect flag on a test line is allowed",
     "if pairs and all(workflow_test_steps_only(o, n) for o, n in pairs):",
     "if pairs and all(True for o, n in pairs):",
     "guard", "adds a deselect flag to a test run line"),
    ("test-author write check: test config is refused, so a conflicted pytest.ini edit in a test-conflict merge is refused",
     "if ok(rel) or under_session_scratchpad(full, session_id):",
     "if (ok(rel) and not is_test_config_rel(rel)) or under_session_scratchpad(full, session_id):",
     "guard", "a conflicted pytest.ini in a test-conflict merge is allowed"),
    ("test-author write check: the Edit's own strings are judged, so a lone if false line is allowed (the pitfall)",
     "if pairs and all(workflow_test_steps_only(o, n) for o, n in pairs):",
     "if pairs and all(not workflow_builder_refused(o, n) for o, n in pairs):",
     "guard", "adds if false to a test step in a conflicted workflow is refused"),
]
