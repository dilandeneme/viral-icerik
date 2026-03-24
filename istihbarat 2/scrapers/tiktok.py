"""
TikTok scraper — TikTok'un profil sayfasına gömülü JSON verisini kullanır.
API key gerektirmez, public profilleri okur.
"""

import httpx
import asyncio
import json
import re
from datetime import datetime, timedelta, timezone
from .models import Post, DataSource

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "tr-TR,tr;q=0.9,en-US;q=0.8",
    "Accept": "text/html,application/xhtml+xml",
    "Referer": "https://www.tiktok.com/",
}


async def fetch_profile(username: str, days: int) -> list[Post]:
    """
    TikTok profil sayfasını çekip gömülü veriyi parse eder.
    Bulunamazsa veya parse edilemezse boş liste döner (halüsinasyon yok).
    """
    url = f"https://www.tiktok.com/@{username}"
    try:
        async with httpx.AsyncClient(
            headers=HEADERS,
            follow_redirects=True,
            timeout=20,
        ) as client:
            r = await client.get(url)
            if r.status_code != 200:
                return []
            html = r.text
    except Exception:
        return []

    # TikTok sayfasına gömülü JSON verisini bul
    raw_data = None

    # Yöntem 1: __UNIVERSAL_DATA_FOR_REHYDRATION__
    m = re.search(
        r'<script id="__UNIVERSAL_DATA_FOR_REHYDRATION__"[^>]*>(\{.+?\})</script>',
        html, re.DOTALL
    )
    if m:
        try:
            raw_data = json.loads(m.group(1))
        except Exception:
            pass

    # Yöntem 2: SIGI_STATE
    if not raw_data:
        m = re.search(r'window\[\'SIGI_STATE\'\]\s*=\s*(\{.+?\});\s*window', html, re.DOTALL)
        if m:
            try:
                raw_data = json.loads(m.group(1))
            except Exception:
                pass

    if not raw_data:
        return []

    # Video listesini çıkar
    videos = []
    try:
        # Farklı TikTok sayfa yapısı versiyonları
        items = (
            raw_data.get("__DEFAULT_SCOPE__", {})
                    .get("webapp.user-detail", {})
                    .get("userInfo", {})
                    .get("stats", {})
        )
        # Video listesi için farklı path'ler dene
        for path in [
            ["itemList"],
            ["__DEFAULT_SCOPE__", "webapp.video-list", "itemList"],
        ]:
            obj = raw_data
            for key in path:
                obj = obj.get(key, {}) if isinstance(obj, dict) else None
                if obj is None:
                    break
            if isinstance(obj, list):
                videos = obj
                break
    except Exception:
        pass

    if not videos:
        return []

    cutoff = datetime.now(timezone.utc) - timedelta(days=days)

    # Baseline: son 10 videonun play sayısı ortalaması
    baseline_videos = videos[:10]
    baseline_metrics = [int(v.get("stats", {}).get("playCount", 0)) for v in baseline_videos]
    baseline_avg = sum(baseline_metrics) / len(baseline_metrics) if baseline_metrics else 0

    posts: list[Post] = []
    for v in videos:
        try:
            create_time = int(v.get("createTime", 0))
            if not create_time:
                continue
            pub = datetime.fromtimestamp(create_time, tz=timezone.utc)
            if pub < cutoff:
                break

            stats = v.get("stats", {})
            play_count = int(stats.get("playCount", 0))
            like_count = int(stats.get("diggCount", 0))
            comment_count = int(stats.get("commentCount", 0))

            desc = v.get("desc", "") or "TikTok Videosu"
            vid_id = str(v.get("id", ""))

            author = v.get("author", {})
            author_handle = author.get("uniqueId", username)

            viral_score = (play_count / baseline_avg) if baseline_avg > 0 else None

            # Cover image
            video_obj = v.get("video", {})
            thumbnail = (
                video_obj.get("cover") or
                video_obj.get("originCover") or
                v.get("music", {}).get("coverLarge") or ""
            )

            posts.append(Post(
                id             = vid_id,
                platform       = "TikTok",
                handle         = author_handle,
                account_name   = author.get("nickname", username),
                title          = desc[:200],
                views          = play_count,
                likes          = like_count,
                comments       = comment_count,
                published_at   = pub,
                url            = f"https://www.tiktok.com/@{author_handle}/video/{vid_id}",
                thumbnail      = thumbnail,
                viral_score    = round(viral_score, 3) if viral_score is not None else None,
                baseline_avg   = round(baseline_avg),
                baseline_count = len(baseline_videos),
                data_source    = DataSource.SCRAPE,
            ))
        except Exception:
            continue

    return posts


async def fetch_all(handles: list[str], days: int) -> list[Post]:
    """TikTok profillerini 3'lü paralel batch'lerle çeker."""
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
