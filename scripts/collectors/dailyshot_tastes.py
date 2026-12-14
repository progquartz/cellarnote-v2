"""Collect Dailyshot tasting notes, taste intensities, pairings, and specs from item SSR __NEXT_DATA__.

Usage:
  python3 scripts/collectors/dailyshot_tastes.py --limit 600
  python3 scripts/collectors/dailyshot_tastes.py --limit 0     # collect all remaining domestic items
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

DOMESTIC_SERVICE_TYPES = (0, 1, 2, 3, 7, 9, 10)
NEXT_DATA_RE = re.compile(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', re.S)
HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
    'Accept': 'text/html,application/xhtml+xml',
}

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS dailyshot_tastes (
    top_product_id INTEGER PRIMARY KEY,
    item_id INTEGER,
    aroma TEXT,
    taste TEXT,
    finish TEXT,
    tastes_json TEXT,
    pairings TEXT,
    country TEXT,
    region TEXT,
    grapes TEXT,
    alcohol TEXT,
    volume TEXT,
    vivino_score REAL,
    vivino_count INTEGER,
    status TEXT NOT NULL,
    checked_at TEXT NOT NULL
);
"""

UPSERT_SQL = """
INSERT INTO dailyshot_tastes (
    top_product_id, item_id, aroma, taste, finish, tastes_json,
    pairings, country, region, grapes, alcohol, volume,
    vivino_score, vivino_count, status, checked_at
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
ON CONFLICT(top_product_id) DO UPDATE SET
    item_id=excluded.item_id,
    aroma=excluded.aroma,
    taste=excluded.taste,
    finish=excluded.finish,
    tastes_json=excluded.tastes_json,
    pairings=excluded.pairings,
    country=excluded.country,
    region=excluded.region,
    grapes=excluded.grapes,
    alcohol=excluded.alcohol,
    volume=excluded.volume,
    vivino_score=excluded.vivino_score,
    vivino_count=excluded.vivino_count,
    status=excluded.status,
    checked_at=excluded.checked_at
"""


def now_iso():
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


def fetch_item_detail(top_id, item_id, retries=3):
    url = f'https://dailyshot.co/m/item/{top_id}?item={item_id}'
    for attempt in range(retries):
        try:
            if attempt > 0:
                time.sleep(0.7 * (2 ** attempt) + random.uniform(0.1, 0.3))
            req = Request(url, headers=HEADERS)
            with urlopen(req, timeout=15) as r:
                html = r.read().decode('utf-8', errors='ignore')
            m = NEXT_DATA_RE.search(html)
            if not m:
                return None, 'no_next_data'
            nd = json.loads(m.group(1))
            queries = nd.get('props', {}).get('pageProps', {}).get('dehydratedState', {}).get('queries') or []
            for q in queries:
                data = q.get('state', {}).get('data')
                if isinstance(data, dict) and ('tasting_notes' in data or 'information' in data or 'tastes' in data):
                    return data, 'ok'
            return None, 'no_detail_query'
        except HTTPError as e:
            if e.code in (404, 410):
                return None, f'http_{e.code}'
            if e.code in (429, 500, 502, 503, 504) and attempt < retries - 1:
                continue
            return None, f'http_{e.code}'
        except (URLError, OSError, ValueError):
            if attempt < retries - 1:
                continue
            return None, 'err'
    return None, 'err'


def parse_detail_row(top_id, item_id, data, status, ts):
    if not data:
        return (top_id, item_id, '', '', '', '[]', '', '', '', '', '', '', None, None, status, ts)

    aroma = taste = finish = ''
    for tn in data.get('tasting_notes') or []:
        lbl = str(tn.get('label') or tn.get('label_ko') or '').lower()
        val = str(tn.get('value') or '').strip()
        if not val:
            continue
        if 'aroma' in lbl or '향' in lbl:
            aroma = val
        elif 'taste' in lbl or '맛' in lbl:
            taste = val
        elif 'finish' in lbl or '여운' in lbl:
            finish = val

    tastes_raw = data.get('tastes') or []
    tastes_json = json.dumps(tastes_raw, ensure_ascii=False, separators=(',', ':'))
    pairings = str(data.get('pairing_foods') or '').strip()

    info_map = {}
    for inf in data.get('information') or []:
        k = str(inf.get('label') or '').strip()
        v = str(inf.get('value') or '').strip()
        if k and v:
            info_map[k] = v

    viv = data.get('vivino') or {}
    v_score = float(viv['score']) if isinstance(viv, dict) and viv.get('score') else None
    v_count = int(viv['review_count']) if isinstance(viv, dict) and viv.get('review_count') else None

    return (
        int(top_id),
        int(item_id),
        aroma,
        taste,
        finish,
        tastes_json,
        pairings,
        info_map.get('국가', ''),
        info_map.get('지역', ''),
        info_map.get('품종', ''),
        info_map.get('도수', ''),
        info_map.get('용량', ''),
        v_score,
        v_count,
        status,
        ts,
    )


