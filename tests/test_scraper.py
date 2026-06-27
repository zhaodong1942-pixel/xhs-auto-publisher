from datetime import date
import unittest

from src import scraper


class ParsePeapixDateTests(unittest.TestCase):
    def test_parses_english_peapix_date(self) -> None:
        self.assertEqual(scraper.parse_peapix_date("June 27, 2026"), date(2026, 6, 27))

    def test_parses_chinese_peapix_date(self) -> None:
        self.assertEqual(scraper.parse_peapix_date("2026年6月27日"), date(2026, 6, 27))

    def test_returns_none_for_invalid_date(self) -> None:
        self.assertIsNone(scraper.parse_peapix_date("not-a-date"))


class SelectEntryByDateTests(unittest.TestCase):
    def test_returns_matching_entry(self) -> None:
        entries = [
            {"title": "Older", "date": "June 26, 2026"},
            {"title": "Target", "date": "June 27, 2026"},
        ]

        entry = scraper.select_entry_by_date(entries, date(2026, 6, 27))

        self.assertEqual(entry, entries[1])

    def test_returns_none_when_no_match_exists(self) -> None:
        entries = [{"title": "Only", "date": "June 26, 2026"}]

        entry = scraper.select_entry_by_date(entries, date(2026, 6, 27))

        self.assertIsNone(entry)


if __name__ == "__main__":
    unittest.main()
