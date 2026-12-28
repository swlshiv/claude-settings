# section 44350
FAMILY = "agent-mcp-kind"
# What kind of MCP call an agent may make (rule agent-mcp-kind, decision agent-no-remote-tools; owner, 13:48 CST Dec 26
# 2026). An agent's call passes this rule only as a read or as an act on the allowed list, and every other mcp__ call is
# refused. The main session is never refused by it.
# Most cases run a guard copy whose settings.json allows "mcp__*". There rule agent-no-mcp-tools (8c) passes every call,
# as after the owner removes it, so a refusal in the copy is this rule's alone and an allow is a real allow.
# Uses from earlier sections: copy_guard_family, lazy_fixture, AGENT_ID_VALUE, remote_call (29526); mcp_call, probe_run,
# is_write_open (43811); hu_config, HU_BOTH, HU_SID, HU_HANDOFF (37949); ca_copy, ca_config, ca_call, ca_owed,
# CA_BASH (43700).
AMK_RULE = "agent-mcp-kind"
AMK_CARRIES = (AMK_RULE + ": ", "report", "decision agent-no-remote-tools")
AMK_ROOT = os.path.join(ROOT, "agent-mcp-kind-all")
AMK_GUARD = os.path.join(AMK_ROOT, "hooks", "guard.py")


def amk_build():
    os.makedirs(os.path.join(AMK_ROOT, "hooks"), exist_ok=True)
    copy_guard_family(os.path.join(AMK_ROOT, "hooks"))
    # A claude-artifacts db write loads the transcript helper from lint/ beside the hooks folder.
    shutil.copytree(os.path.join(REPO, "lint"), os.path.join(AMK_ROOT, "lint"), dirs_exist_ok=True,
                    ignore=shutil.ignore_patterns("__pycache__"))
    write(os.path.join(AMK_ROOT, "settings.json"), '{"permissions": {"allow": ["mcp__*"]}}\n')


lazy_fixture([AMK_GUARD], amk_build)

AMK_SIM = "mcp__Claude_Code_iOS_Simulator__"
AMK_DOCS = "mcp__1a59c906-04da-521d-bda7-7f71b9f9e01c__"
AMK_DOCS_APP = "mcp__claude_ai_Claude_Docs__"
AMK_CONNECTOR = "mcp__an-unlisted-server__"
AMK_M365 = "mcp__8e242131-516f-4278-a2bc-5b984a015917__"

# A read, by the shape of its short name or by its exact name, on any server.
AMK_READS = tuple(AMK_CONNECTOR + short for short in (
    "get_thing", "list_things", "search_things", "read_thing", "describe_thing", "ha_get_state", "ha_search",
    "ha_config_get_automation", "ha_list_areas", "teams_list_chats", "outlook_email_search", "outlook_calendar_search",
    "chat_message_search", "sharepoint_search", "sharepoint_folder_search", "docs", "whoami", "inspect", "find",
    "screenshot")) + (AMK_M365 + "outlook_email_search", "mcp__ccd_session_mgmt__list_sessions",
                      "mcp__scheduled-tasks__list_scheduled_tasks")
# Reads that agents make whose names the shape misses, so each passes by its exact name.
AMK_READS += ("mcp__claude-artifacts__db_get", "mcp__claude-artifacts__db_list") + tuple(
    "mcp__github__" + short for short in ("pull_request_read", "issue_read", "actions_get", "actions_list"))
