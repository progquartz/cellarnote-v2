"""Run the weekday refresh against a private copy. Git publication is a separate step."""
from datetime import datetime
import json
from pathlib import Path
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor

if __package__:
    from .build_pickup_catalog import is_pickup_item
    from .collectors.dailyshot_tastes import fetch_item_detail
    from .price_tracker import dailyshot_prices
else:
    from build_pickup_catalog import is_pickup_item
    from collectors.dailyshot_tastes import fetch_item_detail
    from price_tracker import dailyshot_prices

ROOT = Path(__file__).resolve().parents[1]
DB = 'data/stock.sqlite'
BUNDLES = ('stock', 'prices', 'taste', 'liquor_catalog', 'liquor_taste',
           'liquor_ratings', 'dailyshot_catalog', 'offers', 'flavor_index')
OUTPUTS = [DB] + [f'dist/{name}.js' for name in BUNDLES]
INPUTS = OUTPUTS + ['dist/catalog.js', 'dist/tasting-sheet.js']
BACKUPS = Path.home() / '.local/share/cellarnote/backups'


def require(condition, reason):
    if not condition:
        raise RuntimeError(reason)


def run(stage, command):
    print('Running', command, flush=True)
    script, *args = command.split()
    result = subprocess.run([sys.executable, '-u', 'scripts/' + script, *args],
                            cwd=stage, text=True, stdout=subprocess.PIPE, timeout=1800)
    print(result.stdout, flush=True)
    result.check_returncode()
    return result.stdout


def bundle(folder, name):
    source = (folder / f'dist/{name}.js').read_text().strip()
    prefix = f'window.{name.upper()}='
    require(source.startswith(prefix), name)
    value = json.loads(source.removeprefix(prefix).removesuffix(';'))
    require(value, f'Empty {name}')
    return value


def check_sources(stage, bunker, daily):
    for kind, minimum in [('wine', 9000), ('liquor', 1800)]:
        match = re.search(f'App {kind} events loaded: ([0-9]+)', bunker)
        require(match and int(match[1]) >= minimum, f'Incomplete {kind} prices')
    count = re.search(r'count=([0-9,]+)', daily)
    require(count and 'Failed pages: 0' in daily and '[WARN]' not in daily,
            'Dailyshot pages incomplete')
    expected = int(count[1].replace(',', ''))
    with sqlite3.connect(stage / DB) as db:
        db.execute('ATTACH DATABASE ? AS old', (str(ROOT / DB),))
        stamp, total = db.execute('SELECT updated_at, COUNT(*) FROM dailyshot_items '
                                  'GROUP BY updated_at ORDER BY updated_at DESC LIMIT 1').fetchone()
        previous, baseline = db.execute('SELECT MAX(updated_at), COUNT(*) FROM old.dailyshot_items '
                                        'WHERE updated_at=(SELECT MAX(updated_at) FROM old.dailyshot_items)').fetchone()
        require(stamp > previous and total >= max(expected * .97, baseline * .95),
                f'Dailyshot incomplete: {total}/{expected}, previous {baseline}')
        print(f'Dailyshot distinct items {total}/{expected}')
        # Retain historical IDs but never sell an unconfirmed offer as in stock.
        db.execute('UPDATE dailyshot_items SET status=NULL, stock=NULL WHERE updated_at != ?', (stamp,))
        fresh_prices = db.execute('SELECT COUNT(*) FROM price_tracker WHERE updated_at > '
                                  '(SELECT MAX(updated_at) FROM old.price_tracker)').fetchone()[0]
        require(fresh_prices >= 11500, f'Incomplete price tracker: {fresh_prices}')
        for prefix in ('official', 'jamsil', 'liquor'):
            fresh, known = db.execute("""
                SELECT COUNT(checked_at), SUM(status IN ('in','out')) FROM stock
                WHERE product_id LIKE ? AND checked_at > (SELECT MAX(checked_at) FROM old.stock)
            """, (prefix + '-%',)).fetchone()
            prior = db.execute("SELECT COUNT(*) FROM old.stock WHERE product_id LIKE ? "
                               "AND checked_at IS NOT NULL", (prefix + '-%',)).fetchone()[0]
            require(fresh >= prior * .98 and known and known >= prior * .95,
                    f'{prefix} incomplete: {fresh} checked, {known} known, previous {prior}')


def discount_changes(previous, current):
    """Compare displayed whole percentages. Absent offers are not confirmed endings."""
    old_sales = {key for key, pct in previous.items() if pct}
    sales = {key for key, pct in current.items() if pct}
    return {
        'previous': len(old_sales),
        'new': len((sales - old_sales) & previous.keys()),
        'no_previous_price': len(sales - previous.keys()),
        'ended': len((old_sales - sales) & current.keys()),
        'rate_changed': sum(previous[k] != current[k] for k in sales & old_sales),
        'active': len(sales),
        'unverified': len(old_sales - current.keys()),
    }


