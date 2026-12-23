#!/usr/bin/env python3
"""The merge tool's permission rule cases (decision merge-split-by-family): merge/cloud_allow.json, install.sh's settings step, and the
merge-tool rules of the repo's settings.json, moved out of merge/test_merge.py. Their bodies are unchanged. They read repo files and
merge.py's parser, so they use no fixture of test_merge.py.

Run: python3 merge/test_cloud_allow.py
One class: python3 merge/test_cloud_allow.py CloudAllow
"""
import contextlib
import io
import json
import os
import re
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import merge  # noqa: E402
import merge_options  # noqa: E402  the one home of the long option names the guard reads (hooks/merge_options.py); merge.py puts hooks on sys.path

REPO_ROOT = os.path.dirname(HERE)
CLOUD_ALLOW_FILE = os.path.join(HERE, "cloud_allow.json")
# The one shim form, plain and with trailing arguments. Bare `merge` is not on a cloud session's PATH, and `bin/merge` would allow any
# repo's own bin/merge. No rule runs merge/merge.py by path: that runs the working copy's file, which on an old lane branch has no role check.
CLOUD_ALLOW_SHIMS = ("~/.claude/bin/merge",)
CLOUD_ALLOW_RULES = tuple(f"Bash({shim} * --confirm{tail})" for shim in CLOUD_ALLOW_SHIMS for tail in ("", " *"))
# A role rule allows one exact `merge --role <tier>` per tier in merge.MERGE_ROLES, except the lane. No `*` and no word after an exact tier,
# so it cannot pass --confirm or a PR number. The tiers come from decision session-tiers (the session tier design). The lane's one rule is
# `--role lane --step *` (ruling own-lanes-merge-claude-settings-prs, owner 11:12 CST Nov 15, 2026): its step is the only word after the
# tier, and the only star. No other lane form is allowed.
LANE_ROLE = "lane"
LANE_STEP_RULE = "Bash(~/.claude/bin/merge --role lane --step *)"
# Ruling 992a (owner, 22:16 CST Dec 5, 2026): a cloud session takes its hat with `lease take <hat>` and gives it back with `lease give back <hat>`,
# one exact rule each for the four hats. No star, no `lift`. The batch-runner and standing role rules go: the lease is the proof now.
LEASE_SHIM = "~/.claude/bin/lease"
LEASE_HATS = ("batch-runner", "triage", "coordinator", "consultant")  # the hats a cloud session holds with its lease (decision lease, session-tiers)
LEASE_RULES = tuple(f"Bash({LEASE_SHIM} {verb} {hat})" for hat in LEASE_HATS for verb in ("take", "give back"))
CLOUD_ROLE_RULES = (LANE_STEP_RULE,) + LEASE_RULES
# One left-to-right pass over a shell script: a quoted string, an escaped character, or a comment, whichever starts first. A `#` opens a
# comment at a line start or after a space, `;`, `&`, `|` or `(`, never inside a string or in `$#` and `${#x}`.
SH_TOKEN = re.compile(r"""'[^']*'|"(?:\\.|[^"\\])*"|\\.|(?:^|(?<=[\s;&|(]))#[^\n]*""", re.M | re.S)

def shell_views(text):
    """-> (code, masked), each as long as `text`. `code` has every comment blanked. `masked` has every comment and the inside of every quoted
    string blanked, so a structural word in a multi-line string is not found. Newlines stay."""
    code, masked = list(text), list(text)
    def blank(chars, lo, hi):
        for i in range(lo, hi):
            if chars[i] != "\n":
                chars[i] = " "
    for m in SH_TOKEN.finditer(text):
        first = m.group()[0]
        if first == "#":
            blank(code, m.start(), m.end())
            blank(masked, m.start(), m.end())
        elif first in "'\"":
            blank(masked, m.start() + 1, m.end() - 1)
    return "".join(code), "".join(masked)

