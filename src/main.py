import argparse
import asyncio
import json
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

try:
    from .scraper import scrape_bing_image
    from .writer import build_xhs_note
    from .publisher_xhs import DEFAULT_MEDIA_DIR, DEFAULT_PROFILE_DIR, DEFAULT_STATE_PATH, publish_dry_run
except ImportError:
    from scraper import scrape_bing_image
    from writer import build_xhs_note
    from publisher_xhs import DEFAULT_MEDIA_DIR, DEFAULT_PROFILE_DIR, DEFAULT_STATE_PATH, publish_dry_run


OUTPUT_PATH = Path("drafts/latest.json")


def parse_requested_date(value: str | None) -> date | None:
    if value is None:
        return None
    return datetime.strptime(value, "%Y-%m-%d").date()


async def run(output_path: Path = OUTPUT_PATH, target_date: date | None = None) -> dict:
    image = await scrape_bing_image(target_date=target_date)
    note = build_xhs_note(image)

    draft = {
        "generated_at": datetime.now(ZoneInfo("Asia/Shanghai")).isoformat(timespec="seconds"),
        "dry_run": True,
        "source": {
            "site": "Peapix",
            "url": "https://peapix.com/bing/cn",
        },
        "requested_date": target_date.isoformat() if target_date else None,
        "image": image,
        "note": note,
    }

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(draft, ensure_ascii=False, indent=2), encoding="utf-8")
    return draft


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate a Xiaohongshu dry-run draft from a Peapix Bing image.")
    parser.add_argument("--dry-run", action="store_true", help="Generate a draft without publishing.")
    parser.add_argument("--publish-draft", action="store_true", help="Generate the latest draft, open Xiaohongshu, and fill it without publishing.")
    parser.add_argument("--date", help="Target Bing image date in YYYY-MM-DD format.")
    parser.add_argument("--output", type=Path, default=OUTPUT_PATH, help="Path to write the JSON draft.")
    parser.add_argument("--state", type=Path, default=DEFAULT_STATE_PATH, help="Path to save/load Xiaohongshu browser storage state.")
    parser.add_argument("--media-dir", type=Path, default=DEFAULT_MEDIA_DIR, help="Directory for downloaded draft images.")
    parser.add_argument("--profile-dir", type=Path, default=DEFAULT_PROFILE_DIR, help="Persistent Xiaohongshu browser profile directory.")
    args = parser.parse_args()

    try:
        target_date = parse_requested_date(args.date)
    except ValueError as exc:
        raise SystemExit(f"Invalid --date value {args.date!r}. Use YYYY-MM-DD.") from exc

    draft = asyncio.run(run(args.output, target_date=target_date))
    print(f"Dry-run draft saved to {args.output}")
    print(f"Title: {draft['note']['title']}")

    if args.publish_draft:
        publish_dry_run(args.output, args.state, args.media_dir, args.profile_dir)


if __name__ == "__main__":
    main()
