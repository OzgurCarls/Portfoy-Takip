"""Dış kaynaklardan güncel fiyat çekme.

Desteklenen asset_type değerleri: 'stock' (yfinance, örn. TUPRS.IS),
'crypto' (Binance public API, örn. BTCUSDT), 'currency' (yfinance FX, örn. USDTRY=X),
'fund' (TEFAS, örn. TTE — 3 harfli fon kodu), 'gold'/'silver' (GenelPara, gram bazlı
TL alış fiyatı — sembol sabittir, kullanıcı girişi UI tarafında salt-okunur yapılır).

Her fonksiyon hata durumunda None döner; UI bu durumu "veri alınamadı" olarak gösterir.

Not: fetch_* fonksiyonları fiyatı **kendi doğal para biriminde** döner (ör. BTCUSDT
için USD, TUPRS.IS için TL) — burada TL'ye zorlama çevrim yapılmaz. Bir varlığın
hangi para biriminde fiyatlandığını öğrenmek için asset_native_currency() kullanılır;
TL/USD arası görüntüleme çevrimi UI katmanında (main_window.py) yapılır.
"""
import time
from datetime import date, timedelta

import requests

BINANCE_TICKER_URL = "https://api.binance.com/api/v3/ticker/price"

# Aynı yenileme döngüsünde birden fazla USDT paritesi varsa (BTCUSDT, XRPUSDT, ...)
# her biri için ayrı ayrı USD/TRY kuru çekmemek için kısa süreli bir önbellek.
_USDTRY_CACHE_TTL_SECONDS = 20
_usdtry_cache: dict = {"rate": None, "ts": 0.0}

# TEFAS fonları günde bir kez fiyatlanır ve hafta sonu/tatil günleri veri
# yayınlanmaz; son işlem gününü bulmak için birkaç günlük aralık taranır.
TEFAS_LOOKBACK_DAYS = 10

# GenelPara API key gerektirmez ama varsayılan User-Agent'sız istekleri
# Cloudflare 403 ile reddediyor.
GENELPARA_ALTIN_URL = "https://api.genelpara.com/json/?list=altin"
GENELPARA_HEADERS = {"User-Agent": "Mozilla/5.0"}
GOLD_GRAM_CODE = "GA"
SILVER_GRAM_CODE = "GAG"


def get_usd_try_rate() -> float | None:
    """Güncel USD/TRY kurunu döner (kısa süreli önbellekli — bkz. _USDTRY_CACHE_TTL_SECONDS).
    UI katmanı, TL/USD görüntüleme çevrimi için bu kuru kullanır."""
    now = time.monotonic()
    if _usdtry_cache["rate"] is not None and now - _usdtry_cache["ts"] < _USDTRY_CACHE_TTL_SECONDS:
        return _usdtry_cache["rate"]
    rate = fetch_currency_price("USDTRY=X")
    if rate is not None:
        _usdtry_cache["rate"] = rate
        _usdtry_cache["ts"] = now
    return rate


# Binance paritelerinin büyük çoğunluğu (ör. XRPUSDT, BTCUSDT) USD bazlı fiyat
# döndürür; bunlar asset_native_currency() tarafından "USD" olarak işaretlenir.
CRYPTO_USD_SUFFIXES = ("USDT", "BUSD", "FDUSD", "USDC", "USD")
CRYPTO_TRY_SUFFIXES = ("TRY",)


def asset_native_currency(symbol: str, asset_type: str) -> str:
    """Bir varlığın fiyatının/maliyetinin ifade edildiği para birimini döner
    ('TRY' ya da 'USD'). UI, TL/USD görüntüleme geçişinde bunu kullanarak
    fiyat, ortalama maliyet, güncel değer ve kâr/zarar tutarlarını çevirir."""
    if asset_type == "crypto":
        symbol_upper = symbol.upper()
        if symbol_upper.endswith(CRYPTO_TRY_SUFFIXES):
            return "TRY"
        if symbol_upper.endswith(CRYPTO_USD_SUFFIXES):
            return "USD"
        return "USD"
    return "TRY"


def fetch_crypto_price(symbol: str) -> float | None:
    try:
        resp = requests.get(BINANCE_TICKER_URL, params={"symbol": symbol}, timeout=5)
        resp.raise_for_status()
        return float(resp.json()["price"])
    except Exception:
        return None


def fetch_stock_price(symbol: str) -> float | None:
    try:
        import yfinance as yf
        ticker = yf.Ticker(symbol)
        price = ticker.fast_info.get("lastPrice")
        return float(price) if price is not None else None
    except Exception:
        return None


def fetch_currency_price(symbol: str) -> float | None:
    # USDTRY=X gibi yfinance FX ticker formatı kullanılır; stock ile aynı mekanizma.
    return fetch_stock_price(symbol)


def fetch_fund_price(symbol: str) -> float | None:
    try:
        from tefas import Crawler
        end = date.today()
        start = end - timedelta(days=TEFAS_LOOKBACK_DAYS)
        crawler = Crawler()
        df = crawler.fetch(start=start.isoformat(), end=end.isoformat(), name=symbol)
        if df.empty:
            return None
        last_row = df.sort_values("date").iloc[-1]
        return float(last_row["price"])
    except Exception:
        return None


def _fetch_genelpara_gram_price(code: str) -> float | None:
    """GenelPara 'altin' listesinden gram bazlı TL alış fiyatını döner.

    Alış fiyatı kullanılır çünkü portföy değerlemesi "şimdi satarsam ne alırım"
    sorusuna karşılık gelir; satış fiyatı piyasadan alım maliyetini gösterir.
    """
    try:
        resp = requests.get(GENELPARA_ALTIN_URL, headers=GENELPARA_HEADERS, timeout=5)
        resp.raise_for_status()
        entry = resp.json()["data"][code]
        return float(entry["alis"])
    except Exception:
        return None


def fetch_gold_price(_symbol: str) -> float | None:
    return _fetch_genelpara_gram_price(GOLD_GRAM_CODE)


def fetch_silver_price(_symbol: str) -> float | None:
    return _fetch_genelpara_gram_price(SILVER_GRAM_CODE)


FETCHERS = {
    "crypto": fetch_crypto_price,
    "stock": fetch_stock_price,
    "currency": fetch_currency_price,
    "fund": fetch_fund_price,
    "gold": fetch_gold_price,
    "silver": fetch_silver_price,
}


def fetch_price(symbol: str, asset_type: str) -> float | None:
    fetcher = FETCHERS.get(asset_type)
    if fetcher is None:
        return None
    return fetcher(symbol)
