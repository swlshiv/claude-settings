"""Two passes: `tests` edits the suites, `code` edits the probe."""
import sys

W = '/home/user/claude-settings/.claude/worktrees/wf_04cfc811-88a-2/'


def swap(rel, pairs):
    s = open(W + rel).read()
    for old, new in pairs:
        assert s.count(old) == 1, (rel, s.count(old), old[:70])
        s = s.replace(old, new)
    open(W + rel, 'w').write(s)


if sys.argv[1] == 'tests':
    swap('lint/test_compliance_probes.py', [
        ('''        # The reason may sit above the first line of the step that holds the pin, as two real workflows write it.
        shared = ("      # The checker and its one reader come from claude-settings at the pinned commit in the raw URL below.\\n"
                  "      - name: Shared resources\\n        env:\\n          CS: %s\\n"
                  "        run: |\\n          curl -fsS -O \\"$CS\\"\\n" % LAG_RAW)
''',
         '''        # The reason may sit above the first line of the step that holds the pin.
        step = ("      - name: Shared resources\\n        env:\\n          CS: %s\\n"
                "        run: |\\n          curl -fsS -O \\"$CS\\"\\n" % LAG_RAW)
        shared = "      # The checker comes from claude-settings at a pinned commit, because its reader moves with it.\\n" + step
        # Two real workflows name the pin and no reason.
        for case, words in (("a pin named with no reason", "come from claude-settings at a pinned commit; standard library only."),
                            ("a pin named with what it is not", "come from claude-settings at the pinned commit in the raw URL "
                                                               "below, which is no `uses:` call.")):
            self.one_item(case, "ci.yml", workflow=LAG_STEPS + "      # The checker and its one reader %s\\n" % words + step)
'''),
    ])
    swap('hooks/test_session_start.py', [
        (r'details: python3 (\S+) lag \.$", lines[0])', r'details: python3 (.+) lag \.$", lines[0])'),
    ])
else:
    swap('lint/compliance_probes.py', [
        ('''LAG_WHY = re.compile(r"\\bpin(s|ned)?\\b|\\bat a full commit sha\\b", re.I)
''',
         '''LAG_WHY = re.compile(r"\\bpin(s|ned)?\\b|\\bat a full commit sha\\b", re.I)
LAG_REASON = re.compile(r"\\bpin(s|ned)?\\s*:\\s*\\w|\\b(so|because|until|since)\\b", re.I)
'''),
        ('''            found.append((rel, at + 1, bool(LAG_WHY.search(comment)) and len(re.findall(r"[A-Za-z]{2,}", comment)) >= 4))
''',
         '''            found.append((rel, at + 1, bool(LAG_WHY.search(comment) and LAG_REASON.search(comment))
                          and len(re.findall(r"[A-Za-z]{2,}", comment)) >= 4))
'''),
        ('''            item("pinned commit", "%s:%d fetches claude-settings at a fixed commit - follow stable, or say why with the "
                 'word "pinned" in a comment on that line or directly above' % (rel, number))
''',
         '''            item("pinned commit", "%s:%d fetches claude-settings at a fixed commit - follow stable, or say why in a comment on "
                 'that line, above it or above its step, such as "pinned: <reason>"' % (rel, number))
'''),
    ])
