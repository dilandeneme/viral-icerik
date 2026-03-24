"""
Selcoin Rakip İstihbarat Sistemi
FastAPI + gerçek veri scrapers + Gemini AI analizi
"""

import asyncio
import json
import os
from datetime import datetime
from typing import Any

import google.generativeai as genai
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.templating import Jinja2Templates

from scrapers import instagram, tiktok, twitter, youtube
from scrapers.models import Post

load_dotenv()

# ── Gemini ───────────────────────────────────────────────────────────────────

GEMINI_KEY = os.getenv("GEMINI_API_KEY", "")
if GEMINI_KEY:
    genai.configure(api_key=GEMINI_KEY)

# ── Rakip listesi ─────────────────────────────────────────────────────────────

COMPETITORS: dict[str, list[dict]] = {
    "YouTube": [
        {"name": "Selcoin (Ana Hesap)",  "handle": "Selcoin"},
        {"name": "Atilla Yeşilada",      "handle": "ATILLAYESILADA"},
        {"name": "Murat Muratoğlu",      "handle": "MuratMuratoglu"},
        {"name": "Özgür Demirtaş",       "handle": "Prof.Dr.OzgurDemirtas"},
        {"name": "Selçuk Geçer",         "handle": "selcukgecer"},
        {"name": "Coin Mühendisi",       "handle": "CoinMuhendisi"},
        {"name": "Alp Işık",             "handle": "alp_isik"},
        {"name": "Mert Başaran",         "handle": "MertBasaran"},
        {"name": "Ekonomi Ekranı",       "handle": "EkonomiEkrani"},
        {"name": "Kripto Kemal",         "handle": "KriptoKemal"},
        {"name": "Beste Naz Süllü",      "handle": "BesteNazSullu"},
        {"name": "Midas Plus",           "handle": "midasplus"},
        {"name": "Cihat E. Çiçek",       "handle": "CihatECicek"},
        {"name": "Tuncay Turşucu",       "handle": "tuncay-tursucu"},
        {"name": "Haluk Tatar",          "handle": "HalukTatar"},
        {"name": "İntegral Forex TV",    "handle": "IntegralForexTV"},
        {"name": "Mesele Ekonomi",       "handle": "MeseleEkonomi"},
        {"name": "Coin Bureau",          "handle": "CoinBureau"},
        {"name": "Altcoin Daily",        "handle": "AltcoinDaily"},
        {"name": "Benjamin Cowen",       "handle": "intothecryptoverse"},
        {"name": "The Crypto Lark",      "handle": "TheCryptoLark"},
        {"name": "Işık Ökte",            "handle": "isikokte"},
        {"name": "Strategy Turkey",      "handle": "StrategyTurkey"},
        {"name": "Fatih Tonguç",         "handle": "FatihTonguc"},
        {"name": "Barış Özcan",          "handle": "barisozcan"},
        {"name": "The Moon",             "handle": "TheMoon"},
        {"name": "99Bitcoins",           "handle": "99Bitcoins"},
        {"name": "InvestAnswers",        "handle": "InvestAnswers"},
        {"name": "Kitco News",           "handle": "kitconews"},
    ],
    "X": [
        {"name": "Paradotor",            "handle": "Paradotor"},
        {"name": "Kripto Sözlük",        "handle": "KriptoSozluk"},
        {"name": "Bozkurt Kripto",       "handle": "Bozkurt_Kripto"},
        {"name": "Michael Saylor",       "handle": "saylor"},
        {"name": "Vitalik Buterin",      "handle": "VitalikButerin"},
        {"name": "PlanB",                "handle": "100trillionUSD"},
        {"name": "CZ Binance",           "handle": "cz_binance"},
        {"name": "Anthony Pompliano",    "handle": "APompliano"},
        {"name": "Coin Mühendisi",       "handle": "coinmuhendisi"},
        {"name": "Kripto Levent",        "handle": "kriptolevent"},
        {"name": "Pentoshi",             "handle": "Pentosh1"},
        {"name": "Glassnode",            "handle": "glassnode"},
        {"name": "Peter Schiff",         "handle": "PeterSchiff"},
        {"name": "Kripto Gekko",         "handle": "kriptogekko"},
    ],
    "Instagram": [
        {"name": "Kripto Hikmet",        "handle": "cryptohikmet"},
        {"name": "Mert Başaran",         "handle": "mertbasaran_ekonomi"},
        {"name": "Kripto Krallar",       "handle": "kriptokrallar"},
        {"name": "Alp Işık",             "handle": "alp_isik"},
        {"name": "Coin Mühendisi",       "handle": "coinmuhendisi"},
        {"name": "Beste Naz Süllü",      "handle": "bestenazsullu"},
        {"name": "Bloomberg HT",         "handle": "bloomberght"},
        {"name": "Kripto Kurdu",         "handle": "kriptokurdu"},
        {"name": "Yatırım 101",          "handle": "yatirim101"},
        {"name": "Finansal Özgürlük",    "handle": "finansalozgurluk"},
        {"name": "Investopedia",         "handle": "investopedia"},
    ],
    "TikTok": [
        {"name": "Kripto Para TR",       "handle": "kriptoparatr"},
        {"name": "Ekonomi Gündem",       "handle": "ekonomigundem"},
        {"name": "Mert Başaran",         "handle": "mertbasaranekonomi"},
        {"name": "Selçuk Geçer",         "handle": "selcukgecer"},
        {"name": "Coin Mühendisi",       "handle": "coinmuhendisi"},
        {"name": "Kripto Kemal",         "handle": "kriptokemal"},
        {"name": "The Wolf of Bitcoins", "handle": "thewolfofbitcoins"},
        {"name": "Virtual Bacon",        "handle": "virtualbacon"},
        {"name": "Borsa Gündem",         "handle": "borsagundem"},
        {"name": "Finansal Bilgi",       "handle": "finansalbilgi"},
        {"name": "Kripto Portföy",       "handle": "kriptoportfoy"},
        {"name": "Dolar Analiz",         "handle": "dolaranaliz"},
    ],
}