def settings_branches(text):
    """-> (head, cloud, local) of install.sh's settings.json step, comments blank. head runs from the TARGET_JSON line to the
    `cloud_settings() {` line. cloud is that function, to its closing `}` at a line start. local runs from there to the `fi` that
    closes the local block, after its `log "wrote ... in place ..."` line. That span also holds cloud-gated lines, and none names the rules file."""
    code, masked = shell_views(text)
    start = code.index('TARGET_JSON="$CLAUDE_DIR/settings.json"')
    found = []
    for pattern, view in ((r"^cloud_settings\(\) \{$", masked), (r"^\}$", masked),
                          (r'^    log "wrote \$TARGET_JSON in place from \$SRC/settings\.json"$', code), (r"^fi$", masked)):
        m = re.compile(pattern, re.M).search(view, found[-1].end() if found else start)
        assert m, f"install.sh's settings step has no line matching {pattern!r}"
        found.append(m)
    opener, close, linked, end = found
    return code[start:opener.start()], code[opener.start():close.end()], code[close.end():end.end()]

def assert_local_branch_names_no_rules_file(test, text):
    """Fails with one cause, "the local path names the rules file", when the local branch of install.sh's settings step mentions it."""
    local = settings_branches(text)[2]
    test.assertNotIn("cloud_allow", local, "the local path names the rules file")

class ShellScan(unittest.TestCase):
    """settings_branches on small scripts: comment openers in strings, a multi-line string and a lone quote must not move a branch edge."""
    NAME = "merge/cloud_allow.json"
    SCRIPT = 'TARGET_JSON="$CLAUDE_DIR/settings.json"\n%s\ncloud_settings() {\n%s\n}\n%s\n    log "wrote $TARGET_JSON in place from $SRC/settings.json"\n  fi\nfi\necho after\n'

    def branches(self, head="", cloud="", local=""):
        return settings_branches(self.SCRIPT % (head, cloud, local))

    def test_a_comment_that_names_the_file_is_no_reference(self):
        for where in range(3):
            with self.subTest(where=where):
                parts = [""] * 3
                parts[where] = f"  # {self.NAME} is only named here"
                self.assertNotIn("cloud_allow", "".join(self.branches(*parts)))

    def test_a_comment_opener_inside_a_string_is_not_a_comment(self):
        head, cloud, local = self.branches(cloud=f'  x="a # b {self.NAME}"')
        self.assertIn(self.NAME, cloud)
        self.assertNotIn(self.NAME, head + local)

    def test_a_multi_line_string_hides_a_closing_brace(self):
        cloud_body = f"  jq '\n}}\n# not a comment: {self.NAME}\n' in.json"
        head, cloud, local = self.branches(cloud=cloud_body, local="  ln -sfn a b")
        self.assertIn(self.NAME, cloud)
        self.assertIn("ln -sfn a b", local)
        self.assertNotIn(self.NAME, head + local)
        self.assertNotIn("after", cloud + local)

    def test_a_rules_file_named_on_the_local_path_fails_the_local_check(self):
        clean = self.SCRIPT % ("", "  ok", "  ln -sfn a b")
        assert_local_branch_names_no_rules_file(self, clean)  # the control: this shape parses, and a clean local path passes
        for local in (f"  ln -sfn a b\n  jq . {self.NAME}", f'  ln -sfn a b\n  echo "{self.NAME}"'):
            with self.subTest(local=local):
                with self.assertRaisesRegex(AssertionError, "the local path names the rules file"):
                    assert_local_branch_names_no_rules_file(self, self.SCRIPT % ("", "  ok", local))

    def test_a_lone_quote_in_a_comment_or_after_a_backslash_opens_no_string(self):
        head, cloud, local = self.branches(head="# it's the head", cloud=f"  # don't stop\n  echo don\\'t {self.NAME}",
                                           local="  # isn't this the local branch\n  ln -sfn a b")
        self.assertIn(self.NAME, cloud)
        self.assertIn("ln -sfn a b", local)
        self.assertNotIn(self.NAME, head + local)

