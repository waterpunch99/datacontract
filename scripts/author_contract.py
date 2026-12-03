"""One-time authoring helper for reviewed v1.0.0 JSON; never runs in builds."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    target = ROOT / 'contracts/common-v1.0.0.json'
    if target.exists():
        raise SystemExit('Existing contract preserved; review/version changes explicitly.')
    spec = json.loads((ROOT/'research/experiment_protocol.json').read_text())
    money = ['SALES_VALUE','RETAIL_DISC','COUPON_DISC','COUPON_MATCH_DISC']
    definitions = {
        'household_key': '가구 식별자; 개인/결제 식별자와 구분', 'BASKET_ID': '구매 기회 식별자',
        'DAY': '원본 상대 거래 일; 달력 기준일 미명시', 'PRODUCT_ID': '원본 상품 식별자',
        'QUANTITY': '품목별 원시 수량; 품목 간 개수 합산/환산 금지',
        'SALES_VALUE': '소매업체 수취액; 고객 결제 승인액과 구분', 'STORE_ID': '원본 매장 식별자',
        'RETAIL_DISC': '충성도 카드 할인 성분; 양수도 관측됨',
        'TRANS_TIME': 'HHmm 해석의 정수 시각; 원래 앞자리 영 표기는 ZIP에서 보존',
        'WEEK_NO': '원본 주차; 다른 시스템 주차로 치환 금지',
        'COUPON_DISC': '제조사 쿠폰 할인 성분; 제조사 환급 관련',
        'COUPON_MATCH_DISC': '소매업체의 제조사 쿠폰 매칭 할인 성분',
        'MANUFACTURER': '동일 제조사 연결 코드', 'DEPARTMENT': '상품 상위 분류; 공백 보존',
        'BRAND': 'National/Private 구분; 개별 브랜드 ID와 구분',
        'COMMODITY_DESC': '상품 중간 분류; 공백 보존', 'SUB_COMMODITY_DESC': '상품 하위 분류; 공백 보존',
        'CURR_SIZE_OF_PRODUCT': '포장 크기 문자열; 범용 수량 환산 계수로 사용하지 않음',
        'display': '가이드 p.6 진열 위치 코드', 'mailer': '가이드 p.6 주간 우편 광고 코드'}
    raw = {
        'fact_transaction': 'household_key BASKET_ID DAY PRODUCT_ID QUANTITY SALES_VALUE STORE_ID RETAIL_DISC TRANS_TIME WEEK_NO COUPON_DISC COUPON_MATCH_DISC'.split(),
        'dim_product': 'PRODUCT_ID MANUFACTURER DEPARTMENT BRAND COMMODITY_DESC SUB_COMMODITY_DESC CURR_SIZE_OF_PRODUCT'.split(),
        'promotion_record': 'PRODUCT_ID STORE_ID WEEK_NO display mailer'.split()}
    texts = set(money + 'DEPARTMENT BRAND COMMODITY_DESC SUB_COMMODITY_DESC CURR_SIZE_OF_PRODUCT display mailer'.split())
    field = lambda kind, meaning, nullable=False, evidence=None: {
        'type': kind, 'nullable': nullable, 'meaning': meaning,
        'evidence': evidence or ['ASM'], 'unit': 'code_or_identifier', 'additivity': 'not_applicable'}
    tables = {}
    for name, columns in raw.items():
        fields = {'SOURCE_FILE_ID': field('INTEGER','source_file 식별자'),
                  'SOURCE_LINE': field('INTEGER','헤더 포함 CSV 물리 행 번호', evidence=['OBS','ASM'])}
        for c in columns:
            fields[c] = field('TEXT' if c in texts else 'INTEGER', definitions[c], evidence=['DOC','ASM'])
            fields[c]['source'] = 'D2 pp.3,5,6; docs/00_sources.md'
            if c in money:
                fields[c].update(unit='source_dollar_text', additivity='disjoint original transaction rows only',
                                 sign='retain original sign; no universal discount sign constraint')
            if c == 'QUANTITY':
                fields[c]['unit'] = 'raw_product_specific_quantity'
        if name == 'fact_transaction':
            for c in money:
                fields[c+'_CENTS'] = field('INTEGER', c+' 행별 HALF_EVEN 센트')
                fields[c+'_CENTS'].update(unit='cent',additivity='same meaning and disjoint original transaction rows')
        file_id, member, grain = {
            'fact_transaction': (1,'transaction_data.csv','원천 영수증 상품 구매 행'),
            'dim_product': (2,'product.csv','상품별 속성'),
            'promotion_record': (3,'causal_data.csv','원본 상품·매장·주·진열·광고 관측 행')}[name]
        tables[name] = {'grain':grain,'evidence':['DOC','OBS','ASM'],'raw_columns':columns,'fields':fields,
                        'source_file_id':file_id,'source_member':member,
                        'primary_key':['PRODUCT_ID'] if name=='dim_product' else ['SOURCE_FILE_ID','SOURCE_LINE']}
    summary = {c: field('INTEGER', definitions[c]) for c in ['PRODUCT_ID','STORE_ID','WEEK_NO']}
    for c, meaning in {'record_count':'해당 키의 원본 프로모션 행 수; 영이면 미매칭',
                       'display_variant_count':'원본 display 코드 종류 수',
                       'mailer_variant_count':'원본 mailer 코드 종류 수',
                       'has_display':'비영 진열 코드 기록 존재=1, 모두 영=0, 미매칭=NULL'}.items():
        summary[c] = field('INTEGER',meaning,c=='has_display')
        summary[c]['unit'] = 'nullable_boolean' if c=='has_display' else 'count'
    tables['promotion_key'] = {'grain':'전체 거래의 상품·매장·주 키마다 한 행; 미매칭 포함',
                              'evidence':['ASM'],'primary_key':['PRODUCT_ID','STORE_ID','WEEK_NO'],'fields':summary}
    rule_specs = {
        'observed_basket_product_key': ('block',['OBS','ASM'],'고정판 후보 키 검사; 미래 일반 PK 아님'),
        'observed_basket_context': ('block',['OBS','ASM'],'고정판 장바구니 문맥 일치'),
        'money_conversion': ('block',['ASM'],'원문 Decimal과 센트 일치'),
        'promotion_domains': ('block',['DOC','ASM'],'가이드 p.6 코드, 미지/Null 중지'),
        'summary_coverage': ('block',['ASM'],'모든 거래 키 포함'),
        'summary_no_extra_keys': ('block',['ASM'],'전체 거래 키와 같은 요약 범위'),
        'summary_consistency': ('block',['ASM'],'원본 관계와 행/코드 수·존재 판정 일치'),
        'joined_lineage_multiplicity': ('block',['ASM'],'조회 결과 계보당 정확히 한 행'),
        'joined_lineage_missing': ('block',['ASM'],'누락 계보 없음'),
        'joined_lineage_extra': ('block',['ASM'],'새 계보 없음'),
        'joined_money_conservation': ('block',['ASM'],'속성 조회가 수취액 보존'),
        'time_format': ('block',['INF','ASM'],'선택한 HHmm 해석 형식'),
        'observed_day_week_alignment': ('warn',['OBS'],'고정판 주차 정렬; 타 시스템 강요 금지'),
        'nonpositive_ids': ('warn',['OBS'],'관측 범위 신호; 자동 삭제 금지'),
        'negative_quantity': ('warn',['OBS'],'반환/취소로 임의 해석 금지')}
    result = {
        'contract_id':'OTMC-common','version':'1.0.0','protocol_id':spec['protocol_id'],'evidence':'ASM',
        'canonical_archive_sha256':spec['input']['sha256'],
        'source_mode':'canonical model accepts the pinned input; registered SYN overlays use the separate experiment-input contract',
        'money_policy':spec['money'],'display_domain':spec['relation']['display_domain'],
        'mailer_domain':['0','A','C','D','F','H','J','L','P','X','Z'], 'tables':tables,
        'metadata_tables':{'source_file':'멤버 해시·행 수·경로','model_metadata':'빌드·계약·프로토콜·코드 해시'},
        'relationships':[
            {'from':'fact_transaction.PRODUCT_ID','to':'dim_product.PRODUCT_ID','cardinality':'N:1','policy':'block missing; no deletion','evidence':['DOC','ASM']},
            {'from':'promotion_record.PRODUCT_ID','to':'dim_product.PRODUCT_ID','cardinality':'N:1','policy':'block missing','evidence':['DOC','ASM']},
            {'from':'fact_transaction.(PRODUCT_ID,STORE_ID,WEEK_NO)','to':'promotion_key.(PRODUCT_ID,STORE_ID,WEEK_NO)','cardinality':'N:1','policy':'full key coverage; record_count=0 is unknown','evidence':['ASM']},
            {'from':'promotion_key.(PRODUCT_ID,STORE_ID,WEEK_NO)','to':'promotion_record.(PRODUCT_ID,STORE_ID,WEEK_NO)','cardinality':'1:0..N','policy':'raw key not unique; retain variants','evidence':['OBS','ASM']}],
        'sql_rules':{name:{'severity':s,'evidence':e,'meaning':m} for name,(s,e,m) in rule_specs.items()},
        'metric_contracts':{
            'S1':{'family':'retailer_all','grains':['all','WEEK_NO'],'definition':'SUM(SALES_VALUE_CENTS), full original fact'},
            'P1':{'family':'retailer_all','grains':['PRODUCT_ID'],'definition':'same measure partitioned by PRODUCT_ID'},
            'C3':{'family':'retailer_display','grains':['all','WEEK_NO'],'definition':'SUM(SALES_VALUE_CENTS) where has_display=1; original lineage once'},
            'CUSTOMER_BURDEN_CANDIDATE':{'family':'customer_burden_candidate','grains':['all'],'definition':'SUM(SALES_VALUE_CENTS+COUPON_DISC_CENTS); meaning control, not actual payment'}},
        'metric_policy':{'same_family_scope':'totals equal within family and scope; no cross-family equality',
                         'null_amount':'blocked/unknown is not zero; not a valid final numeric result',
                         'group_universe':'original observed keys; consumer outputs are validated against the observed group universe'},
        'exception_policy':{'block':'stop candidate/run; retain last valid artifact, private rejection details',
                            'warn':'retain and count, no automatic repair',
                            'allowed':['zero QUANTITY','positive RETAIL_DISC','whitespace categories','multiple raw variants','different metric families']},
        'compatibility':{'versioning':'major: required name/type/grain/meaning change; minor: reviewed nullable optional addition; patch: no meaning change',
                         'extra_columns':'only nullable optional additions may pass structural checks',
                         'source_change':'any archive hash change stops canonical build and requires source/profile review',
                         'scenarios':'policy only; schema-change experiments excluded'},
        'blind_spots':['internally consistent wrong attribute assignment','undefined business semantics','true exposure/causal effect','actual payment/coupon-to-product truth']}
    target.parent.mkdir(parents=True,exist_ok=True)
    target.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(target.relative_to(ROOT))


if __name__ == '__main__':
    main()
