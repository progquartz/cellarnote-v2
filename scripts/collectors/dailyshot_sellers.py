"""Collect store region/address metadata per unique Dailyshot seller_id (for direct store-pickup items).

Formats `short_region` concisely:
  - Seoul: "서울 강남구", "서울 송파구", etc. (includes 구)
  - Non-Seoul: "경기", "부산", "대구", "인천", "제주", etc. (province/metro level only)
"""
import argparse
import concurrent.futures
from datetime import datetime, timezone
import json
from pathlib import Path
import random
import re
import sqlite3
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[2]
DB_PATH = ROOT / 'data' / 'stock.sqlite'

NEXT_DATA_RE = re.compile(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', re.S)
HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
    'Accept': 'text/html,application/xhtml+xml',
}

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS dailyshot_sellers (
    seller_id INTEGER PRIMARY KEY,
    service_type INTEGER,
    name TEXT,
    address TEXT,
    raw_region TEXT,
    short_region TEXT,
    brand_name TEXT,
    status TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
"""

PROVINCE_MAP = [
    (r'서울', '서울'),
    (r'경기', '경기'),
    (r'인천', '인천'),
    (r'부산', '부산'),
    (r'대구', '대구'),
    (r'대전', '대전'),
    (r'광주', '광주'),
    (r'울산', '울산'),
    (r'세종', '세종'),
    (r'강원', '강원'),
    (r'충청북도|충북', '충북'),
    (r'충청남도|충남', '충남'),
    (r'전라북도|전북|전북특별', '전북'),
    (r'전라남도|전남', '전남'),
    (r'경상북도|경북', '경북'),
    (r'경상남도|경남', '경남'),
    (r'제주', '제주'),
]


def format_short_region(raw_region, address):
    """Seoul -> '서울 OO구', Non-Seoul -> '경기'/'부산'/'대구' etc."""
    text = f"{raw_region or ''} {address or ''}".strip()
    if not text:
        return ''
    if '서울' in text:
        m = re.search(r'([가-힣]{1,5}구)\b', text)
        if m:
            return f'서울 {m.group(1)}'
        return '서울'
    for pat, short in PROVINCE_MAP:
        if re.search(pat, text):
            return short
    return ''


def fetch_seller_by_id(seller_id, retries=3):
    url = f'https://api.dailyshot.co/sellers/{seller_id}/'
    api_headers = {
        'User-Agent': HEADERS['User-Agent'],
        'Accept': 'application/json',
    }
    for attempt in range(retries):
        try:
            if attempt > 0:
                time.sleep(0.5 * (2 ** attempt) + random.uniform(0.1, 0.2))
            req = Request(url, headers=api_headers)
            with urlopen(req, timeout=10) as r:
                d = json.loads(r.read().decode('utf-8', errors='ignore'))
            if isinstance(d, dict) and d.get('id'):
                return d, 'ok'
            return None, 'no_seller'
        except HTTPError as e:
            if e.code in (404, 410):
                return None, f'http_{e.code}'
            if e.code in (429, 500, 502, 503, 504) and attempt < retries - 1:
                continue
            return None, f'http_{e.code}'
        except (URLError, OSError, ValueError):
            if attempt < retries - 1:
                continue
            return None, 'net_err'
    return None, 'failed'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--workers', type=int, default=8)
    ap.add_argument('--limit', type=int, default=0)
    args = ap.parse_args()

    conn = sqlite3.connect(DB_PATH)
    conn.execute(SCHEMA_SQL)
    conn.commit()

    already = {r[0] for r in conn.execute("SELECT seller_id FROM dailyshot_sellers WHERE status='ok'")}
    rows = conn.execute("""
        SELECT seller_id, service_type, MIN(top_product_id), MIN(id)
        FROM dailyshot_items
        WHERE seller_id IS NOT NULL
          AND service_type IN (1, 2, 9)
          AND status = 0
          AND COALESCE(stock, 0) > 0
        GROUP BY seller_id
        ORDER BY COUNT(*) DESC
    """).fetchall()

    todo = [r for r in rows if r[0] not in already]
    if args.limit > 0:
        todo = todo[:args.limit]
    print(f'Unique active store-pickup sellers: {len(rows)} total, {len(already)} cached, {len(todo)} to fetch')
    if not todo:
        return

    ts = datetime.now(timezone.utc).isoformat(timespec='seconds')
    ok_cnt = 0
    done = 0

    def worker(row):
        sid, st, tid, iid = row
        seller, status = fetch_seller_by_id(sid)
        return sid, st, seller, status

    with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as ex:
        futs = [ex.submit(worker, r) for r in todo]
        batch = []
        for f in concurrent.futures.as_completed(futs):
            sid, st, seller, status = f.result()
            done += 1
            if seller:
                name = seller.get('name') or ''
                addr = seller.get('address') or ''
                raw_reg = seller.get('region') or ''
                short_reg = format_short_region(raw_reg, addr)
                brand = (seller.get('seller_brand') or {}).get('name') if isinstance(seller.get('seller_brand'), dict) else ''
                batch.append((sid, st, name, addr, raw_reg, short_reg, brand or '', 'ok', ts))
                ok_cnt += 1
            else:
                batch.append((sid, st, '', '', '', '', '', status, ts))
            if len(batch) >= 25:
                conn.executemany(
                    'INSERT OR REPLACE INTO dailyshot_sellers VALUES (?,?,?,?,?,?,?,?,?)',
                    batch,
                )
                conn.commit()
                batch.clear()
                print(f'  progress: {done}/{len(todo)} (ok={ok_cnt})', flush=True)
        if batch:
            conn.executemany(
                'INSERT OR REPLACE INTO dailyshot_sellers VALUES (?,?,?,?,?,?,?,?,?)',
                batch,
            )
            conn.commit()

    print(f'Done! Collected {ok_cnt}/{len(todo)} sellers.')
    for reg, cnt in conn.execute(
        "SELECT short_region, COUNT(*) FROM dailyshot_sellers WHERE status='ok' GROUP BY short_region ORDER BY COUNT(*) DESC LIMIT 20"
    ):
        print(f'  {reg or "(미확인)":<12}: {cnt}개 매장')


if __name__ == '__main__':
    main()
