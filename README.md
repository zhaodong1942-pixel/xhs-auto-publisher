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

## Output Shape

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
