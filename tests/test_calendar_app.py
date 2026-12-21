import datetime
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "calendar"))

from calendar_app import _parse_arguments


class ArgumentTests(unittest.TestCase):
    def test_no_arguments(self):
        self.assertEqual(_parse_arguments([]), (None, None, False))

    def test_values_can_be_separate_or_joined(self):
        expected = (datetime.date(2026, 12, 21), "local:local:personal:uid=1", False)
        self.assertEqual(_parse_arguments(
            ["--date", "2026-12-21", "--event", "local:local:personal:uid=1"]), expected)
        self.assertEqual(_parse_arguments(
            ["--date=2026-12-21", "--event=local:local:personal:uid=1"]), expected)

    def test_new_event_with_date(self):
        self.assertEqual(_parse_arguments(["--new-event", "--date=2026-12-21"]),
                         (datetime.date(2026, 12, 21), None, True))

    def test_invalid_arguments(self):
        for arguments in (["--date"], ["--event"], ["--date=tomorrow"]):
            with self.subTest(arguments=arguments), self.assertRaises(ValueError):
                _parse_arguments(arguments)

    def test_unknown_arguments_are_ignored(self):
        self.assertEqual(_parse_arguments(["--unknown", "file.ics"]), (None, None, False))


if __name__ == "__main__":
    unittest.main()
