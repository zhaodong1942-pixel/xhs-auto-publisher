from __future__ import annotations

import re
from urllib.parse import urljoin

from playwright.async_api import async_playwright


BASE_URL = "https://peapix.com/bing/cn"
DATE_RE = re.compile(r"\b(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]* \d{2}, \d{4}\b")


async def scrape_today_bing_image() -> dict:
    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch(headless=True)
        page = await browser.new_page()
        try:
            await page.goto(BASE_URL, wait_until="domcontentloaded", timeout=60_000)
            await page.wait_for_load_state("networkidle", timeout=30_000)
            entry = await _extract_first_listing_entry(page)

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


async def _extract_first_listing_entry(page) -> dict:
    data = await page.evaluate(
        """
        () => {
          const datePattern = /\\b(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]* \\d{2}, \\d{4}\\b/;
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
          const titleIndex = anchors.findIndex((a) => {
            if (!a.text || ignored.has(a.text)) return false;
            if (/^\\d{4}$/.test(a.text) || /^\\d+$/.test(a.text)) return false;
            return isImageEntry(a.href);
          });

          const titleLink = titleIndex >= 0 ? anchors[titleIndex] : null;
          const imageLink = anchors
            .slice(0, Math.max(titleIndex, 0))
            .reverse()
            .find((a) => isImageEntry(a.href) && a.image) || {};
          const pageText = document.body.innerText || '';
          const date = titleLink?.parentElement?.innerText?.match(datePattern)?.[0]
            || pageText.match(datePattern)?.[0]
            || '';
          const tagLinks = titleIndex > 0
            ? anchors.slice(Math.max(0, titleIndex - 8), titleIndex).filter((a) => a.text && /\\/bing\\/tags\\//.test(pathOf(a.href)))
            : [];

          return {
            title: titleLink?.text || '',
            date,
            detail_url: titleLink?.href || '',
            image_url: imageLink.image || '',
            tags: [...new Set(tagLinks.map((a) => a.text).filter(Boolean))].slice(0, 8)
          };
        }
        """
    )

    data["detail_url"] = urljoin(BASE_URL, data.get("detail_url") or "")
    data["image_url"] = urljoin(BASE_URL, data.get("image_url") or "")
    data["tags"] = [tag.strip() for tag in data.get("tags", []) if tag.strip()]

    if not data.get("title"):
        raise RuntimeError("Could not find today's Bing image title on Peapix.")
    if not DATE_RE.search(data.get("date", "")):
        data["date"] = ""

    return data


async def _extract_detail_data(page) -> dict:
    data = await page.evaluate(
        """
        () => {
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

          return {
            title: textOf(document.querySelector('h1')),
            title_content: textOf(article?.querySelector('h3')),
            description,
            credit: textOf(Array.from(document.querySelectorAll('p')).find((el) => textOf(el).startsWith('©'))),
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
