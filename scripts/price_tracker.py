"""Shared SQLite price_tracker helper for real-time Bottle Bunker discount detection and dist/prices.js export."""
from datetime import datetime, timezone, timedelta
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PRICES_JS_PATH = ROOT / 'dist' / 'prices.js'
KST = timezone(timedelta(hours=9))

PRICE_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS price_tracker(
    product_id TEXT PRIMARY KEY,
    base_price INTEGER NOT NULL,
    current_price INTEGER NOT NULL,
    sale_since TEXT,
    sale_until TEXT,
    updated_at TEXT,
    event_verified INTEGER NOT NULL DEFAULT 0
)
"""


def today_kst():
    return datetime.now(KST).strftime('%Y-%m-%d')


def now_utc():
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


def dailyshot_prices(price, benefit, percent):
    """Use the current offer only, including benefits below the listed price."""
    regular = price
    if percent and 1 <= percent < 100:
        regular = max(price, int(round(price / (1 - percent / 100) / 100) * 100))
    current = benefit if benefit and 0 < benefit < price else price
    return current, regular


def update_price_tracker(db, items):
    """Only a positive event price below the current official price is a sale."""
    db.execute(PRICE_SCHEMA_SQL)
    if 'event_verified' not in {row[1] for row in db.execute('PRAGMA table_info(price_tracker)')}:
        db.execute('ALTER TABLE price_tracker ADD COLUMN event_verified INTEGER NOT NULL DEFAULT 0')
    previous = dict(db.execute('SELECT product_id, sale_since FROM price_tracker WHERE base_price > current_price'))
    today, stamp = today_kst(), now_utc()
    updates = []
    for pid, live, regular, event in items:
        verified = regular > 0
        base = regular if verified else live
        if base <= 0:
            db.execute('DELETE FROM price_tracker WHERE product_id=?', (pid,))
            continue
        active = verified and 0 < event < regular
        current = event if active else base
        since = (previous.get(pid) or today) if active else None
        updates.append((pid, base, current, since, None, stamp, int(verified)))
    db.executemany("""
        INSERT OR REPLACE INTO price_tracker
        (product_id, base_price, current_price, sale_since, sale_until, updated_at, event_verified)
        VALUES (?,?,?,?,?,?,?)
    """, updates)


def export_prices_js(db, catalog_prices):
    """Export dist/prices.js with only changed or discounted items: pid -> [current, base, saleSince, saleUntil]."""
    db.execute(PRICE_SCHEMA_SQL)
    projection = {}
    cur = db.execute('SELECT product_id, base_price, current_price, sale_since, sale_until FROM price_tracker')
    for pid, base, current, sale_since, sale_until in cur:
        if pid not in catalog_prices:
            continue
        cat_p = int(catalog_prices.get(pid) or 0)
        is_discounted = base > current > 0
        is_changed = current > 0 and cat_p > 0 and current != cat_p
        if not (is_discounted or is_changed):
            continue
        entry = [current, base]
        if sale_since or sale_until:
            entry.append(sale_since or '')
        if sale_until:
            entry.append(sale_until)
        projection[pid] = entry

    tmp = PRICES_JS_PATH.with_suffix('.tmp')
    tmp.write_text(
        'window.PRICES=' + json.dumps(projection, ensure_ascii=False, separators=(',', ':')) + ';\n',
        encoding='utf-8',
    )
    tmp.replace(PRICES_JS_PATH)
    discounted = sum(1 for v in projection.values() if v[1] > v[0])
    return len(projection), discounted
