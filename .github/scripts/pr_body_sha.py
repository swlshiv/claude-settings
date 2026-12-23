#!/usr/bin/env python3
"""Prints `body-sha256:<hex>`: the SHA-256 of the pull request description, read as the records step reads it.

The reader is lint/compliance_probes.py `pr_body` (env PR_BODY, else `pull_request.body` of the event file; a null body is empty). The
merge tool hashes the description it holds now the same way (UTF-8, no newline change) and takes the `records-body` commit status as the
records step's result only when the two hashes are equal. A body that cannot be read prints `body-sha256:unread`, which equals no hash.

    python3 .github/scripts/pr_body_sha.py
"""
import hashlib
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "lint"))
import compliance_probes  # noqa: E402  the one home of how the description is read


def main():
    body = compliance_probes.pr_body()
    print("body-sha256:" + ("unread" if body is None else hashlib.sha256(body.encode("utf-8")).hexdigest()))
    return 0


if __name__ == "__main__":
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "hooks"))
    import utf8_streams  # noqa: E402  the one home of the UTF-8 stream switch (hooks/utf8_streams.py)
    utf8_streams.force_utf8_streams()
    sys.exit(main())
