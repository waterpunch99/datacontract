"""SYN software fixtures only. Never execute registered full-data E1/E2 here."""
import copy
import csv
import hashlib
import io
import json
import shutil
import sqlite3
import tempfile
import unittest
import zipfile
from decimal import Decimal, ROUND_HALF_EVEN, localcontext
from pathlib import Path
from unittest.mock import patch

from otmc.contract import CONTRACT_PATH, load_contract, sha
from otmc.validation import passed, validate_model
from otmc_experiments.consumers import compute, validate_cells
from otmc_experiments.evaluation import compare_cells, detection_table, summarize_errors
from otmc_experiments.fixtures import apply_payloads, authorize_fixture
from otmc_experiments.io import ROOT, load, object_digest
from otmc_experiments.oracles import oracle_o1, oracle_o2
from otmc_experiments.preparation import key_counts, sample_selection, select_overlay, source_traces, write_changed_csv
from otmc_experiments.runtime import c_gate, execution_plan, normal_controls, oracle_agreement, raw_audit, run, verify_attestation


def fixture(directory):
    raw_headers = {
      'transaction_data.csv':'household_key BASKET_ID DAY PRODUCT_ID QUANTITY SALES_VALUE STORE_ID RETAIL_DISC TRANS_TIME WEEK_NO COUPON_DISC COUPON_MATCH_DISC'.split(),
      'product.csv':'PRODUCT_ID MANUFACTURER DEPARTMENT BRAND COMMODITY_DESC SUB_COMMODITY_DESC CURR_SIZE_OF_PRODUCT'.split(),
      'causal_data.csv':'PRODUCT_ID STORE_ID WEEK_NO display mailer'.split()}
    data = {
      'transaction_data.csv':[
        [1,101,1,10,0,'10.00',5,'0.50','0935',1,'-0.10','0'],
        [1,102,1,20,1,'1.005',5,'0','0936',1,'0','0'],
        [2,103,15,10,1,'1.00',9,'0','0937',3,'0','0'],
        [2,104,8,30,1,'3.00',5,'0','1010',2,'0','0'],
        [3,105,1,20,1,'2.00',6,'0','1100',1,'0','0']],
      'product.csv':[[10,1,'GROCERY','National','A','X',' '],[20,2,'GROCERY','Private','B','Y',' '],[30,3,'DELI','National','C','Z','1']],
      'causal_data.csv':[[10,5,1,'0','A'],[10,5,1,'A','0'],[20,5,1,'0','A'],[30,5,2,'A','0'],[20,6,1,'1','D']]}
    archive = directory/'tiny_fixture.zip'
    members = []
    with zipfile.ZipFile(archive,'w') as z:
        for name,rows in data.items():
            buffer = io.StringIO(newline='')
            w = csv.writer(buffer); w.writerow(raw_headers[name]); w.writerows(rows)
            raw = buffer.getvalue().encode()
            (directory/name).write_bytes(raw)
            z.writestr('fixture/'+name,raw)
            members.append({'basename':name,'path':'fixture/'+name,'sha256':hashlib.sha256(raw).hexdigest()})
    model,profile = sqlite3.connect(':memory:'),sqlite3.connect(':memory:')
    model.row_factory = profile.row_factory = sqlite3.Row
    model.execute('PRAGMA foreign_keys=ON')
    model.executescript((ROOT/'sql/model_schema.sql').read_text())
    contract = load_contract()
    specs = contract['tables']
    for table in ['dim_product','fact_transaction','promotion_record']:
        spec = specs[table]; name = spec['source_member']; source_id = spec['source_file_id']
        member = next(m for m in members if m['basename']==name)
        model.execute('INSERT INTO source_file VALUES(?,?,?,?,?,?)',(
            source_id,member['path'],member['sha256'],contract['canonical_archive_sha256'],len(data[name]),1))
        types = [spec['fields'][c]['type'] for c in raw_headers[name]]
        staging_cols = ','.join(f'"{c}" {t}' for c,t in zip(raw_headers[name],types))
        money = ['SALES_VALUE','RETAIL_DISC','COUPON_DISC','COUPON_MATCH_DISC'] if table=='fact_transaction' else []
        staging_cols += ''.join(f', {m}_cents INTEGER' for m in money)
        profile.execute(f'CREATE TABLE {name.removesuffix(".csv")}(source_row INTEGER PRIMARY KEY,{staging_cols})')
        for line,raw_row in enumerate(data[name],2):
            values = [int(v) if kind=='INTEGER' else str(v) for v,kind in zip(raw_row,types)]
            original = dict(zip(raw_headers[name],map(str,raw_row)))
            rounded = [int(Decimal(original[m]).quantize(Decimal('.01'),rounding=ROUND_HALF_EVEN)*100) for m in money]
            fields = ['SOURCE_FILE_ID','SOURCE_LINE',*raw_headers[name],*[m+'_CENTS' for m in money]]
            model.execute(f'INSERT INTO {table} ({",".join(fields)}) VALUES({",".join("?" for _ in fields)})',
                          (source_id,line,*values,*rounded))
            profile.execute(f'INSERT INTO {name.removesuffix(".csv")} VALUES({",".join("?" for _ in range(1+len(values)+len(rounded)))})',
                            (line-1,*values,*rounded))
    model.executemany('INSERT INTO model_metadata VALUES(?,?)',{
        'contract_version':contract['version'],'contract_sha256':sha(CONTRACT_PATH),
        'protocol_sha256':sha(ROOT/'research/experiment_protocol.json'),
        'archive_sha256':contract['canonical_archive_sha256']}.items())
    model.executescript((ROOT/'sql/build_model.sql').read_text())
    profile.executescript('''CREATE INDEX raw_key ON causal_data(PRODUCT_ID,STORE_ID,WEEK_NO,display,mailer);
       CREATE INDEX raw_product ON product(PRODUCT_ID);
       CREATE TABLE audit_causal_key_counts AS SELECT PRODUCT_ID,STORE_ID,WEEK_NO,count(*) n FROM causal_data GROUP BY PRODUCT_ID,STORE_ID,WEEK_NO;
       CREATE UNIQUE INDEX audit_keys ON audit_causal_key_counts(PRODUCT_ID,STORE_ID,WEEK_NO);''')
    baseline = {'source_manifest':{'members':members},
        'table_rows':{n.removesuffix('.csv'):len(r) for n,r in data.items()},
        'observations':{'transaction_overview':{'retailer_cents':1700,'loyalty_discount_cents':50,
              'manufacturer_coupon_cents':-10,'coupon_match_cents':0}}}
    return profile,model,archive,baseline


class ExperimentTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix='otmc-experiment-unit-')
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name)
        self.raw,self.model,self.archive,self.baseline = fixture(self.path)
        self.addCleanup(self.raw.close); self.addCleanup(self.model.close)
        self.spec = load(ROOT/'research/experiment_protocol.json')

    def o1(self,lines=()):
        return oracle_o1(self.archive,self.baseline['source_manifest'],lines)

    def test_independent_oracles_agree_without_model_tables(self):
        result = self.o1()
        self.assertTrue(oracle_agreement(result['cells'],oracle_o2(self.raw)))
        self.assertEqual(result['money_diagnostics']['SALES_VALUE']['raw_exact_dollars'],'17.005')

    def test_zip_oracle_does_not_call_common_money_helper(self):
        with patch('otmc.contract.to_cents',side_effect=AssertionError('shared arithmetic forbidden')):
            self.assertEqual(self.o1()['transaction_rows'],5)

    def test_raw_lineage_lookup_uses_an_index_not_a_correlated_scan(self):
        result = raw_audit(self.raw,True)
        self.assertEqual(result['multiplicity'],1)
        self.assertEqual(result['missing'],0)
        self.assertEqual(result['extra'],0)
        query = '''SELECT count(*) FROM fact_transaction t WHERE NOT EXISTS
           (SELECT 1 FROM raw_ledger c WHERE c.SOURCE_FILE_ID=t.SOURCE_FILE_ID
            AND c.SOURCE_LINE=t.SOURCE_LINE AND c.copies>0)'''
        plan = [r[3] for r in self.raw.execute('EXPLAIN QUERY PLAN '+query)]
        self.assertTrue(any('SEARCH c' in text for text in plan),plan)

    def test_direct_join_error_can_leave_conditional_amount_unchanged(self):
        correct = {tuple(c[k] for k in ['consumer','metric','grain','group_key']):c for c in self.o1()['cells']}
        direct = {tuple(c[k] for k in ['consumer','metric','grain','group_key']):c for c in compute(self.raw,'a_direct')}
        self.assertNotEqual(direct[('promotion','S1','all','all')]['cents'],correct[('promotion','S1','all','all')]['cents'])
        self.assertEqual(direct[('promotion','C3','all','all')]['cents'],correct[('promotion','C3','all','all')]['cents'])
        self.assertEqual(direct[('sales','S1','all','all')]['cents'],correct[('sales','S1','all','all')]['cents'])

    def test_safe_a_and_b_match_oracle(self):
        target = self.o1()['cells']
        self.assertTrue(oracle_agreement(compute(self.raw,'a_exists'),target))
        self.assertTrue(oracle_agreement(compute(self.model,'b'),target))

    def test_clean_c_keeps_b_candidate_unchanged(self):
        b = compute(self.model,'b'); before = object_digest(b)
        c = c_gate(self.model,b,self.baseline)
        self.assertEqual(c['status'],'available')
        self.assertEqual(before,c['candidate_sha256'])
        self.assertEqual(before,object_digest(b))
        self.assertTrue(oracle_agreement(c['cells'],b))

    def test_empty_qualified_week_is_zero_with_unknown_coverage(self):
        row = next(c for c in compute(self.model,'b') if (c['metric'],c['grain'],c['group_key'])==('C3','WEEK_NO','3'))
        self.assertEqual((row['cents'],row['row_count'],row['unmatched_rows']),(0,0,1))

    def test_group_completeness_catches_missing_zero_group(self):
        cells = [c for c in compute(self.model,'b') if not (c['metric']=='C3' and c['group_key']=='3')]
        with self.assertRaises(ValueError):
            validate_cells(self.model,cells,load_contract())

    def test_consistent_but_wrong_full_amount_fails_internal_mass_balance(self):
        cells = compute(self.model,'b')
        for c in cells:
            if c['metric'] in ['S1','P1']:
                c['cents'] *= 2
        self.assertEqual(c_gate(self.model,cells,self.baseline)['status'],'blocked')

    def test_weighted_join_matches_materialized_reference_and_blocks(self):
        self.model.executescript((ROOT/'sql/experiments/j01_setup.sql').read_text())
        cells = compute(self.model,'j01')
        actual = next(c for c in cells if (c['consumer'],c['metric'],c['grain'])==('promotion','S1','all'))
        target = self.model.execute('''SELECT sum(t.SALES_VALUE_CENTS),count(*) FROM fact_transaction t
             LEFT JOIN promotion_key k ON t.PRODUCT_ID=k.PRODUCT_ID AND t.WEEK_NO=k.WEEK_NO''').fetchone()
        self.assertEqual((actual['cents'],actual['row_count']),tuple(target))
        gate = c_gate(self.model,cells,self.baseline,'j01_ledger','copies')
        self.assertEqual(gate['status'],'blocked')
        self.assertTrue(all(c['cents'] is None for c in gate['cells']))

    def test_payload_overlay_preserves_keys_and_common_validation(self):
        key_counts(self.raw)
        overlay = select_overlay(self.raw,self.spec)
        self.assertTrue(overlay['valid'])
        output = self.path/'changed.csv'
        before = sha(self.path/'causal_data.csv')
        changed = write_changed_csv(self.path/'causal_data.csv',output,overlay,5)
        self.assertEqual(before,sha(self.path/'causal_data.csv'))
        with output.open(newline='') as f:
            rows = list(csv.DictReader(f))
        with (self.path/'causal_data.csv').open(newline='') as f:
            original = list(csv.DictReader(f))
        self.assertEqual([[r[k] for k in ['PRODUCT_ID','STORE_ID','WEEK_NO']] for r in rows],
                         [[r[k] for k in ['PRODUCT_ID','STORE_ID','WEEK_NO']] for r in original])
        apply_payloads(self.model,overlay,changed['sha256'])
        expected = copy.deepcopy(self.baseline)
        member = next(m for m in expected['source_manifest']['members'] if m['basename']=='causal_data.csv')
        member.update(path='SYN/M01/causal_data.csv',sha256=changed['sha256'])
        self.assertTrue(passed(validate_model(self.model,expected)))
        self.assertEqual(c_gate(self.model,compute(self.model,'b'),expected)['status'],'available')

    def test_overlay_rejects_wrong_original_lineage(self):
        key_counts(self.raw); overlay = select_overlay(self.raw,self.spec)
        overlay['pairs'][0]['positive']['key'][0] += 1
        with self.assertRaises(ValueError):
            apply_payloads(self.model,overlay,'f'*64)

    def test_overlay_pair_selection_is_hash_ranked_and_not_amount_ranked(self):
        key_counts(self.raw); first = select_overlay(self.raw,self.spec)
        self.raw.execute("UPDATE transaction_data SET SALES_VALUE='9999999'")
        self.assertEqual(first,select_overlay(self.raw,self.spec))

    def test_fixed_sample_selection_and_zip_traces_agree(self):
        key_counts(self.raw)
        member = next(m for m in self.baseline['source_manifest']['members'] if m['basename']=='transaction_data.csv')
        selected = sample_selection(self.raw,self.spec,member['sha256'])
        self.assertEqual(selected,sample_selection(self.raw,self.spec,member['sha256']))
        self.assertEqual(len(selected['selected']),len({r['physical_line'] for r in selected['selected']}))
        traces = source_traces(self.raw,self.archive,self.baseline['source_manifest'],selected)
        direct = self.o1([r['physical_line'] for r in selected['selected']])['traces']
        self.assertEqual(traces,direct)
        for label in self.spec['samples']['strata']:
            eligible = [r['physical_line'] for r in direct if label in r['eligible_strata']]
            expected = sorted(eligible,key=lambda line:hashlib.sha256(f'sample-v1|{member["sha256"]}|{line}'.encode()).digest())[:3]
            actual = [r['physical_line'] for r in selected['selected'] if label in r['selected_for']]
            self.assertEqual(set(expected),set(actual))

    def test_normal_meaning_differences_are_one_clean_case(self):
        controls = normal_controls(self.model,compute(self.model,'b'))
        self.assertTrue(controls['different_metric_meanings_allowed'])
        self.assertNotEqual(controls['retailer_cents'],controls['customer_burden_candidate_cents'])

    def test_blocked_amount_is_not_zero_error(self):
        cells = compute(self.model,'b')
        blocked = [dict(c,cents=None,publication_status='blocked') for c in cells]
        rows = compare_cells(blocked,cells)
        self.assertTrue(all(r['error_cents'] is None and r['mismatch'] is None for r in rows))

    def test_confusion_counts_use_scenarios_and_include_blind_spot(self):
        result = detection_table([
            {'case':'N00','truth':'normal','valid':True,'detected':False},
            {'case':'J01','truth':'corrupted','valid':True,'detected':True,'covered':True},
            {'case':'M01','truth':'corrupted','valid':True,'detected':False}])
        self.assertEqual(result['broad_counts'],{'TP':1,'FN':1,'FP':0,'TN':1,'NA':0})
        self.assertEqual((result['positive_denominator'],result['negative_denominator'],result['covered_positive_denominator']),(2,1,1))

    def test_relative_error_is_independent_of_callers_decimal_context(self):
        reference = [{'consumer':'sales','metric':'S1','grain':'all','group_key':'all','cents':3}]
        candidate = [dict(reference[0],cents=4)]
        expected = compare_cells(candidate,reference)
        with localcontext() as ctx:
            ctx.prec = 6
            self.assertEqual(compare_cells(candidate,reference),expected)

    def test_extra_groups_do_not_expand_oracle_denominator(self):
        reference = [{'consumer':'sales','metric':'S1','grain':'WEEK_NO','group_key':'1','cents':3}]
        candidate = reference+[dict(reference[0],group_key='99',cents=7)]
        summary = summarize_errors(compare_cells(candidate,reference))[0]
        self.assertEqual(summary['oracle_group_denominator'],1)
        self.assertEqual(summary['extra_candidate_groups'],1)
        self.assertEqual(summary['all_error_events'],1)
        self.assertIsNone(summary['sum_absolute_error_cents'])

    def test_missing_or_blocked_cells_never_become_zero_absolute_error(self):
        reference = [{'consumer':'sales','metric':'S1','grain':'all','group_key':'all','cents':3}]
        for candidate in [[],[dict(reference[0],cents=None,publication_status='blocked')]]:
            summary = summarize_errors(compare_cells(candidate,reference))[0]
            self.assertIsNone(summary['sum_absolute_error_cents'])

    def test_fixture_authorization_rejects_changed_seed(self):
        key_counts(self.raw); overlay = select_overlay(self.raw,self.spec)
        overlay.update(base_archive_sha256=self.spec['input']['sha256'],base_causal_sha256='fixture')
        overlay['seed'] += 1
        path = self.path/'overlay.json'; path.write_text(json.dumps(overlay))
        prep = {'files':{'overlay':{'path':str(path),'sha256':sha(path)}}}
        with self.assertRaisesRegex(ValueError,'seed'):
            authorize_fixture(prep)

    def test_fixture_authorization_rejects_foreign_original_member(self):
        key_counts(self.raw); overlay = select_overlay(self.raw,self.spec)
        overlay.update(base_archive_sha256=self.spec['input']['sha256'],base_causal_sha256='foreign')
        path = self.path/'overlay.json'; path.write_text(json.dumps(overlay))
        prep = {'files':{'overlay':{'path':str(path),'sha256':sha(path)}}}
        with self.assertRaisesRegex(ValueError,'original causal'):
            authorize_fixture(prep)

    def test_full_execution_cannot_start_before_manual_review(self):
        with patch('otmc_experiments.runtime.verify_preparation',return_value={}),\
             patch('otmc_experiments.runtime.verify_attestation',side_effect=ValueError('review missing')),\
             patch('otmc_experiments.runtime.oracle_o1',side_effect=AssertionError('must not run')):
            with self.assertRaisesRegex(ValueError,'review missing'):
                run()

    def test_invalid_injection_is_na_not_replaced(self):
        result = detection_table([{'case':'M01','truth':'corrupted','valid':False,'detected':False}])
        self.assertEqual(result['broad_counts']['NA'],1)
        self.assertEqual(result['positive_denominator'],0)

    def test_manual_trace_review_gate_rejects_missing_or_wrong_attestation(self):
        prep = {'source_guards':{'archive_sha256':'a','protocol_sha256':'p'},
                'sample_trace_digest':'t','selected_unique_samples':3}
        review = self.path/'review.json'
        with self.assertRaises(ValueError):
            verify_attestation(prep,review)
        review.write_text(json.dumps({'status':'reviewed','reviewer':'SYN fixture','sample_trace_digest':'wrong'}))
        with self.assertRaises(ValueError):
            verify_attestation(prep,review)

    def test_plan_does_not_execute_oracles_or_comparisons(self):
        prep = {'manual_review':'trace_review_required'}
        with patch('otmc_experiments.runtime.ROOT',self.path),\
             patch('otmc_experiments.runtime.verify_preparation',return_value=prep),\
             patch('otmc_experiments.runtime.digest',return_value='fixture'),\
             patch('otmc_experiments.runtime.oracle_o1',side_effect=AssertionError('must not run')):
            plan = execution_plan()
        self.assertFalse(plan['comparison_results_exist'])

    def test_executor_end_to_end_uses_only_disposable_synthetic_sources(self):
        # The production provenance gate is explicitly stubbed only inside this
        # temporary software fixture. No registered real-data run is invoked.
        root = self.path/'sandbox'
        (root/'data/work').mkdir(parents=True)
        (root/'research').mkdir()
        (root/'contracts').mkdir()
        (root/'sql/experiments').mkdir(parents=True)
        for p in (ROOT/'sql/experiments').glob('*.sql'):
            shutil.copyfile(p,root/'sql/experiments'/p.name)
        shutil.copyfile(ROOT/'contracts/experiment-input-v1.0.0.json',root/'contracts/experiment-input-v1.0.0.json')
        shutil.copyfile(self.archive,root/'fixture.zip')
        with sqlite3.connect(root/'data/work/profile.sqlite') as dst:
            self.raw.backup(dst)
        with sqlite3.connect(root/'data/work/common.sqlite') as dst:
            self.model.backup(dst)
        proto = copy.deepcopy(self.spec); proto['input']['archive'] = 'fixture.zip'
        (root/'research/experiment_protocol.json').write_text(json.dumps(proto))
        (root/'research/baseline_evidence.json').write_text(json.dumps(self.baseline))
        key_counts(self.raw)
        overlay = select_overlay(self.raw,self.spec)
        causal_member = next(m for m in self.baseline['source_manifest']['members'] if m['basename']=='causal_data.csv')
        overlay.update(base_archive_sha256=proto['input']['sha256'],base_causal_sha256=causal_member['sha256'])
        (root/'overlay.json').write_text(json.dumps(overlay))
        changed = write_changed_csv(self.path/'causal_data.csv',root/'changed.csv',overlay,5)
        t_member = next(m for m in self.baseline['source_manifest']['members'] if m['basename']=='transaction_data.csv')
        selected = sample_selection(self.raw,self.spec,t_member['sha256'])
        traces = source_traces(self.raw,self.archive,self.baseline['source_manifest'],selected)
        (root/'selection.json').write_text(json.dumps(selected))
        (root/'traces.json').write_text(json.dumps(traces))
        prep = {'source_guards':{'archive_sha256':proto['input']['sha256'],
                    'protocol_sha256':sha(root/'research/experiment_protocol.json'),
                    'model_sha256':sha(root/'data/work/common.sqlite')},
            'files':{'overlay':{'path':'overlay.json','sha256':sha(root/'overlay.json')},
                     'changed_causal_csv':{'path':'changed.csv',**changed},
                     'sample_selection':{'path':'selection.json'},'sample_traces':{'path':'traces.json'}},
            'sample_trace_digest':object_digest(traces),'selected_unique_samples':len(traces)}
        (root/'preparation.json').write_text(json.dumps(prep))
        review = {'status':'reviewed','reviewer':'SYN software fixture',
                  **{k:prep['source_guards'][k] for k in ['archive_sha256','protocol_sha256']},
                  'sample_trace_digest':prep['sample_trace_digest'],'reviewed_samples':len(traces)}
        (root/'review.json').write_text(json.dumps(review))
        before = sha(root/'data/work/common.sqlite')
        with patch('otmc_experiments.runtime.ROOT',root),\
             patch('otmc_experiments.runtime.PROTOCOL',root/'research/experiment_protocol.json'),\
             patch('otmc_experiments.runtime.PREPARATION',root/'preparation.json'),\
             patch('otmc_experiments.runtime.verify_preparation',return_value=prep),\
             patch('otmc_experiments.runtime.code_hashes',return_value={'scope':'SYN software fixture'}),\
             patch('otmc_experiments.fixtures.ROOT',root):
            public = run(review_path=root/'review.json')
        self.assertTrue(load(public/'status.json')['comparisons_executed'])
        self.assertEqual(load(public/'E2_detection.json')['broad_counts'],{'TP':1,'FN':1,'FP':0,'TN':1,'NA':0})
        self.assertEqual(before,sha(root/'data/work/common.sqlite'))
        with (public/'E2_J01_C.csv').open(newline='') as f:
            rows = list(csv.DictReader(f))
        self.assertTrue(all(r['evidence']=='SYN' and r['publication_status']=='blocked' and r['error_cents']=='' for r in rows))


if __name__=='__main__':
    unittest.main()
