"""Registered consumers. Oracles use independent SQL/Python arithmetic."""
from .io import ROOT, cell_key, sorted_cells, sql_sections


def cells_from_queries(con,path):
    """Only reshape SQL values; no money, membership or oracle calculation."""
    out = []
    for name,sql in sql_sections(path).items():
        for raw in con.execute(sql):
            r = dict(raw)
            group = str(r.get('group_key','all'))
            if name.startswith('sales') or name=='product':
                out.append({'consumer':'product' if name=='product' else 'sales',
                    'metric':'P1' if name=='product' else 'S1',
                    'grain':'PRODUCT_ID' if name=='product' else 'WEEK_NO' if name=='sales_week' else 'all',
                    'group_key':group,'cents':r['cents'],'row_count':r['row_count'],
                    'unique_rows':r['unique_rows'],'scope_rows':r['unique_rows'],
                    'matched_rows':None,'unmatched_rows':None})
            else:
                common = {'consumer':'promotion','group_key':group,
                          'scope_rows':r['unique_rows'],'matched_rows':r['matched_unique_rows'],
                          'unmatched_rows':r['unique_rows']-r['matched_unique_rows']}
                if name=='promotion_all':
                    out.append({**common,'metric':'S1','grain':'all','cents':r['s1_cents'],
                                'row_count':r['row_count'],'unique_rows':r['unique_rows']})
                out.append({**common,'metric':'C3','grain':'all' if name=='promotion_all' else 'WEEK_NO',
                            'cents':r['c3_cents'],'row_count':r['qualified_rows'],
                            'unique_rows':r['qualified_unique_rows']})
    for c in out:
        if type(c['cents']) is not int:
            raise ValueError('No float, NULL or guessed zero in a final numeric candidate')
    if len({cell_key(c) for c in out})!=len(out):
        raise ValueError('Repeated output identity')
    return sorted_cells(out)


def compute(con,variant):
    if variant not in ['a_direct','a_exists','b','j01']:
        raise ValueError('Unregistered implementation')
    return cells_from_queries(con,ROOT/f'sql/experiments/{variant}.sql')


def validate_cells(con,cells,contract):
    """C checks groups and partition invariants, never calls an oracle."""
    from otmc.contract import validate_metric_totals
    spec = __import__('json').loads((ROOT/'research/experiment_protocol.json').read_text())
    weeks = {str(r[0]) for r in con.execute('SELECT DISTINCT WEEK_NO FROM fact_transaction')}
    products = {str(r[0]) for r in con.execute('SELECT DISTINCT PRODUCT_ID FROM fact_transaction')}
    expected = {}
    for output in spec['primary_outputs']:
        key = (output['consumer'],output['metric'],output['grain'])
        expected[key] = products if key[2]=='PRODUCT_ID' else weeks if key[2]=='WEEK_NO' else {'all'}
    observed = {}
    for c in cells:
        k = (c['consumer'],c['metric'],c['grain'])
        observed.setdefault(k,[]).append(c)
    if set(observed)!=set(expected):
        raise ValueError('Incomplete or extra consumer/metric/grain outputs')
    bundles = []
    for key,groups in expected.items():
        records = observed[key]
        if {r['group_key'] for r in records}!=groups or len(records)!=len(groups):
            raise ValueError('Incomplete, repeated or extra groups')
        bundles.append({'metric_id':key[1],'grain':key[2],'scope_id':'same-input-all-transactions',
                        'values':[{'group_key':r['group_key'],'cents':r['cents']} for r in records]})
    validate_metric_totals(bundles,contract)
    source_total = con.execute('SELECT sum(SALES_VALUE_CENTS) FROM fact_transaction').fetchone()[0]
    for b in bundles:
        if b['metric_id'] in ['S1','P1'] and sum(v['cents'] for v in b['values'])!=source_total:
            raise ValueError('Full-fact metric does not conserve internal source amount')
    return True
