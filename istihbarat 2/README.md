# Selcoin Rakip İstihbarat Sistemi

Ekonomi / Kripto / Yatırım nişindeki rakip içerikleri gerçek verilerle takip eder.

## Veri Kaynakları

| Platform  | Kaynak                     | API Key?      |
|-----------|----------------------------|---------------|
| YouTube   | Resmi Data API v3          | ✅ Gerekli    |
| Instagram | instaloader (public)       | ❌ Gerekmez   |
| TikTok    | Public JSON scraping       | ❌ Gerekmez   |
| X         | Nitter instance scraping   | ❌ Gerekmez   |

## Viral Skor Formülü

```
Viral Skor = Mevcut Video İzlenmesi / Son 10 Video Ortalaması
```

- Eğer kanalda 10'dan az video varsa mevcut tüm videoların ortalaması kullanılır
- Veri çekilemeyen hesaplar açıkça `hesaplanamadı` olarak işaretlenir (uydurma yok)

## Kurulum (Local)

```bash
# Python 3.11+ gerekli
python -m venv .venv
source .venv/bin/activate      # Mac/Linux
# .venv\Scripts\activate       # Windows

pip install -r requirements.txt

cp .env.example .env
# .env'e YOUTUBE_API_KEY ve GEMINI_API_KEY ekle

uvicorn main:app --reload --port 3000
# → http://localhost:3000
```

## Railway Deployment

1. GitHub'a push et
2. railway.app → New Project → Deploy from GitHub
3. Variables ekle: `YOUTUBE_API_KEY`, `GEMINI_API_KEY`
4. Railway otomatik deploy eder

## YouTube API Key

1. [console.cloud.google.com](https://console.cloud.google.com)
2. Yeni proje oluştur
3. APIs & Services → Enable APIs → "YouTube Data API v3"
4. Credentials → Create Credentials → API Key
5. Ücretsiz kota: 10.000 birim/gün (~30 kanal analizi)

## Notlar

- Instagram rate limit nedeniyle yavaş olabilir
- Nitter instance'ları bazen erişilemez olabilir; X verisi bu durumda boş döner
- TikTok scraping TikTok sayfa yapısı değiştikçe kırılabilir
