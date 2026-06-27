from datetime import date
import unittest

from src import main


class ParseRequestedDateTests(unittest.TestCase):
    def test_parses_iso_date(self) -> None:
        self.assertEqual(main.parse_requested_date("2026-06-27"), date(2026, 6, 27))

    def test_returns_none_for_missing_value(self) -> None:
        self.assertIsNone(main.parse_requested_date(None))

    def test_raises_for_invalid_value(self) -> None:
        with self.assertRaises(ValueError):
            main.parse_requested_date("2026/06/27")


if __name__ == "__main__":
    unittest.main()
