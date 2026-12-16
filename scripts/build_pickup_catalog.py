"""Build unified multi-channel pickup offers (dist/offers.js) and Dailyshot catalog (dist/dailyshot_catalog.js).

Features:
  1. Deduplicates Dailyshot domestic pickup/delivery items by top_product_id (lowest in-stock price wins).
  2. Matches Bottle Bunker (official & jamsil) items with Dailyshot items via:
       - Exact link from liquor_rating.ds_top_id
       - Strict attribute guards (category, wine color, whisky age, bottle volume bucket)
       - Exact normalized Korean/English name or high-precision token Jaccard (>= 0.86)
  3. Outputs:
       - dist/offers.js            : Cross-channel sorted price offers per canonical product ID (lowest first)
       - dist/dailyshot_catalog.js : Dailyshot-exclusive domestic pickup/delivery items not in Bottle Bunker
       - SQLite product_offer_links table for auditability
"""
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import sqlite3

ROOT = Path(__file__).resolve().parents[1]
DB_PATH = ROOT / 'data' / 'stock.sqlite'
DIST = ROOT / 'dist'

DOMESTIC_SERVICE_TYPES = {0, 1, 2, 3, 7, 9, 10}
EXCLUDED_DS_CATEGORIES = {'식품', '주류 용품', '', None}

NOISE_PATTERNS = [
    r'\[[^\]]*\]',
    r'\([^)]*(?:패키지|기획|증정|글라스|잔|전용|한정|세트|케이스|미니어쳐|미니|병|캔|팩|직구|예약|특가|할인|ml|l|도|%)[^)]*\)',
    r'\b(?:EA|ML|CL|YO|YRS?|YEARS?|LIMITED|EDITION|PACKAGE|GIFT|SET|BOX|CASE|MINI|MINIATURE|NV)\b',
    r'(?:패키지|기획|전용잔|글라스|잔증정|한정판|한정수량|선물세트|세트|케이스|미니어쳐|미니어처|병|팩|캔|입고|재입고)',
    r'\b\d+(?:\.\d+)?\s*(?:ml|l|cl|도|%)\b',
]
AGE_RE = re.compile(r'(?:^|[^\d])(\d{1,2})\s*(?:년|yo|y\.?o\.?|yr|yrs|years?|y\b)', re.I)
VOL_RE = re.compile(r'(\d+(?:\.\d+)?)\s*(ml|l\b)', re.I)
PAREN_VOL_RE = re.compile(r'\((200|300|350|375|500|700|720|750|1000|1500)\)')
TOKEN_RE = re.compile(r'[가-힣a-z0-9]+', re.I)

STOPWORDS = {
    'the', 'of', 'and', 'de', 'la', 'le', 'les', 'du', 'des', 'wine', 'red', 'white',
    'single', 'malt', 'scotch', 'whisky', 'whiskey', 'blended', 'bourbon', 'japanese',
    'gin', 'rum', 'vodka', 'tequila', 'brandy', 'cognac', 'liqueur', 'sake', 'junmai',
    '와인', '레드와인', '화이트와인', '스파클링와인', '로제와인', '위스키', '싱글몰트',
    '블렌디드', '버번', '사케', '일본술', '중국술', '리큐르', '브랜디', '보드카', '데킬라',
    '진', '럼', '더', '플러스', '샤또', '샤토', '도멘', '까베르네', '카베르네', '소비뇽',
}


def load_js_var(path):
    raw = Path(path).read_text(encoding='utf-8')
    return json.loads(raw[raw.index('=') + 1:].strip().rstrip(';'))


def now_iso():
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


def clean_name(text):
    s = str(text or '')
    for pat in NOISE_PATTERNS:
        s = re.sub(pat, ' ', s, flags=re.I)
    s = re.sub(r'[^가-힣a-zA-Z0-9\s]', ' ', s)
    return re.sub(r'\s+', ' ', s).strip().lower()


def compact_key(text):
    return re.sub(r'\s+', '', clean_name(text))


