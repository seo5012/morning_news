import html
import os
import re
import sys
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.parse import urlparse

import requests
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

DEFAULT_FEEDS = [
    "https://feeds.finance.yahoo.com/rss/2.0/topstories",
    "https://news.google.com/rss/search?q=US+stock+market+when%3A1d&hl=en-US&gl=US&ceid=US%3Aen",
    "https://www.cnbc.com/id/100003114/device/rss/rss.html",
]



def configured_feeds():
    value = os.getenv("NEWS_FEEDS", "").strip()
    return [item.strip() for item in value.split(",") if item.strip()] if value else DEFAULT_FEEDS


def parse_rss(xml_text):
    root = ET.fromstring(xml_text)
    items = []
    for node in root.findall(".//item"):
        title = (node.findtext("title") or "").strip()
        link = (node.findtext("link") or "").strip()
        description = (node.findtext("description") or "").strip()
        pub_date = node.findtext("pubDate") or ""
        items.append({"title": title, "link": link, "description": description, "pub_date": pub_date})
    return items


def strip_text(value):
    value = re.sub(r"<[^>]+>", " ", value or "")
    return re.sub(r"\s+", " ", html.unescape(value)).strip()


def published_after(item, cutoff):
    try:
        published = parsedate_to_datetime(item["pub_date"])
        if published.tzinfo is None:
            published = published.replace(tzinfo=timezone.utc)
        return published >= cutoff
    except (TypeError, ValueError, OverflowError):
        return True


def collect_news(feeds, cutoff):
    collected = []
    for feed_url in feeds:
        try:
            response = requests.get(feed_url, timeout=15)
            response.raise_for_status()
            for item in parse_rss(response.text):
                if item["title"] and published_after(item, cutoff):
                    item["source"] = urlparse(feed_url).netloc.replace("www.", "")
                    item["description"] = strip_text(item["description"])
                    collected.append(item)
        except (requests.RequestException, ET.ParseError) as exc:
            print(f"[WARN] Feed failed: {feed_url}: {exc}", file=sys.stderr)
    return collected


def deduplicate(items):
    unique = {}
    for item in items:
        key = re.sub(r"[^a-z0-9가-힣]+", "", item["title"].lower())
        if key and key not in unique:
            unique[key] = item
    return list(unique.values())


def rank_news(items):
    keywords = (
        "fed", "rate", "inflation", "earnings", "revenue", "stock", "shares",
        "nasdaq", "dow", "s&p", "treasury", "oil", "jobs", "gdp",
    )

    def score(item):
        text = f"{item['title']} {item['description']}".lower()
        return sum(3 if word in item["title"].lower() else 1 for word in keywords if word in text)

    return sorted(items, key=score, reverse=True)


def extractive_summary(items, limit=8):
    lines = []
    for item in items[:limit]:
        summary = item["description"] or "원문을 확인해 주요 내용을 파악하세요."
        summary = summary[:220].rstrip()
        lines.append(f"- {item['title']} — {summary}")
    return "\n".join(lines)


def ollama_summary(items, limit=8):
    base_url = os.getenv("OLLAMA_BASE_URL", "").rstrip("/")
    model = os.getenv("OLLAMA_MODEL", "llama3.2:3b")
    if not base_url:
        return None

    news_text = "\n".join(
        f"{i + 1}. {item['title']} {item['description']}" for i, item in enumerate(items[:limit])
    )
    prompt = (
        "다음은 미국 증시 관련 최신 뉴스 목록이다. 한국 독자를 위해 제목과 공통 맥락을 "
        "반영한 핵심 포인트 8개 이내로 한국어로 요약해라. 추측하지 말고 각 항목은 "
        "한 문장으로 작성하며 종목/지수가 명확한 항목은 포함해라.\n\n" + news_text
    )
    try:
        response = requests.post(
            f"{base_url}/api/generate",
            json={"model": model, "prompt": prompt, "stream": False},
            timeout=60,
        )
        response.raise_for_status()
        text = response.json().get("response", "").strip()
        return text or None
    except requests.RequestException:
        return None


def summarize(items):
    ai_summary = ollama_summary(items)
    if ai_summary:
        return ai_summary, "Ollama local AI"
    return extractive_summary(items), "무료 추출형 요약"


def escape(text):
    return html.escape(text or "", quote=True)


def build_html(items, summary, method):
    date_text = datetime.now().strftime("%Y년 %m월 %d일")
    lines = [
        "<ul>",
        *[
            f"<li><strong>{escape(item['title'])}</strong>"
            f" <small>{escape(item['source'])}</small>"
            f"<br><a href='{escape(item['link'])}'>기사 열기</a></li>"
            for item in items[:10]
        ],
        "</ul>",
    ]
    summary_html = "".join(
        f"<li>{escape(line[2:] if line.startswith('- ') else line)}</li>"
        for line in summary.splitlines()
        if line.strip()
    )
    return (
        "<html><body>"
        f"<h1>아침 미장 브리핑 — {date_text}</h1>"
        f"<p><b>요약 방식:</b> {escape(method)}</p>"
        "<h2>핵심 요약</h2>"
        f"<ol>{summary_html}</ol>"
        "<h2>오늘 확인할 주요 뉴스</h2>"
        f"{''.join(lines)}"
        "<hr><p>출처 RSS를 통해 수집한 자동 브리핑입니다.</p>"
        "</body></html>"
    )


async def send_via_mcp(subject, body):
    server = StdioServerParameters(
        command=sys.executable,
        args=["email_mcp_server.py"],
        env=os.environ.copy(),
    )
    async with stdio_client(server) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            result = await session.call_tool(
                "send_email",
                {"subject": subject, "html_body": body},
            )
            return str(result.content[0].text)


def run():
    cutoff = datetime.now(timezone.utc) - timedelta(hours=24)
    items = rank_news(deduplicate(collect_news(configured_feeds(), cutoff)))
    if not items:
        raise RuntimeError("No recent market news was collected")

    summary, method = summarize(items)
    subject = f"[아침 미장 브리핑] {datetime.now().strftime('%Y-%m-%d')}"
    body = build_html(items, summary, method)

    output_dir = Path("output")
    output_dir.mkdir(exist_ok=True)
    (output_dir / "latest.html").write_text(body, encoding="utf-8")

    import asyncio
    print(asyncio.run(send_via_mcp(subject, body)))


if __name__ == "__main__":
    run()
