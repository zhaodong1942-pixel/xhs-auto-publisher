import argparse
import asyncio
import json
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

try:
    from .scraper import scrape_today_bing_image
    from .writer import build_xhs_note
    from .publisher_xhs import DEFAULT_MEDIA_DIR, DEFAULT_PROFILE_DIR, DEFAULT_STATE_PATH, publish_dry_run
except ImportError:
    from scraper import scrape_today_bing_image
    from writer import build_xhs_note
    from publisher_xhs import DEFAULT_MEDIA_DIR, DEFAULT_PROFILE_DIR, DEFAULT_STATE_PATH, publish_dry_run


OUTPUT_PATH = Path("drafts/latest.json")


async def run(output_path: Path = OUTPUT_PATH) -> dict:
    image = await scrape_today_bing_image()
    note = build_xhs_note(image)

    draft = {
        "generated_at": datetime.now(ZoneInfo("Asia/Shanghai")).isoformat(timespec="seconds"),
        "dry_run": True,
        "source": {
            "site": "Peapix",
            "url": "https://peapix.com/bing/cn",
        },
        "image": image,
        "note": note,
    }

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(draft, ensure_ascii=False, indent=2), encoding="utf-8")
    return draft


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate a Xiaohongshu dry-run draft from today's Bing image.")
    parser.add_argument("--dry-run", action="store_true", help="Generate a draft without publishing.")
    parser.add_argument("--publish-draft", action="store_true", help="Generate the latest draft, open Xiaohongshu, and fill it without publishing.")
    parser.add_argument("--output", type=Path, default=OUTPUT_PATH, help="Path to write the JSON draft.")
    parser.add_argument("--state", type=Path, default=DEFAULT_STATE_PATH, help="Path to save/load Xiaohongshu browser storage state.")
    parser.add_argument("--media-dir", type=Path, default=DEFAULT_MEDIA_DIR, help="Directory for downloaded draft images.")
    parser.add_argument("--profile-dir", type=Path, default=DEFAULT_PROFILE_DIR, help="Persistent Xiaohongshu browser profile directory.")
    args = parser.parse_args()

    draft = asyncio.run(run(args.output))
    print(f"Dry-run draft saved to {args.output}")
    print(f"Title: {draft['note']['title']}")

    if args.publish_draft:
        publish_dry_run(args.output, args.state, args.media_dir, args.profile_dir)


if __name__ == "__main__":
    main()