# The APK reads of the `rea` server, each by its exact name on that server alone.
AMK_REA_READS = ("inspect_android_class", "inspect_android_package", "trace_android_references")
AMK_READS += tuple("mcp__rea__" + short for short in AMK_REA_READS)
# An act on the allowed list.
AMK_ACTS = (
    # copy-of: hooks/shared_names.py: written out, so a tool dropped from AGENT_ACTS fails its allow case here
    tuple("mcp__Claude_Browser__" + short for short in (
        "computer", "navigate", "form_input", "javascript_tool", "browser_batch", "tabs_create", "preview_start",
        "preview_stop", "preview_click"))
    + ("mcp__remote-devices__Claude_Browser__navigate",)
    + tuple("mcp__terminal__" + short for short in (
        "run_in_terminal", "open_terminal_tab", "read_terminal", "list_terminal_tabs"))
    # copy-of: hooks/shared_names.py: written out, so a tool dropped from AGENT_ACTS fails its allow case here
    + tuple("mcp__computer-use__" + short for short in (
        "screenshot", "left_click", "type", "open_application", "computer_batch", "app_click", "app_type"))
    # copy-of: hooks/shared_names.py: written out, so a tool dropped from AGENT_ACTS fails its allow case here
    + tuple("mcp__claude-in-chrome__" + short for short in (
        "computer", "navigate", "form_input", "javascript_tool", "browser_batch", "tabs_create_mcp"))
    # copy-of: hooks/shared_names.py: written out, so a tool dropped from AGENT_ACTS fails its allow case here
    + tuple("mcp__claude-artifacts__" + short for short in (
        "db_write", "db_write_files", "db_str_replace", "publish_files", "publish_version"))
    # copy-of: hooks/shared_names.py: written out, so a tool dropped from AGENT_ACTS fails its allow case here
    + tuple(AMK_DOCS + short for short in ("batch", "create", "update", "read", "guide", "query"))
    + (AMK_DOCS_APP + "update",)
    + ("mcp__visualize__show_widget", "mcp__6f616b42-0ed8-571e-823f-ee4aca6b7ce9__show_widget",
       "mcp__ccd_turn__update_plan")
)
# Page database inputs in a good shape on an answers/ path (section 44200), so the page rules pass each call.
AMK_PAGE = {"slug": "agent-mcp-kind-probe", "path": "answers/a-1"}
AMK_PAGE_SET = {"op": "set", "path": "answers/a-1", "data": {"note": "x"}}
AMK_INPUTS = {
    "mcp__claude-artifacts__db_write": {"slug": "agent-mcp-kind-probe", "ops": [AMK_PAGE_SET]},
    "mcp__claude-artifacts__db_write_files": {"slug": "agent-mcp-kind-probe", "files": [
        {"op": "set", "path": "answers/a-1", "file_path": os.path.join(ROOT, "amk-doc.json")}]},
    "mcp__claude-artifacts__db_str_replace": dict(AMK_PAGE, field="note", old_str="x", new_str="y"),
    "mcp__Claude_Browser__navigate": {"url": "about:blank"},
    "mcp__Claude_Browser__preview_start": {"name": "web"},
    "mcp__remote-devices__Claude_Browser__navigate": {"url": "about:blank"},
    "mcp__claude-in-chrome__navigate": {"url": "about:blank"},
    "mcp__terminal__run_in_terminal": {"command": "echo hi", "cwd": NOGIT},
}
for _name in AMK_READS + AMK_ACTS:
    add("agent-mcp-kind: an agent's %s is allowed" % _name, "allow", guard=AMK_GUARD,
        raw=mcp_call(_name, AMK_INPUTS.get(_name, {}), AGENT_ID_VALUE, "general-purpose"))
# The simulator control tool is judged by its action.
AMK_UDID = "0D000000-CCCC-4000-8000-000000000003"
for _action in ("tap", "screenshot"):
    add("agent-mcp-kind: an agent's simulator control %s is allowed" % _action, "allow", guard=AMK_GUARD,
        raw=mcp_call(AMK_SIM + "control", {"action": _action, "device": AMK_UDID, "x": 1, "y": 1},
                     AGENT_ID_VALUE, "general-purpose"))

