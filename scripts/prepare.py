"""Verify the supplied archive, extract losslessly, load profiling staging tables."""
from pathlib import Path
import csv
import hashlib
import itertools
import json
import platform
import sqlite3
import sys
import time
import zipfile
from decimal import Decimal, ROUND_HALF_EVEN, getcontext

getcontext().prec = 50

ROOT = Path(__file__).resolve().parents[1]
EXPECTED_SHA256 = '5e0a3d72fe8562fe0ab995f70fb58b74359e8ec4bbccd1521e2b137da0558f9a'
MONEY = {'SALES_VALUE', 'RETAIL_DISC', 'COUPON_DISC', 'COUPON_MATCH_DISC'}
INTEGERS = {'household_key', 'BASKET_ID', 'DAY', 'PRODUCT_ID', 'QUANTITY',
            'STORE_ID', 'TRANS_TIME', 'WEEK_NO', 'CAMPAIGN', 'START_DAY',
            'END_DAY', 'COUPON_UPC', 'MANUFACTURER'}


def digest(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False, default=str) + '\n', encoding='utf-8')


def cents(value):
    d = Decimal(value) * 100
    if not d.is_finite():
        raise ValueError(f'Non-finite amount: {value!r}')
    return int(d.to_integral_value(rounding=ROUND_HALF_EVEN))


