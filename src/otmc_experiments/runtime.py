"""Run the independent oracles and registered full-data comparisons."""
import copy
import csv
import json
from decimal import Decimal
from datetime import datetime, timezone

from otmc.contract import load_contract
from otmc.contract import validate_metric_totals
from otmc.validation import passed, validate_join, validate_model
from .consumers import compute, validate_cells
from .evaluation import compare_cells, detection_table, summarize_errors
from .fixtures import materialize_m01
from .io import ROOT, PROTOCOL, PREPARATION, cell_key, code_hashes, connect_readonly, digest, load, object_digest, save, write_csv
from .oracles import oracle_o1, oracle_o2
from .preparation import verify_preparation


def raw_audit(con,direct):
    # Computed source_row+1 views cannot use the raw rowid for correlated
    # lineage lookups. Materialize only the audit projection with a real key.
    con.executescript('''CREATE TEMP TABLE fact_transaction (
       SOURCE_FILE_ID INTEGER NOT NULL,SOURCE_LINE INTEGER NOT NULL,SALES_VALUE_CENTS INTEGER NOT NULL,
       PRIMARY KEY(SOURCE_FILE_ID,SOURCE_LINE)) WITHOUT ROWID;
       INSERT INTO fact_transaction SELECT 1,source_row+1,SALES_VALUE_cents FROM transaction_data;''')
    if direct:
        con.executescript('''CREATE TEMP TABLE raw_ledger (
          SOURCE_FILE_ID INTEGER NOT NULL,SOURCE_LINE INTEGER NOT NULL,SALES_VALUE_CENTS INTEGER NOT NULL,
          copies INTEGER NOT NULL,PRIMARY KEY(SOURCE_FILE_ID,SOURCE_LINE)) WITHOUT ROWID;
          INSERT INTO raw_ledger SELECT 1,t.source_row+1,t.SALES_VALUE_cents,COALESCE(k.n,1)
          FROM transaction_data t LEFT JOIN audit_causal_key_counts k USING(PRODUCT_ID,STORE_ID,WEEK_NO);''')
        return validate_join(con,'raw_ledger','copies')
    return validate_join(con,'fact_transaction')


def c_gate(con,candidate,baseline,ledger='transaction_with_promotion',weight=None):
    """Same candidate as B, then common checks. No oracle is an argument."""
    before = object_digest(candidate)
    checks = validate_model(con,baseline)
    audit = validate_join(con,ledger,weight)
    metric_error = None
    try:
        validate_cells(con,candidate,load_contract())
    except (ValueError,TypeError,KeyError) as exc:
        metric_error = str(exc)
    accepted = passed(checks) and not any(audit.values()) and metric_error is None
    cells = [dict(c,publication_status='available' if accepted else 'blocked',
                  cents=c['cents'] if accepted else None) for c in candidate]
    if before!=object_digest(candidate):
        raise ValueError('Validation modified the pre-validation candidate')
    return {'status':'available' if accepted else 'blocked','cells':cells,
            'candidate_sha256':before,'common_checks':checks,'lineage_audit':audit,
            'metric_error':metric_error,'auto_correction':False}


def normal_controls(con,cells):
    s1 = next(c['cents'] for c in cells if cell_key(c)==('sales','S1','all','all'))
    c3 = next(c['cents'] for c in cells if cell_key(c)==('promotion','C3','all','all'))
    burden = con.execute('SELECT sum(SALES_VALUE_CENTS+COUPON_DISC_CENTS) FROM fact_transaction').fetchone()[0]
    bundles = [{'metric_id':m,'grain':'all','scope_id':'same-input-all-transactions',
                'values':[{'group_key':'all','cents':v}]} for m,v in [
                    ('S1',s1),('C3',c3),('CUSTOMER_BURDEN_CANDIDATE',burden)]]
    allowed = validate_metric_totals(bundles)
    return {'zero_quantity_rows':con.execute('SELECT count(*) FROM fact_transaction WHERE QUANTITY=0').fetchone()[0],
        'positive_retail_discount_rows':sum(Decimal(r[0])>0 for r in con.execute('SELECT RETAIL_DISC FROM fact_transaction')),
        'multiple_promotion_keys':con.execute('SELECT count(*) FROM promotion_key WHERE record_count>1').fetchone()[0],
        'different_metric_meanings_allowed':allowed,'retailer_cents':s1,
        'customer_burden_candidate_cents':burden,'display_recorded_cents':c3,
        'counting_policy':'subassertions in one N00 scenario, not independent TN cases'}


