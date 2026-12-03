"""Run full-file descriptive profiling. Outputs are pre-gate observations only."""
from pathlib import Path
import csv
import hashlib
import json
import re
import sqlite3
import sys
import time

from prepare import ROOT, write_json

KEYS = {
    'campaign_desc': [('campaign', ['CAMPAIGN'])],
    'campaign_table': [('household_campaign', ['household_key', 'CAMPAIGN'])],
    'product': [('product', ['PRODUCT_ID'])],
    'hh_demographic': [('household', ['household_key'])],
    'coupon': [('coupon_product_campaign', ['COUPON_UPC', 'PRODUCT_ID', 'CAMPAIGN']),
               ('coupon_campaign', ['COUPON_UPC', 'CAMPAIGN'])],
    'coupon_redempt': [('household_day_coupon_campaign', ['household_key', 'DAY', 'COUPON_UPC', 'CAMPAIGN'])],
    'transaction_data': [('basket_product', ['BASKET_ID', 'PRODUCT_ID'])],
    'causal_data': [('product_store_week', ['PRODUCT_ID', 'STORE_ID', 'WEEK_NO'])],
}


def main():
    out = ROOT / 'results/profile'
    private = ROOT / 'results/private'
    private.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(ROOT / 'data/work/profile.sqlite')
    con.row_factory = sqlite3.Row
    con.execute('PRAGMA cache_size=-250000')
    con.execute('PRAGMA temp_store=FILE')
    logs = []
    query_texts = []

    def run(name, query, publish=True):
        start = time.monotonic()
        cursor = con.execute(query)
        fields = [c[0] for c in cursor.description]
        rows = cursor.fetchall()
        target = (out if publish else private) / f'{name}.csv'
        with target.open('w', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            writer.writerow(fields)
            writer.writerows(tuple(row) for row in rows)
        logs.append({'name': name, 'sha256_sql': hashlib.sha256(query.encode()).hexdigest(),
                     'seconds': round(time.monotonic()-start, 3), 'output_rows': len(rows),
                     'output': str(target.relative_to(ROOT))})
        query_texts.append(f'-- @name {name}\n{query};\n')
        print(f'{name}: {len(rows)} rows, {logs[-1]["seconds"]}s', flush=True)
        return rows

    if len(sys.argv) > 1:
        # Re-run selected diagnostics without repeating the expensive whole-file pass.
        if sys.argv[1] != '--only' or len(sys.argv) < 3:
            raise SystemExit('Usage: profile.py [--only query_name ...]')
        old_logs = json.loads((out / 'query_log.json').read_text())
        old_sql = (out / 'executed_queries.sql').read_text()
        queries = {}
        for source in [old_sql, (ROOT / 'sql/profile.sql').read_text()]:
            sections = re.split(r'-- @name (\w+)\s*\n', source)
            for i in range(1, len(sections), 2):
                queries[sections[i]] = sections[i+1].strip().rstrip(';')
        for name in sys.argv[2:]:
            previous = next((l for l in old_logs if l['name'] == name), None)
            run(name, queries[name], publish=not previous or '/private/' not in previous['output'])
        replaced = set(sys.argv[2:])
        write_json(out / 'query_log.json', [l for l in old_logs if l['name'] not in replaced] + logs)
        (out / 'executed_queries.sql').write_text('\n'.join(
            f'-- @name {name}\n{query};\n' for name, query in queries.items()))
        con.close()
        return

    # Disposable staging indexes only; not a common consumer model.
    for table, cols in [
        ('product', 'PRODUCT_ID'), ('hh_demographic', 'household_key'),
        ('campaign_desc', 'CAMPAIGN'), ('campaign_table', 'household_key,CAMPAIGN'),
        ('coupon', 'COUPON_UPC,CAMPAIGN,PRODUCT_ID'), ('coupon', 'PRODUCT_ID'),
        ('transaction_data', 'BASKET_ID,PRODUCT_ID'),
        ('transaction_data', 'household_key,DAY,PRODUCT_ID'),
        ('causal_data', 'PRODUCT_ID,STORE_ID,WEEK_NO,display,mailer')]:
        name = f'idx_{table}_{cols.replace(",", "_")}'
        con.execute(f'CREATE INDEX IF NOT EXISTS {name} ON {table}({cols})')
        con.commit()
        print(f'index {name}', flush=True)

    profiles = json.loads((out / 'table_profile.json').read_text())
    key_results = []
    for table_profile in profiles:
        table = table_profile['table']
        columns = [c['name'] for c in table_profile['columns']]
        specs = KEYS[table] + [('all_original_columns', columns)]
        for key, cols in specs:
            fields = ','.join(f'"{c}"' for c in cols)
            query = f'''SELECT count(*) AS distinct_groups,
                COALESCE(sum(n>1),0) AS duplicate_groups,
                COALESCE(sum(CASE WHEN n>1 THEN n ELSE 0 END),0) AS rows_in_duplicate_groups,
                COALESCE(sum(n-1),0) AS excess_rows, max(n) AS max_multiplicity
                FROM (SELECT count(*) AS n FROM "{table}" GROUP BY {fields})'''
            result = dict(run(f'key_{table}_{key}', query)[0])
            key_results.append({'table': table, 'key': key, 'columns': cols, **result})
        distinct_query = ','.join(f'count(DISTINCT "{c}") AS "{c}"' for c in columns)
        run(f'distinct_{table}', f'SELECT {distinct_query} FROM "{table}"')
    write_json(out / 'key_profile.json', key_results)

    con.execute('DROP TABLE IF EXISTS audit_causal_key_counts')
    con.execute('''CREATE TABLE audit_causal_key_counts AS
        SELECT PRODUCT_ID,STORE_ID,WEEK_NO,count(*) n FROM causal_data
        GROUP BY PRODUCT_ID,STORE_ID,WEEK_NO''')
    con.execute('CREATE UNIQUE INDEX idx_audit_causal ON audit_causal_key_counts(PRODUCT_ID,STORE_ID,WEEK_NO)')
    con.execute('DROP TABLE IF EXISTS audit_households')
    con.execute('CREATE TABLE audit_households AS SELECT DISTINCT household_key FROM transaction_data')
    con.execute('CREATE UNIQUE INDEX idx_audit_households ON audit_households(household_key)')
    con.commit()

    fk_specs = [
        ('transaction_product', 'transaction_data', 'product', ['PRODUCT_ID']),
        ('coupon_product', 'coupon', 'product', ['PRODUCT_ID']),
        ('causal_product', 'causal_data', 'product', ['PRODUCT_ID']),
        ('campaign_desc', 'campaign_table', 'campaign_desc', ['CAMPAIGN']),
        ('coupon_campaign', 'coupon', 'campaign_desc', ['CAMPAIGN']),
        ('redemption_campaign', 'coupon_redempt', 'campaign_desc', ['CAMPAIGN']),
        ('demographic_household', 'hh_demographic', 'audit_households', ['household_key']),
        ('campaign_household', 'campaign_table', 'audit_households', ['household_key']),
        ('redemption_household', 'coupon_redempt', 'audit_households', ['household_key']),
        ('redemption_household_campaign', 'coupon_redempt', 'campaign_table', ['household_key','CAMPAIGN']),
        ('redemption_coupon_campaign', 'coupon_redempt', 'coupon', ['COUPON_UPC','CAMPAIGN']),
    ]
    for name, child, parent, cols in fk_specs:
        predicate = ' AND '.join(f'p."{c}"=c."{c}"' for c in cols)
        run(f'fk_{name}', f'''SELECT count(*) child_rows,
            sum(NOT EXISTS (SELECT 1 FROM "{parent}" p WHERE {predicate})) unmatched_rows
            FROM "{child}" c''')

    sql = (ROOT / 'sql/profile.sql').read_text()
    sections = re.split(r'-- @name (\w+)\s*\n', sql)
    for i in range(1, len(sections), 2):
        run(sections[i], sections[i+1].strip().rstrip(';'))

    # Private row-level diagnostics allow reverse tracing without redistribution.
    run('repeated_basket_product_examples', '''SELECT t.* FROM transaction_data t
        JOIN (SELECT BASKET_ID,PRODUCT_ID FROM transaction_data GROUP BY BASKET_ID,PRODUCT_ID
        HAVING count(*)>1 ORDER BY BASKET_ID,PRODUCT_ID LIMIT 5) d
        USING(BASKET_ID,PRODUCT_ID) ORDER BY t.source_row''', False)
    run('conflicting_causal_examples', '''SELECT c.* FROM causal_data c
        JOIN (SELECT PRODUCT_ID,STORE_ID,WEEK_NO FROM audit_causal_key_counts
        WHERE n>1 ORDER BY PRODUCT_ID,STORE_ID,WEEK_NO LIMIT 5) k
        USING(PRODUCT_ID,STORE_ID,WEEK_NO) ORDER BY c.PRODUCT_ID,c.STORE_ID,c.WEEK_NO,c.source_row''', False)
    run('noncent_examples', '''SELECT source_row,SALES_VALUE,RETAIL_DISC,COUPON_DISC,COUPON_MATCH_DISC
        FROM transaction_data WHERE SALES_VALUE LIKE '%E%' OR RETAIL_DISC LIKE '%E%'
        OR COUPON_DISC LIKE '%E%' OR COUPON_MATCH_DISC LIKE '%E%'
        ORDER BY source_row LIMIT 20''', False)
    run('redemption_outside_campaign_examples', '''SELECT r.*,d.START_DAY,d.END_DAY
        FROM coupon_redempt r JOIN campaign_desc d USING(CAMPAIGN)
        WHERE r.DAY<d.START_DAY OR r.DAY>d.END_DAY ORDER BY r.source_row LIMIT 10''', False)

    (out / 'executed_queries.sql').write_text('\n'.join(query_texts))
    write_json(out / 'query_log.json', logs)
    con.close()


if __name__ == '__main__':
    started = time.monotonic()
    main()
    write_json(ROOT / 'results/profile' / ('profile_run.json' if len(sys.argv)==1 else 'supplement_run.json'),
               {'mode': 'full' if len(sys.argv)==1 else 'selected diagnostics',
                'seconds': round(time.monotonic()-started, 3)})
