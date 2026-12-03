"""Small SYN software fixtures; these are not preregistered E1/E2 runs."""
import json
import sqlite3
import unittest

from otmc.contract import ROOT, CONTRACT_PATH, ContractViolation, load_contract, sha, to_cents, validate_metric_totals
from otmc.validation import passed, validate_join, validate_model


def fixture(without_fact_primary=False):
    con = sqlite3.connect(':memory:')
    con.execute('PRAGMA foreign_keys=ON')
    ddl = (ROOT/'sql/model_schema.sql').read_text()
    if without_fact_primary:
        ddl = ddl.replace('PRIMARY KEY(SOURCE_FILE_ID, SOURCE_LINE)\n) STRICT, WITHOUT ROWID;',
                          'UNIQUE(SOURCE_FILE_ID, SOURCE_LINE)\n) STRICT;',1)
    con.executescript(ddl)
    contract = load_contract()
    members = []
    counts = {'transaction_data':3,'product':2,'causal_data':3}
    for name,spec in contract['tables'].items():
        if 'source_member' not in spec:
            continue
        member = {'basename':spec['source_member'],'path':'fixture/'+spec['source_member'],
                  'sha256':str(spec['source_file_id'])*64}
        members.append(member)
        con.execute('INSERT INTO source_file VALUES(?,?,?,?,?,?)',(
            spec['source_file_id'],member['path'],member['sha256'],contract['canonical_archive_sha256'],
            counts[spec['source_member'].removesuffix('.csv')],1))
    meta = {'contract_version':contract['version'],'contract_sha256':sha(CONTRACT_PATH),
            'protocol_sha256':sha(ROOT/'research/experiment_protocol.json'),
            'archive_sha256':contract['canonical_archive_sha256']}
    con.executemany('INSERT INTO model_metadata VALUES(?,?)',meta.items())
    con.executemany('INSERT INTO dim_product VALUES(?,?,?,?,?,?,?,?,?)',[
        (2,2,10,1,'GROCERY','National','A','X',' '),
        (2,3,20,2,'GROCERY','Private','B','Y',' ')
    ])
    con.executemany('INSERT INTO fact_transaction VALUES('+','.join('?'*18)+')',[
        (1,2,1,101,1,10,0,'10.00',5,'0.50',935,1,'-0.10','0',1000,50,-10,0),
        (1,3,1,102,1,20,1,'1.005',5,'0',936,1,'0','0',100,0,0,0),
        (1,4,2,103,1,10,1,'1.00',9,'0',937,1,'0','0',100,0,0,0)
    ])
    con.executemany('INSERT INTO promotion_record VALUES(?,?,?,?,?,?,?)',[
        (3,2,10,5,1,'0','A'),(3,3,10,5,1,'A','0'),(3,4,20,5,1,'0','A')])
    con.executescript((ROOT/'sql/build_model.sql').read_text())
    baseline = {'table_rows':counts,'source_manifest':{'members':members},
                'observations':{'transaction_overview':{'retailer_cents':1200,
                'loyalty_discount_cents':50,'manufacturer_coupon_cents':-10,'coupon_match_cents':0}}}
    return con,baseline


def bundle(metric,grain,values,scope='same-source-and-filter'):
    return {'metric_id':metric,'grain':grain,'scope_id':scope,
            'values':[{'group_key':k,'cents':v} for k,v in values]}


class AmountTests(unittest.TestCase):
    def test_half_even_and_original_precision(self):
        for raw,expected in [('1.005',100),('1.015',102),('-1.005',-100),
                             ('5.551115E-17',0),('3.99',399),('-0.10',-10)]:
            with self.subTest(raw=raw):
                self.assertEqual(to_cents(raw),expected)

    def test_invalid_amounts_block(self):
        for raw in ['',None,'NaN','Infinity','not-a-price','1E100']:
            with self.subTest(raw=raw),self.assertRaises(ContractViolation):
                to_cents(raw)