def extract_ages(text):
    return frozenset(int(m.group(1)) for m in AGE_RE.finditer(str(text or '')) if 3 <= int(m.group(1)) <= 60)


def extract_vol_ml(text, vol_text=''):
    for src in (vol_text, text):
        s = str(src or '')
        m = VOL_RE.search(s)
        if m:
            n = float(m.group(1))
            ml = round(n * 1000) if m.group(2).lower() == 'l' else round(n)
            if 50 <= ml <= 6000:
                return ml
        m2 = PAREN_VOL_RE.search(s)
        if m2:
            return int(m2.group(1))
    return None


def vol_bucket(ml, text=''):
    s = str(text or '').lower()
    if ml is not None:
        if ml <= 250:
            return 'mini'
        if ml <= 450:
            return 'half'
        if ml <= 1050:
            return 'std'
        return 'magnum'
    if any(k in s for k in ('미니어쳐', '미니어처', 'miniature', '200ml', '(200)')):
        return 'mini'
    if any(k in s for k in ('하프', 'half', '375ml')):
        return 'half'
    if any(k in s for k in ('매그넘', 'magnum', '1.5l', '1500ml')):
        return 'magnum'
    return 'std'


def is_package_text(text):
    s = str(text or '').lower()
    return any(k in s for k in ('전용잔', '글라스', '패키지', '선물세트', '기획', '세트', 'package', 'gift', 'glass'))


def map_ds_category(ds_cat, ds_sub):
    c = str(ds_cat or '').strip()
    sub = str(ds_sub or '').strip()
    if c == '와인':
        if '레드' in sub:
            return 'wine', '레드와인'
        if '화이트' in sub:
            return 'wine', '화이트와인'
        if '스파클링' in sub or '샴페인' in sub:
            return 'wine', '스파클링와인'
        if '로제' in sub:
            return 'wine', '로제와인'
        if '주정강화' in sub or '포트' in sub or '셰리' in sub:
            return 'wine', '주정강화와인'
        if '내추럴' in sub or '내츄럴' in sub:
            return 'wine', '내츄럴와인'
        return 'wine', '레드와인' if not sub else f'{sub}와인'
    if c == '위스키':
        if '싱글몰트' in sub:
            return 'whisky', '싱글몰트위스키'
        if '버번' in sub or '아메리칸' in sub:
            return 'whisky', '버번위스키'
        if '재패니즈' in sub or '일본' in sub:
            return 'whisky', '일본위스키'
        return 'whisky', '블렌디드위스키'
    if c in ('리큐르', '브랜디', '럼'):
        return 'spirits', c
    if c == '사케':
        return 'sake', '일본술'
    if c == '백주':
        return 'sake', '중국술'
    if c in ('우리술', '맥주'):
        return 'beer', sub or c
    # 기타: 진/보드카/데킬라 등 세부 분류
    if any(k in sub for k in ('진', '보드카', '데킬라', '리큐르', '브랜디', '코냑', '럼')):
        return 'spirits', sub
    return 'etc', sub or c or '기타'


def wine_color(kind, text=''):
    s = f'{kind} {text}'.lower()
    if '스파클링' in s or '샴페인' in s or '브뤼' in s or '까바' in s or '프로세코' in s or '모스카토' in s:
        return 'sparkling'
    if '로제' in s or 'rose' in s or 'rosé' in s:
        return 'rose'
    if '화이트' in s or 'white' in s or '샤블리' in s or '소비뇽 블랑' in s or '샤르도네' in s or '리슬링' in s:
        return 'white'
    if '레드' in s or 'red' in s or '주정강화' in s or '포트' in s:
        return 'red'
    return ''


def tokenize_core(text):
    toks = set(TOKEN_RE.findall(clean_name(text)))
    core = {t for t in toks if len(t) > 1 and t not in STOPWORDS}
    return core or toks


NATIONWIDE_SERVICE_TYPES = {0, 7, 10}
STORE_SERVICE_TYPES = {1, 2, 9}
DELIVERY_SERVICE_TYPES = {3}


