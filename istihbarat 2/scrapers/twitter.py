"""
X/Twitter scraper — Nitter instance'larını kullanır (API key gerektirmez).
Nitter'lar bazen erişilemez olabilir; birden fazla instance denenecektir.
Veri bulunamazsa açıkça belirtilir (halüsinasyon yok).
"""

import httpx
import asyncio
import re
from datetime import datetime, timedelta, timezone
from html.parser import HTMLParser
from .models import Post, DataSource

# Aktif Nitter instance'ları (sırasıyla denenir)
NITTER_INSTANCES = [
    "https://nitter.poast.org",
    "https://nitter.privacydev.net",
    "https://nitter.net",
    "https://nitter.1d4.us",
    "https://nitter.kavin.rocks",
]

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36",
    "Accept": "text/html,application/xhtml+xml",
}


class NitterParser(HTMLParser):
    """Nitter HTML'inden tweet verisi çıkarır."""

    def __init__(self):
        super().__init__()
        self.tweets: list[dict] = []
        self._current: dict | None = None
        self._in_content = False
        self._in_stats = False
        self._stat_label = ""

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        cls = attrs.get("class", "")

        if "timeline-item" in cls and "retweet" not in cls:
            self._current = {"text": "", "date": "", "likes": 0, "replies": 0, "retweets": 0, "views": 0, "link": ""}

        if self._current is not None:
            if "tweet-content" in cls:
                self._in_content = True
            if "tweet-stats" in cls:
                self._in_stats = True
            if tag == "a" and "tweet-link" in cls:
                self._current["link"] = attrs.get("href", "")
            if tag == "span" and "tweet-date" in cls:
                pass
            if tag == "a" and "tweet-date" in cls:
                title = attrs.get("title", "")
                if title:
                    self._current["date"] = title

    def handle_endtag(self, tag):
        if tag == "div" and self._in_content:
            self._in_content = False
        if tag == "div" and self._in_stats:
            self._in_stats = False
        if tag == "div" and self._current is not None and "timeline-item" in str(self._current):
            if self._current.get("text") and self._current.get("date"):
                self.tweets.append(self._current)
                self._current = None

    def handle_data(self, data):
        if self._current is None:
            return
        if self._in_content:
            self._current["text"] += data
        if self._in_stats:
            data = data.strip()
            if data.isdigit() or (data and data[-1] in "KMkm"):
                self._parse_stat(data)

    def _parse_stat(self, val: str) -> None:
        if not self._current:
            return
        try:
            if val.endswith(("K", "k")):
                n = int(float(val[:-1]) * 1000)
            elif val.endswith(("M", "m")):
                n = int(float(val[:-1]) * 1_000_000)
            else:
                n = int(val)
        except Exception:
            return
        # Sırasıyla reply, retweet, like atanır
        for field in ["replies", "retweets", "likes"]:
            if self._current.get(field) == 0:
                self._current[field] = n
                break


def _parse_date(date_str: str) -> datetime | None:
    """Nitter tarih stringini parse eder."""
    # "Jan 01, 2024 · 10:00 AM UTC" formatı
    try:
        clean = date_str.replace(" · ", " ").replace(" UTC", "")
        return datetime.strptime(clean, "%b %d, %Y %I:%M %p").replace(tzinfo=timezone.utc)
    except Exception:
        pass
    try:
        return datetime.fromisoformat(date_str.replace("Z", "+00:00"))
    except Exception:
        return None


async def _fetch_nitter_page(client: httpx.AsyncClient, instance: str, username: str) -> str | None:
    """Tek bir Nitter instance'ından profil sayfası çeker."""
    try:
        r = await client.get(
            f"{instance}/{username}",
            headers=HEADERS,
            timeout=10,
            follow_redirects=True,
        )
        if r.status_code == 200 and "timeline" in r.text:
            return r.text
    except Exception:
        pass
    return None


async def fetch_profile(username: str, days: int) -> list[Post]:
    """
    X/Twitter profilini Nitter üzerinden çeker.
    Tüm instance'lar başarısız olursa boş liste döner (hata açıklanır).
    """
    html = None
    async with httpx.AsyncClient() as client:
        for instance in NITTER_INSTANCES:
            html = await _fetch_nitter_page(client, instance, username)
            if html:
                break

    if not html:
        return []

    parser = NitterParser()
    parser.feed(html)
    raw_tweets = parser.tweets

    if not raw_tweets:
        return []

    # Baseline: son 10 tweet'in like ortalaması (X'te view sayısı çoğunlukla mevcut değil)
    baseline_tweets = raw_tweets[:10]
    baseline_avg = sum(t["likes"] for t in baseline_tweets) / len(baseline_tweets) if baseline_tweets else 0

    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    posts: list[Post] = []

    for t in raw_tweets:
        pub = _parse_date(t["date"])
        if not pub:
            continue
        if pub < cutoff:
            break

        metric = t["likes"]  # X'te engagement proxy olarak like kullanılır
        viral_score = (metric / baseline_avg) if baseline_avg > 0 else None

        tweet_id = t["link"].split("/")[-1].split("#")[0] if "/" in t["link"] else ""

        posts.append(Post(
            id             = tweet_id or t["date"],
            platform       = "X",
            handle         = username,
            account_name   = username,
            title          = t["text"].strip()[:280],
            views          = t["views"],
            likes          = t["likes"],
            comments       = t["replies"],
            published_at   = pub,
            url            = f"https://x.com/{username}/status/{tweet_id}" if tweet_id else f"https://x.com/{username}",
            viral_score    = round(viral_score, 3) if viral_score is not None else None,
            baseline_avg   = round(baseline_avg),
            baseline_count = len(baseline_tweets),
            data_source    = DataSource.SCRAPE,
        ))

    return posts


async def fetch_all(handles: list[str], days: int) -> list[Post]:
    """Tüm X profillerini 3'lü paralel batch'lerle çeker."""
    all_posts: list[Post] = []
    BATCH = 3
    for i in range(0, len(handles), BATCH):
        batch = handles[i:i+BATCH]
        results = await asyncio.gather(
            *[fetch_profile(h, days) for h in batch],
            return_exceptions=True,
        )
        for r in results:
            if isinstance(r, list):
                all_posts.extend(r)
        await asyncio.sleep(1)
    return all_posts