def discount_rates(db, schema, source):
    if source == 'Bottle Bunker':
        # The pre-migration snapshot contains the old displayed discounts.
        query = f'SELECT product_id, current_price, base_price FROM {schema}.price_tracker'
        if 'event_verified' in {row[1] for row in db.execute(f'PRAGMA {schema}.table_info(price_tracker)')}:
            query += ' WHERE event_verified=1'
        prices = db.execute(query)
    else:
        rows = db.execute(f"""
            SELECT id, price, benefit_price, discount_percent, service_type, category, name
            FROM {schema}.dailyshot_items
            WHERE updated_at=(SELECT MAX(updated_at) FROM {schema}.dailyshot_items)
              AND status IS NOT NULL AND price>0 AND COALESCE(price_usd,0)=0
        """)
        prices = ((key, *dailyshot_prices(price, benefit, pct))
                  for key, price, benefit, pct, service, category, name in rows
                  if is_pickup_item(service, category, name))
    # Round to a whole percentage as in the browser.
    return {key: int((1 - current / base) * 100 + .5)
            for key, current, base in prices if base > 0}


def recheck_missing_offers(stage):
    """A missing list entry alone does not establish that a promotion ended."""
    with sqlite3.connect(stage / DB) as db:
        db.execute('ATTACH DATABASE ? AS old', (str(ROOT / DB),))
        previous = discount_rates(db, 'old', 'Dailyshot')
        stamp = db.execute('SELECT MAX(updated_at) FROM dailyshot_items').fetchone()[0]
        targets = [row for row in db.execute(
            'SELECT id,top_product_id,service_type FROM dailyshot_items WHERE updated_at != ? AND top_product_id IS NOT NULL',
            (stamp,)) if previous.get(row[0])]
        print('Dailyshot missing discount checks:', len(targets), flush=True)

        def check(row):
            key, top, _ = row
            time.sleep(.4)
            data, status = fetch_item_detail(top, key, retries=1)
            if status in ('http_403', 'http_429'):
                raise RuntimeError(f'Dailyshot detail lookup limited: {status}')
            if not data or (data.get('id'), data.get('top_product_id'), data.get('service_type')) != row:
                return None
            if data.get('is_not_expose_to_app') or data.get('time_sale_end_at'):
                return None
            if not all(k in data for k in ('price', 'discount_percent', 'max_benefit_price', 'stock', 'status')):
                return None
            benefit = data['max_benefit_price'] or {}
            if not isinstance(benefit, dict) or not (data['price'] or 0) > 0 or data['status'] is None:
                return None
            return (data['price'], benefit.get('price'), data['discount_percent'],
                    data['status'], data['stock'], stamp, key)

        results = []
        with ThreadPoolExecutor(max_workers=3) as pool:
            for offset in range(0, len(targets), 3):
                results.extend(r for r in pool.map(check, targets[offset:offset+3]) if r)
        db.executemany("""UPDATE dailyshot_items SET price=?,benefit_price=?,discount_percent=?,
                          status=?,stock=?,updated_at=? WHERE id=?""", results)
        print('Dailyshot verified details:', len(results), '/', len(targets), flush=True)