def ds_pickup_label(service_type, store_region=''):
    if service_type in DELIVERY_SERVICE_TYPES:
        return '데일리샷 택배', 'delivery'
    if service_type in NATIONWIDE_SERVICE_TYPES:
        return '데일리샷 전국픽업', 'nationwide'
    if service_type in STORE_SERVICE_TYPES:
        lbl = f'매장 방문 필요 ({store_region})' if store_region else '매장 방문 필요'
        return lbl, 'store'
    if service_type == 6:
        return '데일리샷 직구', 'overseas'
    return '데일리샷 픽업', 'nationwide'


def calc_ds_base_price(price, discount_pct):
    if price and discount_pct and 1 <= discount_pct < 90:
        return int(round(price / (1 - discount_pct / 100.0) / 100.0) * 100)
    return price


def price_ratio_ok(p1, p2, max_ratio=2.2):
    if not (p1 > 0 and p2 > 0):
        return True
    lo, hi = (p1, p2) if p1 <= p2 else (p2, p1)
    return (hi / lo) <= max_ratio


def sort_offers(offers):
    # In-stock first, then lowest price, then Bottle Bunker official before others on tie
    def key(o):
        st_rank = 0 if o[3] == 'in' else (1 if o[3] == 'unknown' else 2)
        return (st_rank, o[1] if o[1] > 0 else 999999999, o[0])
    # Deduplicate by source label keeping best offer per channel
    by_label = {}
    for o in sorted(offers, key=key):
        lbl = o[0]
        if lbl not in by_label:
            by_label[lbl] = o
    return sorted(by_label.values(), key=key)