def main():
    start = time.monotonic()
    archive = ROOT / 'data/raw/dunnhumby_The-Complete-Journey.zip'
    archive_hash = digest(archive)
    if archive_hash != EXPECTED_SHA256:
        raise ValueError('Input version differs: review the new archive before changing the pin')
    extracted = ROOT / 'data/extracted'
    extracted.mkdir(parents=True, exist_ok=True)
    manifest = {'archive': archive.name, 'sha256': archive_hash,
                'bytes': archive.stat().st_size, 'crc_test': 'pending', 'members': []}
    with zipfile.ZipFile(archive) as z:
        if z.testzip() is not None:
            raise ValueError('ZIP CRC failure')
        manifest['crc_test'] = 'all members passed'
        names = set()
        for info in z.infolist():
            if info.is_dir():
                continue
            name = Path(info.filename).name
            if name in names:
                raise ValueError('Duplicate basename')
            names.add(name)
            dest = extracted / name
            # Never write to the ZIP or its original path.
            with z.open(info) as source, dest.open('wb') as out:
                for block in iter(lambda: source.read(1024 * 1024), b''):
                    out.write(block)
            manifest['members'].append({'path': info.filename, 'basename': name,
                'bytes': info.file_size, 'zip_timestamp': list(info.date_time),
                'crc32': f'{info.CRC:08x}', 'sha256': digest(dest)})
    write_json(ROOT / 'results/profile/source_manifest.json', manifest)
    work = ROOT / 'data/work'
    work.mkdir(parents=True, exist_ok=True)
    db = work / 'profile.sqlite'
    if db.exists():
        db.unlink()  # This disposable profiling database is fully regenerated.
    con = sqlite3.connect(db)
    con.execute('PRAGMA journal_mode=OFF')
    con.execute('PRAGMA synchronous=OFF')
    con.execute('PRAGMA cache_size=-200000')
    profiles = []
    # Large causal table last; all raw rows are retained, without deduplication.
    files = sorted(extracted.glob('*.csv'), key=lambda p: (p.name == 'causal_data.csv', p.name))
    for path in files:
        table_start = time.monotonic()
        with path.open(newline='', encoding='utf-8-sig') as f:
            reader = csv.reader(f)
            headers = next(reader)
            if len(headers) != len(set(headers)):
                raise ValueError('Duplicate headers')
            convert = [Decimal if h in MONEY else int if h in INTEGERS else str for h in headers]
            types = ['INTEGER' if h in INTEGERS else 'TEXT' for h in headers]
            money_idx = [i for i, h in enumerate(headers) if h in MONEY]
            money_stats = {headers[i]: {'non_cent_rows': 0, 'exact_sum_dollars': Decimal(0),
                           'rounded_sum_cents': 0, 'max_abs_rounding_residual_dollars': Decimal(0)}
                           for i in money_idx}
            cols = [{'name': h, 'staging_type': t, 'raw_unit': 'dollar (currency code unspecified)' if h in MONEY else None,
                     'staging_unit': 'raw decimal string' if h in MONEY else None,
                     'empty': 0, 'whitespace_only': 0, 'min': None, 'max': None,
                     'integer_text_roundtrip_changes': 0,
                     'negative': 0, 'zero': 0, 'positive': 0} for h, t in zip(headers, types)]
            schema = ','.join(f'"{h}" {t}' for h, t in zip(headers, types))
            schema += ''.join(f',"{headers[i]}_cents" INTEGER' for i in money_idx)
            con.execute(f'CREATE TABLE "{path.stem}" (source_row INTEGER PRIMARY KEY, {schema})')
            insert = f'INSERT INTO "{path.stem}" VALUES ({",".join("?" for _ in range(len(headers)+len(money_idx)+1))})'
            n = 0
            physical_ok = True

            def rows():
                nonlocal n, physical_ok
                for n, row in enumerate(reader, 1):
                    if len(row) != len(headers):
                        raise ValueError(f'Ragged row {path.name}:{reader.line_num}')
                    physical_ok = physical_ok and reader.line_num == n + 1
                    vals = []
                    for raw, fn, c in zip(row, convert, cols):
                        c['empty'] += raw == ''
                        c['whitespace_only'] += raw != '' and raw.strip() == ''
                        v = fn(raw) if raw != '' else (None if fn is not str else '')
                        if fn is int and raw and str(v) != raw:
                            c['integer_text_roundtrip_changes'] += 1
                        if v is not None:
                            c['min'] = v if c['min'] is None else min(v, c['min'])
                            c['max'] = v if c['max'] is None else max(v, c['max'])
                            if fn is not str:
                                c['negative'] += v < 0
                                c['zero'] += v == 0
                                c['positive'] += v > 0
                        vals.append(raw if fn is Decimal else v)
                    rounded = []
                    for i in money_idx:
                        raw = row[i]
                        d = Decimal(raw) if raw else None
                        cent = cents(raw) if raw else None
                        rounded.append(cent)
                        if d is not None:
                            stat = money_stats[headers[i]]
                            residual = abs(d - Decimal(cent) / 100)
                            stat['non_cent_rows'] += residual != 0
                            stat['exact_sum_dollars'] += d
                            stat['rounded_sum_cents'] += cent
                            stat['max_abs_rounding_residual_dollars'] = max(stat['max_abs_rounding_residual_dollars'], residual)
                    yield (n, *vals, *rounded)

            it = rows()
            while batch := list(itertools.islice(it, 50000)):
                con.executemany(insert, batch)
                con.commit()
                if n % 5000000 == 0:
                    print(f'{path.name}: {n:,} rows loaded', flush=True)
            assert con.execute(f'SELECT count(*) FROM "{path.stem}"').fetchone()[0] == n
            profiles.append({'table': path.stem, 'rows': n, 'columns': cols,
                             'money_diagnostics': money_stats,
                             'physical_line_is_source_row_plus_one': physical_ok})
            print(f'{path.name}: {n:,} rows, {time.monotonic()-table_start:.1f}s', flush=True)
    con.close()
    if digest(archive) != archive_hash:
        raise ValueError('Original ZIP changed during processing')
    write_json(ROOT / 'results/profile/table_profile.json', profiles)
    write_json(ROOT / 'results/profile/environment.json', {
        'python': sys.version, 'sqlite': sqlite3.sqlite_version,
        'platform': platform.platform(), 'prepare_seconds': round(time.monotonic()-start, 3),
        'scope': 'entire archive, no date/household/row filter',
        'money': 'Original decimal text retained. Diagnostic *_cents: ROUND_HALF_EVEN per row; residuals reported. Not a validated payment metric.',
        'null_policy': 'empty numeric -> NULL; empty text preserved; no sentinel inference'})


if __name__ == '__main__':
    main()
