"""Collect public Winenara (winenara.com) wine & liquor pickup catalog into SQLite partner_items."""
import concurrent.futures
from datetime import datetime, timezone
import html
import json
from pathlib import Path
import re
import sqlite3
import time
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[2]
DB_PATH = ROOT / 'data' / 'stock.sqlite'
UA = 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/122.0.0.0 Safari/537.36'
WINENARA_STORE_IDS = [
    'wn-bonjeom', 'wn-seorae', 'wn-seongsu', 'wn-songdo',
    'wn-cityhall', 'wn-yongsan', 'wn-apgujeong', 'wn-coex',
]

KIND_MAP = {
    '레드': '레드와인',
    '화이트': '화이트와인',
    '스파클링': '스파클링와인',
    '샴페인': '스파클링와인',
    '로제': '로제와인',
    '주정강화': '주정강화와인',
    '디저트': '디저트와인',
    '내츄럴': '내츄럴와인',
    '논알콜': '논알콜와인',
    '위스키': '위스키',
    '싱글몰트': '싱글몰트위스키',
    '블렌디드': '블렌디드위스키',
    '버번': '버번위스키',
    '사케': '일본술',
    '진': '진',
    '럼': '럼',
    '보드카': '보드카',
    '데킬라': '데킬라',
    '리큐르': '리큐르',
    '브랜디': '브랜디',
    '꼬냑': '브랜디',
}


def ensure_schema(db):
    db.execute(
        '''
        CREATE TABLE IF NOT EXISTS partner_items (
            id TEXT PRIMARY KEY,
            channel TEXT NOT NULL,
            external_id TEXT NOT NULL,
            name TEXT NOT NULL,
            en_name TEXT,
            category TEXT NOT NULL,
            kind TEXT,
            country TEXT,
            grapes TEXT,
            price INTEGER NOT NULL,
            base_price INTEGER NOT NULL,
            discount_percent INTEGER NOT NULL,
            stock_status TEXT NOT NULL,
            img_url TEXT,
            url TEXT NOT NULL,
            store_ids_json TEXT,
            updated_at TEXT NOT NULL
        )
        '''
    )
    db.execute('CREATE INDEX IF NOT EXISTS idx_partner_channel ON partner_items(channel)')


def fetch_html(url, retries=3):
    for attempt in range(retries):
        try:
            req = Request(url, headers={'User-Agent': UA})
            with urlopen(req, timeout=15) as r:
                return r.read().decode('utf-8', 'ignore')
        except Exception:
            if attempt < retries - 1:
                time.sleep(1.2 * (attempt + 1))
    return ''


def parse_int(text):
    digits = re.sub(r'[^0-9]', '', str(text or ''))
    return int(digits) if digits else 0


def infer_category(cat_cd, kind, name):
    if cat_cd == '10000':
        return 'wine'
    txt = f'{kind} {name}'
    if any(k in txt for k in ('위스키', '싱글몰트', '버번', '블렌디드', '스카치', '하이볼')):
        return 'whisky'
    if any(k in txt for k in ('사케', '일본술', '백주', '고량주', '중국술', '소주')):
        return 'sake'
    if any(k in txt for k in ('맥주', '라거', '에일', '사이더', '전통주', '막걸리')):
        return 'beer'
    if any(k in txt for k in ('진', '보드카', '럼', '데킬라', '메즈칼', '브랜디', '꼬냑', '리큐르', '버무스')):
        return 'spirits'
    return 'wine' if '와인' in txt else 'spirits'