class ModelTests(unittest.TestCase):
    def setUp(self):
        self.con,self.baseline = fixture()
        self.addCleanup(self.con.close)

    def test_valid_model_accepts_legitimate_exceptions(self):
        checks = validate_model(self.con,self.baseline)
        self.assertTrue(passed(checks),[c for c in checks if not c['passed']])
        self.assertEqual(self.con.execute('SELECT QUANTITY,RETAIL_DISC FROM fact_transaction WHERE SOURCE_LINE=2').fetchone(),(0,'0.50'))
        self.assertEqual(self.con.execute('SELECT CURR_SIZE_OF_PRODUCT FROM dim_product WHERE PRODUCT_ID=10').fetchone(),(' ',))

    def test_multiple_variants_and_unknown_are_preserved(self):
        self.assertEqual(self.con.execute('SELECT record_count,display_variant_count,has_display FROM promotion_key WHERE PRODUCT_ID=10 AND STORE_ID=5').fetchone(),(2,2,1))
        self.assertEqual(self.con.execute('SELECT record_count,has_display FROM promotion_key WHERE STORE_ID=9').fetchone(),(0,None))
        states = {r[0] for r in self.con.execute('SELECT promotion_state FROM transaction_with_promotion')}
        self.assertEqual(states,{'matched_display','matched_zero_only','unmatched'})

    def test_same_count_and_sum_cannot_hide_wrong_lineage(self):
        self.con.execute('''CREATE VIEW candidate AS
            SELECT * FROM fact_transaction WHERE SOURCE_LINE!=4
            UNION ALL SELECT * FROM fact_transaction WHERE SOURCE_LINE=3''')
        audit = validate_join(self.con,'candidate')
        self.assertEqual(audit['amount'],0)
        self.assertEqual(audit['multiplicity'],1)
        self.assertEqual(audit['missing'],1)

    def test_weighted_join_checks_each_lineage(self):
        self.con.execute('''CREATE VIEW ledger AS SELECT *,
            CASE SOURCE_LINE WHEN 3 THEN 2 WHEN 4 THEN 0 ELSE 1 END AS copies
            FROM fact_transaction''')
        audit = validate_join(self.con,'ledger','copies')
        self.assertEqual(audit['amount'],0)
        self.assertEqual(audit['multiplicity'],2)
        self.assertEqual(audit['missing'],1)

    def test_wrong_money_transformation_blocks(self):
        self.con.execute('UPDATE fact_transaction SET SALES_VALUE_CENTS=101 WHERE SOURCE_LINE=3')
        checks = validate_model(self.con,self.baseline)
        self.assertFalse(passed(checks))
        self.assertEqual(next(c['failures'] for c in checks if c['rule']=='money_conversion'),1)

    def test_unknown_code_blocks_even_if_sql_constraints_bypassed(self):
        self.con.execute('PRAGMA ignore_check_constraints=ON')
        self.con.execute("UPDATE promotion_record SET display='B' WHERE SOURCE_LINE=2")
        checks = validate_model(self.con,self.baseline)
        self.assertFalse(passed(checks))
        self.assertEqual(next(c['failures'] for c in checks if c['rule']=='promotion_domains'),1)

    def test_required_schema_rename_blocks(self):
        self.con.execute('ALTER TABLE dim_product RENAME COLUMN BRAND TO LABEL')
        checks = validate_model(self.con,self.baseline)
        self.assertFalse(passed(checks))
        self.assertGreaterEqual(next(c['failures'] for c in checks if c['rule']=='schema:dim_product'),1)

    def test_optional_nullable_extension_passes(self):
        self.con.execute('ALTER TABLE dim_product ADD COLUMN optional_note TEXT')
        self.assertTrue(passed(validate_model(self.con,self.baseline)))

    def test_missing_declared_primary_key_blocks_even_unique_data(self):
        con,baseline = fixture(without_fact_primary=True)
        self.addCleanup(con.close)
        self.assertFalse(any(r[5] for r in con.execute('PRAGMA table_info(fact_transaction)')))
        checks = validate_model(con,baseline)
        self.assertFalse(passed(checks))
        self.assertGreaterEqual(next(c['failures'] for c in checks if c['rule']=='schema:fact_transaction'),1)


class MetricTests(unittest.TestCase):
    def test_legitimate_metric_differences_are_not_errors(self):
        self.assertTrue(validate_metric_totals([
            bundle('S1','all',[('all',100)]),
            bundle('P1','PRODUCT_ID',[(10,60),(20,40)]),
            bundle('C3','all',[('all',30)]),
            bundle('C3','WEEK_NO',[(1,30),(2,0)]),
            bundle('CUSTOMER_BURDEN_CANDIDATE','all',[('all',80)])]))

    def test_inconsistent_same_metric_family_blocks(self):
        with self.assertRaises(ContractViolation):
            validate_metric_totals([bundle('S1','all',[('all',100)]),
                                    bundle('P1','PRODUCT_ID',[(10,99)])])

    def test_different_scopes_are_not_forced_equal(self):
        self.assertTrue(validate_metric_totals([bundle('S1','all',[('all',100)]),
                        bundle('P1','PRODUCT_ID',[(10,50)],scope='other-filter')]))

    def test_null_blocked_output_is_not_zero(self):
        with self.assertRaises(ContractViolation):
            validate_metric_totals([bundle('S1','all',[('all',None)])])


if __name__=='__main__':
    unittest.main()
