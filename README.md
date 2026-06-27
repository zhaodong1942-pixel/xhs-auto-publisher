# xhs-auto-publisher

帮助用户在 Codex 中完成“小红书笔记半自动发布”流程：从 Peapix 抓取当天 Bing 图片素材，生成小红书笔记草稿，并打开小红书创作服务平台自动填写。最终发布按钮必须由用户人工确认。

Python + Playwright dry-run tool for turning today's Peapix Bing China image into a Xiaohongshu note draft.

## What It Does

1. Opens `https://peapix.com/bing/cn` with Playwright.
2. Scrapes the newest Bing China image entry and detail page.
3. Generates a Xiaohongshu-style title, body, and tags.
4. Saves the result to `drafts/latest.json`.
5. Optionally opens Xiaohongshu Creator Platform and fills the draft.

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
python -m playwright install
```

## Run

Generate only `drafts/latest.json`:

```bash
python src/main.py --dry-run
```

Generate a draft for a specific Bing image date:

```bash
python src/main.py --date 2026-06-27 --dry-run
```

Log in to Xiaohongshu Creator Platform:

```bash
python src/publisher_xhs.py --login
```

Fill Xiaohongshu with an existing draft:

```bash
python src/publisher_xhs.py --draft drafts/latest.json
```

Generate the latest draft and fill it into Xiaohongshu without publishing:

```bash
python src/main.py --publish-draft
```

Generate a specific date's draft and fill it into Xiaohongshu without publishing:

```bash
python src/main.py --date 2026-06-27 --publish-draft
```

Run the Windows helper script from the project root:

```bat
run_daily.bat
run_daily.bat --date 2026-06-27 --dry-run
```

`run_daily.bat` uses the script's own directory as the project root, maps it to a temporary drive letter, and defaults to `--publish-draft` when no extra arguments are provided.

## Windows Scheduled Task

For Windows Task Scheduler, use the included wrapper:

```bat
run_daily.bat
```

What it does:

1. Maps the project to `X:` with `subst` so Playwright avoids Windows user-profile path issues.
2. Runs `.venv\Scripts\python.exe src\main.py --publish-draft`.
3. Removes the temporary drive mapping after the run ends.

Recommended Task Scheduler settings:

- `Program/script`: `C:\Windows\System32\cmd.exe`
- `Add arguments`: `/c run_daily.bat`
- `Start in`: your project root directory
- Run it under your normal Windows user account.
- Prefer `Run only when user is logged on` so Xiaohongshu can open an interactive browser window.
- The machine must have outbound access to Peapix and Xiaohongshu.

Before using the scheduled task, log in once manually so the browser profile under `storage/` is ready:

```bat
subst X: <project-root>
X:
.venv\Scripts\python.exe src\publisher_xhs.py --login
subst X: /D
```

## Output Shape

```json
{
  "generated_at": "2026-06-27T12:00:00+08:00",
  "dry_run": true,
  "source": {
    "site": "Peapix",
    "url": "https://peapix.com/bing/cn"
  },
  "requested_date": "2026-06-27",
  "image": {
    "title": "...",
    "title_content": "...",
    "description": ["..."],
    "date": "...",
    "detail_url": "...",
    "image_url": "...",
    "credit": "...",
    "tags": ["..."]
  },
  "note": {
    "title": "...",
    "body": "...",
    "tags": ["..."]
  }
}
```
