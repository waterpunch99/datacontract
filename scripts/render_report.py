"""Render the final Korean report/README from verified, immutable result inputs.

No experiments or data transformations run here. Templates contain editorial
interpretation of this completed study; changed outcomes require a new review.
"""
import argparse
import csv
import hashlib
import json
import re
from decimal import Decimal,localcontext
from pathlib import Path

from publication_integrity import MIGRATION_PATH, PublicationIntegrity

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'results/portfolio'
TEMPLATES=ROOT/'report/templates'


def sha(path):
    with Path(path).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()


def number(value):return f'{int(value):,}'


def money(value):
    return 'NULL / blocked' if value is None or value=='' else f'{Decimal(value)/100:,.2f}'


def percent(a,b):
    if a is None or not b:return 'NA'
    with localcontext() as ctx:
        ctx.prec=50
        return f'{Decimal(a)*100/abs(Decimal(b)):.6f}%'


def table(headers,rows):
    def esc(v):return str(v).replace('|','\\|').replace('\n',' ')
    return '\n'.join(['| '+' | '.join(headers)+' |','| '+' | '.join(['---']*len(headers))+' |']+
                     ['| '+' | '.join(esc(v) for v in row)+' |' for row in rows])


def render(text,values):
    return re.sub(r'\{\{([a-z0-9_]+)\}\}',lambda m:str(values[m[1]]),text)


class Inputs:
    def __init__(self):self.hashes={}
    def raw(self,path):
        p=ROOT/path;raw=p.read_bytes();self.hashes[path]=hashlib.sha256(raw).hexdigest()
        return raw.decode('utf-8')
    def json(self,path):return json.loads(self.raw(path))
    def csv(self,path):return list(csv.DictReader(self.raw(path).splitlines()))


