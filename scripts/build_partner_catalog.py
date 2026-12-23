"""Merge SQLite partner_items (Winenara, Kihya) into dist/offers.js and dist/partner_catalog.js."""
import json
from pathlib import Path
import re
import sqlite3

ROOT = Path(__file__).resolve().parents[1]
DB_PATH = ROOT / 'data' / 'stock.sqlite'
DIST = ROOT / 'dist'

NOISE_RE = re.compile(
    r'\[[^\]]*\]|\([^)]*(?:패키지|기획|증정|글라스|잔|전용|한정|세트|케이스|미니어쳐|미니|병|캔|팩|직구|예약|특가|할인|ml|l|도|%)[^)]*\)|\b\d+(?:\.\d+)?\s*(?:ml|l)\b|\b(?:ea|nv)\b',
    re.I,
)
SPACE_PUNCT_RE = re.compile(r'[^0-9a-z가-힣]+')
VOL_RE = re.compile(r'(\d+(?:\.\d+)?)\s*(ml|l\b)', re.I)


def norm_name(s):
    s = NOISE_RE.sub(' ', str(s or '').lower())
    return SPACE_PUNCT_RE.sub('', s)


def parse_vol_ml(name):
    m = VOL_RE.search(str(name or ''))
    if not m:
        return None
    n = float(m.group(1))
    ml = round(n * 1000) if m.group(2).lower() == 'l' else round(n)
    return ml if 50 <= ml <= 6000 else None


def load_js_json(path, prefix):
    if not path.exists():
        return [] if prefix.endswith('CATALOG=') else {}
    txt = path.read_text(encoding='utf-8').strip()
    if txt.startswith(prefix):
        txt = txt[len(prefix):]
    if txt.endswith(';'):
        txt = txt[:-1]
    return json.loads(txt)


def build():
    # 1. Load existing canonical catalogs to match partner offers
    bb_wine = load_js_json(DIST / 'catalog.js', 'window.CATALOG=')
    bb_liq = load_js_json(DIST / 'liquor_catalog.js', 'window.LIQUOR_CATALOG=')
    ds_cat = load_js_json(DIST / 'dailyshot_catalog.js', 'window.DAILYSHOT_CATALOG=')
    offers = load_js_json(DIST / 'offers.js', 'window.OFFERS=')

    # Strip any previous winenara/kihya offers so rebuilds are idempotent
    for k in list(offers.keys()):
        cleaned = [o for o in offers[k] if len(o) < 6 or o[5] not in ('winenara', 'kihya')]
        if cleaned:
            offers[k] = cleaned
        else:
            del offers[k]

    # Build normalized name -> canonical item index (prefer official Bottle Bunker first)
    by_norm = {}
    for pool in (bb_wine, bb_liq, ds_cat):
        for item in pool:
            if item.get('source') == 'jamsil':
                continue
            nk = norm_name(item.get('name'))
            if len(nk) >= 4 and nk not in by_norm:
                by_norm[nk] = item

    with sqlite3.connect(DB_PATH) as db:
        db.row_factory = sqlite3.Row
        rows = db.execute(
            "SELECT * FROM partner_items WHERE channel IN ('winenara', 'kihya') ORDER BY channel, price ASC"
        ).fetchall()

    matched_cnt = 0
    exclusive = []
    seen_exclusive_norm = set()

    for r in rows:
        ch = r['channel']
        label = '와인나라 직영 픽업' if ch == 'winenara' else '키햐 전국픽업'
        store_ids = json.loads(r['store_ids_json'] or '[]')
        offer_row = [label, r['price'], r['base_price'], r['stock_status'], r['url'], ch]
        if store_ids:
            offer_row.append(store_ids)

        nk = norm_name(r['name'])
        target = by_norm.get(nk)
        # Volume guard when both have explicit volumes
        if target:
            v1 = parse_vol_ml(r['name'])
            v2 = target.get('vol') or parse_vol_ml(target.get('name'))
            if v1 and v2 and abs(v1 - v2) > 100:
                target = None

        if target:
            cid = str(target['id'])
            arr = offers.get(cid)
            if not arr:
                # Seed canonical item's own offer first
                t_src = target.get('source', 'official')
                t_lbl = (
                    target.get('pickupLabel')
                    or ('보틀벙커' if t_src in ('official', 'liquor') else '데일리샷 픽업')
                )
                arr = [[
                    t_lbl,
                    int(target.get('price') or 0),
                    int(target.get('basePrice') or target.get('price') or 0),
                    'in',
                    target.get('url') or '',
                    t_src,
                ]]
            # Avoid duplicate channel offer on same canonical product
            if not any(len(o) >= 6 and o[5] == ch for o in arr):
                arr.append(offer_row)
                arr.sort(key=lambda o: (0 if o[3] == 'in' else 1, int(o[1] or 999999999)))
                offers[cid] = arr
                matched_cnt += 1
            continue

        # Exclusive partner item
        if nk in seen_exclusive_norm:
            continue
        seen_exclusive_norm.add(nk)
        is_liq = r['category'] != 'wine'
        item_obj = {
            'id': r['id'],
            'source': ch,
            'itemTp': 'LIQUOR' if is_liq else 'WINE',
            'category': r['category'],
            'kind': r['kind'] or ('와인' if not is_liq else '주류'),
            'name': r['name'],
            'en': r['en_name'] or '',
            'country': r['country'] or '',
            'grapes': r['grapes'] or '',
            'price': r['price'],
            'basePrice': r['base_price'],
            'discountPct': r['discount_percent'],
            'img': r['img_url'] or '',
            'url': r['url'],
            'pickupLabel': '와인나라 직영 8개점' if ch == 'winenara' else '키햐 전국픽업',
            'pickupType': 'store' if ch == 'winenara' else 'national',
            'stockStatus': r['stock_status'],
            'offers': [offer_row],
        }
        vol = parse_vol_ml(r['name'])
        if vol:
            item_obj['vol'] = vol
        exclusive.append(item_obj)

    # Write updated dist/offers.js
    offers_out = DIST / 'offers.js'
    offers_tmp = offers_out.with_suffix('.tmp')
    offers_tmp.write_text('window.OFFERS=' + json.dumps(offers, ensure_ascii=False, separators=(',', ':')) + ';\n', encoding='utf-8')
    offers_tmp.replace(offers_out)

    # Write dist/partner_catalog.js
    cat_out = DIST / 'partner_catalog.js'
    cat_tmp = cat_out.with_suffix('.tmp')
    cat_tmp.write_text('window.PARTNER_CATALOG=' + json.dumps(exclusive, ensure_ascii=False, separators=(',', ':')) + ';\n', encoding='utf-8')
    cat_tmp.replace(cat_out)

    wn_ex = sum(1 for x in exclusive if x['source'] == 'winenara')
    kh_ex = sum(1 for x in exclusive if x['source'] == 'kihya')
    print(f'[PartnerBuild] Matched into existing offers: {matched_cnt}')
    print(f'[PartnerBuild] Exclusive partner catalog: {len(exclusive)} (winenara={wn_ex}, kihya={kh_ex})')
    print(f'[PartnerBuild] Wrote {cat_out} ({cat_out.stat().st_size // 1024} KB)')


if __name__ == '__main__':
    build()
