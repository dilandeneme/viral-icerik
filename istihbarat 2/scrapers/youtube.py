"""
YouTube scraper — YouTube Data API v3 kullanır (ücretsiz, 10.000 birim/gün).
Viral Skor = Mevcut Video İzlenmesi / Son N Video Ortalaması
"""

import os
import httpx
import asyncio
from datetime import datetime, timedelta, timezone
from typing import Optional
from .models import Post, DataSource

YT_API = "https://www.googleapis.com/youtube/v3"
API_KEY = os.getenv("YOUTUBE_API_KEY", "")


async def _get(client: httpx.AsyncClient, endpoint: str, params: dict) -> dict:
    params["key"] = API_KEY
    r = await client.get(f"{YT_API}/{endpoint}", params=params, timeout=15)
    r.raise_for_status()
    return r.json()


async def fetch_channel(client: httpx.AsyncClient, handle: str) -> Optional[dict]:
    """Handle veya kullanıcı adından kanal bilgisi çeker."""
    h = handle.lstrip("@")
    try:
        data = await _get(client, "channels", {
            "part": "contentDetails,snippet,statistics",
            "forHandle": h,
        })
        if data.get("items"):
            return data["items"][0]
    except Exception:
        pass
    try:
        data = await _get(client, "channels", {
            "part": "contentDetails,snippet,statistics",
            "forUsername": h,
        })
        if data.get("items"):
            return data["items"][0]
    except Exception:
        pass
    return None


async def fetch_channel_posts(
    handle: str,
    channel_name: str,
    days: int,
    baseline_count: int = 10,
) -> list[Post]:
    """
    Kanalın son videolarını çeker ve viral skor hesaplar.
    
    Viral Skor = Mevcut Videonun İzlenmesi / Son {baseline_count} Video Ortalaması
    Eğer kanalda {baseline_count}'dan az video varsa, mevcut tüm videoların ortalaması kullanılır.
    Veri bulunamazsa post listesi boş döner (halüsinasyon yok).
    """
    if not API_KEY:
        return []

    async with httpx.AsyncClient() as client:
        ch = await fetch_channel(client, handle)
        if not ch:
            return []

        uploads_id = ch["contentDetails"]["relatedPlaylists"]["uploads"]
        ch_title   = ch["snippet"]["title"]
        subscriber_count = int(ch.get("statistics", {}).get("subscriberCount", 0))

        # Son 50 video al (baseline için yeterli)
        pl = await _get(client, "playlistItems", {
            "part": "contentDetails",
            "playlistId": uploads_id,
            "maxResults": 50,
        })
        if not pl.get("items"):
            return []

        video_ids = [i["contentDetails"]["videoId"] for i in pl["items"]]
        if not video_ids:
            return []

        # Tek çağrıda tüm istatistikler
        vid_data = await _get(client, "videos", {
            "part": "statistics,snippet",
            "id": ",".join(video_ids),
        })
        if not vid_data.get("items"):
            return []

    # Ham video listesi (yeniden eskiye)
    raw = []
    for v in vid_data["items"]:
        stat = v.get("statistics", {})
        snip = v.get("snippet", {})
        raw.append({
            "id":           v["id"],
            "title":        snip.get("title", ""),
            "published_at": snip.get("publishedAt", ""),
            "views":        int(stat.get("viewCount",   0)),
            "likes":        int(stat.get("likeCount",   0)),
            "comments":     int(stat.get("commentCount", 0)),
            "thumbnail":    (
                snip.get("thumbnails", {}).get("high",    {}).get("url") or
                snip.get("thumbnails", {}).get("medium",  {}).get("url") or
                snip.get("thumbnails", {}).get("default", {}).get("url") or ""
            ),
        })

    raw.sort(key=lambda x: x["published_at"], reverse=True)

    # Baseline: son baseline_count videonun izlenme ortalaması
    # Eğer daha az video varsa hepsini kullan (1 video bile olsa hesapla)
    baseline_videos = raw[:baseline_count]
    if not baseline_videos:
        return []

    baseline_avg = sum(v["views"] for v in baseline_videos) / len(baseline_videos)

    # Zaman filtresi
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    posts: list[Post] = []

    for v in raw:
        try:
            pub = datetime.fromisoformat(v["published_at"].replace("Z", "+00:00"))
        except Exception:
            continue

        if pub < cutoff:
            break   # Listesi tarihe göre sıralı, artık eski

        viral_score = (v["views"] / baseline_avg) if baseline_avg > 0 else None

        posts.append(Post(
            id              = v["id"],
            platform        = "YouTube",
            handle          = handle.lstrip("@"),
            account_name    = ch_title,
            title           = v["title"],
            views           = v["views"],
            likes           = v["likes"],
            comments        = v["comments"],
            published_at    = pub,
            url             = f"https://www.youtube.com/watch?v={v['id']}",
            thumbnail       = v["thumbnail"],
            viral_score     = round(viral_score, 3) if viral_score is not None else None,
            baseline_avg    = round(baseline_avg),
            baseline_count  = len(baseline_videos),
            subscriber_count= subscriber_count,
            data_source     = DataSource.API,
        ))

    return posts


async def fetch_all(handles_names: list[tuple[str, str]], days: int) -> list[Post]:
    """Tüm kanalları 5'li paralel batch'lerle çeker."""
    all_posts: list[Post] = []
    BATCH = 5
    for i in range(0, len(handles_names), BATCH):
        batch = handles_names[i:i+BATCH]
        results = await asyncio.gather(
            *[fetch_channel_posts(h, n, days) for h, n in batch],
            return_exceptions=True,
        )
        for r in results:
            if isinstance(r, list):
                all_posts.extend(r)
    return all_posts
