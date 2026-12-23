"""The session title status codes as the tests expect them (decision session-title-status).

Written out here, not imported from hooks/title_status.py, so a wrong list there fails the case that compares the two.
"""
import re

# copy-of: hooks/title_status.py: the tests state the expected codes; hooks/test_title_status.py keeps the two equal
CODES = ("!!", "??", "held", "rev", "mq", "wait", "fin")


def set_codes(text):
    """The codes that `text` writes as a title prefix (`<code> - `), each once."""
    return sorted({c for c in CODES if re.search(r"(?<![\w!?-])%s - " % re.escape(c), text)})
