"""Independent post-run checks of saved results and controlled input changes.

No use of the experiment comparison/summary functions. Does not choose outcomes
or require a hypothesis to succeed; checks arithmetic, lineage and case fidelity.
"""
import argparse
import csv
import hashlib
import json
import sqlite3
from decimal import Decimal, localcontext
from pathlib import Path

from publication_integrity import PublicationIntegrity

ROOT = Path(__file__).resolve().parents[1]


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def sha(path):
    with Path(path).open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()


def numeric_rows(path):
    numbers = ['estimate_cents','oracle_cents','error_cents','absolute_error_cents',
               'candidate_row_count','candidate_unique_rows','oracle_row_count','scope_rows','matched_rows','unmatched_rows']
    with Path(path).open(newline='',encoding='utf-8') as f:
        rows = list(csv.DictReader(f))
    for row in rows:
        for key in numbers:
            row[key] = None if row[key]=='' else int(row[key])
        for key in ['missing_candidate','extra_candidate','mismatch']:
            row[key] = None if row[key]=='' else row[key]=='True'
    return rows


def verify(run_id):
    run = ROOT/'results/experiments'/run_id
    registration_path = run/'run_manifest.json'
    status,registration = read(run/'status.json'),read(registration_path)
    integrity = PublicationIntegrity(ROOT, registration_path)
    if not status.get('comparisons_executed') or registration['mode']!='final_comparisons':
        raise ValueError('Choose an explicit completed comparative run, not a partial attempt')
    checks = []
    def check(name,condition,**evidence):
        checks.append({'check':name,'passed':bool(condition),**evidence})
    for path,digest in read(ROOT/'research/experiment_protocol_lock.json')['frozen_files'].items():
        check('frozen:'+path,sha(ROOT/path)==digest)
    sources = registration['source_guards']
    for name,path in [('archive_sha256','data/raw/dunnhumby_The-Complete-Journey.zip'),
                      ('model_sha256','data/work/common.sqlite'),('profile_sha256','data/work/profile.sqlite'),
                      ('protocol_sha256','research/experiment_protocol.json')]:
        match = integrity.match(path, sources[name])
        check('canonical_source:'+name, match is not None, match=match)
    for name,digest in registration['code_hashes'].items():
        match = integrity.match(name, digest)
        check('executed_code:'+name, match is not None, match=match)
    check('B_C_identical_prevalidation_candidate',status['B_canonical_candidate_sha256']==status['C_canonical_candidate_sha256'])
    oracle = read(run/'oracle_validation.json')
    check('independent_oracles_agreed',oracle['passed'])
    check('manual_trace_attestation_binds_actual_ZIP',status['manual_review_attestation']['sample_trace_digest']==oracle['sample_trace_digest']
          and status['manual_review_attestation']['reviewed_samples']==oracle['samples'])

    files = ['E1_'+v for v in ['A_direct','A_exists','B','C']]
    files += ['E2_'+case+'_'+v for case in ['J01','M01'] for v in ['B','C'] if (run/f'E2_{case}_{v}.csv').exists()]
    for name in files:
        rows = numeric_rows(run/(name+'.csv'))
        identities = {(r['consumer'],r['metric'],r['grain'],r['group_key']) for r in rows}
        check(name+':cell_population',len(rows)==len(identities)==oracle['cells'],cells=len(rows))
        arithmetic_failures = 0
        groups = {}
        with localcontext() as ctx:
            ctx.prec = 50
            for r in rows:
                blocked = r['publication_status']=='blocked'
                a,o = r['estimate_cents'],r['oracle_cents']
                expected_error = None if a is None or o is None else a-o
                arithmetic_failures += r['error_cents']!=expected_error
                arithmetic_failures += r['absolute_error_cents']!=(None if expected_error is None else abs(expected_error))
                expected_rel = None if expected_error is None or o==0 else Decimal(abs(expected_error))/abs(o)
                actual_rel = None if r['absolute_relative_error']=='' else Decimal(r['absolute_relative_error'])
                arithmetic_failures += actual_rel!=expected_rel
                if blocked:
                    arithmetic_failures += a is not None or r['mismatch'] is not None
                groups.setdefault((r['consumer'],r['metric'],r['grain']),[]).append(r)
        check(name+':independent_error_recalculation',arithmetic_failures==0,violations=arithmetic_failures)
        stored = {(r['consumer'],r['metric'],r['grain']):r for r in read(run/(name+'_summary.json'))}
        summary_bad = 0
        for key,values in groups.items():
            reference = [r for r in values if not r['extra_candidate']]
            blocked = sum(r['publication_status']=='blocked' for r in reference)
            mismatch = sum(r['mismatch'] is True for r in reference)
            extra = sum(r['extra_candidate'] for r in values)
            s = stored[key]
            summary_bad += s['oracle_group_denominator']!=len(reference)
            summary_bad += s['mismatched_or_missing_reference_groups']!=mismatch
            summary_bad += s['blocked_reference_groups']!=blocked
            summary_bad += s['extra_candidate_groups']!=extra
            expected_abs = None if blocked or extra or any(r['absolute_error_cents'] is None for r in reference) else sum(r['absolute_error_cents'] for r in reference)
            summary_bad += s['sum_absolute_error_cents']!=expected_abs
        check(name+':independent_group_summary',summary_bad==0,violations=summary_bad)
        def total(consumer,metric,grain,field):
            values=[r[field] for r in rows if (r['consumer'],r['metric'],r['grain'])==(consumer,metric,grain)]
            return None if any(v is None for v in values) else sum(values)
        for field in ['estimate_cents','oracle_cents']:
            check(name+':week_C3_partition:'+field,total('promotion','C3','all',field)==total('promotion','C3','WEEK_NO',field))
            check(name+':week_S1_partition:'+field,total('sales','S1','all',field)==total('sales','S1','WEEK_NO',field))
            check(name+':product_partition:'+field,total('sales','S1','all',field)==total('product','P1','PRODUCT_ID',field))

    # Detection labels and denominators are recomputed from each scenario truth.
    detection=read(run/'E2_detection.json')
    labels=[]
    for r in detection['rows']:
        expected='NA' if not r['valid'] else ('TP' if r['detected'] else 'FN') if r['truth']=='corrupted' else ('FP' if r['detected'] else 'TN')
        check('case_classification:'+r['case'],r['classification']==expected)
        labels.append(expected)
    check('case_matrix_denominator',detection['broad_counts']=={k:labels.count(k) for k in ['TP','FN','FP','TN','NA']})
    check('case_positive_denominator',detection['positive_denominator']==sum(r['valid'] and r['truth']=='corrupted' for r in detection['rows']))
    for name in ['E1','J01','M01']:
        path=run/(name+'_C_validation.json')
        if not path.exists(): continue
        gate=read(path)
        blocked=any(not c['passed'] and c['severity']=='block' for c in gate['common_checks']) or any(gate['lineage_audit'].values()) or gate['metric_error'] is not None
        check('gate_reasons:'+name,(gate['status']=='blocked')==blocked)

    # Actual prespecified sample: compare the weighted operator to a materialized
    # missing-STORE_ID join on exactly these lineages; no outcome-based sampling.
    prep=read(ROOT/'results/preparation/manifest.json')
    selection=read(ROOT/prep['files']['sample_selection']['path'])
    sample_lines=[r['physical_line'] for r in selection['selected']]
    con=sqlite3.connect('file:'+str(ROOT/'data/work/common.sqlite')+'?mode=ro',uri=True)
    con.row_factory=sqlite3.Row
    con.execute('PRAGMA cache_size=-200000')
    con.execute('CREATE TEMP TABLE validation_lines(SOURCE_LINE INTEGER PRIMARY KEY)')
    con.executemany('INSERT INTO validation_lines VALUES(?)',[(line,) for line in sample_lines])
    con.executescript((ROOT/'sql/experiments/j01_setup.sql').read_text())
    reference={r['SOURCE_LINE']:tuple(r)[1:] for r in con.execute('''SELECT t.SOURCE_LINE,count(*) AS copies,
       sum(t.SALES_VALUE_CENTS) AS s1,
       sum(CASE WHEN k.has_display=1 THEN t.SALES_VALUE_CENTS ELSE 0 END) AS c3
       FROM fact_transaction t JOIN validation_lines l ON l.SOURCE_LINE=t.SOURCE_LINE
       LEFT JOIN promotion_key k ON k.PRODUCT_ID=t.PRODUCT_ID AND k.WEEK_NO=t.WEEK_NO
       GROUP BY t.SOURCE_LINE''')}
    weighted={r['SOURCE_LINE']:tuple(r)[1:] for r in con.execute('''SELECT j.SOURCE_LINE,copies,
       SALES_VALUE_CENTS*copies,SALES_VALUE_CENTS*display_copies
       FROM j01_ledger j JOIN validation_lines l ON l.SOURCE_LINE=j.SOURCE_LINE''')}
    check('J01_real_sample_materialized_equivalence',reference==weighted and len(reference)==len(sample_lines),source_sample_count=len(sample_lines))
    private=ROOT/'results/private/runs'/run_id
    (private/'J01_sample_validation.json').write_text(json.dumps({'reference':reference,'weighted':weighted,'passed':reference==weighted},indent=2)+'\n')

    fixture=ROOT/'data/work/experiments'/run_id/'M01.sqlite'
    if fixture.exists():
        m=read(run/'M01_source_manifest.json')
        check('M01_model_fingerprint',sha(fixture)==m['model_sha256'])
        overlay=read(ROOT/prep['files']['overlay']['path'])
        changes={p[side]['physical_line']:p[side] for p in overlay['pairs'] for side in ['positive','zero']}
        original=ROOT/'data/extracted/causal_data.csv'
        changed=ROOT/prep['files']['changed_causal_csv']['path']
        differing=set(); wrong=0
        with original.open('rb') as a,changed.open('rb') as b:
            for line,(old,new) in enumerate(zip(a,b,strict=True),1):
                if old==new: continue
                differing.add(line)
                item=changes.get(line)
                if item is None:
                    wrong+=1; continue
                op=old.rstrip(b'\r\n').split(b','); np=new.rstrip(b'\r\n').split(b',')
                wrong += len(op)!=5 or len(np)!=5 or op[:3]!=np[:3]
                wrong += [v.decode() for v in op[3:]]!=[item['original']['display'],item['original']['mailer']]
                wrong += [v.decode() for v in np[3:]]!=[item['replacement']['display'],item['replacement']['mailer']]
        check('M01_all_CSV_differences_exactly_registered',differing==set(changes) and wrong==0,
              source_rows_compared=line-1,changed_rows=len(differing),unexpected_differences=wrong)
        con.execute('ATTACH DATABASE ? AS altered',('file:'+str(fixture)+'?mode=ro',))
        for table in ['fact_transaction','dim_product']:
            fields=[r[1] for r in con.execute(f'PRAGMA main.table_info({table})')]
            keys=['SOURCE_FILE_ID','SOURCE_LINE'] if table=='fact_transaction' else ['PRODUCT_ID']
            join=' AND '.join('a."'+k+'"=b."'+k+'"' for k in keys)
            different=' OR '.join('a."'+k+'" IS NOT b."'+k+'"' for k in fields)
            count=con.execute(f'SELECT count(*) FROM main.{table} a LEFT JOIN altered.{table} b ON {join} WHERE {different}').fetchone()[0]
            same_count=con.execute(f'SELECT (SELECT count(*) FROM main.{table})=(SELECT count(*) FROM altered.{table})').fetchone()[0]
            check('M01_unchanged_full_table:'+table,count==0 and bool(same_count),different_rows=count)
        con.execute('CREATE TEMP TABLE changed_keys(PRODUCT_ID INTEGER,STORE_ID INTEGER,WEEK_NO INTEGER,PRIMARY KEY(PRODUCT_ID,STORE_ID,WEEK_NO)) WITHOUT ROWID')
        mismatch=0
        for line,item in changes.items():
            q='SELECT PRODUCT_ID,STORE_ID,WEEK_NO,display,mailer FROM {}.promotion_record WHERE SOURCE_FILE_ID=3 AND SOURCE_LINE=?'
            old=tuple(con.execute(q.format('main'),(line,)).fetchone())
            new=tuple(con.execute(q.format('altered'),(line,)).fetchone())
            mismatch += list(old[:3])!=item['key'] or old[:3]!=new[:3]
            mismatch += old[3:]!=(item['original']['display'],item['original']['mailer'])
            mismatch += new[3:]!=(item['replacement']['display'],item['replacement']['mailer'])
            con.execute('INSERT INTO changed_keys VALUES(?,?,?)',item['key'])
        affected=con.execute('''SELECT count(*) FROM fact_transaction t JOIN changed_keys k USING(PRODUCT_ID,STORE_ID,WEEK_NO)''').fetchone()[0]
        flips=con.execute('''SELECT count(*) FROM changed_keys k
             JOIN main.promotion_key a USING(PRODUCT_ID,STORE_ID,WEEK_NO)
             JOIN altered.promotion_key b USING(PRODUCT_ID,STORE_ID,WEEK_NO)
             WHERE a.has_display IS NOT b.has_display''').fetchone()[0]
        check('M01_actual_payload_and_membership_change',mismatch==0 and flips==len(changes),
              changed_keys=len(changes),changed_flag_keys=flips,affected_transaction_rows=affected)
    con.close()
    result={'run_id':run_id,'scope':'Post-run mechanical/source-fidelity verification, not hypothesis success test',
            'checks':checks,'passed':all(c['passed'] for c in checks),'verifier_sha256':sha(Path(__file__))}
    target=ROOT/'results/analysis/validation.json'; target.parent.mkdir(parents=True,exist_ok=True)
    target.write_text(json.dumps(result,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
    print(f"Post-run verification: {sum(c['passed'] for c in checks)}/{len(checks)} passed")
    if not result['passed']: raise SystemExit(1)
    return result


if __name__=='__main__':
    parser=argparse.ArgumentParser(); parser.add_argument('--run-id',required=True)
    verify(parser.parse_args().run_id)