def main():
    conn = sqlite3.connect(DB_PATH)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS product_offer_links (
            offer_id TEXT PRIMARY KEY,
            canonical_id TEXT NOT NULL,
            match_method TEXT NOT NULL,
            match_score REAL NOT NULL,
            updated_at TEXT NOT NULL
        )
    """)
    conn.execute("CREATE INDEX IF NOT EXISTS idx_links_canonical ON product_offer_links(canonical_id)")

    # 1. Load Bottle Bunker catalogs + stock + prices + liquor_rating links
    bb_wines = load_js_var(DIST / 'catalog.js')
    bb_liquors = load_js_var(DIST / 'liquor_catalog.js')
    bb_stock = load_js_var(DIST / 'stock.js')
    bb_prices = load_js_var(DIST / 'prices.js')

    bb_all = bb_wines + bb_liquors
    lr_by_code = {}
    for code, ds_top_id, score, status in conn.execute(
        "SELECT item_code, ds_top_id, match_score, status FROM liquor_rating WHERE status='matched' AND ds_top_id IS NOT NULL"
    ):
        lr_by_code[str(code)] = (int(ds_top_id), float(score or 1.0))

    # Load Dailyshot tasting notes & specs if collected
    ds_tastes = {}
    try:
        for r in conn.execute("""
            SELECT top_product_id, aroma, taste, finish, tastes_json,
                   pairings, country, region, grapes, alcohol, volume,
                   vivino_score, vivino_count
            FROM dailyshot_tastes WHERE status='ok'
        """):
            ds_tastes[int(r[0])] = r[1:]
    except sqlite3.OperationalError:
        pass
    print(f'[Build] Dailyshot taste profiles available: {len(ds_tastes):,}')

    # Load seller short_region map for direct store-pickup items
    seller_regions = {}
    try:
        for sid, sreg in conn.execute("SELECT seller_id, short_region FROM dailyshot_sellers WHERE status='ok' AND COALESCE(short_region, '') != ''"):
            seller_regions[int(sid)] = str(sreg)
    except sqlite3.OperationalError:
        pass
    print(f'[Build] Dailyshot store regions loaded: {len(seller_regions):,} sellers')

    # 2. Load & group Dailyshot domestic items by top_product_id (tracking nationwide/delivery AND store separately)
    ds_groups = {}
    ds_nationwide = {}
    ds_store = {}
    rows = conn.execute("""
        SELECT id, top_product_id, top_product_name, name, en_name,
               category, subcategory, service_type, status, stock,
               price, benefit_price, discount_percent, price_usd,
               vivino_score, review_rate, review_count, sales_count,
               volume_text, thumbnail_image, tags_json, seller_id
        FROM dailyshot_items
        WHERE status IS NOT NULL AND price > 0 AND COALESCE(price_usd, 0) = 0
    """).fetchall()

    for r in rows:
        (ds_id, top_id, top_name, name, en_name,
         ds_cat, ds_sub, st, status, stock_qty,
         price, benefit_price, disc_pct, price_usd,
         vivino, rev_rate, rev_cnt, sales_cnt,
         vol_txt, img, tags_json, seller_id) = r

        if st not in DOMESTIC_SERVICE_TYPES:
            continue
        if ds_cat in EXCLUDED_DS_CATEGORIES:
            continue
        if '테스트' in (name or '') or '설명회' in (name or ''):
            continue

        key = top_id or ds_id
        in_stock = (status == 0 and (stock_qty is None or stock_qty > 0))
        eff_price = int(benefit_price) if (benefit_price and 0 < benefit_price < price) else int(price)
        base_price = calc_ds_base_price(int(price), int(disc_pct or 0))
        if eff_price < price and base_price <= eff_price:
            base_price = int(price)
        s_region = seller_regions.get(int(seller_id), '') if (seller_id and st in STORE_SERVICE_TYPES) else ''

        cand = {
            'id': ds_id,
            'top_id': key,
            'top_name': top_name or name,
            'name': name,
            'en_name': en_name or '',
            'ds_cat': ds_cat,
            'ds_sub': ds_sub or '',
            'service_type': st,
            'store_region': s_region,
            'in_stock': in_stock,
            'stock_status': 'in' if in_stock else 'out',
            'price': eff_price,
            'base_price': base_price,
            'discount_pct': int(round((1 - eff_price / base_price) * 100)) if base_price > eff_price else int(disc_pct or 0),
            'vivino': float(vivino) if vivino and float(vivino) > 0 else None,
            'review_rate': float(rev_rate) if rev_rate and float(rev_rate) > 0 else None,
            'review_count': int(rev_cnt or 0),
            'sales_count': str(sales_cnt or ''),
            'vol_txt': vol_txt or '',
            'img': img or '',
            'url': f'https://dailyshot.co/m/item/{key}?item={ds_id}',
            'is_pkg': is_package_text(name),
        }

        def cand_rank(c):
            return (0 if c['in_stock'] else 1, 1 if c['is_pkg'] else 0, c['price'])

        prev = ds_groups.get(key)
        if prev is None or cand_rank(cand) < cand_rank(prev):
            ds_groups[key] = cand

        if st in NATIONWIDE_SERVICE_TYPES or st in DELIVERY_SERVICE_TYPES:
            pn = ds_nationwide.get(key)
            if pn is None or cand_rank(cand) < cand_rank(pn):
                ds_nationwide[key] = cand
        elif st in STORE_SERVICE_TYPES:
            ps = ds_store.get(key)
            if ps is None or cand_rank(cand) < cand_rank(ps):
                ds_store[key] = cand

    print(f'[Build] Dailyshot domestic unique top_product_id groups: {len(ds_groups):,}')

    # Pre-index Dailyshot groups for fast matching
    ds_by_cat = {}
    ds_by_ko_key = {}
    ds_by_en_key = {}
    for top_id, g in ds_groups.items():
        cat, kind = map_ds_category(g['ds_cat'], g['ds_sub'])
        g['category'] = cat
        g['kind'] = kind
        g['vol_ml'] = extract_vol_ml(g['name'], g['vol_txt'])
        g['vol_bucket'] = vol_bucket(g['vol_ml'], g['name'])
        g['ages'] = extract_ages(f"{g['top_name']} {g['en_name']}")
        g['wcolor'] = wine_color(kind, f"{g['top_name']} {g['en_name']}") if cat == 'wine' else ''
        g['ko_key'] = compact_key(g['top_name'])
        g['en_key'] = compact_key(g['en_name'])
        g['tokens'] = tokenize_core(f"{g['top_name']} {g['en_name']}")

        ds_by_cat.setdefault(cat, []).append(g)
        if len(g['ko_key']) >= 3:
            ds_by_ko_key.setdefault((cat, g['ko_key']), []).append(g)
        if len(g['en_key']) >= 5:
            ds_by_en_key.setdefault((cat, g['en_key']), []).append(g)

    # Build lookup for Bottle Bunker jamsil <-> official matching too
    jamsil_by_ko = {}
    for w in bb_wines:
        if w.get('source') == 'jamsil':
            kk = compact_key(w.get('name'))
            if len(kk) >= 3:
                jamsil_by_ko.setdefault(kk, []).append(w)

    # 3. Match Bottle Bunker items to Dailyshot & build offers map
    offers_map = {}
    matched_ds_top_ids = set()
    link_rows = []
    ts = now_iso()
    match_stats = {'exact_lr': 0, 'exact_ko': 0, 'exact_en': 0, 'jamsil_cross': 0}

    def bb_price_info(w):
        p_arr = bb_prices.get(w['id'])
        cur = int(p_arr[0]) if p_arr and p_arr[0] > 0 else int(w.get('price') or 0)
        base = int(p_arr[1]) if p_arr and p_arr[1] > cur else cur
        st = bb_stock.get(w['id'], ['unknown'])[0]
        return cur, base, st

    for w in bb_all:
        wid = str(w['id'])
        cat = w.get('category') or 'wine'
        cur_p, base_p, st = bb_price_info(w)
        if cur_p <= 0:
            continue

        src_label = '보틀벙커 잠실' if w.get('source') == 'jamsil' else '보틀벙커'
        src_key = 'jamsil' if w.get('source') == 'jamsil' else 'bottlebunker'
        item_offers = [[src_label, cur_p, base_p, st, w.get('url') or '', src_key]]

        # Cross-link official wine <-> jamsil wine if exact Korean name matches
        w_ko = compact_key(w.get('name'))
        w_en = compact_key(w.get('en'))
        w_vol = vol_bucket(extract_vol_ml(w.get('name')), w.get('name'))
        w_ages = extract_ages(f"{w.get('name') or ''} {w.get('en') or ''}")
        w_color = wine_color(w.get('kind') or '', w.get('name') or '') if cat == 'wine' else ''

        if w.get('source') == 'official' and cat == 'wine' and w_ko in jamsil_by_ko:
            for jw in jamsil_by_ko[w_ko]:
                jp, jbase, jst = bb_price_info(jw)
                if jp > 0 and price_ratio_ok(cur_p, jp) and vol_bucket(extract_vol_ml(jw.get('name')), jw.get('name')) == w_vol:
                    item_offers.append(['보틀벙커 잠실', jp, jbase, jst, jw.get('url') or '', 'jamsil'])
                    match_stats['jamsil_cross'] += 1
                    break

        # Match against Dailyshot
        matched_g = None
        match_method = ''
        match_score = 0.0

        # 3a. Exact link via liquor_rating.ds_top_id
        if w.get('itemTp') == 'LIQUOR':
            code = wid.replace('liquor-', '')
            if code in lr_by_code:
                ds_tid, sc = lr_by_code[code]
                cand = ds_groups.get(ds_tid)
                if cand and cand['vol_bucket'] == w_vol and cand['ages'] == w_ages and price_ratio_ok(cur_p, cand['price']):
                    matched_g = cand
                    match_method = 'exact_lr'
                    match_score = sc
                    match_stats['exact_lr'] += 1

        # 3b. Exact normalized Korean name match (with strict guards)
        if matched_g is None and (cat, w_ko) in ds_by_ko_key:
            for cand in ds_by_ko_key[(cat, w_ko)]:
                if cand['vol_bucket'] != w_vol:
                    continue
                if not price_ratio_ok(cur_p, cand['price']):
                    continue
                if cat == 'whisky' and cand['ages'] != w_ages:
                    continue
                if cat == 'wine' and w_color and cand['wcolor'] and cand['wcolor'] != w_color:
                    continue
                matched_g = cand
                match_method = 'exact_ko'
                match_score = 0.98
                match_stats['exact_ko'] += 1
                break

        # 3c. Exact normalized English name match (with strict guards)
        if matched_g is None and len(w_en) >= 5 and (cat, w_en) in ds_by_en_key:
            for cand in ds_by_en_key[(cat, w_en)]:
                if cand['vol_bucket'] != w_vol:
                    continue
                if not price_ratio_ok(cur_p, cand['price']):
                    continue
                if cat == 'whisky' and cand['ages'] != w_ages:
                    continue
                if cat == 'wine' and w_color and cand['wcolor'] and cand['wcolor'] != w_color:
                    continue
                matched_g = cand
                match_method = 'exact_en'
                match_score = 0.96
                match_stats['exact_en'] += 1
                break

        if matched_g is not None:
            mtid = matched_g['top_id']
            matched_ds_top_ids.add(mtid)
            nw = ds_nationwide.get(mtid)
            st_c = ds_store.get(mtid)
            added_any = False
            if nw and nw['in_stock'] and price_ratio_ok(cur_p, nw['price']):
                nw_lbl, _ = ds_pickup_label(nw['service_type'])
                item_offers.append([nw_lbl, nw['price'], nw['base_price'], nw['stock_status'], nw['url'], 'dailyshot'])
                added_any = True
            if st_c and st_c['in_stock'] and price_ratio_ok(cur_p, st_c['price']):
                st_lbl, _ = ds_pickup_label(st_c['service_type'], st_c['store_region'])
                item_offers.append([st_lbl, st_c['price'], st_c['base_price'], st_c['stock_status'], st_c['url'], 'dailyshot-store'])
                added_any = True
            if not added_any:
                ds_lbl, ds_ptype = ds_pickup_label(matched_g['service_type'], matched_g['store_region'])
                item_offers.append([
                    ds_lbl,
                    matched_g['price'],
                    matched_g['base_price'],
                    matched_g['stock_status'],
                    matched_g['url'],
                    'dailyshot-store' if ds_ptype == 'store' else 'dailyshot',
                ])
            link_rows.append((f"ds-{mtid}", wid, match_method, match_score, ts))

        sorted_offers = sort_offers(item_offers)
        if len(sorted_offers) >= 2:
            offers_map[wid] = sorted_offers

    # 4. Build Dailyshot-exclusive catalog (in-stock domestic items not matched to Bottle Bunker)
    ds_catalog = []
    for top_id, g in ds_groups.items():
        if top_id in matched_ds_top_ids:
            continue
        if not g['in_stock']:
            continue
        if not g['img'] or g['price'] <= 0:
            continue

        cat = g['category']
        nw = ds_nationwide.get(top_id)
        st_c = ds_store.get(top_id)
        has_nw = bool(nw and nw['in_stock'])
        has_st = bool(st_c and st_c['in_stock'])
        # Primary display prefers nationwide/delivery if available, else store-direct
        primary = nw if has_nw else (st_c if has_st else g)
        ds_lbl, ds_ptype = ds_pickup_label(primary['service_type'], primary['store_region'])
        is_wine = (cat == 'wine')
        rating = g['vivino'] if (is_wine and g['vivino']) else g['review_rate']
        rating_src = 'Vivino' if (is_wine and g['vivino']) else ('데일리샷' if g['review_rate'] else None)

        item = {
            'id': f'ds-{top_id}',
            'source': 'dailyshot',
            'category': cat,
            'itemTp': 'WINE' if is_wine else 'LIQUOR',
            'name': g['top_name'],
            'en': g['en_name'] or None,
            'kind': g['kind'],
            'img': g['img'],
            'url': primary['url'],
            'price': primary['price'],
            'pickupLabel': ds_lbl,
            'pickupType': ds_ptype,
        }
        if has_st and st_c['store_region']:
            item['storeRegion'] = st_c['store_region']
        elif primary['store_region']:
            item['storeRegion'] = primary['store_region']
        if has_nw and has_st:
            item['hasBothPickup'] = 1
            nw_lbl, _ = ds_pickup_label(nw['service_type'])
            st_lbl, _ = ds_pickup_label(st_c['service_type'], st_c['store_region'])
            dual_offers = sort_offers([
                [nw_lbl, nw['price'], nw['base_price'], nw['stock_status'], nw['url'], 'dailyshot'],
                [st_lbl, st_c['price'], st_c['base_price'], st_c['stock_status'], st_c['url'], 'dailyshot-store'],
            ])
            offers_map[item['id']] = dual_offers
        if primary['base_price'] > primary['price'] and primary['discount_pct'] >= 1:
            item['basePrice'] = primary['base_price']
            item['discountPct'] = primary['discount_pct']
        if rating and rating > 0:
            item['rating'] = round(rating, 2)
            item['ratingCount'] = g['review_count']
            if rating_src:
                item['ratingSource'] = rating_src
        if g['vol_ml']:
            item['vol'] = g['vol_ml']

        dt = ds_tastes.get(int(top_id))
        if dt:
            d_aroma, d_taste, d_finish, d_tjson, d_pair, d_country, d_region, d_grapes, d_alc, d_vol, d_vscore, d_vcnt = dt
            parts = []
            if d_aroma:
                parts.append('향 · ' + d_aroma)
            if d_taste:
                parts.append('맛 · ' + d_taste)
            if d_finish:
                parts.append('여운 · ' + d_finish)
            if parts:
                item['notes'] = ' / '.join(parts)
            if d_country:
                item['country'] = d_country
            if d_region:
                item['region'] = d_region
            if d_grapes:
                item['grapes'] = d_grapes
            if d_alc:
                item['alc'] = d_alc
            if d_pair:
                item['pairings'] = d_pair
            if is_wine and d_vscore and d_vscore > 0 and not item.get('rating'):
                item['rating'] = round(float(d_vscore), 2)
                item['ratingCount'] = int(d_vcnt or 0)
                item['ratingSource'] = 'Vivino'
        ds_catalog.append(item)

    # Sort Dailyshot catalog by review_count desc then price asc for clean ordering
    ds_catalog.sort(key=lambda x: (-(x.get('ratingCount') or 0), x.get('price') or 999999999))

    # Persist links to SQLite
    conn.execute("DELETE FROM product_offer_links")
    conn.executemany(
        "INSERT OR REPLACE INTO product_offer_links(offer_id, canonical_id, match_method, match_score, updated_at) VALUES (?,?,?,?,?)",
        link_rows,
    )
    conn.commit()
    conn.close()

    # Write dist/offers.js & dist/dailyshot_catalog.js
    offers_path = DIST / 'offers.js'
    ds_cat_path = DIST / 'dailyshot_catalog.js'

    offers_path.write_text(
        'window.OFFERS=' + json.dumps(offers_map, ensure_ascii=False, separators=(',', ':')) + ';\n',
        encoding='utf-8',
    )
    ds_cat_path.write_text(
        'window.DAILYSHOT_CATALOG=' + json.dumps(ds_catalog, ensure_ascii=False, separators=(',', ':')) + ';\n',
        encoding='utf-8',
    )

    print(f'[Build] Match stats: {match_stats}')
    print(f'[Build] Multi-channel offers written: {len(offers_map):,} products -> {offers_path.name} ({offers_path.stat().st_size:,} bytes)')
    print(f'[Build] Dailyshot-exclusive in-stock catalog: {len(ds_catalog):,} items -> {ds_cat_path.name} ({ds_cat_path.stat().st_size:,} bytes)')

    # Print 5 sample multi-channel matches
    print('\n=== Sample Multi-Channel Offers (sorted lowest first) ===')
    shown = 0
    for wid, offs in offers_map.items():
        if len(offs) >= 2 and any(o[5] == 'dailyshot' for o in offs):
            print(f'  {wid}:')
            for idx, o in enumerate(offs[:3], 1):
                print(f'    {idx}. {o[0]:<12} {o[1]:>8,}원 (정가 {o[2]:>8,}원) [{o[3]}]')
            shown += 1
            if shown >= 5:
                break


if __name__ == '__main__':
    main()
