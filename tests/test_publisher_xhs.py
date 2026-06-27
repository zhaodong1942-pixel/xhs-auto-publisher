from pathlib import Path
from types import SimpleNamespace
from unittest import mock
import unittest

from src import publisher_xhs


class LaunchPersistentContextTests(unittest.TestCase):
    def test_passes_resolved_chrome_path_to_playwright(self) -> None:
        chromium = mock.Mock()
        playwright = SimpleNamespace(chromium=chromium)

        with mock.patch.object(publisher_xhs, "resolve_chrome_executable", return_value=r"D:\Chrome\chrome.exe"):
            publisher_xhs._launch_persistent_context(playwright, Path(r"C:\profile"))

        chromium.launch_persistent_context.assert_called_once_with(
            user_data_dir=r"C:\profile",
            headless=False,
            slow_mo=80,
            viewport={"width": 1440, "height": 1000},
            executable_path=r"D:\Chrome\chrome.exe",
        )


if __name__ == "__main__":
    unittest.main()
