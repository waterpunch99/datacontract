"""Model/lineage validation. No A/B/C or independent oracle implementation."""
import json
import re
import sqlite3
import time

from .contract import ROOT, CONTRACT_PATH, ContractViolation, load_contract, sha, to_cents


def identifier(name):
    if not re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]*',name):
        raise ValueError('Unsafe SQL identifier')
    return '"'+name+'"'


def validate_join(con, candidate, weight_column=None):
    """Check a candidate relation or one-row-per-lineage multiplicity ledger.

    A weighted ledger avoids materializing a large join; per-lineage weights,
    missing/extra identities, and amount preservation are all checked.
    """
    name = identifier(candidate)
    weight = '1' if weight_column is None else 'c.'+identifier(weight_column)
    same = 'c.SOURCE_FILE_ID=t.SOURCE_FILE_ID AND c.SOURCE_LINE=t.SOURCE_LINE'
    queries = {
        'multiplicity': f'''SELECT count(*) FROM (SELECT SOURCE_FILE_ID,SOURCE_LINE
            FROM {name} c GROUP BY SOURCE_FILE_ID,SOURCE_LINE
            HAVING count(*)!=1 OR sum({weight}) IS NOT 1)''',
        'missing': f'''SELECT count(*) FROM fact_transaction t WHERE NOT EXISTS
            (SELECT 1 FROM {name} c WHERE {same} AND {weight}>0)''',
        'extra': f'''SELECT count(*) FROM {name} c WHERE NOT EXISTS
            (SELECT 1 FROM fact_transaction t WHERE {same})''',
        'amount': f'''SELECT (SELECT sum(SALES_VALUE_CENTS) FROM fact_transaction)
            IS NOT (SELECT sum(c.SALES_VALUE_CENTS*({weight})) FROM {name} c)'''
    }
    if weight_column is not None:
        queries['weight_domain'] = f'SELECT count(*) FROM {name} c WHERE typeof({weight})!=\'integer\' OR {weight}<0'
    return {name:con.execute(query).fetchone()[0] for name,query in queries.items()}