def main():
    parser = argparse.ArgumentParser(description='Collect Dailyshot tasting notes & taste intensities')
    parser.add_argument('--limit', type=int, default=600, help='Max new top_product_ids to fetch (0 = all)')
    parser.add_argument('--workers', type=int, default=8)
    parser.add_argument('--delay', type=float, default=0.06)
    args = parser.parse_args()

    conn = sqlite3.connect(DB_PATH)
    conn.executescript(SCHEMA_SQL)
    conn.commit()

    # Select uncollected top_product_ids prioritized by review_count desc (in-stock domestic items)
    q = f"""
        SELECT d.top_product_id, MIN(d.id) AS item_id, MAX(COALESCE(d.review_count, 0)) AS rc
        FROM dailyshot_items d
        LEFT JOIN dailyshot_tastes t ON t.top_product_id = d.top_product_id
        WHERE t.top_product_id IS NULL
          AND d.top_product_id IS NOT NULL
          AND d.service_type IN ({','.join(map(str, DOMESTIC_SERVICE_TYPES))})
          AND COALESCE(d.price_usd, 0) = 0
          AND d.status = 0 AND COALESCE(d.stock, 1) > 0
          AND d.category NOT IN ('식품', '주류 용품', '')
        GROUP BY d.top_product_id
        ORDER BY rc DESC, d.top_product_id ASC
    """
    if args.limit > 0:
        q += f' LIMIT {args.limit}'

    targets = [(r[0], r[1]) for r in conn.execute(q).fetchall()]
    print(f'[Dailyshot Tastes] Targets to fetch: {len(targets):,} (workers={args.workers})')
    if not targets:
        conn.close()
        return

    ts = now_iso()
    t0 = time.time()
    ok_cnt = 0
    with_taste = 0
    batch = []

    def worker(pair):
        tid, iid = pair
        time.sleep(args.delay + random.uniform(0, 0.06))
        data, st = fetch_item_detail(tid, iid)
        return parse_detail_row(tid, iid, data, st, ts)

    done = 0
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as ex:
        for row in ex.map(worker, targets):
            done += 1
            batch.append(row)
            if row[14] == 'ok':
                ok_cnt += 1
                if row[2] or row[3] or row[4] or (row[5] and row[5] != '[]'):
                    with_taste += 1
            if len(batch) >= 50:
                conn.executemany(UPSERT_SQL, batch)
                conn.commit()
                batch.clear()
                print(f'  progress: {done}/{len(targets)} | ok={ok_cnt} | with_taste={with_taste} | {time.time() - t0:.1f}s')

    if batch:
        conn.executemany(UPSERT_SQL, batch)
        conn.commit()

    total_db = conn.execute("SELECT COUNT(*) FROM dailyshot_tastes WHERE status='ok'").fetchone()[0]
    total_with_notes = conn.execute(
        "SELECT COUNT(*) FROM dailyshot_tastes WHERE status='ok' AND (aroma!='' OR taste!='' OR finish!='' OR tastes_json!='[]')"
    ).fetchone()[0]
    print(f'\n[Dailyshot Tastes] Done in {time.time() - t0:.1f}s. Fetched ok={ok_cnt}/{len(targets)}, with_taste={with_taste}.')
    print(f'[Dailyshot Tastes] Total in SQLite: {total_db:,} ok ({total_with_notes:,} with tasting notes/intensities)')
    conn.close()


if __name__ == '__main__':
    main()