def validate(stage):
    with sqlite3.connect(stage / DB) as db:
        require(db.execute('PRAGMA integrity_check').fetchall() == [('ok',)], 'SQLite integrity')
        db.execute('ATTACH DATABASE ? AS old', (str(ROOT / DB),))
        for name in BUNDLES:
            data = bundle(stage, name)
            if name == 'prices':
                shown = {pid: entry[:2] for pid, entry in data.items() if entry[1] > entry[0]}
            if name == 'stock':
                require(data == {k: [s, t] for k, s, t in db.execute(
                    'SELECT product_id,status,checked_at FROM stock')}, 'Stock mismatch')
            if name == 'flavor_index':
                require(set(data['items']) == {r[0] for r in db.execute(
                    'SELECT product_id FROM item_flavor_index')}, 'Flavor index mismatch')
            if name in ('offers', 'dailyshot_catalog', 'liquor_catalog'):
                require(len(data) >= .9 * len(bundle(ROOT, name)), f'{name} dropped over 10%')
        for table in ('stock', 'price_tracker', 'product_offer_links', 'item_flavor_index'):
            now, before = db.execute(f'SELECT COUNT(*), (SELECT COUNT(*) FROM old.{table}) FROM {table}').fetchone()
            require(now >= .9 * before and now > 0, f'{table} dropped over 10%')
            print(table, before, '->', now)
        for table, condition in [('stock', "status='in'"), ('dailyshot_items', 'status=0 AND stock>0')]:
            available, previous = db.execute(
                f'SELECT COUNT(*), (SELECT COUNT(*) FROM old.{table} WHERE {condition}) '
                f'FROM {table} WHERE {condition}').fetchone()
            require(available >= previous * .9 and available > 0, f'{table} availability dropped over 10%')
            print(table, 'available', previous, '->', available)
        print('Bottle Bunker new, sold out, restocked:', db.execute("""
            SELECT SUM(o.product_id IS NULL), SUM(o.status='in' AND n.status='out'),
                   SUM(o.status='out' AND n.status='in')
            FROM stock n LEFT JOIN old.stock o USING(product_id)""").fetchone())
        print('Bottle Bunker price changes:', db.execute("""
            SELECT COUNT(*) FROM price_tracker n JOIN old.price_tracker o USING(product_id)
            WHERE n.current_price != o.current_price""").fetchone()[0])
        print('Dailyshot new IDs, list price changes, sold out, restocked:', db.execute("""
            SELECT SUM(o.id IS NULL), SUM(o.price != n.price),
                   SUM(o.status=0 AND o.stock>0 AND (n.status!=0 OR n.stock=0)),
                   SUM((o.status!=0 OR o.stock=0) AND n.status=0 AND n.stock>0)
            FROM dailyshot_items n LEFT JOIN old.dailyshot_items o USING(id)
            WHERE n.updated_at=(SELECT MAX(updated_at) FROM dailyshot_items)""").fetchone())
        expected = {pid: [cur, base] for pid, cur, base in db.execute('''SELECT product_id, current_price, base_price FROM price_tracker
               WHERE base_price > current_price AND event_verified=1''')}
        require(shown == expected, 'Unverified or missing discount in prices.js')
        for source in ('Bottle Bunker', 'Dailyshot'):
            previous = discount_rates(db, 'old', source)
            current = discount_rates(db, 'main', source)
            changes = discount_changes(previous, current)
            print(source, 'discounts by source ID:', changes)
            require(changes['unverified'] <= max(2, changes['previous'] * .05),
                    f'{source} discount verification coverage too low')


def finish(stage, bunker, daily):
    check_sources(stage, bunker, daily)
    recheck_missing_offers(stage)
    run(stage, 'collectors/dailyshot_sellers.py --workers 4')
    run(stage, 'collectors/dailyshot_tastes.py --workers 4 --limit 600')
    run(stage, 'build_pickup_catalog.py')
    run(stage, 'build_flavor_index.py')
    validate(stage)


def check_clean():
    changes = subprocess.check_output(['git', 'status', '--porcelain', '--', *INPUTS, 'scripts'], cwd=ROOT)
    require(not changes, f'Local data or script changes: {changes!r}')
    require(not any((ROOT / 'data').glob('stock.sqlite-*')), 'SQLite sidecar present')


def install(stage):
    check_clean()
    with tempfile.TemporaryDirectory(dir=ROOT) as folder:
        for name in OUTPUTS:
            shutil.copyfile(stage / name, Path(folder) / Path(name).name)
        for name in OUTPUTS:
            (Path(folder) / Path(name).name).replace(ROOT / name)
    print('Validated files:', *OUTPUTS)


def main():
    check_clean()
    head = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT)
    BACKUPS.mkdir(parents=True, exist_ok=True)
    backup = BACKUPS / datetime.now().strftime('%Y%m%d-%H%M%S.sqlite')
    with sqlite3.connect((ROOT / DB).as_uri() + '?mode=ro', uri=True) as src, sqlite3.connect(backup) as dest:
        src.backup(dest)
    print('Backup:', backup, flush=True)
    with tempfile.TemporaryDirectory(prefix='cellarnote-') as directory:
        stage = Path(directory)
        shutil.copytree(ROOT / 'scripts', stage / 'scripts')
        (stage / 'dist').mkdir()
        (stage / 'data').mkdir()
        shutil.copyfile(backup, stage / DB)
        for name in INPUTS[1:]:
            shutil.copyfile(ROOT / name, stage / name)
        bunker = run(stage, 'refresh_stock.py')
        bunker += run(stage, 'refresh_liquor.py --in-stock-only --workers 3 --delay 0.2 --limit 150')
        daily = run(stage, 'collectors/dailyshot.py')
        run(stage, 'refresh_taste.py --in-stock-only --workers 2 --delay 0.4 --limit 60')
        run(stage, 'refresh_liquor_ratings.py --in-stock-only --workers 6 --limit 300')
        run(stage, 'refresh_vivino_tastes.py --in-stock-only --workers 3 --delay 0.2 --limit 500')
        finish(stage, bunker, daily)
        require(head == subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT), 'HEAD changed')
        install(stage)
    # Keep the last ten dated snapshots, including today's pre-refresh copy.
    snapshots = [p for p in BACKUPS.glob('*.sqlite') if re.fullmatch(r'\d{8}-\d{6}\.sqlite', p.name)]
    for old in sorted(snapshots)[:-10]:
        old.unlink()


if __name__ == '__main__':
    main()
