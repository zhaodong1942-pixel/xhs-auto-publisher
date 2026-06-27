from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.request
from pathlib import Path
from urllib.parse import urlparse

from playwright.sync_api import Frame, Locator, Page, TimeoutError as PlaywrightTimeoutError, Error as PlaywrightError, sync_playwright

try:
    from .browser_config import resolve_chrome_executable
except ImportError:
    from browser_config import resolve_chrome_executable


PUBLISH_URL = "https://creator.xiaohongshu.com/publish/publish"
PEAPIX_URL = "https://peapix.com/bing/cn"
DEFAULT_DRAFT_PATH = Path("drafts/latest.json")
DEFAULT_STATE_PATH = Path("storage/xhs_state.json")
DEFAULT_MEDIA_DIR = Path("storage/media")
DEFAULT_PROFILE_DIR = Path("storage/xhs_profile")
SOURCE_DECLARATION_URL = "https://peapix.com/bing"


TITLE_SELECTORS = [
    'input[placeholder*="标题"]',
    'textarea[placeholder*="标题"]',
    '[contenteditable="true"][placeholder*="标题"]',
    '[contenteditable="true"][data-placeholder*="标题"]',
]

BODY_SELECTORS = [
    'textarea[placeholder*="正文"]',
    'textarea[placeholder*="描述"]',
    'textarea[placeholder*="分享"]',
    '[contenteditable="true"][placeholder*="正文"]',
    '[contenteditable="true"][data-placeholder*="正文"]',
    '[contenteditable="true"][placeholder*="描述"]',
    '[contenteditable="true"][data-placeholder*="描述"]',
    ".ql-editor",
    ".tiptap.ProseMirror",
    ".ProseMirror",
]

IMAGE_MODE_TEXTS = ["上传图文", "发布图文", "图文发布", "图文笔记", "图文", "图片"]
AFTER_UPLOAD_TEXTS = ["下一步", "确定", "完成"]


def log(message: str) -> None:
    print(message, flush=True)


def _launch_persistent_context(playwright, profile_dir: Path):
    launch_options = {
        "user_data_dir": str(profile_dir),
        "headless": False,
        "slow_mo": 80,
        "viewport": {"width": 1440, "height": 1000},
    }
    executable_path = resolve_chrome_executable()
    if executable_path:
        launch_options["executable_path"] = executable_path
    return playwright.chromium.launch_persistent_context(**launch_options)


def login(state_path: Path, profile_dir: Path) -> None:
    state_path = state_path.resolve()
    profile_dir = profile_dir.resolve()
    state_path.parent.mkdir(parents=True, exist_ok=True)
    profile_dir.mkdir(parents=True, exist_ok=True)

    with sync_playwright() as playwright:
        context = _launch_persistent_context(playwright, profile_dir)
        page = context.pages[0] if context.pages else context.new_page()
        page.goto(PUBLISH_URL, wait_until="domcontentloaded", timeout=60_000)

        log("请在打开的浏览器中扫码登录小红书创作者平台。")
        log("脚本会在检测到发布页表单后保存登录状态。")
        if _wait_for_login_and_save(page, context, state_path):
            log(f"登录状态已保存到 {state_path}")
        else:
            log(f"未检测到发布页表单。若已扫码登录，最近一次浏览器状态已保存到 {state_path}")
        context.close()


def load_draft(path: Path) -> dict:
    if not path.exists():
        raise FileNotFoundError(f"Draft file not found: {path}")

    draft = json.loads(path.read_text(encoding="utf-8"))
    note = draft.get("note") or {}
    if not note.get("title") or not note.get("body"):
        raise ValueError("Draft must contain note.title and note.body.")
    return draft


def build_publish_text(note: dict) -> tuple[str, str]:
    title = str(note["title"]).strip()
    body = str(note["body"]).strip()
    tags = [str(tag).strip() for tag in note.get("tags", []) if str(tag).strip()]

    if tags:
        body = f"{body}\n\n{' '.join(tags)}"
    return title, body


