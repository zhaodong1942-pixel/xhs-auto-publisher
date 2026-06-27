from __future__ import annotations

import re
from datetime import date, datetime
from urllib.parse import urljoin

from playwright.async_api import async_playwright

try:
    from .browser_config import resolve_chrome_executable
except ImportError:
    from browser_config import resolve_chrome_executable


BASE_URL = "https://peapix.com/bing/cn"
DATE_RE = re.compile(r"\b(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]* \d{1,2}, \d{4}\b")


async def scrape_bing_image(target_date: date | None = None) -> dict:
    async with async_playwright() as playwright:
        executable_path = resolve_chrome_executable()
        launch_options = {"headless": True}
        if executable_path:
            launch_options["executable_path"] = executable_path
        browser = await playwright.chromium.launch(**launch_options)
        page = await browser.new_page()
        try:
            entry = await _load_latest_entry(page) if target_date is None else await _load_archive_entry(page, target_date)

            if entry["detail_url"]:
                detail_page = await browser.new_page()
                try:
                    await detail_page.goto(entry["detail_url"], wait_until="domcontentloaded", timeout=60_000)
                    await detail_page.wait_for_load_state("networkidle", timeout=30_000)
                    detail = await _extract_detail_data(detail_page)
                    for key, value in detail.items():
                        if value:
                            entry[key] = value
                finally:
                    await detail_page.close()

            if not entry.get("image_url"):
                raise RuntimeError("Could not find an image URL on Peapix.")

            return entry
        finally:
            await browser.close()


async def scrape_today_bing_image() -> dict:
    return await scrape_bing_image()


def parse_peapix_date(value: str) -> date | None:
    if not value:
        return None

    english_match = DATE_RE.search(value)
    if english_match:
        return datetime.strptime(english_match.group(0), "%B %d, %Y").date()

    chinese_match = re.search(r"(\d{4})年(\d{1,2})月(\d{1,2})日", value)
    if chinese_match:
        year, month, day = (int(part) for part in chinese_match.groups())
        return date(year, month, day)

    month_day_match = re.search(r"(\d{1,2})月(\d{1,2})日", value)
    if month_day_match:
        return None

    return None


def select_entry_by_date(entries: list[dict], target_date: date) -> dict | None:
    for entry in entries:
        if parse_peapix_date(entry.get("date", "")) == target_date:
            return entry
    return None


async def _load_latest_entry(page) -> dict:
    await page.goto(BASE_URL, wait_until="domcontentloaded", timeout=60_000)
    await page.wait_for_load_state("networkidle", timeout=30_000)
    entries = await _extract_latest_listing_entries(page)
    if not entries:
        raise RuntimeError("Could not find any Bing image entries on Peapix.")
    return entries[0]


async def _load_archive_entry(page, target_date: date) -> dict:
    archive_url = f"{BASE_URL}/{target_date.year}/{target_date.month:02d}"
    await page.goto(archive_url, wait_until="domcontentloaded", timeout=60_000)
    await page.wait_for_load_state("networkidle", timeout=30_000)
    entry = await _extract_archive_entry(page, target_date)
    if not entry:
        raise RuntimeError(f"Could not find a Peapix Bing image for {target_date.isoformat()}.")
    return entry


async def _extract_latest_listing_entries(page) -> list[dict]:
    payload = await page.evaluate(
        """
        () => {
          const ignored = new Set([
            'Peapix', 'Bing Gallery', 'Spotlight Gallery', 'Collections', 'Home',
            'Australia', 'Canada', 'China', 'Germany', 'France', 'India', 'Japan',
            'Spain', 'United Kingdom', 'United States', 'Italy', 'Brazil'
          ]);

          const anchors = Array.from(document.querySelectorAll('a')).map((a) => ({
            text: (a.innerText || a.textContent || '').trim(),
            href: a.href,
            image: a.querySelector('img')?.currentSrc || a.querySelector('img')?.src || ''
          }));

          const pathOf = (href) => {
            try {
              return new URL(href, document.baseURI).pathname;
            } catch {
              return '';
            }
          };
          const isImageEntry = (href) => /\\/bing\\/\\d+\\/?$/.test(pathOf(href));
          const titleIndexes = anchors.flatMap((a, index) => {
            if (!a.text || ignored.has(a.text)) return [];
            if (/^\\d{4}$/.test(a.text) || /^\\d+$/.test(a.text)) return [];
            return isImageEntry(a.href) ? [index] : [];
          });

          return titleIndexes.map((titleIndex, listIndex) => {
            const titleLink = anchors[titleIndex];
            const previousTitleIndex = listIndex > 0 ? titleIndexes[listIndex - 1] : -1;
            const nearbyAnchors = anchors.slice(previousTitleIndex + 1, titleIndex);
            const imageLink = nearbyAnchors
              .slice()
              .reverse()
              .find((a) => isImageEntry(a.href) && a.image) || {};
            const tagLinks = nearbyAnchors.filter((a) => a.text && /\\/bing\\/tags\\//.test(pathOf(a.href)));

            return {
              title: titleLink?.text || '',
              date: '',
              detail_url: titleLink?.href || '',
              image_url: imageLink.image || '',
              tags: [...new Set(tagLinks.map((a) => a.text).filter(Boolean))].slice(0, 8)
            };
          });
        }
        """
    )

    entries = []
    for data in payload:
        data["detail_url"] = urljoin(BASE_URL, data.get("detail_url") or "")
        data["image_url"] = urljoin(BASE_URL, data.get("image_url") or "")
        data["tags"] = [tag.strip() for tag in data.get("tags", []) if tag.strip()]
        if data.get("title"):
            entries.append(data)
    return entries