TIME_DAYS = {"weekly": 7, "biweekly": 14, "monthly": 30}

# ── FastAPI ───────────────────────────────────────────────────────────────────

app = FastAPI(title="Selcoin İstihbarat")
templates = Jinja2Templates(directory="templates")


# ── Routes ────────────────────────────────────────────────────────────────────

@app.get("/", response_class=HTMLResponse)
async def index(request: Request):
    return templates.TemplateResponse("index.html", {
        "request": request,
        "competitors": COMPETITORS,
    })


@app.get("/api/health")
async def health():
    return {
        "status":    "ok",
        "youtube":   bool(os.getenv("YOUTUBE_API_KEY")),
        "gemini":    bool(GEMINI_KEY),
        "timestamp": datetime.utcnow().isoformat(),
    }


@app.get("/api/competitors")
async def get_competitors():
    return COMPETITORS


@app.post("/api/analyze")
async def analyze(request: Request):
    """
    Ana analiz endpoint'i.
    Body: { "platforms": ["YouTube","X",...], "period": "weekly"|"biweekly"|"monthly" }
    """
    body = await request.json()
    platforms: list[str] = body.get("platforms", ["YouTube"])
    period: str          = body.get("period", "weekly")
    days: int            = TIME_DAYS.get(period, 7)

    if not platforms:
        raise HTTPException(400, "En az bir platform seçin")

    # Platform bazında paralel çekme
    tasks = {}
    if "YouTube" in platforms:
        handles_names = [(c["handle"], c["name"]) for c in COMPETITORS["YouTube"]]
        tasks["YouTube"] = youtube.fetch_all(handles_names, days)

    if "X" in platforms:
        handles = [c["handle"] for c in COMPETITORS["X"]]
        tasks["X"] = twitter.fetch_all(handles, days)

    if "Instagram" in platforms:
        handles = [c["handle"] for c in COMPETITORS["Instagram"]]
        tasks["Instagram"] = instagram.fetch_all(handles, days)

    if "TikTok" in platforms:
        handles = [c["handle"] for c in COMPETITORS["TikTok"]]
        tasks["TikTok"] = tiktok.fetch_all(handles, days)

    results = await asyncio.gather(*tasks.values(), return_exceptions=True)
    platform_posts: dict[str, list[Post]] = {}
    for platform, result in zip(tasks.keys(), results):
        if isinstance(result, list):
            platform_posts[platform] = result
        else:
            platform_posts[platform] = []

    # Tüm postları JSON'a dönüştür
    all_posts_dicts: list[dict] = []
    platform_summary: dict[str, dict] = {}

    for platform, posts in platform_posts.items():
        posts_sorted = sorted(
            posts,
            key=lambda p: (p.viral_score or 0),
            reverse=True,
        )
        dicts = [p.to_dict() for p in posts_sorted]
        all_posts_dicts.extend(dicts)

        has_score = [p for p in posts if p.viral_score is not None]
        platform_summary[platform] = {
            "total":          len(posts),
            "viral_3x":       sum(1 for p in posts if (p.viral_score or 0) >= 3),
            "viral_1_5x":     sum(1 for p in posts if (p.viral_score or 0) >= 1.5),
            "avg_viral_score": round(
                sum(p.viral_score for p in has_score) / len(has_score), 2
            ) if has_score else None,
        }

    # Gemini analizi
    ai_analysis = None
    if GEMINI_KEY and all_posts_dicts:
        ai_analysis = await _run_gemini_analysis(all_posts_dicts, period)

    return JSONResponse({
        "period":           period,
        "days":             days,
        "platform_summary": platform_summary,
        "posts":            sorted(all_posts_dicts, key=lambda p: p.get("viral_score") or 0, reverse=True),
        "ai_analysis":      ai_analysis,
        "generated_at":     datetime.utcnow().isoformat(),
    })