def bash_rule_matches(rule, command):
    """True when a `Bash(...)` allow rule's pattern matches the whole command. Each `*` matches any text: modelled here as `.*`, which is
    a model of the rule and not the harness's own matcher."""
    pattern = rule[len("Bash("):-1]
    return re.fullmatch(".*".join(re.escape(part) for part in pattern.split("*")), command) is not None

class CloudAllow(unittest.TestCase):
    """merge/cloud_allow.json holds the `merge --confirm` and `merge --role` allow rules that only a cloud session's settings.json gets
    (install.sh's cloud_settings function). A local settings.json is written in place from the repo's settings.json, which holds only the
    read-only merge rules (class RepoMergeRules), and gets none of these."""

    def allow(self):
        with open(CLOUD_ALLOW_FILE, encoding="utf-8") as f:
            return json.load(f)["permissions"]["allow"]

    def test_a_confirm_rule_matches_the_repo_dir_and_c_spellings(self):
        """A `merge --repo-dir PATH <pr> --confirm` and a `merge -C PATH <pr> --confirm` are the same confirm shape as a bare one: the rule's `*`
        takes the flag and its value. The repo check is the guard's, not this file's."""
        for command in ("~/.claude/bin/merge --repo-dir /home/user/mailaudit 185 --confirm",
                        "~/.claude/bin/merge -C /home/user/mailaudit 185 --confirm"):
            with self.subTest(command=command):
                self.assertTrue(any(bash_rule_matches(rule, command) for rule in self.allow() if "--confirm" in rule),
                                f"no confirm rule allows {command!r}")

    # decision session-tiers: a coordinator merges on its standing hat lease, so the rules file names no coordinator role. Ruling
    # own-lanes-merge-claude-settings-prs adds the lane's one step rule, so the file holds four rules.
    # ruling 992a: the batch-runner and standing role rules go, and the eight lease rules come in: the rules file holds 11 rules
    def test_the_rules_file_holds_the_eleven_rules_and_no_batch_runner_or_standing_role_rule(self):
        allow = self.allow()
        self.assertEqual(len(allow), 11, allow)
        self.assertNotIn("Bash(~/.claude/bin/merge --role coordinator)", allow)
        self.assertNotIn("Bash(~/.claude/bin/merge --role batch-runner)", allow)
        self.assertNotIn("Bash(~/.claude/bin/merge --role standing)", allow)
        self.assertIn(LANE_STEP_RULE, allow)

    def test_the_rules_file_holds_one_exact_take_and_give_back_rule_per_hat(self):
        allow = self.allow()
        for hat in LEASE_HATS:
            for verb in ("take", "give back"):
                with self.subTest(hat=hat, verb=verb):
                    self.assertIn(f"Bash(~/.claude/bin/lease {verb} {hat})", allow)
        self.assertEqual(sorted(rule for rule in allow if LEASE_SHIM in rule), sorted(LEASE_RULES), "want the eight lease rules, no more")

    def test_the_rules_file_holds_no_lease_lift_rule(self):
        self.assertEqual([rule for rule in self.allow() if "lift" in rule], [], "a lift rule would let a cloud session take a hat from another")

    def test_the_rules_file_is_exactly_the_confirm_and_role_rules_of_the_home_shim(self):
        with open(CLOUD_ALLOW_FILE, encoding="utf-8") as f:
            data = json.load(f)
        self.assertEqual(set(data), {"permissions"})
        self.assertEqual(set(data["permissions"]), {"allow"})
        self.assertEqual(sorted(data["permissions"]["allow"]), sorted(CLOUD_ALLOW_RULES + CLOUD_ROLE_RULES))  # no more, no fewer, no repeat

    def test_no_rule_names_the_script_or_python(self):
        for rule in self.allow():
            with self.subTest(rule=rule):
                self.assertNotIn("merge.py", rule)
                self.assertNotIn("python", rule)

    def test_each_rules_command_word_is_the_home_shim(self):
        for rule in self.allow():
            with self.subTest(rule=rule):
                self.assertTrue(rule.startswith("Bash(") and rule.endswith(")"), rule)
                self.assertIn(rule[len("Bash("):-1].split(" ", 1)[0], CLOUD_ALLOW_SHIMS + (LEASE_SHIM,))  # the merge shim, or the lease shim

    def test_no_rule_has_merge_or_bin_merge_as_its_command_word(self):
        # A bare `merge` call in a cloud session matches no allow rule, so each rule names the installed path. `bin/merge` is the
        # cwd's file, any repo's own.
        for rule in self.allow():
            with self.subTest(rule=rule):
                self.assertNotIn(rule[len("Bash("):].split(" ", 1)[0], ("merge", "bin/merge"))

    def test_every_rule_is_a_confirm_shape_or_an_exact_role_command_and_none_is_broad(self):
        narrow = re.compile(r"Bash\(~/\.claude/bin/merge \* --confirm( \*)?\)")
        role = re.compile(r"Bash\(~/\.claude/bin/merge --role (\S+)\)")
        lease = re.compile(r"Bash\(~/\.claude/bin/lease (take|give back) (\S+)\)")
        for rule in self.allow():
            with self.subTest(rule=rule):
                self.assertNotEqual(rule, "Bash(*)")
                if rule == LANE_STEP_RULE:  # the lane's one form: test_no_role_rule_holds_a_star_or_anything_after_the_tier pins its shape
                    continue
                m = role.fullmatch(rule)
                held = lease.fullmatch(rule)
                if m:
                    self.assertIn(m.group(1), merge.MERGE_ROLES, f"{rule} names a tier the code does not know")
                elif held:
                    self.assertIn(held.group(2), LEASE_HATS, f"{rule} names a hat the lease rules do not hold")
                else:
                    # the shim, one `*` for the PR, --confirm, then at most one `*` for trailing arguments
                    self.assertTrue(narrow.fullmatch(rule), f"{rule} is neither a narrow confirm shape, an exact role command nor an exact lease command")

    def test_no_role_rule_holds_a_star_or_anything_after_the_tier(self):
        role_rules = [rule for rule in self.allow() if "--role" in rule]
        # ruling 992a: the only merge role rule left is the lane's step rule. A batch-runner or standing role rule is no proof.
        self.assertEqual(role_rules, [LANE_STEP_RULE], "want the lane's step rule as the one role rule")
        for rule in role_rules:
            with self.subTest(rule=rule):
                if rule == LANE_STEP_RULE:  # the lane's one form: one star, for the step, and nothing after it
                    self.assertEqual(rule.count("*"), 1, rule)
                    self.assertTrue(rule.endswith(" --step *)"), rule)
                    continue
                self.assertNotIn("*", rule)
                self.assertTrue(rule.endswith(")"), rule)
                self.assertIn(rule[:-1].rsplit(" ", 1)[1], merge.MERGE_ROLES)  # the tier is the last word: nothing after it

    def test_each_start_brief_names_its_hat_take_command_word_for_word_as_its_rule_allows_it(self):
        # The 3b plan's Taken block (22:30 CST Dec 5): an exact rule matches only the text typed, so a start step must print the rule's
        # command word for word. The rule is read first, so the case fails on the old rules file and not on the brief alone (P7).
        allow = self.allow()
        for hat in LEASE_HATS:
            with self.subTest(hat=hat):
                rule = f"Bash({LEASE_SHIM} take {hat})"
                self.assertIn(rule, allow, "scope: the take rule for %s is not in the rules file" % hat)
                command = rule[len("Bash("):-1]
                path = os.path.join(REPO_ROOT, "skills", "project-ops", "templates", "brief-%s.md" % hat)
                with open(path, encoding="utf-8") as f:
                    self.assertIn(command, f.read(), "the %s start brief does not name `%s` word for word" % (hat, command))

    def test_install_sh_names_the_rules_file_in_its_cloud_branch(self):
        with open(os.path.join(REPO_ROOT, "install.sh"), encoding="utf-8") as f:
            cloud = settings_branches(f.read())[1]
        self.assertTrue(cloud.startswith("cloud_settings() {"), "the cloud branch is not the cloud_settings function")  # scope before subject
        # a log line names the file too, so pin the read: the variable set to the file, and the jq that reads that variable
        self.assertIn('ALLOW_FILE="$SRC/merge/cloud_allow.json"', cloud, "the cloud branch does not set the rules file as the file to read")
        self.assertIn('--slurpfile extra "$ALLOW_FILE"', cloud, "the cloud branch does not read the rules file")

    def test_install_sh_names_the_rules_file_nowhere_in_its_local_branch(self):
        with open(os.path.join(REPO_ROOT, "install.sh"), encoding="utf-8") as f:
            text = f.read()
        local = settings_branches(text)[2]
        self.assertIn('done < "$SRC/landed-dirs.txt"', local, "the local branch does not hold the landing loop")  # scope before subject
        self.assertIn('cat "$SRC/settings.json" > "$TARGET_JSON"', local, "the local branch does not reach the write block")
        assert_local_branch_names_no_rules_file(self, text)


