"""Compare result cells and compute error and detection summaries."""
from decimal import Decimal, localcontext
from .io import cell_key


def compare_cells(candidate,oracle):
    actual = {cell_key(c):c for c in candidate}
    reference = {cell_key(c):c for c in oracle}
    if len(actual)!=len(candidate) or len(reference)!=len(oracle):
        raise ValueError('Repeated metric cell')
    result = []
    for key in sorted(set(actual)|set(reference)):
        a,o = actual.get(key),reference.get(key)
        value = a['cents'] if a else None
        target = o['cents'] if o else None
        blocked = a is not None and a.get('publication_status')=='blocked'
        error = None if value is None or target is None else value-target
        with localcontext() as ctx:
            ctx.prec = 50
            relative = None if error is None or target==0 else str(Decimal(abs(error))/abs(target))
        result.append(dict(zip(['consumer','metric','grain','group_key'],key))|{
            'estimate_cents':value,'oracle_cents':target,'error_cents':error,
            'absolute_error_cents':None if error is None else abs(error),
            'absolute_relative_error':relative,'missing_candidate':a is None,
            'extra_candidate':o is None,'publication_status':'blocked' if blocked else 'available',
            'candidate_row_count':None if a is None else a.get('row_count'),
            'candidate_unique_rows':None if a is None else a.get('unique_rows'),
            'oracle_row_count':None if o is None else o.get('row_count'),
            'scope_rows':None if a is None else a.get('scope_rows'),
            'matched_rows':None if a is None else a.get('matched_rows'),
            'unmatched_rows':None if a is None else a.get('unmatched_rows'),
            'mismatch':None if blocked else a is None or o is None or error!=0})
    return result


def summarize_errors(rows):
    """Denominators are original oracle cells; never pool different grains."""
    groups = {}
    for r in rows:
        groups.setdefault((r['consumer'],r['metric'],r['grain']),[]).append(r)
    output = []
    for key,values in sorted(groups.items()):
        reference = [r for r in values if not r['extra_candidate']]
        blocked = sum(r['publication_status']=='blocked' for r in reference)
        mismatched = sum(r['mismatch'] is True for r in reference)
        extra = sum(r['extra_candidate'] for r in values)
        with localcontext() as ctx:
            ctx.prec = 50
            rate = None if not reference or blocked else str(Decimal(mismatched)/len(reference))
        output.append(dict(zip(['consumer','metric','grain'],key))|{
            'oracle_group_denominator':len(reference),'mismatched_or_missing_reference_groups':mismatched,
            'extra_candidate_groups':extra,
            'blocked_reference_groups':blocked,'reference_mismatch_rate':rate,
            'sum_absolute_error_cents':None if blocked or extra or any(r['absolute_error_cents'] is None for r in reference)
                else sum(r['absolute_error_cents'] for r in reference),
            'all_error_events':mismatched+extra})
    return output


def detection_table(cases):
    rows = []
    for case in cases:
        truth,detected = case['truth'],case['detected']
        if not case.get('valid',True):
            label = 'NA'
        else:
            label = ('TP' if detected else 'FN') if truth=='corrupted' else ('FP' if detected else 'TN')
        rows.append({'case':case['case'],'truth':truth,'covered':case.get('covered',False),
                     'valid':case.get('valid',True),'detected':detected,'classification':label})
    return {'rows':rows,'broad_counts':{k:sum(r['classification']==k for r in rows) for k in ['TP','FN','FP','TN','NA']},
            'positive_denominator':sum(r['truth']=='corrupted' and r['valid'] for r in rows),
            'negative_denominator':sum(r['truth']=='normal' and r['valid'] for r in rows),
            'covered_positive_denominator':sum(r['truth']=='corrupted' and r['valid'] and r['covered'] for r in rows),
            'unit':'scenario; not expanded rows or normal-control subassertions'}