@app.get("/api/analyze/youtube/{handle}")
async def analyze_single_youtube(handle: str, period: str = "weekly"):
    """Tek YouTube kanalı analizi."""
    days = TIME_DAYS.get(period, 7)
    posts = await youtube.fetch_channel_posts(handle, handle, days)
    return [p.to_dict() for p in posts]


# ── Gemini AI ─────────────────────────────────────────────────────────────────

async def _run_gemini_analysis(posts: list[dict], period: str) -> dict | None:
    """
    Viral içerikleri Gemini'ye gönderip stratejik analiz alır.
    Başarısız olursa None döner (sessizce fail etmez, hata loglanır).
    """
    try:
        # Sadece viral içerikleri gönder (max 30)
        viral = sorted(
            [p for p in posts if (p.get("viral_score") or 0) >= 1.5],
            key=lambda p: p.get("viral_score") or 0,
            reverse=True,
        )[:30]

        if not viral:
            viral = sorted(posts, key=lambda p: p.get("viral_score") or 0, reverse=True)[:15]

        summary = [{
            "platform":    p["platform"],
            "handle":      p["handle"],
            "title":       p["title"][:100],
            "views":       p["views"],
            "likes":       p["likes"],
            "viral_score": p["viral_score"],
            "baseline":    p["baseline_avg"],
            "date":        p["published_at"][:10],
        } for p in viral]

        period_label = {"weekly": "son 7 gün", "biweekly": "son 14 gün", "monthly": "son 30 gün"}.get(period, "son hafta")

        prompt = f"""Sen ekonomi/kripto/yatırım içerik strateji uzmanısın. @Selcoin kanalı için çalışıyorsun.

Aşağıda {period_label} içinde rakip kanallarda öne çıkan {len(summary)} içerik var.
"viral_score" = Mevcut Video İzlenmesi / Son 10 Video Ortalaması (matematiksel)
"baseline" = Kanalın normal izlenme ortalaması

{json.dumps(summary, ensure_ascii=False, indent=2)}

Bu verileri analiz et ve aşağıdaki JSON formatında yanıt ver. Başka hiçbir şey yazma:

{{
  "top_themes": ["dönemin en çok işlenen 5 konusu"],
  "why_viral": "Bu içerikler neden viral oldu? Kitle psikolojisi, piyasa bağlamı, zamanlama açısından 3-4 cümle.",
  "cross_platform_patterns": "4 platformda ortak gözlemlenen örüntüler. 2 cümle.",
  "sentiment": {{
    "fomo": 0,
    "fud": 0,
    "rational": 0,
    "panic": 0
  }},
  "platform_insights": {{
    "YouTube": "Bu platformda öne çıkan içerik tipi ve format",
    "X": "...",
    "Instagram": "...",
    "TikTok": "..."
  }},
  "content_gaps": ["Hiç üretilmemiş ama yüksek ilgi görecek 3 konu"],
  "selcoin_recommendations": [
    {{"title": "Öneri başlığı", "detail": "Somut adım, 2 cümle.", "urgency": "yüksek"}},
    {{"title": "...", "detail": "...", "urgency": "yüksek"}},
    {{"title": "...", "detail": "...", "urgency": "orta"}},
    {{"title": "...", "detail": "...", "urgency": "orta"}},
    {{"title": "...", "detail": "...", "urgency": "düşük"}}
  ],
  "viral_formula": "Bu dönem viral içeriklerinin ortak yapısı. 2 cümle."
}}"""

        loop = asyncio.get_event_loop()
        model = genai.GenerativeModel("gemini-1.5-flash")

        def _call():
            return model.generate_content(
                prompt,
                generation_config=genai.GenerationConfig(
                    response_mime_type="application/json",
                    max_output_tokens=2000,
                ),
            )

        response = await loop.run_in_executor(None, _call)
        text = response.text or ""

        # JSON çıkar
        m_start = text.find("{")
        m_end   = text.rfind("}") + 1
        if m_start >= 0 and m_end > m_start:
            return json.loads(text[m_start:m_end])

    except Exception as e:
        print(f"Gemini hatası: {e}")

    return None
