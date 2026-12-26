"""A stand-in for bin/push-ledger: the same argv, it prints nothing, refuses nothing, and pushes nothing.

lint/test_check_ledger.py runs its command cases against it with --stand-in-cli lint/_push_ledger_stub_test.py. Each
refusal case then fails on its exit-code assert, and the clean-push case fails on the origin branch that did not move.
"""
import sys

sys.exit(0)
