"""Collect public Kihya (kihya.com) domestic pickup catalog into SQLite partner_items."""
import concurrent.futures
from datetime import datetime, timezone
import html
from pathlib import Path
import re
import sqlite3
import time
from urllib.request import Request, urlopen

from .winenara import ensure_schema

ROOT = Path(__file__).resolve().parents[2]
DB_PATH = ROOT / 'data' / 'stock.sqlite'
UA = 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/122.0.0.0 Safari/537.36'

# Domestic pickup categories (excludes 022 해외직구, 050 안주·용품)
KIHYA_CATS = [
    ('041', 'sake', '일본술'),
    ('042', 'whisky', '위스키'),
    ('043', 'sake', '일본술'),
    ('044', 'wine', '와인'),
    ('045', 'spirits', '리큐르'),
    ('046', 'beer', '맥주'),
    ('047', 'sake', '중국술'),
    ('048', 'beer', '증류주'),
    ('049', 'spirits', '기타주류'),
]

CLEAN_PREFIX_RE = re.compile(r'^(?:\[[^\]]+\]\s*)+')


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


def refine_kind(default_kind, name):
    t = name
    if default_kind == '위스키':
        if '싱글몰트' in t:
            return '싱글몰트위스키'
        if '버번' in t:
            return '버번위스키'
        if '블렌디드' in t:
            return '블렌디드위스키'
        if any(k in t for k in ('야마자키', '히비키', '하쿠슈', '닛카', '산토리', '재패니즈', '일본')):
            return '일본위스키'
        return '싱글몰트위스키' if '몰트' in t else '블렌디드위스키'
    if default_kind == '와인':
        if '스파클링' in t or '샴페인' in t or '프로세코' in t or '까바' in t or '모스카토' in t:
            return '스파클링와인'
        if '로제' in t:
            return '로제와인'
        if '화이트' in t or '샤르도네' in t or '소비뇽' in t or '리슬링' in t:
            return '화이트와인'
        return '레드와인'
    if default_kind == '기타주류':
        if '진' in t:
            return '진'
        if '럼' in t:
            return '럼'
        if '보드카' in t:
            return '보드카'
        if '데킬라' in t or '테킬라' in t:
            return '데킬라'
        if '브랜디' in t or '꼬냑' in t or '코냑' in t:
            return '브랜디'
    return default_kind


def parse_page_items(page_html, cat_id, default_cat, default_kind):
    # Split on product boxes
    blocks = re.split(r'<div[^>]*class=["\'][^"\']*goods_prd_item\d*_box[^"\']*["\'][^>]*>', page_html)[1:]
    out = []
    for blk in blocks:
        m_no = re.search(r'goodsNo=([0-9]+)', blk)
        if not m_no:
            continue
        gno = m_no.group(1)
        m_name = re.search(r'class=["\'][^"\']*prd_name[^"\']*["\'][^>]*>(.*?)</li>', blk, re.S)
        raw_name = html.unescape(re.sub(r'<[^>]+>|\s+', ' ', m_name.group(1)).strip()) if m_name else ''
        if not raw_name:
            continue
        if '해외직구' in raw_name or '직구' in raw_name:
            continue
        name = CLEAN_PREFIX_RE.sub('', raw_name).strip() or raw_name
        is_sold_out = bool(re.search(r'soldout|품절', blk, re.I))
        m_img = re.search(r'<img[^>]+src=["\']([^"\']+)["\']', blk)
        img_url = m_img.group(1).strip() if m_img else ''
        if img_url.startswith('//'):
            img_url = 'https:' + img_url
        elif img_url.startswith('/'):
            img_url = 'https://www.kihya.com' + img_url
        m_price = re.search(r'class=["\']c_price["\'][^>]*>(.*?)</span>', blk, re.S)
        m_fixed = re.search(r'class=["\'][^"\']*fixed[-_]price[^"\']*["\'][^>]*>(.*?)</li>', blk, re.S)
        price = parse_int(m_price.group(1)) if m_price else 0
        base_price = parse_int(m_fixed.group(1)) if m_fixed else price
        if price <= 0 and base_price > 0:
            price = base_price
        if price <= 0:
            continue
        if base_price < price:
            base_price = price
        dc = round((1 - price / base_price) * 100) if base_price > price else 0
        kind = refine_kind(default_kind, name)
        out.append({
            'id': f'kh-{gno}',
            'channel': 'kihya',
            'external_id': gno,
            'name': name,
            'en_name': '',
            'category': default_cat,
            'kind': kind,
            'country': '',
            'grapes': '',
            'price': price,
            'base_price': base_price,
            'discount_percent': dc,
            'stock_status': 'out' if is_sold_out else 'in',
            'img_url': img_url,
            'url': f'https://www.kihya.com/goods/goods_view.php?goodsNo={gno}',
            'store_ids_json': '[]',
        })
    return out


def collect_category(cat_cd, default_cat, default_kind):
    base_url = f'https://www.kihya.com/goods/goods_list.php?cateCd={cat_cd}&page='
    items = {}
    page = 1
    batch = 6
    max_pages = 150
    with concurrent.futures.ThreadPoolExecutor(max_workers=batch) as pool:
        while page <= max_pages:
            p_nums = list(range(page, min(page + batch, max_pages + 1)))
            futs = [(p, pool.submit(fetch_html, base_url + str(p))) for p in p_nums]
            added_in_batch = 0
            for p, fut in futs:
                h = fut.result()
                rows = parse_page_items(h, cat_cd, default_cat, default_kind) if h else []
                for r in rows:
                    if r['id'] not in items:
                        items[r['id']] = r
                        added_in_batch += 1
            if added_in_batch == 0:
                break
            page += batch
    return list(items.values())


def collect():
    all_items = {}
    for cat_cd, default_cat, default_kind in KIHYA_CATS:
        rows = collect_category(cat_cd, default_cat, default_kind)
        for r in rows:
            all_items[r['id']] = r
        print(f'[Kihya] cat {cat_cd} ({default_kind}): {len(rows)} items', flush=True)
    now = datetime.now(timezone.utc).isoformat(timespec='seconds')
    with sqlite3.connect(DB_PATH) as db:
        ensure_schema(db)
        db.execute("DELETE FROM partner_items WHERE channel='kihya'")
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
    print(f'[Kihya] Saved {len(all_items)} unique items to SQLite partner_items', flush=True)
    return len(all_items)


if __name__ == '__main__':
    collect()