def validate_model(con, baseline, contract=None):
    contract = contract or load_contract()
    checks = []
    def add(name, failures, severity='block', evidence=None, seconds=None):
        row = {'rule':name,'failures':int(failures),'severity':severity,
               'passed':failures==0,'evidence':evidence or ['ASM']}
        if seconds is not None:
            row['seconds'] = round(seconds,3)
        checks.append(row)

    for table,spec in contract['tables'].items():
        actual = {r[1]:r for r in con.execute(f'PRAGMA table_info({identifier(table)})')}
        expected = spec['fields']
        failures = sum(name not in actual or actual[name][2].upper()!=field['type']
                       for name,field in expected.items())
        failures += sum(not (r[3] or r[5]) for name,r in actual.items()
                        if name in expected and not expected[name]['nullable'])
        # Extra non-null columns require an explicit reviewed contract change.
        failures += sum(bool(r[3] or r[5]) for name,r in actual.items() if name not in expected)
        primary = [name for name,r in sorted(actual.items(),key=lambda item:item[1][5]) if r[5]]
        failures += primary!=spec['primary_key']
        if 'source_member' in spec and primary!=['SOURCE_FILE_ID','SOURCE_LINE']:
            unique_keys = []
            for index in con.execute(f'PRAGMA index_list({identifier(table)})'):
                if index[2]:
                    unique_keys.append([r[2] for r in con.execute(f'PRAGMA index_info({identifier(index[1])})')])
            failures += ['SOURCE_FILE_ID','SOURCE_LINE'] not in unique_keys
        add('schema:'+table,failures)
        if failures:
            return checks  # Do not run queries against an incompatible schema.
        expressions = []
        for name,field in expected.items():
            q = identifier(name)
            typed = f"typeof({q})!='{field['type'].lower()}'"
            expressions.append(f'({q} IS NOT NULL AND {typed})' if field['nullable'] else
                               f'({q} IS NULL OR {typed})')
        count = con.execute(f'SELECT count(*) FROM {identifier(table)} WHERE '+ ' OR '.join(expressions)).fetchone()[0]
        add('types_nulls:'+table,count)

    add('foreign_keys',sum(1 for _ in con.execute('PRAGMA foreign_key_check')),evidence=['DOC','ASM'])
    members = {m['basename']:m for m in baseline['source_manifest']['members']}
    add('source_registry_count',abs(con.execute('SELECT count(*) FROM source_file').fetchone()[0]-3))
    for table,spec in contract['tables'].items():
        if 'source_member' not in spec:
            continue
        source_name = spec['source_member']
        expected_count = baseline['table_rows'][source_name.removesuffix('.csv')]
        member = members[source_name]
        source = con.execute('SELECT member_path,sha256,archive_sha256,row_count,header_lines FROM source_file WHERE SOURCE_FILE_ID=?',
                             (spec['source_file_id'],)).fetchone()
        wanted = (member['path'],member['sha256'],contract['canonical_archive_sha256'],expected_count,1)
        add('source_binding:'+table,int(source is None or tuple(source)!=wanted),evidence=['OBS','ASM'])
        count,lo,hi,wrong = con.execute(f'''SELECT count(*),min(SOURCE_LINE),max(SOURCE_LINE),
           COALESCE(sum(SOURCE_FILE_ID!=?),0) FROM {identifier(table)}''',(spec['source_file_id'],)).fetchone()
        add('source_count:'+table,abs(count-expected_count),evidence=['OBS','ASM'])
        add('lineage_range:'+table,int((lo,hi)!=(2,expected_count+1))+wrong,evidence=['OBS','ASM'])
    con.create_function('otmc_cents',1,_safe_cents,deterministic=True)
    text = (ROOT/'sql/validate_model.sql').read_text()
    sections = re.split(r'-- @name (\w+)\s*\n',text)
    declared = set(contract['sql_rules'])
    names = set(sections[1::2])
    if names != declared:
        raise ContractViolation('Contract rule registry and SQL definitions differ')
    for i in range(1,len(sections),2):
        name,query = sections[i],sections[i+1].strip()
        spec = contract['sql_rules'][name]
        start = time.monotonic()
        failures = con.execute(query).fetchone()[0]
        add(name,failures,spec['severity'],spec['evidence'],time.monotonic()-start)

    # Known canonical transaction sums are source-binding checks, not a C3 oracle.
    sums = baseline['observations']['transaction_overview']
    for column,source in [('SALES_VALUE_CENTS','retailer_cents'),('RETAIL_DISC_CENTS','loyalty_discount_cents'),
                          ('COUPON_DISC_CENTS','manufacturer_coupon_cents'),('COUPON_MATCH_DISC_CENTS','coupon_match_cents')]:
        actual = con.execute(f'SELECT sum({identifier(column)}) FROM fact_transaction').fetchone()[0]
        add('canonical_money:'+column,int(actual!=sums[source]),evidence=['OBS','ASM'])
    meta = dict(con.execute('SELECT key,value FROM model_metadata'))
    for key,value in [('contract_sha256',sha(CONTRACT_PATH)),('contract_version',contract['version']),
                      ('protocol_sha256',sha(ROOT/'research/experiment_protocol.json')),
                      ('archive_sha256',contract['canonical_archive_sha256'])]:
        add('metadata:'+key,int(meta.get(key)!=value))
    add('sqlite_quick_check',int(con.execute('PRAGMA quick_check').fetchone()[0]!='ok'))
    return checks


def _safe_cents(raw):
    try:
        return to_cents(raw)
    except (ContractViolation,TypeError,ValueError):
        return None


def passed(checks):
    return all(c['passed'] or c['severity']=='warn' for c in checks)
