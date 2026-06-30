#!/usr/bin/env python3
"""Fetch major global news from the past 24 hours and email a daily digest."""

from __future__ import annotations

import email.utils
import html
import json
import os
import re
import smtplib
import ssl
import sys
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from typing import Iterable

RECIPIENT_EMAIL = os.environ.get("DIGEST_TO", "Edward.Zhangyuan@gmail.com")
FROM_EMAIL = os.environ.get("DIGEST_FROM", "Global News Digest <onboarding@resend.dev>")
HOURS_LOOKBACK = int(os.environ.get("NEWS_HOURS", "24"))
MAX_ARTICLES = int(os.environ.get("MAX_ARTICLES", "20"))

RSS_FEEDS = [
    ("BBC World", "https://feeds.bbci.co.uk/news/world/rss.xml"),
    ("The Guardian World", "https://www.theguardian.com/world/rss"),
    ("NY Times World", "https://rss.nytimes.com/services/xml/rss/nyt/World.xml"),
    ("Al Jazeera", "https://www.aljazeera.com/xml/rss/all.xml"),
    ("NPR World", "https://feeds.npr.org/1004/rss.xml"),
    ("DW World", "https://rss.dw.com/rdf/rss-en-world"),
]

USER_AGENT = "DailyGlobalNewsDigest/1.0 (+https://github.com/EdHK2024/Doctor-of-fintech)"


@dataclass(frozen=True)
class Article:
    title: str
    link: str
    source: str
    published: datetime | None
    summary: str


def fetch_url(url: str, timeout: int = 20) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return response.read()


