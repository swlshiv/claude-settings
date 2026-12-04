#!/usr/bin/env python3
"""The root package.json pins Playwright to the version .github/shoot/package.json pins, exactly.

CI's bin/shoot job installs the copy that .github/shoot/package-lock.json pins. The root package.json and its lock
pin the same Playwright, so one install in this repo serves both, and no child repo points into it (owner pick,
fb-0203-1). A pin that drifts apart installs two Playwrights, one per copy. A range such as ^1.64.1 is no pin.

    python3 lint/test_playwright_pin.py

Each case reads the three files from this checkout, so a copy under test is the one checked.
"""
import json
import os
import re
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
ROOT_PACKAGE = os.path.join(ROOT, "package.json")
ROOT_LOCK = os.path.join(ROOT, "package-lock.json")
SHOOT_PACKAGE = os.path.join(ROOT, ".github", "shoot", "package.json")
EXACT = re.compile(r"\A\d+\.\d+\.\d+\Z")  # anchored: a range such as ^1.64.1 or 1.64.1-rc holds no exact version


def read_json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def shoot_pin():
    """The Playwright version .github/shoot/package.json pins. Its own pin is the one the other pins must equal."""
    return read_json(SHOOT_PACKAGE).get("dependencies", {}).get("playwright")


def root_pin():
    """The Playwright range or version the root package.json lists, under dependencies or devDependencies, else None."""
    package = read_json(ROOT_PACKAGE)
    for section in ("dependencies", "devDependencies"):
        if "playwright" in package.get(section, {}):
            return package[section]["playwright"]
    return None


class PlaywrightPin(unittest.TestCase):
    def test_shoot_pin_is_read_and_exact(self):
        # The control: the shoot copy's pin is read, and it is an exact version. The other cases compare against it.
        pin = shoot_pin()
        self.assertIsNotNone(pin, ".github/shoot/package.json pins no playwright, so there is nothing to match")
        self.assertRegex(pin, EXACT, "the shoot playwright pin %r is not an exact version" % pin)

    def test_root_package_lists_playwright(self):
        self.assertIsNotNone(root_pin(), "the root package.json lists no playwright")

    def test_root_playwright_pin_is_exact_and_equals_the_shoot_pin(self):
        pin = root_pin()
        self.assertIsNotNone(pin, "the root package.json lists no playwright")
        self.assertRegex(pin, EXACT, "the root playwright pin %r is a range, not an exact version" % pin)
        self.assertEqual(pin, shoot_pin(), "the root playwright pin %r is not the shoot pin" % pin)

    def test_root_lock_records_the_shoot_pin(self):
        # The lock is what npm ci installs. A lock out of step with the package.json pin breaks every install.
        packages = read_json(ROOT_LOCK).get("packages", {})
        locked = packages.get("node_modules/playwright", {}).get("version")
        self.assertIsNotNone(locked, "the root package-lock.json records no playwright")
        self.assertEqual(locked, shoot_pin(),
                         "the root package-lock.json records playwright %r, not the shoot pin" % locked)


if __name__ == "__main__":
    unittest.main()
