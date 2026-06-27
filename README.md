# xhs-auto-publisher

Python + Playwright dry-run tool for turning today's Peapix Bing China image into a Xiaohongshu note draft.

## What it does

1. Opens `https://peapix.com/bing/cn` with Playwright.
2. Scrapes the newest Bing China image entry.
3. Generates a Xiaohongshu-style title, body, and tags.
4. Saves the result to `drafts/latest.json`.

It does not publish anything automatically.

## Agent Skill

Project-specific reusable instructions live in `AGENTS.md`. Read that file before changing automation behavior, selectors, safety rules, or the Xiaohongshu publishing flow.

Key rules from the skill:

- Do not bypass CAPTCHA or login verification.
- Do not save passwords.
- Do not click the final publish button.
- Use Xiaohongshu's content source declaration: `来源转载` with `https://peapix.com/bing`.

## Setup

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
playwright install chromium
```

## Run

```bash
python -m src.main
```

The draft will be written to:

```text
drafts/latest.json
```

To generate the latest draft and fill it into Xiaohongshu without publishing:

```bash
python src/main.py --publish-draft
```

Other useful commands:

```bash
python src/main.py --dry-run
python src/publisher_xhs.py --login
python src/publisher_xhs.py --draft drafts/latest.json
python src/main.py --publish-draft
```

## Output shape

```json
{
  "generated_at": "2026-06-27T12:00:00+08:00",
  "dry_run": true,
  "source": {
    "site": "Peapix",
    "url": "https://peapix.com/bing/cn"
  },
  "image": {
    "title": "...",
    "date": "...",
    "detail_url": "...",
    "image_url": "...",
    "tags": ["..."]
  },
  "note": {
    "title": "...",
    "body": "...",
    "tags": ["..."]
  }
}
```
