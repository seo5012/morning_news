from datetime import datetime, timezone
from email.utils import format_datetime

from news_agent import (
    build_html,
    deduplicate,
    parse_rss,
    published_after,
    rank_news,
)


def test_parse_rss():
    xml = """
    <rss><channel>
      <item>
        <title>Fed keeps rates unchanged</title>
        <link>https://example.com/news</link>
        <description>&lt;p&gt;Markets react.&lt;/p&gt;</description>
        <pubDate>Fri, 28 Nov 2025 12:00:00 GMT</pubDate>
      </item>
    </channel></rss>
    """
    items = parse_rss(xml)
    assert len(items) == 1
    assert items[0]["title"] == "Fed keeps rates unchanged"


def test_deduplicate():
    items = [
        {"title": "Apple stock rises", "link": "1"},
        {"title": "Apple stock rises!", "link": "2"},
        {"title": "Oil prices fall", "link": "3"},
    ]
    result = deduplicate(items)
    assert len(result) == 2


def test_rank_news_prioritizes_market_keywords():
    items = [
        {"title": "Local weather", "description": "", "source": "example"},
        {"title": "Fed rate decision", "description": "stock market", "source": "example"},
    ]
    assert rank_news(items)[0]["title"] == "Fed rate decision"


def test_published_after():
    cutoff = datetime(2025, 11, 28, tzinfo=timezone.utc)
    item = {"pub_date": format_datetime(datetime(2025, 11, 28, 13, 0, tzinfo=timezone.utc))}
    assert published_after(item, cutoff)


def test_build_html():
    items = [{"title": "Fed & markets", "source": "example", "link": "https://example.com"}]
    output = build_html(items, "- Rates remain in focus", "무료 추출형 요약")
    assert "Fed &amp; markets" in output
    assert "Rates remain in focus" in output
