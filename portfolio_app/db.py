import sys
import sqlite3
from pathlib import Path

# PyInstaller --onefile ile paketlendiğinde __file__, her çalıştırmada silinen
# geçici bir çıkarma klasörünü gösterir; bu durumda veritabanını .exe'nin yanına
# koyuyoruz ki kullanıcı verisi her kapanışta kaybolmasın.
if getattr(sys, "frozen", False):
    BASE_DIR = Path(sys.executable).resolve().parent
else:
    BASE_DIR = Path(__file__).resolve().parent.parent

DB_PATH = BASE_DIR / "data" / "portfolio.db"

DEFAULT_PORTFOLIO_NAME = "Varsayılan"

SCHEMA = """
CREATE TABLE IF NOT EXISTS portfolios (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS assets (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    portfolio_id INTEGER NOT NULL REFERENCES portfolios(id),
    symbol TEXT NOT NULL,
    asset_type TEXT NOT NULL,
    name TEXT,
    UNIQUE(portfolio_id, symbol, asset_type)
);

CREATE TABLE IF NOT EXISTS transactions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    asset_id INTEGER NOT NULL REFERENCES assets(id),
    tx_type TEXT NOT NULL CHECK(tx_type IN ('buy', 'sell')),
    quantity REAL NOT NULL,
    price REAL NOT NULL,
    tx_date TEXT NOT NULL,
    note TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS portfolio_snapshots (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    portfolio_id INTEGER NOT NULL REFERENCES portfolios(id),
    snapshot_date TEXT NOT NULL,
    total_value REAL NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(portfolio_id, snapshot_date)
);

CREATE TABLE IF NOT EXISTS price_alerts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    asset_id INTEGER NOT NULL REFERENCES assets(id),
    direction TEXT NOT NULL CHECK(direction IN ('above', 'below')),
    target_price REAL NOT NULL,
    triggered INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);
"""


def get_connection():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    conn = get_connection()
    conn.executescript(SCHEMA)
    conn.commit()
    _migrate_legacy_schema(conn)
    _ensure_default_portfolio(conn)
    conn.close()


def _ensure_default_portfolio(conn):
    row = conn.execute("SELECT id FROM portfolios ORDER BY id LIMIT 1").fetchone()
    if row is None:
        conn.execute("INSERT INTO portfolios (name) VALUES (?)", (DEFAULT_PORTFOLIO_NAME,))
        conn.commit()


def _migrate_legacy_schema(conn):
    """Çoklu portföy desteği öncesi oluşturulmuş veritabanlarını (portfolio_id
    sütunu olmayan assets/portfolio_snapshots) mevcut verileri koruyarak günceller.
    Yeni kurulumlarda SCHEMA zaten güncel tabloları oluşturduğu için burada yapılacak
    bir şey kalmaz.
    """
    asset_columns = {row["name"] for row in conn.execute("PRAGMA table_info(assets)")}
    if "portfolio_id" in asset_columns:
        return

    _ensure_default_portfolio(conn)
    default_id = conn.execute("SELECT id FROM portfolios ORDER BY id LIMIT 1").fetchone()["id"]

    conn.execute("PRAGMA foreign_keys = OFF")

    # assets, transactions ve price_alerts tarafından FK ile referans alınıyor;
    # bu yüzden "assets" adını hiç boşta bırakmadan yeni tabloyu ayrı adla
    # oluşturup veriyi taşıyor, eskisini silip yeniyi yeniden adlandırıyoruz.
    conn.execute("""
        CREATE TABLE assets_new (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            portfolio_id INTEGER NOT NULL REFERENCES portfolios(id),
            symbol TEXT NOT NULL,
            asset_type TEXT NOT NULL,
            name TEXT,
            UNIQUE(portfolio_id, symbol, asset_type)
        )
    """)
    conn.execute(
        "INSERT INTO assets_new (id, portfolio_id, symbol, asset_type, name) "
        "SELECT id, ?, symbol, asset_type, name FROM assets",
        (default_id,),
    )
    conn.execute("DROP TABLE assets")
    conn.execute("ALTER TABLE assets_new RENAME TO assets")

    snap_columns = {row["name"] for row in conn.execute("PRAGMA table_info(portfolio_snapshots)")}
    if "portfolio_id" not in snap_columns:
        # Hiçbir tablo portfolio_snapshots'a FK ile referans vermiyor, basit rename yeterli.
        conn.execute("ALTER TABLE portfolio_snapshots RENAME TO portfolio_snapshots_old")
        conn.execute("""
            CREATE TABLE portfolio_snapshots (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                portfolio_id INTEGER NOT NULL REFERENCES portfolios(id),
                snapshot_date TEXT NOT NULL,
                total_value REAL NOT NULL,
                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                UNIQUE(portfolio_id, snapshot_date)
            )
        """)
        conn.execute(
            "INSERT INTO portfolio_snapshots (id, portfolio_id, snapshot_date, total_value, created_at) "
            "SELECT id, ?, snapshot_date, total_value, created_at FROM portfolio_snapshots_old",
            (default_id,),
        )
        conn.execute("DROP TABLE portfolio_snapshots_old")

    conn.commit()
    conn.execute("PRAGMA foreign_keys = ON")


