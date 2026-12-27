"""Mutant rows for the keep-both reading of a JS or TS test file in a builder's merge (decision
builders-cannot-edit-tests). Each row breaks one clause of hooks/guard_builder_js_merge.py or its call in
hooks/guard_paths.py. Its last field is a fragment of the one case label that must go red for the kill to count."""

ROWS = [
    ("builder js merge: git's text is read without its base parts, so a keep-both merge reads unread",
     '"merge.conflictStyle=diff3"',
     '"merge.conflictStyle=merge"',
     "guard", "a committed .spec.ts merge that keeps both added tests"),
    ("builder js merge: the sides are not checked for whole blocks, so a side inside a test body passes",
     "if not (_whole_blocks(contexts, sides, 0) and _whole_blocks(contexts, sides, 1)):",
     "if False:",
     "guard", "sides that add column-0 lines inside one test body"),
    ("builder js merge: the result is not compared, so a merge that drops main's added test passes",
     'return "" if _keeps_both(result, contexts, sides) else "unread"',
     'return ""',
     "guard", "a result that drops main's added test"),
    ("builder js merge: a blank line between the two sides may not be dropped",
     "while tail and not tail[0].strip():",
     "while False:",
     "guard", "a blank line between the two sides dropped"),
    ("builder js merge: a `)` never ends a statement, so a side that ends on }) with no semicolon reads unread",
     "return len(before) - 1 not in headers",
     "return False",
     "guard", "sides that end with no semicolon"),
    ("builder js merge: a header's `)` ends a statement, so a side that ends on if (x) passes",
     "return len(before) - 1 not in headers",
     "return True",
     "guard", "a side that ends on an if (x) header"),
    ("builder js merge: any ending is a finished statement, so a side that ends on an arrow with no body passes",
     "return word is not None and word.group() not in _OPEN_WORDS",
     "return True",
     "guard", "a side that ends on an arrow with no body"),
    ("builder js merge: a rename that conflicts is unread for JS too, so a renamed spec with both tests kept is refused",
     "return guard_builder_js_merge.why(root, top, rel, parents, new)",
     'return "unread" if None in [text_at(root, p, rel, top, missing=None) for p in parents] else '
     'guard_builder_js_merge.why(root, top, rel, parents, new)',
     "guard", "a spec that main renamed, both added tests kept"),
]
