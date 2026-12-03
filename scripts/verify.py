"""Verify source profiling against the original ZIP."""
import csv
import hashlib
import io
import json
import sqlite3
import time
import zipfile
from decimal import Decimal, ROUND_HALF_EVEN, getcontext

from prepare import ROOT, EXPECTED_SHA256, MONEY, write_json


def main():
    getcontext().prec = 50
    started = time.monotonic()
    profiles = json.loads((ROOT / 'results/profile/table_profile.json').read_text())
    profiles = {t['table']: t for t in profiles}
    manifest = json.loads((ROOT / 'results/profile/source_manifest.json').read_text())
    checks = []

    def check(name, actual, expected):
        passed = actual == expected
        checks.append({'check': name, 'actual': actual, 'expected': expected, 'passed': passed})
        if not passed:
            raise AssertionError(f'{name}: {actual!r} != {expected!r}')

    con = sqlite3.connect(f'file:{ROOT / "data/work/profile.sqlite"}?mode=ro', uri=True)
    archive = ROOT / 'data/raw/dunnhumby_The-Complete-Journey.zip'
    with archive.open('rb') as f:
        check('original_archive_sha256', hashlib.file_digest(f, 'sha256').hexdigest(), EXPECTED_SHA256)
    with zipfile.ZipFile(archive) as z:
        for member in manifest['members']:
            name = member['basename']
            with z.open(member['path']) as f:
                check(f'{name}:member_digest', hashlib.file_digest(f, 'sha256').hexdigest(), member['sha256'])
            if not name.endswith('.csv'):
                continue
            table = name.removesuffix('.csv')
            with z.open(member['path']) as raw:
                reader = csv.DictReader(io.TextIOWrapper(raw, encoding='utf-8-sig', newline=''))
                check(f'{table}:headers', reader.fieldnames, [c['name'] for c in profiles[table]['columns']])
                count = 0
                sums = {m: Decimal(0) for m in MONEY}
                cents = {m: 0 for m in MONEY}
                for row in reader:
                    count += 1
                    if table == 'transaction_data':
                        for m in MONEY:
                            d = Decimal(row[m])
                            sums[m] += d
                            cents[m] += int(d.quantize(Decimal('.01'), rounding=ROUND_HALF_EVEN)*100)
                check(f'{table}:zip_csv_rows', count, profiles[table]['rows'])
                db_count, lo, hi = con.execute(f'SELECT count(*),min(source_row),max(source_row) FROM {table}').fetchone()
                check(f'{table}:staging_rows', db_count, count)
                check(f'{table}:lineage_contiguous', (lo, hi), (1, count))
                if table == 'transaction_data':
                    for m in MONEY:
                        check(f'{m}:exact_zip_sum', str(sums[m]), profiles[table]['money_diagnostics'][m]['exact_sum_dollars'])
                        sql_sum = con.execute(f'SELECT sum({m}_cents) FROM transaction_data').fetchone()[0]
                        check(f'{m}:independent_quantized_sum_vs_sql', cents[m], sql_sum)
            print(f'verified {name}', flush=True)
    check('sqlite_quick_check', con.execute('PRAGMA quick_check').fetchone()[0], 'ok')

    def first(name):
        with (ROOT / f'results/profile/{name}.csv').open(newline='') as f:
            return next(csv.DictReader(f))

    overview = first('transaction_overview')
    for name in ['join_product', 'join_demographic', 'join_coupon_product_only', 'join_causal_exact_keys']:
        result = first(name)
        check(f'{name}:preserves_all_source_rows', int(result['source_rows']), int(overview['rows']))
    causal = first('join_causal_exact_keys')
    weighted = first('join_causal_weight_check')
    check('causal_join:independent_weighted_rows', causal['joined_rows'], weighted['expected_left_join_rows'])
    check('causal_join:independent_weighted_money', causal['joined_retailer_cents'], weighted['expected_joined_retailer_cents'])
    check('causal_join:independent_unmatched', causal['unmatched_rows'], weighted['unmatched_rows'])
    product = first('join_product')
    check('product_join:row_invariance', product['joined_rows'], overview['rows'])
    check('product_join:money_invariance', product['joined_retailer_cents'], overview['retailer_cents'])
    with (ROOT / 'results/profile/transaction_weekly.csv').open(newline='') as f:
        weekly = list(csv.DictReader(f))
    check('weekly_partition:money_invariance', sum(int(r['retailer_cents']) for r in weekly), int(overview['retailer_cents']))
    con.close()
    write_json(ROOT / 'results/profile/verification.json', {
        'scope': 'independent source profiling verification',
        'checks': checks, 'passed': all(c['passed'] for c in checks),
        'seconds': round(time.monotonic()-started, 3)})
    print(f'{len(checks)} checks passed', flush=True)


if __name__ == '__main__':
    main()