def publish_dry_run(draft_path: Path, state_path: Path, media_dir: Path, profile_dir: Path) -> None:
    draft_path = draft_path.resolve()
    state_path = state_path.resolve()
    media_dir = media_dir.resolve()
    profile_dir = profile_dir.resolve()
    draft = load_draft(draft_path)
    title, body = build_publish_text(draft["note"])
    image_path = prepare_image(draft, media_dir)

    state_path.parent.mkdir(parents=True, exist_ok=True)
    profile_dir.mkdir(parents=True, exist_ok=True)

    with sync_playwright() as playwright:
        context = _launch_persistent_context(playwright, profile_dir)
        page = context.pages[0] if context.pages else context.new_page()
        page.goto(PUBLISH_URL, wait_until="domcontentloaded", timeout=60_000)

        if not state_path.exists():
            log("首次运行：请在打开的浏览器中扫码登录小红书创作者平台。")
            input("登录完成并看到发布页面后，回到终端按 Enter 保存登录状态并继续...")
            context.storage_state(path=str(state_path))
            log(f"登录状态已保存到 {state_path}")
            page.goto(PUBLISH_URL, wait_until="domcontentloaded", timeout=60_000)

        log(f"上传图片：{image_path}")
        _upload_image(page, image_path)
        _fill_note(page, title, body)
        _set_content_source_statement(page)
        _verify_filled_note(page, title)
        _save_publish_state_screenshot(page)
        context.storage_state(path=str(state_path))

        log("已填写标题、正文、标签和内容来源声明。")
        log("已停在发布页面待你预览确认，脚本不会点击最终发布按钮。")
        if sys.stdin.isatty():
            try:
                input("确认后可手动发布；如需结束脚本，请回到终端按 Enter 关闭浏览器...")
            except EOFError:
                _wait_for_browser_close(page)
        else:
            log("当前是非交互运行；关闭浏览器窗口即可结束脚本。")
            _wait_for_browser_close(page)

        context.close()


def prepare_image(draft: dict, media_dir: Path) -> Path:
    image = draft.get("image") or {}
    image_url = str(image.get("image_url") or "").strip()
    if not image_url:
        raise ValueError("Draft must contain image.image_url so Xiaohongshu can show the edit form.")

    media_dir.mkdir(parents=True, exist_ok=True)
    suffix = Path(urlparse(image_url).path).suffix or ".jpg"
    image_path = media_dir / f"latest{suffix}"

    request = urllib.request.Request(
        image_url,
        headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131 Safari/537.36",
            "Referer": PEAPIX_URL,
        },
    )
    with urllib.request.urlopen(request, timeout=60) as response:
        image_path.write_bytes(response.read())
    return image_path


def _upload_image(page: Page, image_path: Path) -> None:
    page.wait_for_load_state("domcontentloaded")
    _dismiss_common_popups(page)
    _wait_for_upload_page_assets(page)
    _log_upload_page_state(page, "切换图文前")
    _select_image_publish_mode(page)
    _wait_for_upload_page_assets(page)
    _log_upload_page_state(page, "切换图文后")

    file_input = _find_image_file_input(page)
    if file_input is None:
        raise RuntimeError("Could not find the Xiaohongshu image upload field.")
    file_input.set_input_files(str(image_path), timeout=30_000)
    page.wait_for_timeout(3_000)
    _log_upload_page_state(page, "上传图片后")
    _advance_after_upload(page)

    _wait_until_publish_form_ready(page)


def _wait_for_browser_close(page: Page) -> None:
    log("当前没有可读取的终端输入；关闭浏览器窗口即可结束脚本。")
    while not page.is_closed():
        time.sleep(1)


def _log_upload_page_state(page: Page, label: str) -> None:
    for frame in page.frames:
        try:
            state = frame.evaluate(
                """
                () => {
                  const visible = (el) => {
                    const style = window.getComputedStyle(el);
                    const rect = el.getBoundingClientRect();
                    return style.visibility !== 'hidden' && style.display !== 'none' && rect.width > 0 && rect.height > 0;
                  };
                  const texts = Array.from(document.querySelectorAll('button, [role="tab"], [class*="tab"], a, span, div'))
                    .filter(visible)
                    .map((el) => (el.innerText || el.textContent || '').trim())
                    .filter((text) => text && text.length <= 40)
                    .slice(0, 80);
                  const inputs = Array.from(document.querySelectorAll('input[type="file"]')).map((input, index) => ({
                    index,
                    accept: input.getAttribute('accept') || '',
                    multiple: input.hasAttribute('multiple')
                  }));
                  const fields = Array.from(document.querySelectorAll('input, textarea, [contenteditable="true"]'))
                    .filter(visible)
                    .map((el, index) => ({
                      index,
                      tag: el.tagName.toLowerCase(),
                      type: el.getAttribute('type') || '',
                      placeholder: el.getAttribute('placeholder') || el.getAttribute('data-placeholder') || '',
                      aria: el.getAttribute('aria-label') || '',
                      className: el.className || '',
                      text: (el.innerText || el.value || '').trim().slice(0, 40)
                    }));
                  return { texts: [...new Set(texts)], inputs, fields };
                }
                """
            )
        except PlaywrightError:
            continue

        log(f"{label} frame={frame.url} 可见文本：{state['texts']}")
        log(f"{label} frame={frame.url} 文件输入框：{state['inputs']}")
        log(f"{label} frame={frame.url} 可填写字段：{state['fields']}")