def get_portfolios():
    conn = get_connection()
    rows = conn.execute("SELECT * FROM portfolios ORDER BY id").fetchall()
    conn.close()
    return [dict(r) for r in rows]


def create_portfolio(name: str) -> int:
    conn = get_connection()
    cur = conn.execute("INSERT INTO portfolios (name) VALUES (?)", (name,))
    conn.commit()
    portfolio_id = cur.lastrowid
    conn.close()
    return portfolio_id


def rename_portfolio(portfolio_id: int, new_name: str):
    conn = get_connection()
    conn.execute("UPDATE portfolios SET name = ? WHERE id = ?", (new_name, portfolio_id))
    conn.commit()
    conn.close()


def delete_portfolio(portfolio_id: int):
    """Portföyü, içindeki tüm varlıkları/işlemleri/alarmları ve geçmiş snapshot'ları
    kalıcı olarak siler. Çağıran taraf en az bir portföyün kalmasını garantilemeli
    (son portföyün silinmesine izin verilmemeli)."""
    conn = get_connection()
    conn.execute(
        "DELETE FROM price_alerts WHERE asset_id IN (SELECT id FROM assets WHERE portfolio_id = ?)",
        (portfolio_id,),
    )
    conn.execute(
        "DELETE FROM transactions WHERE asset_id IN (SELECT id FROM assets WHERE portfolio_id = ?)",
        (portfolio_id,),
    )
    conn.execute("DELETE FROM assets WHERE portfolio_id = ?", (portfolio_id,))
    conn.execute("DELETE FROM portfolio_snapshots WHERE portfolio_id = ?", (portfolio_id,))
    conn.execute("DELETE FROM portfolios WHERE id = ?", (portfolio_id,))
    conn.commit()
    conn.close()


def delete_asset(asset_id: int):
    """Bir varlığı (ör. tüm TUPRS.IS pozisyonunu) ve ona ait tüm işlem/alarm
    kayıtlarını siler."""
    conn = get_connection()
    conn.execute("DELETE FROM price_alerts WHERE asset_id = ?", (asset_id,))
    conn.execute("DELETE FROM transactions WHERE asset_id = ?", (asset_id,))
    conn.execute("DELETE FROM assets WHERE id = ?", (asset_id,))
    conn.commit()
    conn.close()


def get_or_create_asset(portfolio_id: int, symbol: str, asset_type: str, name: str = "") -> int:
    conn = get_connection()
    cur = conn.execute(
        "SELECT id FROM assets WHERE portfolio_id = ? AND symbol = ? AND asset_type = ?",
        (portfolio_id, symbol, asset_type),
    )
    row = cur.fetchone()
    if row:
        asset_id = row["id"]
    else:
        cur = conn.execute(
            "INSERT INTO assets (portfolio_id, symbol, asset_type, name) VALUES (?, ?, ?, ?)",
            (portfolio_id, symbol, asset_type, name),
        )
        asset_id = cur.lastrowid
        conn.commit()
    conn.close()
    return asset_id