def build(run_id):
    inputs=Inputs()
    s=inputs.json('results/analysis/summary.json')
    validation=inputs.json('results/analysis/validation.json')
    analysis_path='results/analysis/analysis_manifest.json'
    analysis=inputs.json(analysis_path)
    if (ROOT/MIGRATION_PATH).is_file():
        inputs.json(MIGRATION_PATH)
    inputs.raw('scripts/publication_integrity.py')
    analysis_integrity=PublicationIntegrity(ROOT, ROOT/analysis_path)
    if (s['run_id']!=run_id or validation['run_id']!=run_id or not validation['passed']
            or analysis['selected_run_id']!=run_id):
        raise ValueError('Select the explicitly analyzed and independently verified completed run')
    for path,digest in analysis['result_hashes'].items():
        if not analysis_integrity.match(path,digest):raise ValueError('Saved analysis result changed: '+path)
    run='results/experiments/'+run_id+'/'
    registration_path=run+'run_manifest.json'
    registration=inputs.json(registration_path)
    if inputs.hashes[registration_path]!=analysis['run_manifest_sha256']:
        raise ValueError('Run registration differs from the analyzed registration')
    status_path=run+'status.json'
    status=inputs.json(status_path)
    if not analysis_integrity.match(status_path,analysis['source_result_hashes'][status_path]):
        raise ValueError('Run status differs from the analyzed run status')
    run_integrity=PublicationIntegrity(ROOT, ROOT/registration_path)
    for path,digest in registration['code_hashes'].items():
        if not run_integrity.match(path,digest):raise ValueError('Executed comparison code changed: '+path)
    protocol_path='research/experiment_protocol.json'
    if not run_integrity.match(protocol_path,registration['protocol_sha256']):
        raise ValueError('Comparison protocol differs from the registered protocol')
    lock=inputs.json('research/experiment_protocol_lock.json')
    for path,digest in lock['frozen_files'].items():
        if sha(ROOT/path)!=digest:raise ValueError('Frozen protocol changed: '+path)
    if not status['comparisons_executed']:raise ValueError('Partial comparison cannot be reported')
    # This is an edition guard for editorial statements, never an experiment
    # success gate. No failed/changed source result is erased or relabeled.
    cases={r['case']:r['classification'] for r in s['e2']['detection']['rows']}
    if (s['e1']['H1_condition']!='conditional_support_only' or s['e1']['direct_C3_error_cents']!=0
        or cases!={'N00':'TN','J01':'TP','M01':'FN'}):
        raise ValueError('Observed conclusions differ from this report edition. Preserve results and review the prose; do not force the old conclusion.')
    source=inputs.json('results/profile/source_manifest.json')
    protocol=inputs.json(protocol_path)
    if source['sha256']!=s['data_version'] or source['sha256']!=protocol['input']['sha256']:
        raise ValueError('Source versions disagree')
    overview={k:int(v) for k,v in inputs.csv('results/profile/transaction_overview.csv')[0].items()}
    causal={k:int(v) for k,v in inputs.csv('results/profile/causal_overview.csv')[0].items()}
    conflict={k:int(v) for k,v in inputs.csv('results/profile/causal_conflicting_attributes.csv')[0].items()}
    joined={k:int(v) for k,v in inputs.csv('results/profile/join_causal_exact_keys.csv')[0].items()}
    redemption={k:int(v) for k,v in inputs.csv('results/profile/redemption_join_ambiguity.csv')[0].items()}
    profiles={t['table']:t for t in inputs.json('results/profile/table_profile.json')}
    keys={(k['table'],k['key']):k for k in inputs.json('results/profile/key_profile.json')}
    build_report=inputs.json('results/model/build_report.json')
    if build_report['model_sha256']!=registration['source_guards']['model_sha256']:
        raise ValueError('Model build report differs from the analyzed model')
    contract=inputs.json('contracts/common-v1.0.0.json')
    sources=inputs.json('research/source_references.json')
    preparation_path='results/preparation/manifest.json'
    if sha(ROOT/preparation_path)!=registration['preparation_sha256']:
        preparation_path=f"results/preparation/history/{registration['preparation_sha256']}.json"
    preparation=inputs.json(preparation_path)
    if inputs.hashes[preparation_path]!=registration['preparation_sha256']:
        raise ValueError('Preparation differs from the registered preparation')
    diag=inputs.json('results/analysis/e1_diagnostics.json')['values']
    env=inputs.json('results/analysis/analysis_environment.json')
    normal=inputs.json(run+'N00_normal_controls.json')
    e1=inputs.csv('results/analysis/e1_total_errors.csv')
    groups=inputs.csv('results/analysis/e1_group_validation.csv')
    e2=inputs.csv('results/analysis/e2_amounts.csv')
    detection=s['e2']['detection']
    ct=inputs.json('results/model/unit_tests.json');et=inputs.json('results/implementation/unit_tests.json')
    at=inputs.json('results/analysis/analysis_tests.json')
    for test in [ct,et,at]:
        if not test['passed']:raise ValueError('A required saved software check failed')
    profiling=inputs.json('results/profile/profile_run.json')
    initial_verify=inputs.json('results/profile/verification.json')
    initial_env=inputs.json('results/profile/environment.json')
    selection=inputs.json('results/analysis/run_selection.json')
    fidelity=next(c for c in validation['checks'] if c['check']=='M01_actual_payload_and_membership_change')
    m01=next(r for r in e2 if (r['case'],r['variant'],r['metric'])==('M01','C','C3'))
    fields={c['name']:c for c in profiles['transaction_data']['columns']}
    values={
        'checked_on':sources['checked_on'],'run_id':run_id,'protocol_id':protocol['protocol_id'],
        'transaction_rows':number(s['row_counts']['transaction']),'causal_rows':number(s['row_counts']['causal']),
        'oracle_cells':number(s['oracle_cells']),'post_checks':number(len(validation['checks'])),
        'direct_error':money(s['e1']['direct_promotion_S1_error_cents']),
        'direct_relative':percent(s['e1']['direct_promotion_S1_error_cents'],s['e1']['retailer_receipts_cents']),
        'm01_error':money(m01['error_cents']),
        'zip_sha':source['sha256'],'zip_bytes':number(source['bytes']),'crc_result':source['crc_test'],
        'member_count':number(len(source['members'])),'guide_year':next(x for x in sources['sources'] if x['id']=='D2')['copyright_year'],
        'households':number(overview['households']),'baskets':number(overview['baskets']),
        'purchased_products':number(overview['products']),'stores':number(overview['stores']),
        'min_day':number(overview['min_day']),'max_day':number(overview['max_day']),
        'min_week':number(overview['min_week']),'max_week':number(overview['max_week']),
        'causal_stores':number(causal['stores']),'causal_min_week':number(causal['min_week']),'causal_max_week':number(causal['max_week']),
        'duplicate_promotion_keys':number(conflict['duplicate_keys']),
        'multiple_transaction_rows':number(diag['multiple_relation_transaction_rows']),
        'joined_rows':number(joined['joined_rows']),'baseline_s1':money(s['e1']['retailer_receipts_cents']),
        'direct_total':money(joined['joined_retailer_cents']),
        'raw_sales_exact':profiles['transaction_data']['money_diagnostics']['SALES_VALUE']['exact_sum_dollars'],
        'positive_retail_rows':number(fields['RETAIL_DISC']['positive']),
        'zero_quantity_rows':number(normal['zero_quantity_rows']),
        'burden_candidate':money(overview['customer_burden_candidate_cents']),
        'negative_burden_rows':number(overview['negative_burden_candidate_rows']),
        'redemptions':number(redemption['redemptions']),'redemption_single':number(redemption['single_candidate']),
        'redemption_multiple':number(redemption['multiple_candidates']),'redemption_none':number(redemption['no_candidate']),
        'decimal_precision':number(protocol['money']['decimal_precision']),
        'tolerance_cents':number(protocol['money']['absolute_tolerance_cents']),
        'manual_samples':number(s['manual_samples']),'contract_version':contract['version'],
        'model_check_count':number(len(build_report['checks'])),
        'matched_rows':number(joined['source_rows']-joined['unmatched_rows']),
        'unmatched_rows':number(joined['unmatched_rows']),
        'matching_rate':percent(joined['source_rows']-joined['unmatched_rows'],joined['source_rows']),
        'max_qualified_records':number(diag['max_qualified_records_per_multiple_key']),
        'multiple_qualified_rows':number(diag['multiple_qualified_source_rows']),
        'm01_seed':str(next(c for c in protocol['e2_cases'] if c['id']=='M01')['seed']),
        'm01_pairs':number(preparation['M01']['pairs']),
        'm01_changed_rows':number(preparation['files']['changed_causal_csv']['changed_rows']),
        'm01_affected_rows':number(fidelity['affected_transaction_rows']),
        'positive_cases':number(detection['positive_denominator']),
        'negative_cases':number(detection['negative_denominator']),
        'covered_cases':number(detection['covered_positive_denominator']),
        **{k.lower():number(v) for k,v in detection['broad_counts'].items()},
        'rejected_rows':number(normal['rejected_original_lineage_rows']),
        'whole_run_blocked':str(normal['whole_run_blocked']),
        'contract_tests':number(ct['tests_run']),'experiment_tests':number(et['tests_run']),'analysis_tests':number(at['tests_run']),
        'model_bytes':number(build_report['model_bytes']),'python_version':env['python'].split()[0],
        'sqlite_version':env['sqlite'],'cairo_version':env['version'],'font':env['font'],
        'profile_minutes':f"{(initial_env['prepare_seconds']+profiling['seconds']+initial_verify['seconds'])/60:.1f}",
        'model_minutes':f"{build_report['seconds']/60:.1f}",
        'experiment_minutes':f"{selection['elapsed_seconds_from_file_metadata']/60:.1f}"}
    definitions=[
        ('transaction_data','영수증 상품 구매 행','basket_product','BASKET_ID + PRODUCT_ID'),
        ('product','상품별 속성','product','PRODUCT_ID'),
        ('causal_data','상품·매장·주·display/mailer 관측','product_store_week','PRODUCT_ID + STORE_ID + WEEK_NO'),
        ('campaign_desc','캠페인별 기간·유형','campaign','CAMPAIGN'),
        ('campaign_table','가구·캠페인 수신 관계','household_campaign','household_key + CAMPAIGN'),
        ('coupon','쿠폰·상품·캠페인 적용 가능 관계','coupon_product_campaign','COUPON_UPC + PRODUCT_ID + CAMPAIGN'),
        ('coupon_redempt','가구·일·쿠폰·캠페인 상환 기록','household_day_coupon_campaign','household_key + DAY + COUPON_UPC + CAMPAIGN'),
        ('hh_demographic','일부 가구의 일반화 분류','household','household_key')]
    values['source_table']=table(['원본 테이블','행 수 [OBS]','행 Grain [DOC/INF]','검사한 열 조합 [OBS]'],[
        (name,number(profiles[name]['rows']),grain,key+(' (유일)' if keys[(name,k)]['duplicate_groups']==0 else
            ' (복수 '+number(keys[(name,k)]['duplicate_groups'])+'그룹; PK 아님)')) for name,grain,k,key in definitions])
    money_fields=[('SALES_VALUE','retailer_cents'),('RETAIL_DISC','loyalty_discount_cents'),
                  ('COUPON_DISC','manufacturer_coupon_cents'),('COUPON_MATCH_DISC','coupon_match_cents')]
    values['money_table']=table(['성분','행별 센트 합계 $ [OBS]','음수 행(원문)','영 행(원문)','양수 행(원문)'],[
        (name,money(overview[key]),number(fields[name]['negative']),number(fields[name]['zero']),number(fields[name]['positive']))
        for name,key in money_fields])
    values['metric_table']=table(['소비자/지표 [ASM]','질문·집계·결과 Grain','허용 차이/불변조건'],[
        ('매출 / S1','전체 또는 WEEK_NO별 소매업체 수취액 센트 합; 전체 원천 거래','주별 합 = 동일 전체 S1'),
        ('상품 / P1','PRODUCT_ID별 같은 수취액 센트 합; 검증된 상품 N:1 조회','상품별 합 = 동일 전체 S1'),
        ('프로모션 / S1','전체 수취액의 소비자 간 보존 검산','매출 S1과 같은 의미·범위'),
        ('프로모션 / C3','같은 상품·매장·주의 비영 display 기록이 존재하는 거래의 센트 합; 전체/WEEK_NO','S1과 다름이 정상; 자격 판정 뒤 거래당 한 번')])
    values['variant_table']=table(['경로 [ASM]','매출/상품','프로모션','검증 역할'],[
        ('A_direct','원천 거래 직접 집계, 상품은 N:1 조회','세 공통 키 LEFT JOIN 관계 펼침','독립 구현의 결과 비교'),
        ('A_exists','같은 안전한 원천 집계','원천 EXISTS 후 거래당 한 번','안전한 독립 해석의 대조군'),
        ('B','공통 거래 사실/상품 차원','공유 키 요약으로 존재 판정','공통 사실의 재사용'),
        ('C','B와 같은 후보','B와 같은 후보','출처/스키마/키/계보/집계 검증 후 게시 또는 차단')])
    values['model_table']=table(['모델 [ASM]','실제 행 수 [OBS]','키/보존 정책'],[
        (name,number(build_report['tables'][name]),key) for name,key in [
            ('fact_transaction','SOURCE_FILE_ID + SOURCE_LINE 기술 PK; 원문/센트 병행'),
            ('dim_product','PRODUCT_ID PK; 원천 계보 UNIQUE'),
            ('promotion_record','SOURCE_FILE_ID + SOURCE_LINE 기술 PK; 전체 원본 관계 보존'),
            ('promotion_key','PRODUCT_ID + STORE_ID + WEEK_NO PK; 거래 미매칭도 포함')]])
    values['e1_table']=table(['경로 [OBS]','같은 프로모션 지표','기준 $','후보 $','오차 $'],[
        (r['variant'],r['metric'],money(r['oracle_cents']),money(r['estimate_cents']),money(r['error_cents'])) for r in e1])
    values['group_table']=table(['경로 [OBS]','소비자/지표/Grain','기준 그룹','불일치/누락','추가','차단'],[
        (r['variant'],r['consumer']+'/'+r['metric']+'/'+r['grain'],number(r['oracle_group_denominator']),
         r['mismatched_or_missing_reference_groups'],r['extra_candidate_groups'],r['blocked_reference_groups']) for r in groups])
    values['e2_table']=table(['사례 [SYN]','경로','지표','원본 기준 $','후보 $','편차 $','게시 상태'],[
        (r['case'],r['variant'],r['metric'],money(r['original_oracle_cents']),money(r['estimate_cents']),
         money(r['error_cents']),r['publication_status']) for r in e2])
    values['detection_table']=table(['사례','근거','진실 라벨','선언 범위','탐지','판정'],[
        (r['case'],'OBS+ASM' if r['case']=='N00' else 'SYN',r['truth'],
         'covered' if r['covered'] else 'normal control' if r['case']=='N00' else 'outside',r['detected'],r['classification'])
        for r in detection['rows']])
    values['reference_table']=table(['근거','자료·URL','사용 위치','확인일'],[
        (r['id'],'['+r['title']+']('+r['url']+')',r['location'],r['accessed_on']) for r in sources['sources']])
    values['readme_results_table']=table(['핵심 결과','수치·조건','증거'],[
        ('[OBS] 정확한 키에서도 조인 증폭','S1 +'+values['direct_error']+'달러 ('+values['direct_relative']+'); +'+number(diag['extra_S1_join_rows'])+'행','[오차 표](results/analysis/e1_total_errors.csv)'),
        ('[OBS] 개선 없는 반례','A_exists/B/C '+values['oracle_cells']+'셀 일치; A_direct C3 전체/주별 오차 영','[그룹별 검산](results/analysis/e1_group_validation.csv)'),
        ('[SYN] 탐지와 사각지대','J01 차단 / 허용된 속성 교환 M01 미탐, C3 +'+values['m01_error']+'달러','[사례·분모](results/analysis/e2_detection.csv), [금액](results/analysis/e2_amounts.csv)')])
    documents={}
    for template,target in [('FINAL_REPORT.md','report/FINAL_REPORT.md'),('README.md','README.md')]:
        text=inputs.raw('report/templates/'+template)
        documents[target]=render(text,values)
    return documents,values,inputs.hashes