def oracle_agreement(o1,o2):
    comparisons = compare_cells(o1,o2)
    if any(r['mismatch'] for r in comparisons):
        raise ValueError('O1/O2 amount/group disagreement; no chosen design is an oracle')
    left,right = {cell_key(c):c for c in o1},{cell_key(c):c for c in o2}
    for k in left:
        if any(left[k][f]!=right[k][f] for f in ['row_count','unique_rows','scope_rows','matched_rows','unmatched_rows']):
            raise ValueError('O1/O2 lineage/membership counts disagree')
    return True


def verify_attestation(preparation,path):
    if not path.exists():
        raise ValueError('Manual trace review missing. Run --oracles-only and inspect the private trace table first.')
    review = load(path)
    expected = {'archive_sha256':preparation['source_guards']['archive_sha256'],
                'protocol_sha256':preparation['source_guards']['protocol_sha256'],
                'sample_trace_digest':preparation['sample_trace_digest'],
                'reviewed_samples':preparation['selected_unique_samples']}
    if any(review.get(k)!=v for k,v in expected.items()) or review.get('status')!='reviewed' or not review.get('reviewer'):
        raise ValueError('Trace review does not bind the current selected original traces')
    return review


def write_review_table(path,traces):
    lines = ['# 원본 역추적 검토용 — private',
             '독립 ZIP 오라클에서 재구성했다. 실제 원문·코드·반올림을 검토하고 공개 요약 해시로 확인한다.',
             '| 물리 행 | 원문 수취액 | 센트 | 수량 | 소매 할인 | 프로모션 원문 행/코드 | 기록상 진열 | 층 |',
             '|---|---|---|---|---|---|---|---|']
    for r in traces:
        p = '; '.join(f"{x['physical_line']}:{x['raw']['display']}/{x['raw']['mailer']}" for x in r['promotions']) or '미매칭'
        t = r['transaction']
        lines.append(f"| {r['physical_line']} | {t['SALES_VALUE']} | {r['sales_value_cents']} | {t['QUANTITY']} | {t['RETAIL_DISC']} | {p} | {r['has_display']} | {', '.join(r['eligible_strata'])} |")
    path.write_text('\n'.join(lines)+'\n',encoding='utf-8')


def execution_plan():
    prepared = verify_preparation()
    return {'stage':'comparison execution plan',
            'protocol_id':load(PROTOCOL)['protocol_id'],'preparation_sha256':digest(PREPARATION),
            'code_hashes':code_hashes(),'variants':['A_direct','A_exists','B','C'],
            'cases':['N00','J01','M01'],'oracles':['O1 direct ZIP','O2 raw SQL'],
            'manual_review':prepared['manual_review'],
            'execution_commands':['python3 scripts/run_experiments.py --oracles-only',
                               'inspect private sample_review.md and record a hash-bound review attestation',
                               'python3 scripts/run_experiments.py --execute'],
            'comparison_results_exist':any(load(p).get('comparisons_executed',False)
                 for p in (ROOT/'results/experiments').glob('*/status.json'))}


