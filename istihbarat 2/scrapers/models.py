"""Paylaşılan veri modelleri."""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Optional


class DataSource(str, Enum):
    API      = "api"       # Resmi API
    SCRAPE   = "scrape"    # Web scraping
    UNKNOWN  = "unknown"


@dataclass
class Post:
    id:               str
    platform:         str
    handle:           str
    account_name:     str
    title:            str
    views:            int
    likes:            int
    comments:         int
    published_at:     datetime
    url:              str
    thumbnail:        str            = ""
    viral_score:      Optional[float] = None  # None = hesaplanamadı
    baseline_avg:     Optional[int]   = None  # Baz ortalama izlenme
    baseline_count:   int             = 0     # Kaç videoyla hesaplandı
    subscriber_count: int             = 0
    data_source:      DataSource      = DataSource.UNKNOWN
    error:            Optional[str]   = None  # Veri çekilemediyse açıklama

    def to_dict(self) -> dict:
        return {
            "id":               self.id,
            "platform":         self.platform,
            "handle":           self.handle,
            "account_name":     self.account_name,
            "title":            self.title,
            "views":            self.views,
            "likes":            self.likes,
            "comments":         self.comments,
            "published_at":     self.published_at.isoformat(),
            "url":              self.url,
            "thumbnail":        self.thumbnail,
            "viral_score":      self.viral_score,
            "baseline_avg":     self.baseline_avg,
            "baseline_count":   self.baseline_count,
            "subscriber_count": self.subscriber_count,
            "data_source":      self.data_source.value,
            "error":            self.error,
            # Kolaylık için türetilmiş alanlar
            "engagement_rate":  round((self.likes + self.comments) / self.views * 100, 2)
                                if self.views > 0 else None,
            "viral_label":      self._viral_label(),
        }

    def _viral_label(self) -> str:
        if self.viral_score is None:
            return "hesaplanamadı"
        if self.viral_score >= 10:
            return "ultra_viral"
        if self.viral_score >= 5:
            return "mega_viral"
        if self.viral_score >= 3:
            return "viral"
        if self.viral_score >= 1.5:
            return "yükseliyor"
        return "normal"


@dataclass
class PlatformResult:
    """Bir platform için toplam sonuç."""
    platform:     str
    posts:        list[Post]     = field(default_factory=list)
    errors:       list[str]      = field(default_factory=list)
    not_found:    list[str]      = field(default_factory=list)   # Bulunamayan hesaplar
    total_fetched: int           = 0
