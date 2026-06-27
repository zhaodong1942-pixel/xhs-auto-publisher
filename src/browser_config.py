from __future__ import annotations

import os
from pathlib import Path


def _default_chrome_candidates() -> tuple[str, ...]:
    candidates = [
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    ]
    local_app_data = os.environ.get("LOCALAPPDATA", "").strip()
    if local_app_data:
        candidates.append(str(Path(local_app_data) / "Google" / "Chrome" / "Application" / "chrome.exe"))
    return tuple(candidates)


def resolve_chrome_executable() -> str | None:
    explicit = os.environ.get("XHS_CHROME_PATH", "").strip()
    if explicit:
        return explicit

    for candidate in _default_chrome_candidates():
        if Path(candidate).exists():
            return candidate

    return None