def run(oracles_only=False,review_path=None):
    preparation = verify_preparation()
    if not oracles_only:
        review = verify_attestation(preparation,review_path or ROOT/'research/sample_review_attestation.json')
    else:
        review = None
    now = datetime.now(timezone.utc)
    run_id = now.strftime('%Y%m%dT%H%M%S%fZ')
    private = ROOT/'results/private/runs'/run_id
    public = ROOT/'results/experiments'/run_id
    work = ROOT/'data/work/experiments'/run_id
    private.mkdir(parents=True,exist_ok=False)
    public.mkdir(parents=True,exist_ok=False)
    work.mkdir(parents=True,exist_ok=False)
    # Registration is written before any oracle or comparative queries execute.
    registration = {'run_id':run_id,'registered_at_utc':now.isoformat(),
        'protocol_sha256':digest(PROTOCOL),'preparation_sha256':digest(PREPARATION),
        'source_guards':preparation['source_guards'],'code_hashes':code_hashes(),
        'mode':'oracles_only' if oracles_only else 'final_comparisons',
        'scenario_list':['N00','J01','M01'],'status':'registered_before_execution'}
    save(public/'run_manifest.json',registration)
    try:
        baseline = load(ROOT/'research/baseline_evidence.json')
        selection = load(ROOT/preparation['files']['sample_selection']['path'])
        sample_lines = [r['physical_line'] for r in selection['selected']]
        print('Executing independent ZIP oracle O1',flush=True)
        o1 = oracle_o1(ROOT/load(PROTOCOL)['input']['archive'],baseline['source_manifest'],sample_lines)
        print('Executing independent raw SQL oracle O2',flush=True)
        with connect_readonly(ROOT/'data/work/profile.sqlite') as con:
            o2 = oracle_o2(con)
        oracle_agreement(o1['cells'],o2)
        expected_traces = load(ROOT/preparation['files']['sample_traces']['path'])
        if o1['traces']!=expected_traces or object_digest(o1['traces'])!=preparation['sample_trace_digest']:
            raise ValueError('Independent ZIP trace reconstruction disagrees with the prepared source traces')
        for item in selection['selected']:
            t = next(t for t in o1['traces'] if t['physical_line']==item['physical_line'])
            if not set(item['selected_for']).issubset(t['eligible_strata']):
                raise ValueError('Selected sample does not belong to its declared original stratum')
        save(private/'oracle_o1.json',o1)
        save(private/'oracle_o2.json',o2)
        save(private/'sample_traces.json',o1['traces'])
        write_review_table(private/'sample_review.md',o1['traces'])
        save(public/'oracle_validation.json',{'passed':True,'cells':len(o2),
             'sample_trace_digest':object_digest(o1['traces']),'samples':len(o1['traces']),
             'manual_review':'pending' if review is None else 'attested',
             'row_counts':{'transaction':o1['transaction_rows'],'causal':o1['causal_rows']},
             'money_diagnostics':o1['money_diagnostics']})
        if oracles_only:
            save(public/'status.json',{'status':'oracles_agree_manual_review_pending',
                'comparisons_executed':False,'private_review_table':str((private/'sample_review.md').relative_to(ROOT))})
            print(f'Oracles agree; manual trace review required: {private / "sample_review.md"}',flush=True)
            return public
        candidates = {}
        audits = {}
        for label,variant in [('A_direct','a_direct'),('A_exists','a_exists')]:
            with connect_readonly(ROOT/'data/work/profile.sqlite') as con:
                candidates[label] = compute(con,variant)
                audits[label] = raw_audit(con,variant=='a_direct')
        with connect_readonly(ROOT/'data/work/common.sqlite') as con:
            candidates['B'] = compute(con,'b')
            clean_controls = normal_controls(con,candidates['B'])
            control = c_gate(con,candidates['B'],baseline)
            candidates['C'] = control['cells']
            audits['B'] = validate_join(con,'transaction_with_promotion')
        for label,values in candidates.items():
            rows = compare_cells(values,o1['cells'])
            write_csv(public/f'E1_{label}.csv',[{'experiment':'E1','case':'canonical','variant':label,
                         'evidence':'OBS query reproduction, not a production incident',**r} for r in rows])
            save(public/f'E1_{label}_summary.json',summarize_errors(rows))
            save(private/f'E1_{label}_cells.json',values)
        save(public/'E1_lineage_audits.json',audits)
        save(public/'E1_C_validation.json',{k:v for k,v in control.items() if k!='cells'})
        denominator = o1['transaction_rows']
        clean_controls.update(original_lineage_denominator=denominator,
            rejected_original_lineage_rows=denominator if control['status']=='blocked' else 0,
            whole_run_blocked=control['status']=='blocked',
            normal_data_rejection_rate='1' if control['status']=='blocked' else '0')
        save(public/'N00_normal_controls.json',clean_controls)
        # N00 reuses exactly the canonical B/C computation; not an independent replicate.
        cases = [{'case':'N00','truth':'normal','covered':False,'valid':True,'detected':control['status']=='blocked'}]
        with connect_readonly(ROOT/'data/work/common.sqlite') as con:
            con.executescript((ROOT/'sql/experiments/j01_setup.sql').read_text())
            invalid = con.execute('SELECT count(*) FROM j01_ledger WHERE copies>1').fetchone()[0]
            j_candidate = compute(con,'j01')
            j_gate = c_gate(con,j_candidate,baseline,'j01_ledger','copies')
        cases.append({'case':'J01','truth':'corrupted','covered':True,'valid':invalid>0,
                      'detected':j_gate['status']=='blocked'})
        _save_case(public,private,'J01',j_candidate,j_gate,o1['cells'])
        m = materialize_m01(preparation,work/'M01.sqlite')
        if m is None:
            cases.append({'case':'M01','truth':'corrupted','covered':False,'valid':False,'detected':False})
        else:
            fixture_baseline,fixture_manifest = m
            with connect_readonly(work/'M01.sqlite') as con:
                m_candidate = compute(con,'b')
                m_gate = c_gate(con,m_candidate,fixture_baseline)
            cases.append({'case':'M01','truth':'corrupted','covered':False,'valid':True,'detected':m_gate['status']=='blocked'})
            _save_case(public,private,'M01',m_candidate,m_gate,o1['cells'])
            save(public/'M01_source_manifest.json',fixture_manifest)
        detection = detection_table(cases)
        detection['artifact_references'] = {'N00':['E1_B.csv','E1_C.csv','N00_normal_controls.json'],
            'J01':['E2_J01_B.csv','E2_J01_C.csv'],
            'M01':['E2_M01_B.csv','E2_M01_C.csv'] if m is not None else []}
        save(public/'E2_detection.json',detection)
        save(private/'lineage_recipes.json',lineage_recipes())
        if verify_preparation()['source_guards']!=registration['source_guards']:
            raise ValueError('Canonical sources changed during execution')
        save(public/'status.json',{'status':'comparison_complete',
             'comparisons_executed':True,'manual_review_attestation':review,
             'C_canonical_candidate_sha256':control['candidate_sha256'],
             'B_canonical_candidate_sha256':object_digest(candidates['B']),
             'C_never_repairs_values':True})
        print(f'Executed run {run_id}; failures/zero effects retained',flush=True)
        return public
    except Exception as exc:
        save(public/'status.json',{'status':'failed_not_promoted','error_type':type(exc).__name__,
                                  'reason':str(exc),'partial_outputs_are_final':False})
        raise