# Everything else is refused for an agent, and the same call from the main session passes.
AMK_REFUSED = tuple((name, {}) for name in (
    # local session tools, scheduled tasks, app settings, sidebar, host and directory writes
    "mcp__ccd_session_mgmt__stop_session", "mcp__ccd_session_mgmt__delete_session",
    "mcp__ccd_session_mgmt__clear_session", "mcp__ccd_session_mgmt__set_session_model",
    "mcp__ccd_session__spawn_task", "mcp__scheduled-tasks__create_scheduled_task",
    "mcp__scheduled-tasks__delete_scheduled_task", "mcp__ccd_settings__set_setting",
    "mcp__ccd_sidebar__delete_group", "mcp__ccd_sidebar__move_sessions", "mcp__ccd_host__clean_up_worktrees",
    "mcp__ccd_host__sync_with_base_branch", "mcp__ccd_directory__request_directory",
    "mcp__mcp-registry__suggest_connectors", "mcp__terminal__stop_terminal_tab",
    # GitHub, Home Assistant, Cloudflare
    "mcp__ha-mcp__ha_call_service",
    "mcp__ha-mcp__ha_config_set_automation", "mcp__Cloudflare__execute",
    "mcp__f2eb6b00-115a-49e6-91f2-5615732d2b3d__execute", "mcp__57f4a2ec-9bbf-45cf-a0da-f5b6e6ef52d2__execute",
    # deletes, and the calls that raise a card
    "mcp__claude-artifacts__delete_artifact", "mcp__claude-artifacts__delete_asset",
    AMK_DOCS + "delete", AMK_DOCS_APP + "delete",
    "mcp__Claude_Browser__request_access", "mcp__Claude_Browser__file_upload",
    "mcp__claude-in-chrome__switch_browser", "mcp__claude-in-chrome__file_upload",
    "mcp__claude-in-chrome__upload_image", "mcp__claude-in-chrome__request_credentials",
    "mcp__computer-use__request_access", "mcp__computer-use__request_full_control",
    "mcp__computer-use__request_teach_access",
    # an unlisted connector: a write, and names that only look like reads
    AMK_CONNECTOR + "delete_thing", AMK_CONNECTOR + "get_or_create_label", AMK_CONNECTOR + "mark_as_read",
    AMK_CONNECTOR + "delete_saved_search", AMK_CONNECTOR + "find_and_replace", AMK_CONNECTOR + "getaway",
    AMK_CONNECTOR + "read_and_archive",
))
# The app raises its own card for this one, though its name has the shape of a read.
AMK_REFUSED += (("mcp__ccd_session_mgmt__read_cloud_session", {}),)
AMK_REFUSED += tuple((AMK_CONNECTOR + short, {}) for short in AMK_REA_READS)
# These inputs pass the page, merge and draft rules, so the session's control reads this rule alone.
AMK_REFUSED += (("mcp__claude-artifacts__db_delete", AMK_PAGE),
                ("mcp__ccd_pr__set_auto_merge", {"enabled": False}),
                ("mcp__github__create_pull_request", {"draft": True}))
# Each returns a usable credential, though its name has the shape of a read, so it is refused on any server.
AMK_NEON = "mcp__903cddbc-4f3d-40bd-92be-4b5cf141ff33__"
AMK_REFUSED += tuple((server + short, {}) for server in (AMK_NEON, AMK_CONNECTOR)
                     for short in ("get_connection_string", "get_realtime_secret"))
# A GitHub secret-scanning alert carries the secret's value.
AMK_REFUSED += tuple((server + short, {}) for server in ("mcp__github__", AMK_CONNECTOR)
                     for short in ("get_secret_scanning_alert", "list_secret_scanning_alerts"))
# A simulator build starts past the compile queue and the load brake, so an agent builds through the shell.
AMK_REFUSED += ((AMK_SIM + "build", {}),)
AMK_REFUSED += ((AMK_SIM + "control", {"action": "set_clipboard", "device": "AMK-UDID", "text": "x"}),)
for _name, _input in AMK_REFUSED:
    add("agent-mcp-kind: an agent's %s %s is refused" % (_name, _input.get("action", "call")), "deny", guard=AMK_GUARD,
        rule=AMK_RULE, carries=AMK_CARRIES, raw=mcp_call(_name, _input, AGENT_ID_VALUE, "general-purpose"))
    add("agent-mcp-kind: the session's own %s %s is allowed" % (_name, _input.get("action", "call")), "allow",
        guard=AMK_GUARD, raw=mcp_call(_name, _input))
# The control of the secret reads: a plain read on the same server passes.
add("agent-mcp-kind: an agent's Neon list_projects is allowed", "allow", guard=AMK_GUARD,
    raw=mcp_call(AMK_NEON + "list_projects", {}, AGENT_ID_VALUE, "general-purpose"))
# And of the GitHub ones: another scanning read, which returns no secret value, passes.
add("agent-mcp-kind: an agent's GitHub list_code_scanning_alerts is allowed", "allow", guard=AMK_GUARD,
    raw=mcp_call("mcp__github__list_code_scanning_alerts", {}, AGENT_ID_VALUE, "general-purpose"))
# A browser batch passes only when each item it names does.
add("agent-mcp-kind: an agent's browser_batch holding a file_upload is refused", "deny", guard=AMK_GUARD, rule=AMK_RULE,
    carries=AMK_CARRIES, raw=mcp_call("mcp__claude-in-chrome__browser_batch",
                                      {"actions": [{"name": "navigate"}, {"name": "file_upload"}]}, AGENT_ID_VALUE))
add("agent-mcp-kind: an agent's browser_batch of listed acts is allowed", "allow", guard=AMK_GUARD,
    raw=mcp_call("mcp__claude-in-chrome__browser_batch", {"actions": [{"name": "navigate"}, {"name": "computer"}]},
                 AGENT_ID_VALUE))