# The repo's settings.json holds merge-tool allows only for the read-only modes that hooks/merge_options.py names, and never a rule that
# admits a merging act: a session that reads the repo's file through its link must not get a merge from it. A `--reviewed *` or
# `* --review-record *` rule also matches a command with --confirm in it. merge.py refuses those combinations at parse time, so no
# merge runs; the checks below count the merging acts that run a merge, not those refusals.
REPO_MERGE_SHIMS = ("~/.claude/bin/merge", "bin/merge")
MERGING_ACTS = ("--confirm", "--express", "--ready", "--unlock", "--draft-idle")

def rule_command(rule):
    """-> the command word of a `Bash(...)` rule, up to its first space or colon: `~/.claude/bin/merge` for
    `Bash(~/.claude/bin/merge --reviewed *)`, and `bin/merge` for `Bash(bin/merge:*)`."""
    return re.split(r"[ :]", rule[len("Bash("):-1], maxsplit=1)[0]

def is_merge_tool_rule(rule):
    """True when a rule runs the merge tool: its command word's basename is `merge` (a shim, any path to one, or a bare `merge`),
    or the rule names the script. `gh pr merge:*` has the command word `gh`, so it is no merge-tool rule."""
    return rule_command(rule).rsplit("/", 1)[-1] == "merge" or "merge.py" in rule

