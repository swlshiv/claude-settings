"""The session title status codes as the tests expect them (decision session-title-status).

Written out here, not imported from hooks/title_status.py, so a wrong list there fails the case that compares the two.
"""
import re

# copy-of: hooks/title_status.py: the tests state the expected codes; hooks/test_title_status.py keeps the two equal
CODES = ("!!", "??", "bz", "park", "rev", "mq", "W8", "fin")
# The kinds of a work title and the roles of a role title (owner, 04:04 and 04:06 CST Dec 25, 2026).
# copy-of: hooks/title_status.py: the tests state the expected kinds; hooks/test_title_status.py keeps the two equal
KINDS = ("UX", "Feat", "Fix", "Plumb", "Rule", "Docs")
# copy-of: hooks/title_status.py: the tests state the expected roles; hooks/test_title_status.py keeps the two equal
ROLES = ("Coordinator", "Triage", "Consultant")
# The short-name table (owner, 04:06 CST Dec 25, 2026).
# copy-of: hooks/title_status.py: the tests state the expected rows; hooks/test_title_status.py keeps the two equal
SHORT_NAMES = {"session-mailbox": "mb", "mailaudit": "ma", "excel-ui-kit": "eu", "claude-settings": "cs", "banchi": "bc",
               "home": "ha", "ios-adblock": "ia", "degen": "dg", "q_max": "qm", "shiv-mac": "sm", "intake-triage": "it",
               "joyous": "jo", "tile-windows": "tw", "frag-head-beta": "fh", "intake-submissions": "is",
               "adblock-lists": "al", "claude-sharables": "cs2", "rea": "re", "inbox-engine": "ie", "Brewer-KYC": "bk",
               "job-cost-reporting": "jc", "glen-tools": "gt", "teams-daily-digest": "td", "note-scrape": "ns"}


def set_codes(text):
    """The codes that `text` writes as a title prefix (`<code> [`), each once."""
    return sorted({c for c in CODES if re.search(r"(?<![\w!?-])%s \[" % re.escape(c), text)})
