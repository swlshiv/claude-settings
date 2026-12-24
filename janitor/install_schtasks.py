#!/usr/bin/env python3
"""Generates the daily Windows Task Scheduler task that sweeps every repository.

Writes an XML task definition file. NOBODY COMMITS THAT FILE: it names an absolute path on one
machine. What the job runs, the default time, the flags, and the refusal to install from a
linked worktree live in `janitor/install_job.py`; read its docstring for why.

The TASK NAME is a fixed, generic string. It never names a worktree, a branch, or any path.
Task Scheduler identifies the task by this name alone.

This installer only WRITES the XML task definition and PRINTS the `schtasks` command the owner
would run to register it. It never calls `schtasks` itself. Registering a machine-wide daily job
is a separate, later act, on the owner's own word. Never calling it keeps this installer
testable on Linux.

Usage:
    python3 janitor/install_schtasks.py                 # write <output-dir>/<TaskName>.xml
    python3 janitor/install_schtasks.py --hour 3 --minute 17

Testing overrides (never used by a real install): --repo-root, --output-dir.
"""
import argparse
import os
import sys
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import install_job  # noqa: E402  the shared core: command, default time, flags, worktree refusal

TASK_NAME = "claude-settings-janitor-daily-sweep"
TASK_XML_NAMESPACE = "http://schemas.microsoft.com/windows/2004/02/mit/task"


def build_task_xml(repo_root: str, hour: int, minute: int) -> bytes:
    """Return a minimal, valid Task Scheduler XML task definition as bytes.

    The command is `python <repo>/janitor/sweep.py --confirm`, split into Task Scheduler's own
    `<Command>` (the interpreter) and `<Arguments>` (everything else) fields. No `--discover`
    root: `sweep.py` resolves its own roots at run time (see janitor/install_job.py).
    """
    command = install_job.sweep_command(repo_root)  # [interpreter, sweep.py, --confirm]
    arguments = "%s %s" % (_quote_arg(command[1]), " ".join(command[2:]))
    ET.register_namespace("", TASK_XML_NAMESPACE)
    task = ET.Element("{%s}Task" % TASK_XML_NAMESPACE, attrib={"version": "1.2"})

    registration_info = ET.SubElement(task, "{%s}RegistrationInfo" % TASK_XML_NAMESPACE)
    ET.SubElement(registration_info, "{%s}Description" % TASK_XML_NAMESPACE).text = (
        "Daily janitor sweep for repositories under claude-settings."
    )

    triggers = ET.SubElement(task, "{%s}Triggers" % TASK_XML_NAMESPACE)
    calendar_trigger = ET.SubElement(triggers, "{%s}CalendarTrigger" % TASK_XML_NAMESPACE)
    ET.SubElement(calendar_trigger, "{%s}StartBoundary" % TASK_XML_NAMESPACE).text = (
        "2024-01-01T%02d:%02d:00" % (hour, minute)
    )
    ET.SubElement(calendar_trigger, "{%s}Enabled" % TASK_XML_NAMESPACE).text = "true"
    schedule_by_day = ET.SubElement(calendar_trigger, "{%s}ScheduleByDay" % TASK_XML_NAMESPACE)
    ET.SubElement(schedule_by_day, "{%s}DaysInterval" % TASK_XML_NAMESPACE).text = "1"

    settings = ET.SubElement(task, "{%s}Settings" % TASK_XML_NAMESPACE)
    ET.SubElement(settings, "{%s}Enabled" % TASK_XML_NAMESPACE).text = "true"
    ET.SubElement(settings, "{%s}StartWhenAvailable" % TASK_XML_NAMESPACE).text = "true"

    actions = ET.SubElement(task, "{%s}Actions" % TASK_XML_NAMESPACE)
    exec_action = ET.SubElement(actions, "{%s}Exec" % TASK_XML_NAMESPACE)
    ET.SubElement(exec_action, "{%s}Command" % TASK_XML_NAMESPACE).text = command[0]
    ET.SubElement(exec_action, "{%s}Arguments" % TASK_XML_NAMESPACE).text = arguments

    # `schtasks /create /xml` requires UTF-16. Measured here, same document, unchanged structure:
    #   UTF-8, no BOM      -> "malformed" at (1,40), cannot switch encoding. Exit code 1.
    #   UTF-8, with BOM    -> "malformed" at (1,2), incorrect document syntax. Exit code 1.
    #   UTF-16 LE, with BOM -> the task is created, then deletes cleanly. Exit code 0.
    # This is a requirement of the real tool, not a style choice.
    return ET.tostring(task, encoding="UTF-16", xml_declaration=True)


def _quote_arg(value: str) -> str:
    """Wrap VALUE in double quotes for the `<Arguments>` command line, escaping any quote it
    already holds. A path with a space is the ordinary case this guards against on Windows."""
    return '"%s"' % value.replace('"', '\\"')


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    install_job.add_common_args(parser)
    parser.add_argument("--output-dir", default=None,
                         help="testing only: overrides where the task XML is written")
    args = parser.parse_args(argv)

    repo_root = install_job.resolve_repo_root(args)
    output_dir = os.path.abspath(args.output_dir) if args.output_dir else install_job.janitor_dir()

    refused = install_job.refuse_if_not_main_checkout(repo_root)
    if refused:
        return refused

    os.makedirs(output_dir, exist_ok=True)

    xml_bytes = build_task_xml(repo_root, args.hour, args.minute)
    xml_path = os.path.join(output_dir, TASK_NAME + ".xml")
    with open(xml_path, "wb") as handle:
        handle.write(xml_bytes)

    print("Wrote %s" % xml_path)
    print('Register it with: schtasks /create /tn "%s" /xml "%s" /f' % (TASK_NAME, xml_path))
    print('Unregister it with: schtasks /delete /tn "%s" /f' % TASK_NAME)
    return 0


if __name__ == "__main__":
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "hooks"))
    import utf8_streams  # noqa: E402  the one home of the UTF-8 stream switch (hooks/utf8_streams.py)
    utf8_streams.force_utf8_streams()
    sys.exit(main())