def merge_rule_fault(rule, read_only):
    """-> the one cause a merge-tool rule fails the ruling on, or None. The first cause in this order is the one returned.
    read_only is the read-only modes the caller reads from hooks/merge_options.py MERGE_READ_ONLY_MODES."""
    if "merge.py" in rule:
        return "names merge.py"
    if rule_command(rule) not in REPO_MERGE_SHIMS:
        return "its command word is not the home shim"
    for act in MERGING_ACTS:
        if act in rule:
            return f"admits the merging act {act}"
    if not any(re.search(rf"\s{re.escape(mode)}(\s|\)|$)", rule) for mode in read_only):
        return "names no read-only mode, so it admits every merge-tool command"
    return None

class RepoMergeRules(unittest.TestCase):
    """The repo's settings.json, which a local session reads through its link, holds merge-tool allows only for the read-only modes.
    Each case reads the repo's file or a synthetic list, and each failure names one cause."""

    def repo_allow(self):
        with open(os.path.join(REPO_ROOT, "settings.json"), encoding="utf-8") as f:
            return json.load(f).get("permissions", {}).get("allow", [])

    def read_only_modes(self):
        """-> the read-only modes, hooks/merge_options.py MERGE_READ_ONLY_MODES: the one home the rule checks read. The constant is
        asserted present, not imported, so a missing one fails the case that reads it, with its cause."""
        modes = getattr(merge_options, "MERGE_READ_ONLY_MODES", None)
        self.assertIsNotNone(modes, "hooks/merge_options.py names no MERGE_READ_ONLY_MODES: the read-only modes have no home")
        return tuple(modes)

    def test_the_repo_settings_json_admits_only_read_only_merge_modes(self):
        allow = self.repo_allow()
        self.assertTrue(allow)
        read_only = self.read_only_modes()
        for rule in allow:
            if not is_merge_tool_rule(rule):
                continue
            with self.subTest(rule=rule):
                fault = merge_rule_fault(rule, read_only)
                self.assertIsNone(fault, f"{rule}: {fault}")

    def test_every_flag_in_a_merge_tool_rule_is_a_merge_option(self):
        """Each --flag a merge-tool rule names is an option hooks/merge_options.py MERGE_OPTIONS lists. A dead flag, such as the removed
        --batch-label, passes every other case here: the tool refuses it, so the rule admits a command that never runs."""
        merge_rules = [rule for rule in self.repo_allow() if is_merge_tool_rule(rule)]
        self.assertTrue(merge_rules, "settings.json holds no merge-tool rule: the scan reached nothing")  # scope before subject
        for rule in merge_rules:
            for flag in re.findall(r"--[a-z][a-z-]*", rule):
                with self.subTest(rule=rule, flag=flag):
                    self.assertIn(flag, merge_options.MERGE_OPTIONS, f"{rule} names {flag}, which merge_options.MERGE_OPTIONS does not list")

    def test_no_merge_tool_rule_pairs_a_read_only_mode_with_confirm(self):
        merge_rules = [rule for rule in self.repo_allow() if is_merge_tool_rule(rule)]
        self.assertTrue(merge_rules, "settings.json holds no merge-tool rule: the scan reached nothing")  # scope before subject
        read_only = self.read_only_modes()
        for rule in merge_rules:
            with self.subTest(rule=rule):
                paired = [mode for mode in read_only if re.search(rf"\s{re.escape(mode)}(\s|\)|$)", rule)]
                confirm = re.search(r"\s--confirm(\s|\)|$)", rule)
                self.assertFalse(paired and confirm, f"{rule} pairs --confirm with read-only {paired}")

    def test_the_read_only_modes_hold_each_listed_mode(self):
        """The read-only modes hold each mode the owner's read-only merge form lists (decision auto-mode-owner-acts): the reads and checks
        that merge no pull request. --lane-lint stays, because settings.json still allows it."""
        modes = self.read_only_modes()
        for mode in ("--fast-checks", "--idle-lanes", "--review-tally", "--release-check", "--touches", "--main-run",
                     "--reviewed", "--review-record", "--lane-lint"):
            with self.subTest(mode=mode):
                self.assertIn(mode, modes, f"the read-only modes do not hold {mode}")

    def test_the_read_only_modes_leave_out_audit_prs_and_batch_label(self):
        """--audit-prs accepts --write, so it is no read-only mode; --batch-label is a dead flag the tool lacks."""
        modes = self.read_only_modes()
        for mode in ("--audit-prs", "--batch-label"):
            with self.subTest(mode=mode):
                self.assertNotIn(mode, modes, f"the read-only modes hold {mode}")

    def test_every_read_only_mode_is_a_merge_option(self):
        modes = self.read_only_modes()
        self.assertTrue(modes, "the read-only modes are empty: the rule checks would pass every rule")  # scope before subject
        for mode in modes:
            with self.subTest(mode=mode):
                self.assertIn(mode, merge_options.MERGE_OPTIONS, f"the read-only modes hold {mode}, which the tool does not list")

    def test_no_merging_act_reaches_a_rule(self):
        """Models the harness matcher (bash_rule_matches). A bare merge with a PR number, and each merging act with the PR number before
        it or after it, is admitted by no Bash rule. No probe pairs an act with a read-only mode: that combination is refused."""
        allow = [rule for rule in self.repo_allow() if rule.startswith("Bash(")]
        for shim in REPO_MERGE_SHIMS:
            probes = [f"{shim} 185"] + [probe for act in MERGING_ACTS for probe in (f"{shim} 185 {act}", f"{shim} {act} 185")]
            for command in probes:
                with self.subTest(command=command):
                    admitted = [rule for rule in allow if bash_rule_matches(rule, command)]
                    self.assertEqual(admitted, [], f"a rule admits {command!r}")

    def test_each_merging_act_is_a_real_merge_option(self):
        """The acts are checked against merge.build_parser(), so a misspelt act cannot pass as a flag no rule would ever need to admit."""
        options = merge.build_parser()._option_string_actions
        for act in MERGING_ACTS:
            with self.subTest(act=act):
                self.assertIn(act, options, f"{act} is not an option of merge.build_parser()")

    def test_a_read_only_mode_rule_is_clean(self):
        read_only = self.read_only_modes()
        for rule in ("Bash(bin/merge --reviewed *)", "Bash(~/.claude/bin/merge --lane-lint *)",
                     "Bash(bin/merge * --review-record)", "Bash(~/.claude/bin/merge * --review-record *)"):
            with self.subTest(rule=rule):
                self.assertIsNone(merge_rule_fault(rule, read_only))

    def test_control_a_plain_reviewed_read_still_parses_and_matches_a_merge_tool_rule(self):
        """The control for the --out cases in merge/test_ledger_out.py: `bin/merge --reviewed 4221` parses, and a merge-tool rule still admits it."""
        merge_rules = [rule for rule in self.repo_allow() if is_merge_tool_rule(rule)]
        self.assertTrue(merge_rules, "settings.json holds no merge-tool rule: the scan reached nothing")  # scope before subject
        try:
            with contextlib.redirect_stderr(io.StringIO()):
                merge.build_parser().parse_args(["--reviewed", "4221"])
        except SystemExit:
            self.fail("merge's parser refuses `bin/merge --reviewed 4221`")
        self.assertTrue(any(bash_rule_matches(rule, "bin/merge --reviewed 4221") for rule in merge_rules),
                        "no merge-tool rule admits bin/merge --reviewed 4221: the plain read is refused")

    def test_a_merging_act_rule_is_flagged_on_the_act(self):
        for rule, act in (("Bash(bin/merge --confirm *)", "--confirm"), ("Bash(~/.claude/bin/merge * --confirm *)", "--confirm"),
                          ("Bash(~/.claude/bin/merge --express *)", "--express"), ("Bash(~/.claude/bin/merge --ready *)", "--ready"),
                          ("Bash(~/.claude/bin/merge --unlock)", "--unlock"), ("Bash(~/.claude/bin/merge --draft-idle *)", "--draft-idle")):
            with self.subTest(rule=rule):
                self.assertEqual(merge_rule_fault(rule, ()), f"admits the merging act {act}")  # () : the act is named before the read-only set is read

    def test_a_bare_or_script_rule_is_flagged(self):
        read_only = self.read_only_modes()
        for rule, cause in (("Bash(merge *)", "its command word is not the home shim"),
                            ("Bash(bin/merge *)", "names no read-only mode, so it admits every merge-tool command"),
                            ("Bash(~/.claude/bin/merge *)", "names no read-only mode, so it admits every merge-tool command"),
                            ("Bash(bin/merge:*)", "names no read-only mode, so it admits every merge-tool command"),
                            ("Bash(/home/example/.claude/bin/merge --confirm *)", "its command word is not the home shim"),
                            ("Bash(./bin/merge --confirm *)", "its command word is not the home shim"),
                            ("Bash(python3 merge/merge.py *)", "names merge.py")):
            with self.subTest(rule=rule):
                self.assertEqual(merge_rule_fault(rule, read_only), cause)

    def test_gh_pr_merge_is_not_a_merge_tool_rule(self):
        self.assertFalse(is_merge_tool_rule("Bash(gh pr merge:*)"))
        self.assertTrue(is_merge_tool_rule("Bash(bin/merge --reviewed *)"))

    def test_a_dot_slash_shim_rule_is_a_merge_tool_rule(self):
        """`./bin/merge` names the merge tool, so a rule for it is checked like the others."""
        self.assertTrue(is_merge_tool_rule("Bash(./bin/merge --confirm *)"))


if __name__ == "__main__":
    unittest.main()