def _save_case(public,private,name,b,c,oracle):
    for variant,values in [('B',b),('C',c['cells'])]:
        rows = compare_cells(values,oracle)
        write_csv(public/f'E2_{name}_{variant}.csv',[
            {'experiment':'E2','case':name,'variant':variant,'evidence':'SYN',**r} for r in rows])
        save(public/f'E2_{name}_{variant}_summary.json',summarize_errors(rows))
    save(private/f'{name}_pre_validation_cells.json',b)
    save(public/f'{name}_C_validation.json',{k:v for k,v in c.items() if k!='cells'})


def lineage_recipes():
    return {'unit':'original transaction physical line; protected row data stays private',
        'A_direct_promotion':'''SELECT t.source_row+1 AS transaction_line,c.source_row+1 AS causal_line,t.*
 FROM transaction_data t LEFT JOIN causal_data c USING(PRODUCT_ID,STORE_ID,WEEK_NO)
 WHERE (:grain='all' OR t.WEEK_NO=:group_key) AND (:metric='S1' OR c.display!='0')''',
        'A_exists_promotion':'''SELECT t.source_row+1 AS transaction_line,t.* FROM transaction_data t
 WHERE (:grain='all' OR t.WEEK_NO=:group_key) AND (:metric='S1' OR EXISTS
 (SELECT 1 FROM causal_data c WHERE c.PRODUCT_ID=t.PRODUCT_ID AND c.STORE_ID=t.STORE_ID AND c.WEEK_NO=t.WEEK_NO AND c.display!='0'))''',
        'shared_promotion':'''SELECT * FROM transaction_with_promotion
 WHERE (:grain='all' OR WEEK_NO=:group_key) AND (:metric='S1' OR has_display=1)''',
        'shared_product':'''SELECT * FROM fact_transaction WHERE PRODUCT_ID=:group_key''',
        'shared_sales':'''SELECT * FROM fact_transaction WHERE (:grain='all' OR WEEK_NO=:group_key)''',
        'raw_sales_product':'''SELECT source_row+1 AS transaction_line,* FROM transaction_data
 WHERE (:grain='all' OR (:grain='WEEK_NO' AND WEEK_NO=:group_key) OR (:grain='PRODUCT_ID' AND PRODUCT_ID=:group_key))''',
        'J01':'Recreate sql/experiments/j01_setup.sql; SELECT * FROM j01_ledger with the same group filter. copies/display_copies preserve per-lineage weights.',
        'M01':'Use the run-specific M01.sqlite and its source manifest, not the canonical database.'}