def add_transaction(asset_id: int, tx_type: str, quantity: float, price: float,
                     tx_date: str, note: str = ""):
    conn = get_connection()
    conn.execute(
        "INSERT INTO transactions (asset_id, tx_type, quantity, price, tx_date, note) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        (asset_id, tx_type, quantity, price, tx_date, note),
    )
    conn.commit()
    conn.close()


def get_assets_with_transactions(portfolio_id: int):
    conn = get_connection()
    assets = conn.execute(
        "SELECT * FROM assets WHERE portfolio_id = ? ORDER BY asset_type, symbol",
        (portfolio_id,),
    ).fetchall()
    result = []
    for asset in assets:
        txs = conn.execute(
            "SELECT * FROM transactions WHERE asset_id = ? ORDER BY tx_date, id",
            (asset["id"],),
        ).fetchall()
        result.append({"asset": dict(asset), "transactions": [dict(t) for t in txs]})
    conn.close()
    return result


def get_transactions(asset_id: int):
    conn = get_connection()
    txs = conn.execute(
        "SELECT * FROM transactions WHERE asset_id = ? ORDER BY tx_date, id",
        (asset_id,),
    ).fetchall()
    conn.close()
    return [dict(t) for t in txs]


def delete_transaction(tx_id: int):
    conn = get_connection()
    conn.execute("DELETE FROM transactions WHERE id = ?", (tx_id,))
    conn.commit()
    conn.close()


def update_transaction(tx_id: int, tx_type: str, quantity: float, price: float,
                        tx_date: str, note: str = ""):
    conn = get_connection()
    conn.execute(
        "UPDATE transactions SET tx_type = ?, quantity = ?, price = ?, tx_date = ?, note = ? "
        "WHERE id = ?",
        (tx_type, quantity, price, tx_date, note, tx_id),
    )
    conn.commit()
    conn.close()


def save_portfolio_snapshot(portfolio_id: int, snapshot_date: str, total_value: float):
    """Günlük toplam portföy değerini kaydeder; aynı gün için tekrar çağrılırsa günceller."""
    conn = get_connection()
    conn.execute(
        "INSERT INTO portfolio_snapshots (portfolio_id, snapshot_date, total_value) "
        "VALUES (?, ?, ?) "
        "ON CONFLICT(portfolio_id, snapshot_date) DO UPDATE SET total_value = excluded.total_value",
        (portfolio_id, snapshot_date, total_value),
    )
    conn.commit()
    conn.close()


def get_portfolio_snapshots(portfolio_id: int):
    conn = get_connection()
    rows = conn.execute(
        "SELECT snapshot_date, total_value FROM portfolio_snapshots "
        "WHERE portfolio_id = ? ORDER BY snapshot_date",
        (portfolio_id,),
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def add_price_alert(asset_id: int, direction: str, target_price: float):
    conn = get_connection()
    conn.execute(
        "INSERT INTO price_alerts (asset_id, direction, target_price) VALUES (?, ?, ?)",
        (asset_id, direction, target_price),
    )
    conn.commit()
    conn.close()


def get_alerts():
    conn = get_connection()
    rows = conn.execute(
        "SELECT price_alerts.*, assets.symbol, assets.name FROM price_alerts "
        "JOIN assets ON assets.id = price_alerts.asset_id "
        "ORDER BY price_alerts.triggered, price_alerts.created_at"
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_active_alerts():
    conn = get_connection()
    rows = conn.execute(
        "SELECT price_alerts.*, assets.symbol, assets.name FROM price_alerts "
        "JOIN assets ON assets.id = price_alerts.asset_id "
        "WHERE price_alerts.triggered = 0"
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def mark_alert_triggered(alert_id: int):
    conn = get_connection()
    conn.execute("UPDATE price_alerts SET triggered = 1 WHERE id = ?", (alert_id,))
    conn.commit()
    conn.close()


def delete_alert(alert_id: int):
    conn = get_connection()
    conn.execute("DELETE FROM price_alerts WHERE id = ?", (alert_id,))
    conn.commit()
    conn.close()
