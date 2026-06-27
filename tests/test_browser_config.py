import os
from pathlib import Path
from unittest import mock
import unittest

from src import browser_config


class BrowserConfigTests(unittest.TestCase):
    def test_uses_explicit_env_chrome_path_when_present(self) -> None:
        with mock.patch.dict(os.environ, {"XHS_CHROME_PATH": r"D:\Chrome\chrome.exe"}, clear=False):
            self.assertEqual(browser_config.resolve_chrome_executable(), r"D:\Chrome\chrome.exe")

    def test_falls_back_to_installed_google_chrome(self) -> None:
        with mock.patch.dict(os.environ, {"LOCALAPPDATA": r"C:\Users\tester\AppData\Local"}, clear=True):
            with mock.patch.object(Path, "exists", autospec=True) as exists:
                exists.side_effect = lambda path: str(path) == r"C:\Program Files\Google\Chrome\Application\chrome.exe"

                self.assertEqual(
                    browser_config.resolve_chrome_executable(),
                    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
                )

    def test_uses_local_app_data_chrome_when_present(self) -> None:
        local_chrome = r"C:\Users\tester\AppData\Local\Google\Chrome\Application\chrome.exe"
        with mock.patch.dict(os.environ, {"LOCALAPPDATA": r"C:\Users\tester\AppData\Local"}, clear=True):
            with mock.patch.object(Path, "exists", autospec=True) as exists:
                exists.side_effect = lambda path: str(path) == local_chrome

                self.assertEqual(browser_config.resolve_chrome_executable(), local_chrome)

    def test_returns_none_when_no_known_chrome_exists(self) -> None:
        with mock.patch.dict(os.environ, {}, clear=True):
            with mock.patch.object(Path, "exists", return_value=False):
                self.assertIsNone(browser_config.resolve_chrome_executable())


if __name__ == "__main__":
    unittest.main()
