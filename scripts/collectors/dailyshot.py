"""Collect full public Dailyshot catalog into data/stock.sqlite (dailyshot_items table).

Usage:
  python3 scripts/collectors/dailyshot.py
  python3 scripts/collectors/dailyshot.py --max-pages 5   # quick smoke test
"""
import argparse
import concurrent.futures
from datetime import datetime, timezone
import json
import math
from pathlib import Path
import random
import sqlite3
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[2]
DB_PATH = ROOT / 'data' / 'stock.sqlite'

API_URL = 'https://api.dailyshot.co/items/?page={page}&page_size={page_size}'
HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
    'Accept': 'application/json',
}

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS dailyshot_items (
    id INTEGER PRIMARY KEY,
    top_product_id INTEGER,
    top_product_name TEXT,
    name TEXT NOT NULL,
    en_name TEXT,
    category TEXT,
    subcategory TEXT,
    service_type INTEGER,
    expose_service INTEGER,
    status INTEGER,
    stock INTEGER,
    price INTEGER,
    benefit_price INTEGER,
    discount_percent INTEGER,
    price_usd REAL,
    vivino_score REAL,
    review_rate REAL,
    review_count INTEGER,
    sales_count INTEGER,
    volume_text TEXT,
    thumbnail_image TEXT,
    tags_json TEXT,
    raw_json TEXT,
    seller_id INTEGER,
    updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_ds_top_product ON dailyshot_items(top_product_id);
CREATE INDEX IF NOT EXISTS idx_ds_category ON dailyshot_items(category, subcategory);
CREATE INDEX IF NOT EXISTS idx_ds_status_price ON dailyshot_items(status, price);
CREATE INDEX IF NOT EXISTS idx_ds_seller ON dailyshot_items(seller_id);
"""

UPSERT_SQL = """
INSERT INTO dailyshot_items (
    id, top_product_id, top_product_name, name, en_name,
    category, subcategory, service_type, expose_service, status,
    stock, price, benefit_price, discount_percent, price_usd,
    vivino_score, review_rate, review_count, sales_count,
    volume_text, thumbnail_image, tags_json, raw_json, seller_id, updated_at
) VALUES (
    ?, ?, ?, ?, ?,
    ?, ?, ?, ?, ?,
    ?, ?, ?, ?, ?,
    ?, ?, ?, ?,
    ?, ?, ?, ?, ?, ?
)
ON CONFLICT(id) DO UPDATE SET
    top_product_id=excluded.top_product_id,
    top_product_name=excluded.top_product_name,
    name=excluded.name,
    en_name=excluded.en_name,
    category=excluded.category,
    subcategory=excluded.subcategory,
    service_type=excluded.service_type,
    expose_service=excluded.expose_service,
    status=excluded.status,
    stock=excluded.stock,
    price=excluded.price,
    benefit_price=excluded.benefit_price,
    discount_percent=excluded.discount_percent,
    price_usd=excluded.price_usd,
    vivino_score=excluded.vivino_score,
    review_rate=excluded.review_rate,
    review_count=excluded.review_count,
    sales_count=excluded.sales_count,
    volume_text=excluded.volume_text,
    thumbnail_image=excluded.thumbnail_image,
    tags_json=excluded.tags_json,
    raw_json=excluded.raw_json,
    seller_id=excluded.seller_id,
    updated_at=excluded.updated_at
"""


def now_iso():
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


def fetch_page(page, page_size=100, retries=4):
    url = API_URL.format(page=page, page_size=page_size)
    for attempt in range(retries):
        try:
            if attempt > 0:
                time.sleep(0.8 * (2 ** attempt) + random.uniform(0.1, 0.4))
            req = Request(url, headers=HEADERS)
            with urlopen(req, timeout=20) as resp:
                return json.loads(resp.read().decode('utf-8'))
        except HTTPError as e:
            if e.code == 404:
                return {'results': [], 'count': 0}
            if e.code in (429, 500, 502, 503, 504) and attempt < retries - 1:
                continue
            raise
        except (URLError, OSError, ValueError):
            if attempt < retries - 1:
                continue
            raise
    return {'results': [], 'count': 0}


def row_from_item(item, ts):
    if not all(field in item for field in ('price', 'benefit_price', 'discount_percent', 'status')):
        raise ValueError(f"Missing Dailyshot price or status field for {item.get('id')}")
    tags = item.get('tags')
    tags_json = json.dumps(tags, ensure_ascii=False) if tags else '[]'
    raw_json = None
    return (
        int(item['id']),
        item.get('top_product_id'),
        item.get('top_product_name'),
        str(item.get('name') or ''),
        item.get('en_name'),
        item.get('category'),
        item.get('subcategory'),
        item.get('service_type'),
        item.get('expose_service'),
        item.get('status'),
        item.get('stock'),
        item.get('price'),
        item.get('benefit_price'),
        item.get('discount_percent'),
        item.get('price_usd'),
        item.get('vivino_score'),
        item.get('review_rate'),
        item.get('review_count'),
        item.get('sales_count'),
        item.get('thumbnail_display_volume'),
        item.get('thumbnail_image'),
        tags_json,
        raw_json,
        item.get('seller_id'),
        ts,
    )


def print_summary(conn):
    total = conn.execute('SELECT COUNT(*) FROM dailyshot_items').fetchone()[0]
    uniq_top = conn.execute('SELECT COUNT(DISTINCT top_product_id) FROM dailyshot_items WHERE top_product_id IS NOT NULL').fetchone()[0]
    print(f'\n=== Dailyshot SQLite Summary ===')
    print(f'Total items: {total:,} | Unique top_product_id: {uniq_top:,}')

    print('\nBy service_type:')
    for st, cnt, in_cnt in conn.execute(
        'SELECT service_type, COUNT(*), SUM(CASE WHEN status=0 AND COALESCE(stock,0)>0 THEN 1 ELSE 0 END) '
        'FROM dailyshot_items GROUP BY service_type ORDER BY COUNT(*) DESC'
    ):
        print(f'  service_type={str(st):>4} : {cnt:>6,} (in-stock active: {in_cnt or 0:>6,})')

    print('\nBy category:')
    for cat, cnt, uniq in conn.execute(
        'SELECT category, COUNT(*), COUNT(DISTINCT top_product_id) '
        'FROM dailyshot_items GROUP BY category ORDER BY COUNT(*) DESC'
    ):
        print(f'  {str(cat):<14} : {cnt:>6,} items ({uniq:>5,} unique products)')


def main():
    parser = argparse.ArgumentParser(description='Collect Dailyshot full public catalog')
    parser.add_argument('--page-size', type=int, default=100)
    parser.add_argument('--workers', type=int, default=4)
    parser.add_argument('--start-page', type=int, default=1)
    parser.add_argument('--max-pages', type=int, default=0, help='0 = all pages')
    parser.add_argument('--delay', type=float, default=0.18, help='polite delay per worker request (s)')
    args = parser.parse_args()

    conn = sqlite3.connect(DB_PATH)
    conn.executescript(SCHEMA_SQL)
    conn.commit()

    ts = now_iso()
    first = fetch_page(args.start_page, page_size=args.page_size)
    total_count = int(first.get('count') or 0)
    total_pages = max(1, math.ceil(total_count / args.page_size))
    end_page = min(total_pages, args.start_page + args.max_pages - 1) if args.max_pages > 0 else total_pages

    print(f'[Dailyshot] count={total_count:,}, page_size={args.page_size}, fetching pages {args.start_page}..{end_page} (workers={args.workers})')

    rows = [row_from_item(it, ts) for it in first.get('results') or [] if it.get('id')]
    conn.executemany(UPSERT_SQL, rows)
    conn.commit()
    saved = len(rows)
    failed_pages = []
    t0 = time.time()

    remaining = list(range(args.start_page + 1, end_page + 1))

    def worker(p):
        time.sleep(args.delay + random.uniform(0, 0.12))
        data = fetch_page(p, page_size=args.page_size)
        items = data.get('results') or []
        if not items:
            raise ValueError('Empty Dailyshot page')
        return p, items

    batch = []
    done_pages = 1
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as ex:
        future_map = {ex.submit(worker, p): p for p in remaining}
        for fut in concurrent.futures.as_completed(future_map):
            p = future_map[fut]
            done_pages += 1
            try:
                _, items = fut.result()
                for it in items:
                    if it.get('id'):
                        batch.append(row_from_item(it, ts))
            except Exception as e:
                failed_pages.append((p, str(e)))
                print(f'  [WARN] page {p} failed: {e}')

            if len(batch) >= 1000 or done_pages % 25 == 0:
                if batch:
                    conn.executemany(UPSERT_SQL, batch)
                    conn.commit()
                    saved += len(batch)
                    batch.clear()
                elapsed = time.time() - t0
                print(f'  progress: {done_pages}/{end_page - args.start_page + 1} pages | saved {saved:,} items | {elapsed:.1f}s')

    if batch:
        conn.executemany(UPSERT_SQL, batch)
        conn.commit()
        saved += len(batch)

    print(f'\n[Dailyshot] Done in {time.time() - t0:.1f}s. Saved {saved:,} items. Failed pages: {len(failed_pages)}')
    if failed_pages:
        print('Failed pages:', failed_pages[:20])

    print_summary(conn)
    conn.close()


if __name__ == '__main__':
    main()