# Any non-empty agent_id counts, whatever its shape and with no agent_type.
add("agent-mcp-kind: a delete from an agent_id that fails the AGENT_ID shape is refused", "deny", guard=AMK_GUARD,
    rule=AMK_RULE, carries=AMK_CARRIES, raw=mcp_call(AMK_CONNECTOR + "delete_thing", {}, "agent:1"))
# The rule runs before agent-no-mcp-tools (8c), so with the real settings.json its remedy is the one an agent reads.
add("agent-mcp-kind: with the real settings, an agent's unlisted connector write gets this rule's refusal", "deny",
    rule=AMK_RULE, carries=AMK_CARRIES, lacks="agent-no-mcp-tools",
    raw=mcp_call(AMK_CONNECTOR + "delete_thing", {}, AGENT_ID_VALUE, "general-purpose"))
# The claude-code-remote outward tools stay with agent-no-remote-tools.
add("agent-mcp-kind: an agent's remote create_session stays with agent-no-remote-tools", "deny", guard=AMK_GUARD,
    rule=AGENT_NO_REMOTE, lacks=AMK_RULE,
    raw=remote_call("create_session", {"prompt": "x"}, AGENT_ID_VALUE, "general-purpose"))

# The acting tools the matcher newly names (decision agent-no-remote-tools). A main-session call to one returns at once:
# it meets no handoff-unread or compaction-audit hold, so those holds refuse no more of the session than they did.
AMK_NEWLY_MATCHED = (
    "mcp__ccd_session_mgmt__stop_session", "mcp__ccd_session_mgmt__delete_session",
    "mcp__ccd_session_mgmt__clear_session", "mcp__scheduled-tasks__create_scheduled_task",
    "mcp__scheduled-tasks__update_scheduled_task", "mcp__scheduled-tasks__delete_scheduled_task",
    "mcp__claude-artifacts__delete_artifact", "mcp__Cloudflare__execute",
    "mcp__f2eb6b00-115a-49e6-91f2-5615732d2b3d__execute", "mcp__57f4a2ec-9bbf-45cf-a0da-f5b6e6ef52d2__execute",
    "mcp__ccd_settings__set_setting",
    "mcp__ccd_sidebar__delete_group", "mcp__ccd_sidebar__delete_section", "mcp__ccd_host__clean_up_worktrees",
    "mcp__ccd_host__sync_with_base_branch", "mcp__terminal__stop_terminal_tab",
    "mcp__github__add_reply_to_pull_request_comment", "mcp__github__resolve_review_thread",
)
# Matched for rule one-driver (section 44400). The session's own call meets no other rule and no hold.
AMK_NEWLY_MATCHED += (
    "mcp__claude-in-chrome__computer", "mcp__claude-in-chrome__navigate",
    "mcp__computer-use__left_click", "mcp__computer-use__computer_batch",
)
for _name in AMK_NEWLY_MATCHED:
    add("agent-mcp-kind: the session's %s passes while its handoff is unread" % _name, "allow", tool=_name, cwd=NOGIT,
        session=HU_SID, config=HU_BOTH, silent=True)
# The control: a send the matcher named before this rule is still held.
add("agent-mcp-kind: the session's send_message is still refused while its handoff is unread", "deny",
    rule="handoff-unread", tool="mcp__claude-code-remote__send_message", cwd=NOGIT, session=HU_SID, config=HU_BOTH,
    carries=((HU_HANDOFF, slash(HU_HANDOFF)),), session_id="session_AMKSEND01", message="x")


def amk_audit_case(state):
    """The session's newly matched calls print nothing while the compaction audit is `state` (owed or paused). The
    controls, a shell call and a send the matcher already named, are refused by compaction-audit."""
    def check():
        folder = ca_copy("amk", False)
        cfg = ca_config("amk-" + state, "")
        flag, why = ca_owed(folder, cfg)
        if not flag:
            return False, why
        if state == "paused":
            write(flag, "paused")
        for tool, tool_input in (("Bash", CA_BASH),
                                 ("mcp__claude-code-remote__send_message",
                                  {"session_id": "session_AMKSEND01", "message": "x"})):
            out = ca_call(folder, cfg, tool, tool_input).stdout
            if "compaction-audit" not in out:
                return False, "control: %s is not held while the audit is %s: %r" % (tool, state, out[:200])
        for tool in AMK_NEWLY_MATCHED:
            done = ca_call(folder, cfg, tool, {})
            if done.returncode != 0 or done.stdout.strip():
                return False, "%s is not let through while the audit is %s: exit %d %r" % (
                    tool, state, done.returncode, done.stdout[:200])
        return True, "every newly matched call passes while the audit is %s" % state
    return check