def main(run_id):
    documents,values,input_hashes=build(run_id)
    OUT.mkdir(parents=True,exist_ok=True)
    for name,text in documents.items():
        path=ROOT/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_text(text,encoding='utf-8')
    value_path=OUT/'report_values.json'
    value_path.write_text(json.dumps({'run_id':run_id,'scope':'rendered values/tables derived from input files; editorial text in templates',
                                    'values':values},indent=2,ensure_ascii=False)+'\n')
    outputs={name:sha(ROOT/name) for name in documents}
    outputs[str(value_path.relative_to(ROOT))]=sha(value_path)
    manifest={'run_id':run_id,'status':'final_report_rendered',
              'evidence_policy':'DOC/OBS/INF/ASM/SYN; amounts from verified saved outputs only',
              'interpretation_policy':'This edition describes observed H1 conditional support, zero C3 error and TN/TP/FN. Different outcomes stop rendering for editorial review; experiment results are never removed.',
              'input_hashes':input_hashes,'renderer_sha256':sha(Path(__file__)),'output_hashes':outputs,
              'external_publication':False,'new_experiments_executed':False}
    (OUT/'report_manifest.json').write_text(json.dumps(manifest,indent=2,ensure_ascii=False)+'\n')
    print('Rendered report/FINAL_REPORT.md and README.md from verified run '+run_id)


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--run-id',required=True)
    main(parser.parse_args().run_id)