def parse_rss_date(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        parsed = email.utils.parsedate_to_datetime(value)
        if parsed.tzinfo is None:
            return parsed.replace(tzinfo=timezone.utc)
        return parsed.astimezone(timezone.utc)
    except (TypeError, ValueError, OverflowError):
        return None


def element_text(node: ET.Element | None) -> str:
    if node is None:
        return ""
    text = "".join(node.itertext())
    return re.sub(r"\s+", " ", text).strip()


def strip_html(text: str) -> str:
    cleaned = re.sub(r"<[^>]+>", " ", text)
    return re.sub(r"\s+", " ", html.unescape(cleaned)).strip()


def normalize_title(title: str) -> str:
    lowered = title.lower()
    lowered = re.sub(r"[^\w\s]", "", lowered)
    return re.sub(r"\s+", " ", lowered).strip()


def parse_rss_feed(source: str, xml_bytes: bytes) -> list[Article]:
    root = ET.fromstring(xml_bytes)
    channel = root.find("channel")
    items: Iterable[ET.Element]
    if channel is not None:
        items = channel.findall("item")
    else:
        atom_ns = {"atom": "http://www.w3.org/2005/Atom"}
        items = root.findall("atom:entry", atom_ns) or root.findall("entry")

    articles: list[Article] = []
    for item in items:
        title = element_text(item.find("title"))
        link_node = item.find("link")
        if link_node is not None and link_node.get("href"):
            link = link_node.get("href", "")
        else:
            link = element_text(link_node)

        if not title or not link:
            continue

        published = parse_rss_date(element_text(item.find("pubDate")))
        if published is None:
            published = parse_rss_date(element_text(item.find("updated")))

        summary = strip_html(
            element_text(item.find("description"))
            or element_text(item.find("summary"))
            or element_text(item.find("{http://purl.org/rss/1.0/modules/content/}encoded"))
        )

        articles.append(
            Article(
                title=title,
                link=link,
                source=source,
                published=published,
                summary=summary[:280],
            )
        )
    return articles


def collect_articles(cutoff: datetime) -> list[Article]:
    seen_titles: set[str] = set()
    collected: list[Article] = []

    for source, feed_url in RSS_FEEDS:
        try:
            xml_bytes = fetch_url(feed_url)
            articles = parse_rss_feed(source, xml_bytes)
        except (urllib.error.URLError, ET.ParseError, TimeoutError) as exc:
            print(f"Warning: failed to fetch {source}: {exc}", file=sys.stderr)
            continue

        for article in articles:
            if article.published and article.published < cutoff:
                continue

            key = normalize_title(article.title)
            if not key or key in seen_titles:
                continue

            seen_titles.add(key)
            collected.append(article)

    collected.sort(
        key=lambda article: article.published or datetime.min.replace(tzinfo=timezone.utc),
        reverse=True,
    )
    return collected[:MAX_ARTICLES]


def build_html_digest(articles: list[Article], generated_at: datetime) -> str:
    date_label = generated_at.strftime("%A, %B %d, %Y")
    if not articles:
        body = "<p>No major global headlines were found in the last 24 hours.</p>"
    else:
        items = []
        for index, article in enumerate(articles, start=1):
            published = (
                article.published.astimezone(timezone.utc).strftime("%b %d, %Y %H:%M UTC")
                if article.published
                else "Recently"
            )
            summary = (
                f'<p style="margin:8px 0 0;color:#444;">{html.escape(article.summary)}</p>'
                if article.summary
                else ""
            )
            items.append(
                f"""
                <li style="margin-bottom:18px;">
                  <strong>{index}. {html.escape(article.title)}</strong><br>
                  <span style="color:#666;font-size:13px;">{html.escape(article.source)} · {published}</span>
                  {summary}
                  <div><a href="{html.escape(article.link)}">Read more</a></div>
                </li>
                """
            )
        body = "<ol>" + "".join(items) + "</ol>"

    return f"""
    <html>
      <body style="font-family:Arial,Helvetica,sans-serif;line-height:1.5;color:#111;max-width:760px;margin:0 auto;padding:24px;">
        <h1 style="margin-bottom:4px;">Major Global News</h1>
        <p style="color:#666;margin-top:0;">Past 24 hours · {date_label}</p>
        {body}
        <hr style="border:none;border-top:1px solid #ddd;margin:28px 0;">
        <p style="color:#888;font-size:12px;">
          Automated daily digest from BBC, The Guardian, NY Times, Al Jazeera, NPR, and DW.
        </p>
      </body>
    </html>
    """


def build_text_digest(articles: list[Article], generated_at: datetime) -> str:
    lines = [
        "Major Global News",
        f"Past 24 hours · {generated_at.strftime('%A, %B %d, %Y')}",
        "",
    ]
    if not articles:
        lines.append("No major global headlines were found in the last 24 hours.")
    else:
        for index, article in enumerate(articles, start=1):
            published = (
                article.published.astimezone(timezone.utc).strftime("%b %d, %Y %H:%M UTC")
                if article.published
                else "Recently"
            )
            lines.append(f"{index}. {article.title}")
            lines.append(f"   {article.source} · {published}")
            if article.summary:
                lines.append(f"   {article.summary}")
            lines.append(f"   {article.link}")
            lines.append("")
    return "\n".join(lines)


def send_via_resend(subject: str, html_body: str, text_body: str) -> None:
    api_key = os.environ["RESEND_API_KEY"]
    payload = {
        "from": FROM_EMAIL,
        "to": [RECIPIENT_EMAIL],
        "subject": subject,
        "html": html_body,
        "text": text_body,
    }
    request = urllib.request.Request(
        "https://api.resend.com/emails",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "User-Agent": USER_AGENT,
        },
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        result = json.loads(response.read().decode("utf-8"))
    print(f"Resend response: {result}")


def send_via_smtp(subject: str, html_body: str, text_body: str) -> None:
    host = os.environ.get("SMTP_HOST", "smtp.gmail.com")
    port = int(os.environ.get("SMTP_PORT", "587"))
    username = os.environ["SMTP_USERNAME"]
    password = os.environ["SMTP_PASSWORD"]
    use_ssl = os.environ.get("SMTP_SECURE", "false").lower() == "true"

    message = MIMEMultipart("alternative")
    message["Subject"] = subject
    message["From"] = FROM_EMAIL
    message["To"] = RECIPIENT_EMAIL
    message.attach(MIMEText(text_body, "plain", "utf-8"))
    message.attach(MIMEText(html_body, "html", "utf-8"))

    if use_ssl:
        context = ssl.create_default_context()
        with smtplib.SMTP_SSL(host, port, context=context) as server:
            server.login(username, password)
            server.sendmail(FROM_EMAIL, [RECIPIENT_EMAIL], message.as_string())
    else:
        context = ssl.create_default_context()
        with smtplib.SMTP(host, port) as server:
            server.starttls(context=context)
            server.login(username, password)
            server.sendmail(FROM_EMAIL, [RECIPIENT_EMAIL], message.as_string())


def send_digest(subject: str, html_body: str, text_body: str) -> None:
    if os.environ.get("RESEND_API_KEY"):
        send_via_resend(subject, html_body, text_body)
        return
    if os.environ.get("SMTP_USERNAME") and os.environ.get("SMTP_PASSWORD"):
        send_via_smtp(subject, html_body, text_body)
        return
    raise RuntimeError(
        "No email credentials configured. Set RESEND_API_KEY or SMTP_USERNAME/SMTP_PASSWORD."
    )


def main() -> int:
    dry_run = "--dry-run" in sys.argv
    now = datetime.now(timezone.utc)
    cutoff = now - timedelta(hours=HOURS_LOOKBACK)
    articles = collect_articles(cutoff)

    subject = f"Major Global News · {now.strftime('%b %d, %Y')}"
    html_body = build_html_digest(articles, now)
    text_body = build_text_digest(articles, now)

    print(f"Collected {len(articles)} articles from the past {HOURS_LOOKBACK} hours.")
    if dry_run:
        print(text_body)
        return 0

    send_digest(subject, html_body, text_body)
    print(f"Digest sent to {RECIPIENT_EMAIL}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