for _state in ("owed", "paused"):
    _label = "agent-mcp-kind: the session's newly matched calls pass while the compaction audit is %s" % _state
    LOG_FAMILY[_label] = FAMILY
    LOG_CHECKS = LOG_CHECKS + ((_label, amk_audit_case(_state)),)


def amk_cost_case():
    """An allowed agent call writes no file. A refused one writes one guard.log line and nothing else. A newly matched
    call of the session writes no file and starts no process."""
    materialize(AMK_GUARD)
    allowed = probe_run("amk-allowed", AMK_GUARD, mcp_call(AMK_CONNECTOR + "get_thing", {}, AGENT_ID_VALUE))
    refused = probe_run("amk-refused", AMK_GUARD, mcp_call(AMK_CONNECTOR + "delete_thing", {}, AGENT_ID_VALUE))
    own = mcp_call("mcp__ccd_session_mgmt__delete_session", {})
    main_opens = probe_run("amk-main", AMK_GUARD, own)
    main_starts = probe_run("amk-main-starts", AMK_GUARD, own, event="subprocess.Popen")
    terminal = mcp_call("mcp__terminal__run_in_terminal", {"command": "echo hi"})
    term_opens = probe_run("amk-term", AMK_GUARD, terminal)
    term_starts = probe_run("amk-term-starts", AMK_GUARD, terminal, event="subprocess.Popen")
    if None in (allowed, refused, main_opens, main_starts, term_opens, term_starts):
        return False, "a probe did not finish"
    if term_opens[0].strip() or any(is_write_open(e) for e in term_opens[1]) or term_starts[1]:
        return False, "the session's plain terminal call printed, wrote or started a process"
    if allowed[0].strip() or any(is_write_open(e) for e in allowed[1]):
        return False, "an allowed agent call printed or wrote"
    if AMK_RULE + ": " not in refused[0]:
        return False, "the agent's connector write was not refused by " + AMK_RULE
    if len(refused[2]) != 1 or len([e for e in refused[1] if is_write_open(e)]) != 1:
        return False, "a refusal wrote more or less than one guard.log line"
    if main_opens[0].strip() or any(is_write_open(e) for e in main_opens[1]):
        return False, "the session's newly matched call printed or wrote"
    if main_starts[1]:
        return False, "the session's newly matched call started a process"
    return True, "no write when allowed, one guard.log line when refused, no write or start for the session"


AMK_COST_LABEL = ("agent-mcp-kind: an allowed call writes nothing, a refusal writes one guard.log line, and the session's "
                  "newly matched call writes nothing and starts no process")
LOG_FAMILY[AMK_COST_LABEL] = FAMILY
LOG_CHECKS = LOG_CHECKS + ((AMK_COST_LABEL, amk_cost_case),)


# An agent's terminal command gets the shell rules, as a Bash command does. It names its own `cwd`, the folder judged,
# since the guard cannot see the tab's folder; a call that names none is refused by agent-mcp-kind. It counts as a
# background call. The session's own terminal call meets the same rules (owner, 15:46 CST Dec 27 2026). Uses from earlier sections: VCS, SUBJCLEANWT, SUBJDIRTY (00442).
AMK_TERMINAL = "mcp__terminal__run_in_terminal"
AMK_STASH = VCS + " stash"


def amk_terminal(command, cwd, tool_cwd=None, agent_id=None):
    """mcp_call with the payload's own folder and, beside the command, the terminal tool's `cwd`."""
    tool_input = {"command": command}
    if tool_cwd is not None:
        tool_input["cwd"] = tool_cwd
    return json.dumps(dict(json.loads(mcp_call(AMK_TERMINAL, tool_input, agent_id)), cwd=cwd))


def amk_session_terminal(name, expected, command, cwd, tool_cwd=None, rule=None, **more):
    add("terminal shell rules: the session's " + name, expected, guard=AMK_GUARD, rule=rule,
        raw=amk_terminal(command, cwd, tool_cwd), **more)


amk_session_terminal("stash in a terminal is refused", "deny", AMK_STASH, NOGIT, rule="shared-tree")
amk_session_terminal("echo in a terminal is allowed", "allow", "echo hi", NOGIT, silent=True)
amk_session_terminal("hard reset is judged in the input's dirty cwd, not the clean payload folder", "deny",
                     VCS + " reset --hard", SUBJCLEANWT, SUBJDIRTY, rule="shared-tree")
