import html
from datetime import datetime, timezone
from typing import List, Dict, Any
from dateutil import parser as date_parser


def format_rfc822(date_str: str) -> str:
    """Format date to RFC 822 standard for RSS feeds."""
    try:
        dt = date_parser.parse(date_str)
        if not dt.tzinfo:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.strftime("%a, %d %b %Y %H:%M:%S %z")
    except Exception:
        return datetime.now(timezone.utc).strftime("%a, %d %b %Y %H:%M:%S %z")


def generate_rss_xml(
    feed_title: str,
    feed_description: str,
    feed_link: str,
    articles: List[Dict[str, Any]],
) -> str:
    """Generate clean RSS 2.0 XML containing only curated high-quality articles."""
    build_date = datetime.now(timezone.utc).strftime("%a, %d %b %Y %H:%M:%S %z")

    items_xml = []
    seen_titles = set()

    for art in articles:
        raw_title = (art.get("title") or "无标题").strip()
        if raw_title in seen_titles:
            continue
        seen_titles.add(raw_title)

        title = html.escape(raw_title)
        link = html.escape(art.get("link", ""))
        guid = html.escape(art.get("id", link))
        author = html.escape(art.get("author", "AI Curator"))
        pub_date = format_rfc822(art.get("pub_date", art.get("created_at", "")))
        original_content = art.get("original_content", "")

        item_str = f"""
    <item>
        <title>{title}</title>
        <link>{link}</link>
        <guid isPermaLink="false">{guid}</guid>
        <pubDate>{pub_date}</pubDate>
        <author>{author}</author>
        <description><![CDATA[{original_content}]]></description>
    </item>"""
        items_xml.append(item_str)

    xml_content = f"""<?xml version="1.0" encoding="UTF-8" ?>
<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">
<channel>
    <title>{html.escape(feed_title)}</title>
    <link>{html.escape(feed_link)}</link>
    <description>{html.escape(feed_description)}</description>
    <lastBuildDate>{build_date}</lastBuildDate>
    <generator>RSS AI Curator (Gemini Decision 2)</generator>
    {''.join(items_xml)}
</channel>
</rss>
"""
    return xml_content.strip()