async def _extract_archive_entry(page, target_date: date) -> dict | None:
    english_day_label = target_date.strftime("%B %d")
    chinese_day_label = f"{target_date.month}月{target_date.day}日"
    data = await page.evaluate(
        """
        ({ englishDayLabel, chineseDayLabel }) => {
          const ignored = new Set([
            'Peapix', 'Bing Gallery', 'Spotlight Gallery', 'Collections', 'Home',
            'Australia', 'Canada', 'China', 'Germany', 'France', 'India', 'Japan',
            'Spain', 'United Kingdom', 'United States', 'Italy', 'Brazil'
          ]);

          const anchors = Array.from(document.querySelectorAll('a')).map((a) => ({
            text: (a.innerText || a.textContent || '').trim(),
            href: a.href,
            image: a.querySelector('img')?.currentSrc || a.querySelector('img')?.src || '',
            contextText: [
              a.parentElement?.innerText || '',
              a.parentElement?.parentElement?.innerText || '',
              a.parentElement?.parentElement?.parentElement?.innerText || ''
            ].join('\\n')
          }));

          const pathOf = (href) => {
            try {
              return new URL(href, document.baseURI).pathname;
            } catch {
              return '';
            }
          };
          const isImageEntry = (href) => /\\/bing\\/\\d+\\/?$/.test(pathOf(href));
          const match = anchors.find((a) => {
            if (!a.text || ignored.has(a.text)) return false;
            if (/^\\d{4}$/.test(a.text) || /^\\d+$/.test(a.text)) return false;
            if (!isImageEntry(a.href)) return false;
            return a.contextText.includes(englishDayLabel) || a.contextText.includes(chineseDayLabel);
          });

          if (!match) return null;

          return {
            title: match.text,
            date: englishDayLabel,
            detail_url: match.href || '',
            image_url: match.image || '',
            tags: []
          };
        }
        """,
        {
            "englishDayLabel": english_day_label,
            "chineseDayLabel": chinese_day_label,
        },
    )

    if not data:
        return None

    data["detail_url"] = urljoin(BASE_URL, data.get("detail_url") or "")
    data["image_url"] = urljoin(BASE_URL, data.get("image_url") or "")
    return data


async def _extract_detail_data(page) -> dict:
    data = await page.evaluate(
        """
        () => {
          const datePattern = /\\b(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]* \\d{1,2}, \\d{4}\\b/;
          const chineseDatePattern = /\\d{4}年\\d{1,2}月\\d{1,2}日/;
          const textOf = (el) => (el?.innerText || el?.textContent || '').trim();
          const images = Array.from(document.images)
            .map((img) => img.currentSrc || img.src)
            .filter(Boolean)
            .filter((src) => !/logo|avatar|icon/i.test(src));

          const download = Array.from(document.querySelectorAll('a'))
            .map((a) => a.href)
            .find((href) => /\\.(jpg|jpeg|png|webp)(\\?|$)/i.test(href));

          const article = Array.from(document.querySelectorAll('div.position-relative'))
            .find((el) => el.querySelector('h3') && el.querySelector('p'));
          const description = article
            ? Array.from(article.querySelectorAll('p')).map(textOf).filter(Boolean)
            : [];
          const tagList = document.querySelector('.tag-list:not(.mb-4)') || document.querySelector('.tag-list');
          const pageText = document.body.innerText || '';
          const englishDate = pageText.match(datePattern)?.[0] || '';
          const chineseDate = pageText.match(chineseDatePattern)?.[0] || '';

          return {
            title: textOf(document.querySelector('h1')),
            title_content: textOf(article?.querySelector('h3')),
            description,
            date: englishDate || chineseDate,
            credit: textOf(Array.from(document.querySelectorAll('p')).find((el) => textOf(el).startsWith('©') || textOf(el).startsWith('漏'))),
            tags: tagList
              ? Array.from(tagList.querySelectorAll('a')).map(textOf).filter(Boolean)
              : [],
            image_url: download || images.find((src) => /\\.(jpg|jpeg|png|webp)(\\?|$)/i.test(src)) || ''
          };
        }
        """
    )

    data["image_url"] = urljoin(page.url, data.get("image_url") or "") if data.get("image_url") else ""
    return data