def parse_page_items(page_html, cat_cd):
    idx = page_html.find('id="product_ul"')
    if idx < 0:
        idx = page_html.find("id='product_ul'")
    if idx < 0:
        return []
    tail = page_html[idx:]
    end_idx = tail.find('class="pagination"')
    if end_idx > 0:
        tail = tail[:end_idx]
    blocks = re.split(r'<div\s+class=["\']item["\']\s*>', tail)[1:]
    out = []
    for blk in blocks:
        m_cd = re.search(r'product_view\?product_cd=([A-Za-z0-9_-]+)', blk)
        if not m_cd:
            continue
        code = m_cd.group(1)
        m_name = re.search(r'class=["\']prd_name["\'][^>]*>.*?<a[^>]*>(.*?)</a>', blk, re.S)
        name = html.unescape(re.sub(r'<[^>]+>|\s+', ' ', m_name.group(1)).strip()) if m_name else ''
        if not name:
            continue
        # Sold out check
        is_sold_out = bool(re.search(r'sold_?out|품절', blk, re.I))
        m_img = re.search(r'<img[^>]+src=["\']([^"\']+)["\']', blk)
        img_url = ''
        if m_img:
            u = m_img.group(1).strip()
            img_url = ('https://www.winenara.com' + u) if u.startswith('/') else u
        labels = []
        m_lbl = re.search(r'class=["\']cate_label["\'][^>]*>(.*?)</div>', blk, re.S)
        if m_lbl:
            for sp in re.findall(r'<span[^>]*>(.*?)</span>', m_lbl.group(1), re.S):
                t = html.unescape(re.sub(r'<[^>]+>|\s+', ' ', sp).strip())
                if t:
                    labels.append(t)
        raw_kind = labels[0] if len(labels) >= 1 else ''
        country = labels[1] if len(labels) >= 2 else ''
        grapes = labels[2] if len(labels) >= 3 else ''
        kind = KIND_MAP.get(raw_kind, raw_kind)
        m_ins = re.search(r'<ins[^>]*>(.*?)</ins>', blk, re.S)
        m_del = re.search(r'<del[^>]*>(.*?)</del>', blk, re.S)
        price = parse_int(m_ins.group(1)) if m_ins else 0
        base_price = parse_int(m_del.group(1)) if m_del else price
        if price <= 0 and base_price > 0:
            price = base_price
        if price <= 0:
            continue
        if base_price < price:
            base_price = price
        dc = round((1 - price / base_price) * 100) if base_price > price else 0
        category = infer_category(cat_cd, kind, name)
        if not kind and category == 'wine':
            kind = '와인'
        out.append({
            'id': f'wn-{code}',
            'channel': 'winenara',
            'external_id': code,
            'name': name,
            'en_name': '',
            'category': category,
            'kind': kind,
            'country': country,
            'grapes': grapes,
            'price': price,
            'base_price': base_price,
            'discount_percent': dc,
            'stock_status': 'out' if is_sold_out else 'in',
            'img_url': img_url,
            'url': f'https://www.winenara.com/shop/product/product_view?product_cd={code}',
            'store_ids_json': json.dumps(WINENARA_STORE_IDS),
        })
    return out


def collect_category(cat_cd):
    base_url = f'https://www.winenara.com/shop/product/product_lists?sh_category1_cd={cat_cd}&page='
    items = {}
    page = 1
    batch = 4
    max_pages = 120
    consecutive_empty = 0
    with concurrent.futures.ThreadPoolExecutor(max_workers=batch) as pool:
        while page <= max_pages:
            p_nums = list(range(page, min(page + batch, max_pages + 1)))
            futs = [(p, pool.submit(fetch_html, base_url + str(p))) for p in p_nums]
            added_in_batch = 0
            for p, fut in futs:
                h = fut.result()
                rows = parse_page_items(h, cat_cd) if h else []
                if not rows:
                    consecutive_empty += 1
                    continue
                consecutive_empty = 0
                for r in rows:
                    if r['id'] not in items:
                        items[r['id']] = r
                        added_in_batch += 1
            if consecutive_empty >= 3 or added_in_batch == 0:
                break
            page += batch
    return list(items.values())


def collect():
    all_items = {}
    for cat_cd in ('10000', '20000'):
        rows = collect_category(cat_cd)
        for r in rows:
            all_items[r['id']] = r
        print(f'[Winenara] cat {cat_cd}: {len(rows)} items', flush=True)
    now = datetime.now(timezone.utc).isoformat(timespec='seconds')
    with sqlite3.connect(DB_PATH) as db:
        ensure_schema(db)
        db.execute("DELETE FROM partner_items WHERE channel='winenara'")
        db.executemany(
            '''
            INSERT OR REPLACE INTO partner_items
            (id, channel, external_id, name, en_name, category, kind, country, grapes,
             price, base_price, discount_percent, stock_status, img_url, url, store_ids_json, updated_at)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
            ''',
            [
                (
                    r['id'], r['channel'], r['external_id'], r['name'], r['en_name'],
                    r['category'], r['kind'], r['country'], r['grapes'],
                    r['price'], r['base_price'], r['discount_percent'], r['stock_status'],
                    r['img_url'], r['url'], r['store_ids_json'], now,
                )
                for r in all_items.values()
            ],
        )
    print(f'[Winenara] Saved {len(all_items)} unique items to SQLite partner_items', flush=True)
    return len(all_items)


if __name__ == '__main__':
    collect()
