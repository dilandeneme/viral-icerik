"""
Instagram scraper — instaloader kütüphanesi kullanır.
Giriş gerektirmez, public profilleri okur.
Rate limit nedeniyle hesap başına ~30 saniye bekleme olabilir.
"""

import asyncio
import instaloader
from datetime import datetime, timedelta, timezone
from typing import Optional
from .models import Post, DataSource

# Global loader instance (oturum bilgisi taşıması için)
_loader: Optional[instaloader.Instaloader] = None


def _get_loader() -> instaloader.Instaloader:
    global _loader
    if _loader is None:
        _loader = instaloader.Instaloader(
            quiet=True,
            download_pictures=False,
            download_videos=False,
            download_video_thumbnails=False,
            download_geotags=False,
            download_comments=False,
            save_metadata=False,
            post_metadata_txt_pattern="",
        )
    return _loader


def _fetch_profile_sync(username: str, days: int) -> list[dict]:
    """Senkron Instagram profil çekme (thread pool'da çalışır)."""
    loader = _get_loader()
    try:
        profile = instaloader.Profile.from_username(loader.context, username)
    except instaloader.exceptions.ProfileNotExistsException:
        return []
    except Exception as e:
        return [{"error": str(e)}]

    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    posts = []

    # Son 50 post al (baseline için)
    try:
        for i, post in enumerate(profile.get_posts()):
            if i >= 50:
                break
            pub = post.date_utc.replace(tzinfo=timezone.utc)
            posts.append({
                "id":           post.shortcode,
                "title":        post.caption or "Instagram Gönderisi",
                "published_at": pub.isoformat(),
                "views":        post.video_view_count or 0,
                "likes":        post.likes,
                "comments":     post.comments,
                "is_video":     post.is_video,
                "url":          f"https://www.instagram.com/p/{post.shortcode}/",
                "thumbnail":    post.url or "",
                "in_period":    pub >= cutoff,
            })
    except Exception as e:
        return [{"error": str(e)}]

    return posts


async def fetch_profile(username: str, days: int) -> list[Post]:
    """Instagram profilini async wrapper ile çeker."""
    loop = asyncio.get_event_loop()
    raw = await loop.run_in_executor(None, _fetch_profile_sync, username, days)

    if not raw or (len(raw) == 1 and "error" in raw[0]):
        return []

    # Baseline hesapla: son 10 videonun view ortalaması
    # Fotoğraflar için like sayısı proxy olarak kullanılır
    baseline_videos = raw[:10]
    metrics = [
        r["views"] if r.get("is_video") and r["views"] > 0 else r["likes"]
        for r in baseline_videos
    ]
    baseline_avg = sum(metrics) / len(metrics) if metrics else 0

    posts: list[Post] = []
    for r in raw:
        if not r.get("in_period"):
            continue
        metric = r["views"] if r.get("is_video") and r["views"] > 0 else r["likes"]
        viral_score = (metric / baseline_avg) if baseline_avg > 0 else None

        try:
            pub = datetime.fromisoformat(r["published_at"])
        except Exception:
            continue

        posts.append(Post(
            id             = r["id"],
            platform       = "Instagram",
            handle         = username,
            account_name   = username,
            title          = (r["title"] or "")[:200],
            views          = r["views"],
            likes          = r["likes"],
            comments       = r["comments"],
            published_at   = pub,
            url            = r["url"],
            thumbnail      = r["thumbnail"],
            viral_score    = round(viral_score, 3) if viral_score is not None else None,
            baseline_avg   = round(baseline_avg),
            baseline_count = len(baseline_videos),
            data_source    = DataSource.SCRAPE,
        ))

    return posts


async def fetch_all(handles: list[str], days: int) -> list[Post]:
    """
    Tüm Instagram profillerini sırayla çeker.
    Instagram rate limit nedeniyle paralel değil sıralı çalışır.
    """
    all_posts: list[Post] = []
    for handle in handles:
        try:
            posts = await fetch_profile(handle, days)
            all_posts.extend(posts)
        except Exception:
            pass
        # Rate limit koruması
        await asyncio.sleep(2)
    return all_posts