def _wait_for_upload_page_assets(page: Page, timeout_seconds: int = 20) -> None:
    deadline = time.monotonic() + timeout_seconds
    while time.monotonic() < deadline:
        for frame in page.frames:
            try:
                text = frame.locator("body").inner_text(timeout=1_000)
                has_publish_tab = any(item in text for item in IMAGE_MODE_TEXTS)
                has_file_input = frame.locator('input[type="file"]').count() > 0
                if has_publish_tab or has_file_input:
                    return
            except PlaywrightError:
                continue
        page.wait_for_timeout(500)


def _select_image_publish_mode(page: Page) -> None:
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        for text in IMAGE_MODE_TEXTS:
            for frame in page.frames:
                try:
                    clicked = frame.evaluate(
                        """
                        (targetText) => {
                          const visible = (el) => {
                            const style = window.getComputedStyle(el);
                            const rect = el.getBoundingClientRect();
                            return style.visibility !== 'hidden' && style.display !== 'none' && rect.width > 0 && rect.height > 0;
                          };
                          const candidates = Array.from(document.querySelectorAll('button, [role="tab"], [class*="tab"], a, span, div'))
                            .filter(visible)
                            .filter((el) => ((el.innerText || el.textContent || '').trim() === targetText));
                          const candidate = candidates[candidates.length - 1];
                          if (!candidate) return false;
                          const clickable = candidate.closest('button, [role="tab"], a, [class*="tab"], [class*="item"], [class*="upload"]') || candidate;
                          clickable.click();
                          return true;
                        }
                        """,
                        text,
                    )
                    if clicked:
                        page.wait_for_timeout(1_000)
                        log(f"已切换到：{text}")
                        return
                except PlaywrightError:
                    continue
        page.wait_for_timeout(500)


def _find_image_file_input(page: Page) -> Locator | None:
    image_accept_tokens = ("image", ".jpg", ".jpeg", ".png", ".webp")
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        for frame in page.frames:
            file_inputs = frame.locator('input[type="file"]')
            for index in range(file_inputs.count()):
                item = file_inputs.nth(index)
                accept = (item.get_attribute("accept") or "").lower()
                if any(token in accept for token in image_accept_tokens):
                    log(f"使用图片上传框 frame={frame.url} index={index} accept={accept}")
                    return item

        page.wait_for_timeout(500)

    return None


def _advance_after_upload(page: Page) -> None:
    for _ in range(4):
        if _first_visible_in_page(page, TITLE_SELECTORS) and _first_visible_in_page(page, BODY_SELECTORS):
            return

        clicked = False
        for text in AFTER_UPLOAD_TEXTS:
            if _click_visible_text(page, text):
                log(f"上传后点击：{text}")
                clicked = True
                page.wait_for_timeout(3_000)
                _log_upload_page_state(page, f"点击{text}后")
                break

        if not clicked:
            page.wait_for_timeout(2_000)


def _click_visible_text(page: Page, text: str) -> bool:
    for frame in page.frames:
        locator = frame.get_by_text(text, exact=True)
        try:
            for index in range(locator.count() - 1, -1, -1):
                item = locator.nth(index)
                if item.is_visible(timeout=300):
                    item.click(timeout=1_000)
                    return True
        except PlaywrightError:
            pass

        try:
            locator = frame.get_by_text(text)
            for index in range(locator.count() - 1, -1, -1):
                item = locator.nth(index)
                if item.is_visible(timeout=300):
                    item.click(timeout=1_000)
                    return True
        except PlaywrightError:
            pass

        try:
            clicked = frame.evaluate(
                """
                (targetText) => {
                  const visible = (el) => {
                    const style = window.getComputedStyle(el);
                    const rect = el.getBoundingClientRect();
                    return style.visibility !== 'hidden' && style.display !== 'none' && rect.width > 0 && rect.height > 0;
                  };
                  const candidates = Array.from(document.querySelectorAll('button, [role="button"], a, span, div'))
                    .filter(visible)
                    .filter((el) => {
                      const text = (el.innerText || el.textContent || '').trim();
                      return text === targetText || text.includes(targetText);
                    });
                  const candidate = candidates
                    .sort((a, b) => a.getBoundingClientRect().top - b.getBoundingClientRect().top)
                    [candidates.length - 1];
                  if (!candidate) return false;
                  const clickable = candidate.closest('button, [role="button"], a, [class*="btn"], [class*="button"]') || candidate;
                  clickable.click();
                  return true;
                }
                """,
                text,
            )
            if clicked:
                return True
        except PlaywrightError:
            continue
    return False