amk_session_terminal("hard reset is judged in the payload folder when the input names none", "deny",
                     VCS + " reset --hard", SUBJDIRTY, rule="shared-tree")
amk_session_terminal("server start in a terminal passes, since it has no field for the until note", "allow",
                     "npm run dev", NOGIT)
add("terminal shell rules: the session's terminal call is refused while its handoff is unread", "deny",
    rule="handoff-unread", tool=AMK_TERMINAL, cwd=NOGIT, session=HU_SID, config=HU_BOTH,
    carries=((HU_HANDOFF, slash(HU_HANDOFF)),), command="echo hi")


def amk_agent_terminal(name, expected, command, cwd, tool_cwd=None, rule=None, guard=AMK_GUARD):
    add("terminal shell rules: " + name, expected, guard=guard, rule=rule,
        raw=amk_terminal(command, cwd, tool_cwd, AGENT_ID_VALUE))


amk_agent_terminal("an agent's stash in a terminal is refused", "deny", AMK_STASH, NOGIT, NOGIT, rule="shared-tree")
amk_agent_terminal("an agent's echo in a terminal is allowed", "allow", "echo hi", NOGIT, NOGIT)
# The control of the MCP rules: with the real settings.json, a command no shell rule hits is judged on the sent name.
amk_agent_terminal("an agent's echo in a terminal is still refused as an unlisted MCP tool", "deny", "echo hi", NOGIT,
                   rule=AGENT_NO_MCP, guard=None, tool_cwd=NOGIT)
# No cwd, an empty one and a non-string one each leave the folder unknown.
for _label, _cwd in (("no cwd", None), ("an empty cwd", ""), ("a cwd that is no string", 5)):
    amk_agent_terminal("an agent's terminal call with %s is refused" % _label, "deny", "echo hi", NOGIT, _cwd,
                       rule=AMK_RULE)
# A relative cwd is judged against the session's folder, not the tab's, so only an absolute one, or a ~ one, names it.
for _label, _cwd in (("a cwd of .", "."), ("a cwd of ..", ".."), ("a bare folder name as cwd", "repo"),
                     ("a cwd of one space", " "), ("a cwd of one newline", "\n")):
    amk_agent_terminal("an agent's terminal call with %s is refused" % _label, "deny", "echo hi", NOGIT, _cwd,
                       rule=AMK_RULE)
amk_agent_terminal("an agent's terminal call with a ~ cwd is allowed", "allow", "echo hi", NOGIT, "~")
amk_agent_terminal("an agent's hard reset is judged in the input's dirty cwd, not the clean payload folder", "deny",
                   VCS + " reset --hard", SUBJCLEANWT, SUBJDIRTY, rule="shared-tree")
amk_agent_terminal("an agent's hard reset in the input's clean cwd is allowed from a dirty payload folder", "allow",
                   VCS + " reset --hard", SUBJDIRTY, SUBJCLEANWT)
amk_agent_terminal("an agent's checks watch passes, since a terminal call counts as background", "allow",
                   "gh pr checks 1 --watch", NOGIT, NOGIT)


# A send from an agent's terminal is a shell send: rule relay-grant-words reads its body as it reads a Bash one.
# Uses from earlier sections: RELAY_CFG, RELAY_SENDER (15172); RELAY_RULE, RELAY_FORM, WRITE_FIRST, SEND_TO (43517).
def amk_agent_send(name, expected, command, carries=()):
    add("terminal shell rules: " + name, expected, guard=AMK_GUARD, config=RELAY_CFG,
        rule=RELAY_RULE if expected == "deny" else None, carries=carries,
        raw=json.dumps(dict(json.loads(amk_terminal(command, NOGIT, NOGIT, AGENT_ID_VALUE)),
                            session_id=RELAY_SENDER)))


AMK_SEND = "mail send --to %s --body-file " % SEND_TO
amk_agent_send("an agent's mail send of an unquoted Grant line from a terminal is refused", "deny",
               AMK_SEND + "- <<'EOF'\nGrant: merge it now, 13:19 CST\nEOF", (RELAY_FORM, "not in that form"))
amk_agent_send("an agent's mail send of a body no one can read, from a terminal, is refused", "deny",
               AMK_SEND + "/nonexistent-body.txt", WRITE_FIRST)
amk_agent_send("an agent's mail send with no Grant line from a terminal is allowed", "allow",
               AMK_SEND + "- <<'EOF'\nPR 12 is green. Status only.\nEOF")
