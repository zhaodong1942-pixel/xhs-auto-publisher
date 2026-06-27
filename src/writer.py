from __future__ import annotations


DEFAULT_TAGS = ["每日壁纸", "Bing每日一图", "治愈风景", "小众旅行", "审美积累"]
TAG_TRANSLATIONS = {
    "Beach": "海滩",
    "Sunrise": "日出",
    "Winter": "冬天",
    "Sunset": "日落",
    "Tree": "树",
    "Lake": "湖",
    "Water": "水",
    "Sky": "天空",
    "Nature": "自然",
    "Landscape": "景观",
    "Outdoor": "户外的",
    "Calm": "冷静的",
    "Red Sky At Morning": "清晨的红霞",
}


def build_xhs_note(image: dict) -> dict:
    title = image.get("title", "").strip()
    title_content = image.get("title_content", "").strip()
    description = [line.strip() for line in image.get("description", []) if line.strip()]
    source_tags = [tag.strip() for tag in image.get("tags", []) if tag.strip()]

    note_title = title_content or title or "今日 Bing 图片"
    body_lines = description or ([title] if title else ["今日 Bing 图片分享"])

    tags = _build_tags(source_tags)
    return {
        "title": note_title[:40],
        "body": "\n\n".join(body_lines),
        "tags": tags,
    }


def _build_tags(source_tags: list[str]) -> list[str]:
    normalized = []
    fallback = not source_tags
    for tag in source_tags or DEFAULT_TAGS:
        translated = TAG_TRANSLATIONS.get(tag, tag)
        cleaned = translated.replace(" ", "").replace("-", "")
        if cleaned and cleaned not in normalized:
            normalized.append(cleaned)
    limit = 10 if fallback else 13
    return [f"#{tag}" for tag in normalized[:limit]]