def _fill_note(page: Page, title: str, body: str) -> None:
    page.wait_for_load_state("domcontentloaded")
    _dismiss_common_popups(page)
    _wait_until_publish_form_ready(page)

    title_field = _first_visible_in_page(page, TITLE_SELECTORS)
    if title_field is None:
        raise RuntimeError("Could not find the Xiaohongshu title field.")
    _set_text(title_field, title)

    body_field = _first_visible_in_page(page, BODY_SELECTORS)
    if body_field is None:
        raise RuntimeError("Could not find the Xiaohongshu body field.")
    _set_text(body_field, body)


def _verify_filled_note(page: Page, expected_title: str) -> None:
    title_field = _first_visible_in_page(page, TITLE_SELECTORS)
    body_field = _first_visible_in_page(page, BODY_SELECTORS)
    if title_field is None or body_field is None:
        raise RuntimeError("Could not verify Xiaohongshu draft fields after filling.")

    title_value = title_field.evaluate("(el) => el.value || el.innerText || el.textContent || ''").strip()
    body_value = body_field.evaluate("(el) => el.value || el.innerText || el.textContent || ''").strip()

    log(f"反读标题：{title_value}")
    log(f"反读正文长度：{len(body_value)}")

    if not title_value or expected_title not in title_value:
        raise RuntimeError("Xiaohongshu title was not filled correctly.")
    if not body_value:
        raise RuntimeError("Xiaohongshu body was not filled correctly.")


def _save_publish_state_screenshot(page: Page) -> None:
    path = Path("storage/last_publish_state.png")
    path.parent.mkdir(parents=True, exist_ok=True)
    page.screenshot(path=str(path), full_page=True)
    log(f"已保存页面截图：{path}")


def _set_content_source_statement(page: Page) -> None:
    page.wait_for_timeout(1_000)
    if not _click_text_with_scroll(page, "添加内容类型声明"):
        raise RuntimeError("Could not open Xiaohongshu content type declaration menu.")
    log("已打开：添加内容类型声明")
    page.wait_for_timeout(500)
    if not _click_text_with_scroll(page, "内容来源声明"):
        raise RuntimeError("Could not open Xiaohongshu content source declaration submenu.")
    log("已打开：内容来源声明")
    page.wait_for_timeout(500)
    if not _click_text_with_scroll(page, "来源转载"):
        raise RuntimeError("Could not select Xiaohongshu content source declaration: 来源转载.")
    page.wait_for_timeout(500)
    if not _fill_source_url_modal(page, SOURCE_DECLARATION_URL):
        raise RuntimeError("Could not fill Xiaohongshu source URL declaration.")
    log(f"已选择内容来源声明：来源转载，来源网址：{SOURCE_DECLARATION_URL}")


def _fill_source_url_modal(page: Page, source_url: str) -> bool:
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        for frame in page.frames:
            try:
                filled = frame.evaluate(
                    """
                    (sourceUrl) => {
                      const visible = (el) => {
                        const style = window.getComputedStyle(el);
                        const rect = el.getBoundingClientRect();
                        return style.visibility !== 'hidden' && style.display !== 'none' && rect.width > 0 && rect.height > 0;
                      };
                      const inputs = Array.from(document.querySelectorAll('input'))
                        .filter(visible)
                        .filter((input) => input.type !== 'file')
                        .sort((a, b) => b.getBoundingClientRect().top - a.getBoundingClientRect().top);
                      const input = inputs.find((el) => {
                        const placeholder = el.getAttribute('placeholder') || '';
                        return placeholder.includes('媒体') || placeholder.includes('来源') || !el.value;
                      }) || inputs[0];
                      if (!input) return false;
                      input.focus();
                      input.value = sourceUrl;
                      input.dispatchEvent(new Event('input', { bubbles: true }));
                      input.dispatchEvent(new Event('change', { bubbles: true }));
                      return true;
                    }
                    """,
                    source_url,
                )
                if filled:
                    page.wait_for_timeout(300)
                    if _click_visible_text(page, "确认"):
                        return True
            except PlaywrightError:
                continue
        page.wait_for_timeout(300)
    return False


