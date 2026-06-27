# AGENTS.md

Reusable project instructions for agents working on `xhs-auto-publisher`.

## Project Goal

This project automates a Xiaohongshu draft workflow:

1. Scrape the latest Bing China image material from `https://peapix.com/bing/cn`.
2. Generate a Xiaohongshu note draft with title, body, tags, image metadata, and source metadata.
3. Save the draft to `drafts/latest.json`.
4. Open Xiaohongshu Creator Platform and fill the draft into the publishing form.
5. Stop at preview/manual confirmation. Never publish automatically.

## Safety Rules

- Do not bypass CAPTCHAs, verification challenges, login protections, or platform safety checks.
- Do not save account passwords. Browser login state may be stored only as Playwright storage/profile data under `storage/`.
- Do not click the final publish/post/submit button.
- Do not enable automatic publishing unless the user explicitly asks for a separate design and safety review first.
- If Xiaohongshu asks for manual login, QR scan, CAPTCHA, or extra account verification, stop and let the user handle it.
- Keep source attribution truthful. The platform content source declaration should use `来源转载` with source URL `https://peapix.com/bing`.

## Project Structure

```text
.
├── AGENTS.md
├── README.md
├── requirements.txt
├── drafts/
│   └── latest.json
├── src/
│   ├── main.py
│   ├── publisher_xhs.py
│   ├── scraper.py
│   └── writer.py
└── storage/
    ├── media/
    │   └── latest.jpg
    ├── xhs_profile/
    └── xhs_state.json
```

- `src/scraper.py`: Playwright scraper for Peapix Bing China listing/detail pages.
- `src/writer.py`: Converts scraped image data into Xiaohongshu note fields.
- `src/main.py`: Main CLI for dry-run draft generation and integrated publish-draft flow.
- `src/publisher_xhs.py`: Opens Xiaohongshu Creator Platform, uploads the image, fills draft fields, and selects source declaration.
- `drafts/latest.json`: Latest generated draft.
- `storage/xhs_profile/`: Persistent browser profile used for Xiaohongshu login state.
- `storage/xhs_state.json`: Exported Playwright storage state.
- `storage/media/latest.jpg`: Downloaded image prepared for upload.

## Commands

Generate only `drafts/latest.json`:

```bash
python src/main.py --dry-run
```

Generate only `drafts/latest.json` for a specific Bing image date:

```bash
python src/main.py --date 2026-06-27 --dry-run
```

Log in to Xiaohongshu Creator Platform and save browser state:

```bash
python src/publisher_xhs.py --login
```

Fill Xiaohongshu with the existing draft:

```bash
python src/publisher_xhs.py --draft drafts/latest.json
```

Full integrated flow: scrape, generate draft, open Xiaohongshu, fill content, and stop before publish:

```bash
python src/main.py --publish-draft
```

Full integrated flow for a specific Bing image date:

```bash
python src/main.py --date 2026-06-27 --publish-draft
```

On this Windows project, prefer the virtualenv Python when running from automation:

```bash
.venv\Scripts\python.exe src/main.py --publish-draft
```

## `drafts/latest.json` Format

```json
{
  "generated_at": "2026-06-27T14:00:00+08:00",
  "dry_run": true,
  "source": {
    "site": "Peapix",
    "url": "https://peapix.com/bing/cn"
  },
  "requested_date": "2026-06-27",
  "image": {
    "title": "Peapix detail page H1",
    "title_content": "Short title/subtitle from the Peapix detail page",
    "description": [
      "First Peapix description paragraph",
      "Second Peapix description paragraph"
    ],
    "date": "June 27, 2026",
    "detail_url": "https://peapix.com/bing/56627",
    "image_url": "https://img.peapix.com/...",
    "credit": "© ...",
    "tags": ["Beach", "Sunrise"]
  },
  "note": {
    "title": "Xiaohongshu title",
    "body": "Xiaohongshu body text, without a source block at the end",
    "tags": ["#海滩", "#日出"]
  }
}
```

Notes:

- `note.title` should come from `image.title_content` when available.
- `note.body` should use the Peapix description paragraphs.
- `note.tags` should be Xiaohongshu-style hashtags.
- Do not append source text to `note.body`; source attribution is handled through Xiaohongshu's content source declaration.

## Troubleshooting

- Playwright cannot start or reports `EPERM` under your Windows user profile directory:
  Run the command outside the sandbox/with approval. Playwright needs access to its browser driver and profile paths.

- `ModuleNotFoundError: playwright`:
  Install dependencies:
  ```bash
  pip install -r requirements.txt
  python -m playwright install
  ```

- `ZoneInfoNotFoundError: Asia/Shanghai`:
  Ensure `tzdata` from `requirements.txt` is installed.

- Xiaohongshu opens but is not logged in:
  Run:
  ```bash
  python src/publisher_xhs.py --login
  ```
  Scan the QR code manually. Do not automate CAPTCHA or account verification.

- Xiaohongshu opens the video upload tab:
  The publisher should click `上传图文` before uploading. Check `storage/publisher.log` or `storage/main_publish.log` for `已切换到：上传图文`.

- Image upload fails:
  Check that `drafts/latest.json` has `image.image_url`, and that `storage/media/latest.jpg` exists after running the publisher.

- Source declaration fails:
  The expected platform flow is `添加内容类型声明` -> `内容来源声明` -> `来源转载`, then fill `https://peapix.com/bing` and confirm. Inspect `storage/publisher.err` or `storage/main_publish.err`.

- Chinese text or `©` displays as garbled text in PowerShell:
  The files are UTF-8. Use Python with `encoding="utf-8"` or write to `sys.stdout.buffer` when inspecting JSON.

- The script seems stuck:
  It may be intentionally keeping the browser open for manual preview. Close the browser window to end the script. Check running Python processes before starting another publisher flow.

## Implementation Notes

- Keep the workflow dry-run by default.
- Do not add publishing automation.
- Keep selectors conservative and log page state when Xiaohongshu UI changes.
- Prefer updating `src/publisher_xhs.py` for publishing-page behavior instead of duplicating browser automation in `src/main.py`.