def _click_text_with_scroll(page: Page, text: str, attempts: int = 8) -> bool:
    for _ in range(attempts):
        if _click_visible_text(page, text):
            return True
        _scroll_page_down(page)
        page.wait_for_timeout(400)
    return False


def _scroll_page_down(page: Page) -> None:
    try:
        page.mouse.wheel(0, 700)
    except PlaywrightError:
        pass

    for frame in page.frames:
        try:
            frame.evaluate(
                """
                () => {
                  window.scrollBy(0, 700);
                  for (const el of Array.from(document.querySelectorAll('*'))) {
                    if (el.scrollHeight > el.clientHeight + 20) {
                      el.scrollTop = Math.min(el.scrollTop + 700, el.scrollHeight);
                    }
                  }
                }
                """
            )
        except PlaywrightError:
            continue


def _page_has_text(page: Page, text: str) -> bool:
    for frame in page.frames:
        try:
            found = frame.evaluate(
                """
                (targetText) => Array.from(document.querySelectorAll('body *'))
                  .some((el) => ((el.innerText || el.textContent || '').trim() === targetText))
                """,
                text,
            )
            if found:
                return True
        except PlaywrightError:
            continue
    return False


def _wait_until_publish_form_ready(page: Page) -> None:
    deadline = time.monotonic() + 10 * 60
    while time.monotonic() < deadline:
        if _first_visible_in_page(page, TITLE_SELECTORS) and _first_visible_in_page(page, BODY_SELECTORS):
            return
        page.wait_for_timeout(1_000)

    raise RuntimeError("Timed out waiting for Xiaohongshu title and body fields.")


def _wait_for_login_and_save(page: Page, context, state_path: Path, timeout_seconds: int = 600) -> bool:
    deadline = time.monotonic() + timeout_seconds
    while time.monotonic() < deadline:
        if page.is_closed():
            return False

        try:
            if not (_first_visible_in_page(page, TITLE_SELECTORS) and _first_visible_in_page(page, BODY_SELECTORS)):
                page.wait_for_timeout(2_000)
                context.storage_state(path=str(state_path))
                continue
            context.storage_state(path=str(state_path))
            return True
        except PlaywrightTimeoutError:
            context.storage_state(path=str(state_path))
        except PlaywrightError:
            return False

    return False


def _first_visible_in_page(page: Page, selectors: list[str]) -> Locator | None:
    for frame in page.frames:
        item = _first_visible(frame, selectors)
        if item is not None:
            return item
    return None


def _first_visible(frame: Frame, selectors: list[str]) -> Locator | None:
    for selector in selectors:
        locator = frame.locator(selector)
        for index in range(locator.count()):
            item = locator.nth(index)
            try:
                if item.is_visible(timeout=1_000):
                    return item
            except PlaywrightTimeoutError:
                continue
    return None


def _set_text(locator: Locator, value: str) -> None:
    locator.scroll_into_view_if_needed()
    locator.click()
    tag_name = locator.evaluate("el => el.tagName.toLowerCase()")
    if tag_name in {"input", "textarea"}:
        locator.fill(value)
        return

    locator.press("Control+A")
    locator.press("Backspace")
    locator.type(value, delay=5)


def _dismiss_common_popups(page: Page) -> None:
    for text in ["我知道了", "知道了", "稍后再说", "取消"]:
        button = page.get_by_text(text, exact=True)
        try:
            if button.first.is_visible(timeout=500):
                button.first.click()
        except PlaywrightTimeoutError:
            pass


def main() -> None:
    parser = argparse.ArgumentParser(description="Fill a Xiaohongshu creator draft without publishing.")
    parser.add_argument("--login", action="store_true", help="Open Xiaohongshu login and save browser storage state only.")
    parser.add_argument("--draft", type=Path, default=DEFAULT_DRAFT_PATH, help="Path to drafts/latest.json.")
    parser.add_argument("--state", type=Path, default=DEFAULT_STATE_PATH, help="Path to save/load browser storage state.")
    parser.add_argument("--media-dir", type=Path, default=DEFAULT_MEDIA_DIR, help="Directory for downloaded draft images.")
    parser.add_argument("--profile-dir", type=Path, default=DEFAULT_PROFILE_DIR, help="Persistent browser profile directory.")
    args = parser.parse_args()

    if args.login:
        login(args.state, args.profile_dir)
        return

    publish_dry_run(args.draft, args.state, args.media_dir, args.profile_dir)


if __name__ == "__main__":
    main()
