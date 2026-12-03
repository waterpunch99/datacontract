"""Generate source profile and storage documentation from executed result artifacts."""
from pathlib import Path
import csv
import hashlib
import json
from decimal import Decimal

from prepare import ROOT, write_json

OUT = ROOT / 'results/profile'


def load(name):
    return json.loads((OUT / f'{name}.json').read_text())


def rows(name):
    with (OUT / f'{name}.csv').open(newline='', encoding='utf-8') as f:
        return list(csv.DictReader(f))


def one(name):
    return rows(name)[0]


def n(value):
    return f'{int(value):,}'


def dollars(cents):
    return f'{Decimal(cents)/100:,.2f}'


def pct(a, b):
    return f'{Decimal(a)*100/Decimal(b):.6f}%'


def table(headers, values):
    def escape(v):
        return str(v).replace('|', '\\|').replace('\n', ' ')
    return '\n'.join(['| ' + ' | '.join(headers) + ' |',
                      '| ' + ' | '.join('---' for _ in headers) + ' |'] +
                     ['| ' + ' | '.join(escape(v) for v in row) + ' |' for row in values])


def write(path, text):
    (ROOT / path).write_text(text.strip() + '\n', encoding='utf-8')


def main():
    manifest = load('source_manifest')
    profiles = load('table_profile')
    profile = {t['table']: t for t in profiles}
    keys = load('key_profile')
    overview = one('transaction_overview')
    causal = one('join_causal_exact_keys')
    causal_scope = one('causal_overview')
    weights = one('join_causal_weight_check')
    conflicts = one('causal_conflicting_attributes')
    ambiguity = one('redemption_join_ambiguity')
    upcs = one('coupon_upc_scope')
    coupon_mult = one('coupon_product_campaign_multiplicity')
    verification = load('verification')
    environment = load('environment')
    assert verification['passed']
    assert all(t['physical_line_is_source_row_plus_one'] for t in profiles)
    total_rows = int(overview['rows'])
    total_cents = int(overview['retailer_cents'])
    extra_rows = int(causal['joined_rows']) - total_rows
    extra_cents = int(causal['joined_retailer_cents']) - total_cents
    money = profile['transaction_data']['money_diagnostics']
    # This fallback only supports artifacts from the initial diagnostic pass.
    # A fresh reproduce emits the currency-neutral field names.
    exact = lambda m: money[m].get('exact_sum_dollars', money[m].get('exact_sum_usd'))
    residual = lambda m: money[m].get('max_abs_rounding_residual_dollars', money[m].get('max_abs_rounding_residual_usd'))
    alignments = []
    for offset in range(7):
        mismatch = sum(int(r['rows']) for r in rows('observed_day_week_pairs')
                       if (int(r['DAY'])-1+offset)//7+1 != int(r['WEEK_NO']))
        alignments.append({'day_offset': offset, 'mismatched_rows': mismatch})
    with (OUT / 'week_alignment.csv').open('w', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=['day_offset','mismatched_rows'])
        writer.writeheader()
        writer.writerows(alignments)
    summary = {
        'evidence': 'OBS; descriptive source profiling only',
        'version_sha256': manifest['sha256'],
        'source_rows': total_rows, 'source_retailer_cents': total_cents,
        'causal_join_extra_rows': extra_rows, 'causal_join_extra_cents': extra_cents,
        'causal_join_relative_amount_error': str(Decimal(extra_cents)/total_cents),
        'sources': ['transaction_overview.csv','join_causal_exact_keys.csv',
                    'join_causal_weight_check.csv','verification.json'],
        'formula': 'extra = full LEFT JOIN aggregate - unjoined source aggregate',
        'week_alignment_source': 'observed_day_week_pairs.csv; (DAY-1+offset)//7+1',
    }
    write_json(OUT / 'summary.json', summary)
    code_paths = [*sorted((ROOT/'scripts').glob('*.py')), *sorted((ROOT/'sql').rglob('*.sql')),
                  *sorted((ROOT/'src').rglob('*.py')), *sorted((ROOT/'tests').glob('*.py')),
                  *sorted((ROOT/'contracts').glob('*.json')),
                  ROOT/'Makefile', ROOT/'requirements.txt', ROOT/'.python-version']
    write_json(OUT / 'code_manifest.json', {
        str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest() for p in code_paths})

    grains = {
        'transaction_data': ('영수증 상품 구매 행 [DOC p.3]', 'BASKET_ID, PRODUCT_ID [OBS 유일; 미래 보장 아님]'),
        'product': ('상품별 속성 [DOC p.5]', 'PRODUCT_ID'),
        'hh_demographic': ('제공된 일부 가구의 분류 속성 [DOC p.4]', 'household_key'),
        'campaign_desc': ('캠페인별 기간·유형 [DOC p.4]', 'CAMPAIGN'),
        'campaign_table': ('가구가 수신한 캠페인 관계 [DOC p.4]', 'household_key, CAMPAIGN'),
        'coupon': ('쿠폰·상품·캠페인 적용 가능 관계 [DOC p.5]', 'COUPON_UPC, PRODUCT_ID, CAMPAIGN'),
        'coupon_redempt': ('가구·일·쿠폰·캠페인 상환 기록 [DOC p.5]', 'household_key, DAY, COUPON_UPC, CAMPAIGN'),
        'causal_data': ('상품·매장·주·display·mailer 속성 관측 [DOC p.6 + OBS]', '전 원본 열 조합만 유일 [OBS]'),
    }
    grain_table = table(['테이블','행 수 [OBS]','행 Grain','관측 후보 키 [OBS]'],
        [(t['table'],n(t['rows']),*grains[t['table']]) for t in profiles])
    archive_table = table(['파일','바이트 [OBS]','SHA-256 [OBS]'],
        [(m['basename'],n(m['bytes']),f"`{m['sha256']}`") for m in manifest['members']])
    key_table = table(['테이블 / 검사','고유 그룹','중복 그룹','관련 행','초과 행','최대 중복도'],
        [(f"{r['table']} / {r['key']}",*(n(r[c]) for c in [
            'distinct_groups','duplicate_groups','rows_in_duplicate_groups','excess_rows','max_multiplicity'])) for r in keys])
    schema_tables = []
    for t in profiles:
        schema_tables.append(f"### {t['table']}\n\n" + table(
            ['열','적재 타입','빈 문자열','공백만','정수 텍스트 변화','최솟값','최댓값','음수 / 영 / 양수'],
            [(c['name'],c['staging_type'],n(c['empty']),n(c['whitespace_only']),
              n(c.get('integer_text_roundtrip_changes',0)),
              c['min'],c['max'],f"{n(c['negative'])} / {n(c['zero'])} / {n(c['positive'])}"
              if c['staging_type']=='INTEGER' or c['name'] in money else '해당 없음')
             for c in t['columns']]))
    schema_table = '\n\n'.join(schema_tables)
    fks = []
    for path in sorted(OUT.glob('fk_*.csv')):
        r = one(path.stem)
        fks.append((path.stem,n(r['child_rows']),n(r['unmatched_rows']),
                    pct(int(r['child_rows'])-int(r['unmatched_rows']),r['child_rows'])))
    fk_table = table(['참조 검사','자식 행','미매칭 행','일치율'],fks)
    joins = []
    for name in ['join_product','join_demographic','join_coupon_product_only','join_causal_exact_keys']:
        r = one(name)
        joins.append((name,n(r['joined_rows']),n(r['source_rows']),n(r['unmatched_rows']),
                      n(int(r['joined_rows'])-total_rows),dollars(r['joined_retailer_cents']),
                      dollars(int(r['joined_retailer_cents'])-total_cents)))
    join_table = table(['LEFT JOIN','결합 행','고유 원천 행','미매칭 원천 행','추가 행','수취액 $','증가액 $'],joins)
    money_table = table(['성분','원문 Decimal 합계 ($)','센트 진단 합계 ($)','비센트 행','행별 최대 절대 잔차 ($)'],
        [(m,exact(m),dollars(money[m]['rounded_sum_cents']),n(money[m]['non_cent_rows']),residual(m))
         for m in ['SALES_VALUE','RETAIL_DISC','COUPON_DISC','COUPON_MATCH_DISC']])

    write('docs/01_data_profile.md', f'''
# 원본 데이터 프로파일과 도메인 사전

`scripts/render_docs.py`는 프로파일링 JSON·CSV에서 이 문서를 생성한다.
계산 결과 [OBS]는 고정 ZIP의 모든 행을 사용한다. 공식 의미는 [DOC: D2]와 쪽수,
추론은 [INF], 제안 정책은 [ASM]으로 구분한다. 출처 원장은 [00_sources.md](00_sources.md).
이 결과는 연구 범위 선택을 위한 예비 관측이며 A/B/C 비교 결과가 아니다.

## 입력 버전·무결성

- [OBS] ZIP `{manifest['archive']}`: {n(manifest['bytes'])} bytes.
- [OBS] SHA-256: `{manifest['sha256']}`. ZIP CRC 전체 통과; 원본 쓰기 없음.
- [INF] 동봉 가이드 ©2023 및 ZIP 패키징 시각에 근거한 고정판. 관측 달력 연도·의미 버전·서버 동일성은 미확정.
- 재현: `python3 scripts/prepare.py` → [manifest](../results/profile/source_manifest.json).

{archive_table}

## 테이블 Grain과 식별자

{grain_table}

[OBS] 거래는 {n(overview['households'])}가구, {n(overview['baskets'])}장바구니,
{n(overview['products'])}구매 상품, {n(overview['stores'])}매장을 포함한다.
기간은 DAY {n(overview['min_day'])}–{n(overview['max_day'])}, WEEK_NO {n(overview['min_week'])}–{n(overview['max_week'])}다.
가이드의 두 해 [DOC p.2]와 관측 일자 범위를 구분한다. 시작 연도·달력 기준일은 알 수 없다.
근거: [transaction_overview.csv](../results/profile/transaction_overview.csv).

### 주요 필드 의미 사전

| 테이블 / 필드 | 원문 의미 [DOC: D2]와 적용 경계 |
|---|---|
| transaction_data.household_key / BASKET_ID | 가구 / 구매 기회 식별자 (p.3). 개인·결제 승인 식별자로 확장하지 않음 [ASM] |
| transaction_data.PRODUCT_ID / STORE_ID | 상품 / 매장 식별자 (p.3). 다른 API의 동명 ID와 매핑 근거 없음 [INF] |
| transaction_data.DAY / WEEK_NO / TRANS_TIME | 거래 일·주·하루 중 시각 (p.3). 달력 기준일·시간대는 미명시. HHmm은 원본 예시와 관측 범위에 따른 해석 [INF] |
| transaction_data.QUANTITY | 해당 구매의 상품 수량 (p.3). 구체적 품목별 측정/환산 단위 미명시 |
| transaction_data.SALES_VALUE | 소매업체가 수취하는 dollar 금액. 제조사 쿠폰 환급과 고객 부담을 구분 (p.3) |
| transaction_data.RETAIL_DISC | 소매업체 충성도 카드 할인 성분 (p.3). 원시 부호를 그대로 기록 |
| transaction_data.COUPON_DISC / COUPON_MATCH_DISC | 제조사 쿠폰 / 소매업체의 제조사 쿠폰 매칭 할인 성분 (p.3) |
| product.MANUFACTURER / BRAND | 동일 제조사를 연결하는 코드 / National·Private 구분 (p.5). BRAND를 개별 브랜드 식별자로 간주하지 않음 |
| product.DEPARTMENT / COMMODITY_DESC / SUB_COMMODITY_DESC | 상위→하위 상품 분류 (p.5). 분류별 Null/공백 검사를 별도로 유지 |
| product.CURR_SIZE_OF_PRODUCT | 포장 크기 문자열, 모든 상품에 존재하지 않음 (p.5). 일반적인 수량 환산 계수로 파싱하지 않음 [ASM] |
| campaign_table.household_key / CAMPAIGN / DESCRIPTION | 가구가 수신한 캠페인과 유형 (p.4). 개인 노출·열람을 관측한 것이 아님 [INF] |
| campaign_desc.START_DAY / END_DAY / DESCRIPTION | 캠페인 유효기간과 유형 (p.4). 기간 안 구매가 캠페인의 인과 효과라는 뜻은 아님 [INF] |
| coupon.COUPON_UPC / PRODUCT_ID / CAMPAIGN | 캠페인 쿠폰이 적용 가능한 상품 관계 (p.5). 가구별 발급 기록으로 해석하지 않음 [ASM] |
| coupon_redempt.household_key / DAY / COUPON_UPC / CAMPAIGN | 가구의 쿠폰 상환 기록 (p.5). 구매 장바구니·상품·금액·수량 연결 필드 없음 [OBS] |
| causal_data.display / mailer | 상품·매장·주의 진열 위치 / 주간 우편 광고 위치 코드 (p.6). 문자 코드를 보존. 원문 코드 0은 각각 진열/광고 없음, 매칭 행 부재는 미상 [ASM] |
| hh_demographic.classification_* 등 | 일부 가구의 일반화한 분류값 (p.4). 표의 잘못된 거래 필드명과 실제 CSV 불일치가 있어 상세 의미 복원 보류 [ASM] |

단위·부호·가산성: 금액은 동일 관점·서로 겹치지 않는 원천 거래 행 집합에서 가산한다 [INF/ASM].
관계 조인으로 복제된 행, 상품별 비율, 서로 다른 관점의 금액을 무조건 더하지 않는다.
수량 합계는 품목 내부의 원시 단위로 한정하고 서로 다른 상품 간 '개수' 합산은 채택하지 않는다 [ASM].

[OBS] 이 버전의 `(BASKET_ID, PRODUCT_ID)`는 유일하다. 중복이 있을 것이라는 가정은 지지되지 않았다.
각 장바구니의 가구·매장·일·주·시각도 단일값이다
([basket_consistency.csv](../results/profile/basket_consistency.csv)).
[ASM] 검증한 스냅샷의 후보 키로만 기록하고 새 버전에서도 검사한다.
`source_row`는 헤더 제외 CSV 순번이며 물리 행 번호와의 일치는 전 파일에서 확인했다.
행 계보는 **멤버 SHA-256 + 물리 행 번호(source_row + 1)**다. 개별 가구 진단은 `results/private/`에만 둔다.

### 후보 키와 전체 행 중복

{key_table}

근거: [key_profile.json](../results/profile/key_profile.json), `key_*.csv`;
실행 SQL은 [executed_queries.sql](../results/profile/executed_queries.sql)의 동일 이름.
전체 행 중복 검사는 기술 행 번호·파생 센트 열을 제외한 모든 원본 열로 실행했다.

## 관계·조인 카디널리티

```mermaid
flowchart LR
    T[거래 원천 행] -->|상품 키 N:1| P[상품 속성]
    T -->|가구 키 N:0..1| H[일부 가구 분류]
    HT[가구-캠페인 수신 관계] -->|N:1| C[캠페인 기간·유형]
    CP[쿠폰-상품-캠페인 관계] --> P
    CP --> C
    R[쿠폰 상환 기록] -->|쿠폰+캠페인; 상품 귀속 미확정| CP
    T -->|상품+매장+주; 다중 속성 가능| A[프로모션 관측 행]
```

[DOC: D2 pp.3–6] 사건/관계의 의미를 구분한다. [OBS] 참조 검사 결과는 아래와 같다.
거래·상환·캠페인의 가구 도메인 대조는 거래에 관측된 가구 집합을 사용하며
존재하지 않는 전체 가구 차원을 만들어 낸 것이 아니다. 매장 속성 테이블은 제공되지 않는다.

{fk_table}

근거: `fk_*.csv`; `scripts/profile.py`에 참조 열 조합 명시. Null/미매칭 발견 시 조용히 버리지 않는다 [ASM].

[OBS] COUPON_UPC {n(upcs['coupon_upcs'])}개 중 {n(upcs['upcs_multiple_campaigns'])}개가 여러 캠페인에 나타난다.
쿠폰 하나는 최대 {n(upcs['max_products'])}상품과 관계를 맺고,
상품·캠페인 조합 중 {n(coupon_mult['multiple_coupon_groups'])}개에는 여러 쿠폰이 연결된다.
따라서 UPC 단독을 전역 쿠폰 사건 PK로 두거나 적용 가능 관계를 구매 사실과 무조건 평탄화할 수 없다 [INF].
근거: [coupon_upc_scope.csv](../results/profile/coupon_upc_scope.csv),
[coupon_product_campaign_multiplicity.csv](../results/profile/coupon_product_campaign_multiplicity.csv).

### 동일 거래를 유지한 LEFT JOIN 검사

결합 전은 {n(total_rows)}행, 소매업체 수취액 진단 합계 {dollars(total_cents)}달러다.
모든 조인은 동일 전체 거래를 왼쪽에 두고 행 수·고유 원천 행·합계를 함께 대조했다 [OBS].

{join_table}

각 행의 근거는 [results/profile/](../results/profile/)의 동명 CSV와 `sql/profile.sql`이다.
쿠폰 상품 단독 조인은 범위 제한 없는 **관계 증폭 진단**이며, 특정 캠페인 매출이나 정당한 A군 지표가 아니다 [ASM].
인구통계 INNER JOIN으로 범위를 축소하면 관측 가구 모집단 자체가 달라진다 [INF].
LEFT JOIN 미매칭을 원본 참조 무결성 결함과 동일시하지 않는다.

[OBS] 프로모션 파일은 {n(causal_scope['stores'])}매장, WEEK_NO {n(causal_scope['min_week'])}–{n(causal_scope['max_week'])}를 포함한다.
거래의 프로모션 공통 키 미매칭은 {n(causal['unmatched_rows'])}행
({pct(causal['unmatched_rows'],total_rows)})이다.
근거: [causal_overview.csv](../results/profile/causal_overview.csv), `join_causal_exact_keys.csv`.
[INF] 이 범위 차이 때문에 조인 미매칭을 표시/광고 미실시로 단정할 수 없다.

### 비자명한 위험: 모든 공통 키를 써도 프로모션 속성이 단일값이 아니다

[OBS] `(PRODUCT_ID, STORE_ID, WEEK_NO)` 중 {n(conflicts['duplicate_keys'])}키는 복수 행이다.
전체 원본 열 중복은 없고, display가 다른 키 {n(conflicts['differing_display'])}개,
mailer가 다른 키 {n(conflicts['differing_mailer'])}개, 둘 다 다른 키 {n(conflicts['both_differ'])}개다.
원본의 원인/정답 상태는 확인되지 않는다. 이를 일괄 삭제하거나 임의 코드 우선순위로 고치지 않는다 [ASM].

[OBS] 정확한 공통 키 조인에서도 {n(weights['fanout_source_rows'])}원천 행이 복제되어
행 수가 {n(extra_rows)}행, 수취액이 {dollars(extra_cents)}달러 증가한다.
전체 수취액 대비 증가율은 {pct(extra_cents,total_cents)}다.
이는 직접 조인 SQL과 키별 행 수를 가중한 별도 SQL이 일치하며,
기준 수취액은 원본 ZIP의 Decimal 재집계로 다시 확인했다.
근거: [causal_conflicting_attributes.csv](../results/profile/causal_conflicting_attributes.csv),
[join_causal_weight_check.csv](../results/profile/join_causal_weight_check.csv),
[verification.json](../results/profile/verification.json).
[INF] 이 자료에서는 조인 열 나열에 더해 결과 Grain/가산성의 명시가 필요하다.
효과가 작아도 숨기지 않으며 실제 업체 피해 규모·발생 빈도로 해석하지 않는다.

## 금액·부호·정밀도

[DOC: D2 p.3] `SALES_VALUE`는 쿠폰 매칭·충성도 할인을 반영한 소매업체 수취액이다.
제조사 쿠폰 할인은 환급되므로 고객 부담과 구분된다. `RETAIL_DISC`는 충성도 할인,
`COUPON_DISC`는 제조사 쿠폰, `COUPON_MATCH_DISC`는 소매업체의 제조사 쿠폰 매칭 할인이다.
원문 단위는 dollar이며 ISO 통화 코드는 명시되지 않는다.

{money_table}

[OBS] 실제 부호·범위는 아래 필드 프로파일을 따른다. 양수 RETAIL_DISC도 존재하므로
모든 할인은 음수라는 절대 계약은 부적절하다 [INF]. 원문 Decimal의 미소 양수와 반올림 영액을 구분한다.
[ASM] `*_cents`는 행별 Decimal HALF_EVEN으로 소수 둘째 자리까지 반올림한 **진단 전용** 열이다.
원문 TEXT를 보존하고 잔차를 기록한다. Float 오차의 원인을 입증한 것은 아니며,
관측 정밀도 흔적이 비즈니스 금액 차이와 얼마나 다른지 드러낸다.
재현: `prepare.py`의 money_diagnostics → `table_profile.json`.

[INF: D2 p.3 사례+OBS] `SALES_VALUE + COUPON_DISC`의 센트 진단 합계는
{dollars(overview['customer_burden_candidate_cents'])}달러다. 이 값과 수취액 차이는 제조사 쿠폰 성분이다.
하지만 이 파생식이 음수인 거래 행도 {n(overview['negative_burden_candidate_rows'])}개다.
실제 고객 결제 원장·배분·세금·과다할인 처리 정보가 없어 결제 금액 정답으로 삼지 않는다 [ASM].
수취액과 고객 부담 후보의 차이 자체는 정상적인 관점 차이이며 계약 오류로 판정하지 않는다.
가이드의 가격 공식 이름/예시의 불안정성 때문에 선반 가격 복원 실험도 보류한다.

## 수량·시간·쿠폰 해석의 경계

- [OBS] QUANTITY 범위 {n(next(c for c in profile['transaction_data']['columns'] if c['name']=='QUANTITY')['min'])}–{n(next(c for c in profile['transaction_data']['columns'] if c['name']=='QUANTITY')['max'])},
  영수량 {n(overview['zero_quantity_rows'])}행. 큰 값은 KIOSK-GAS 등 부서에 집중된다.
  [quantity_by_department.csv](../results/profile/quantity_by_department.csv).
  [INF] 개수 이외 수량 해석 가능성은 있으나 환산 단위는 알 수 없다. 모든 상품 수량을 '개'로 합산하지 않는다 [ASM].
- [OBS] TRANS_TIME의 HHmm 형식 범위 검사는 위반 {n(overview['invalid_hhmm_rows'])}행.
  [DOC p.3] 거래 시각이라는 설명 이상으로 시간대·달력 일자·승인 시각을 만들지 않는다.
- [OBS] DAY/WEEK_NO 관측 쌍을 대상으로 오프셋 후보를 비교했다.
  근거: [observed_day_week_pairs.csv](../results/profile/observed_day_week_pairs.csv),
  [week_alignment.csv](../results/profile/week_alignment.csv).

{table(['식: (DAY-1+offset)//7+1 의 offset','불일치 거래 행 [OBS]'],[(r['day_offset'],n(r['mismatched_rows'])) for r in alignments])}

[ASM] 위 관계는 관측 스냅샷 설명이며 달력 기준일/요일의 추정 또는 다른 시스템 공통 주차 규칙이 아니다.

- [DOC: D2 p.5] TypeA 개인별 수신 쿠폰은 관측 불가. TypeB/C는 캠페인 참여 가구가 해당 쿠폰을 수신한다는 설명이 있다.
  실제 광고 열람·개인 노출·개인별 발급 이벤트를 뜻하지 않는다.
- [OBS] 상환 {n(ambiguity['redemptions'])}기록을 가구·DAY와 쿠폰 적용 가능 상품으로 대조하면
  거래 후보 없음 {n(ambiguity['no_candidate'])}, 단일 후보 {n(ambiguity['single_candidate'])},
  복수 후보 {n(ambiguity['multiple_candidates'])}, 최대 후보 {n(ambiguity['max_candidate_lines'])}행이다.
  단일 후보도 실제 사용 상품의 증명이 아니다 [INF].
  [redemption_join_ambiguity.csv](../results/profile/redemption_join_ambiguity.csv).

| 관측 불가 | 연구 영향 |
|---|---|
| 결제 승인/취소·주문 상태·결제수단·세금·정산 | 결제 금액 복원·상태 전이 실험 제외 |
| 재고·품절·원가·마진·포인트 | 재고·이익·적립 지표 제외 |
| TypeA 가구별 구체적 수신 쿠폰 | 발급/수신율·미사용률 분모 확정 불가 |
| 상환 기록의 BASKET_ID·PRODUCT_ID·수량·금액 | 상환→특정 판매 행/금액의 독립 정답 없음 |
| 개인의 프로모션 열람·원인·접촉 | 프로모션 인과효과 추정 제외 |
| 인구통계 generic classification의 실제 의미 | 가이드 표 오류도 있어 역매핑·인구 특성 분석 제외 |
| 미매칭 프로모션의 이유·완전한 매장 차원 | 미매칭을 '프로모션 없음'으로 확정 금지 |

## 필드별 타입·Null/빈값·범위·부호

근거: [table_profile.json](../results/profile/table_profile.json), `prepare.py` 전행 파싱.
타입은 [ASM] 적재 타입이며 공식 물리 타입 선언이 아니다. 모든 입력은 CSV 문자열이다.
금액 원문 TEXT는 Decimal 비교로 min/max·부호를 산출했다.
정수 텍스트 변화는 원문과 `str(int(원문))`이 다른 횟수다. TRANS_TIME의 앞자리 영 표기는
정수 적재에서 사라지며 원본 CSV에서 보존한다. 식별자 열의 표기 변화 여부도 같은 표로 확인한다.
빈 숫자는 SQL NULL, 빈 텍스트는 그대로 보존한다. 이번 입력에는 빈 문자열이 없지만
공백만인 값이 있어 원문을 trim/delete하지 않았다. `Unknown`, `None/Unknown`은 별도 범주로 보존했다.

{schema_table}

## 검증과 재현

[OBS] [verification.json](../results/profile/verification.json)의 {n(len(verification['checks']))}검사 전부 통과.
원본 ZIP 멤버 해시, 별도 CSV 행 수, 원문 Decimal 합계, 독립 반올림 합계,
SQL 집계·주별 분할 합계·조인 가중 검산·행 계보 연속성·SQLite quick_check를 대조했다.
검산 후 원본 ZIP의 SHA-256도 다시 확인했다.

`make reproduce`는 원본 준비·프로파일링·검산·문서 생성을 수행한다. 실행 SQL과 출력 연결은
[query_log.json](../results/profile/query_log.json), [executed_queries.sql](../results/profile/executed_queries.sql).
개별 행 역추적 표본은 로컬 `results/private/`와 `data/work/profile.sqlite`에만 저장한다.
''')

    write('data/README.md', f'''
# 데이터 보관과 재현 입력

- `raw/`: 해시가 고정된 원본 ZIP. 원본은 읽기만 한다. Git에 넣지 않는다.
- `extracted/`: ZIP 멤버를 그대로 풀어 놓은 재생성 가능 파일. Git 제외.
- `work/`: 전행 프로파일링 SQLite·공통 모델 SQLite·임시 PDF 텍스트·실행 로그. Git 제외.
- `../results/private/`: 개별 원천 행 진단. 원본 배포와 같은 주의가 필요하므로 Git 제외.
- `work/experiment-input/`: 등록된 SYN CSV 사본. 원본과 분리하고 Git 제외.
- `../results/private/preparation/`: 고정 원천 표본·payload 교환 목록. 실제 행 값이 있으므로 Git 제외.
- `../results/profile/`: 집계/체크섬/실행 SQL. 게시 가능 권한까지 자동으로 인정하지 않는다.

입력: `raw/{manifest['archive']}`. {n(manifest['bytes'])} bytes.
SHA-256: `{manifest['sha256']}`.
크기·해시는 [manifest](../results/profile/source_manifest.json)에서 자동 생성된다.
출처·가이드·이용 조건은 [출처 원장](../docs/00_sources.md)을 따른다.
공식 서버의 독립 해시는 미확인이며 새 입력에는 출처와 원본 프로파일의 재검토가 필요하다.

`python3 scripts/prepare.py`는 ZIP CRC와 해시를 검사하고,
무손실 추출 뒤 각 CSV 원본 열을 전부 유지하는 폐기 가능한 staging DB를 만든다.
돈 열은 원문 TEXT, `*_cents`는 별도 진단 열이다.
`source_row`는 헤더 제외 행 순번이고 현재 파일에는 여러 줄 CSV 레코드가 없어
물리 행 번호는 source_row+1이다 [OBS: table_profile.json].
결측/공백·영수량·음수/양수 성분·복수 관계는 삭제하지 않는다.

새 환경: 이용 조건을 확인한 동일 ZIP 준비 → 프로젝트 루트에서 `make reproduce`.
공통 모델은 그다음 `make model`로 생성하고 `make model-check`로 읽기 전용 검증한다.
공통 모델의 SOURCE_LINE은 헤더를 포함한 물리 행 번호다. 원본 관계 전행과 금액 문자열을 보존한다.
계보·보관 범위·재현 명령은 [모델/계약 문서](../docs/05_contract_and_model.md)를 따른다.
`make experiment-prepare`는 입력 사본과 표본을 등록하며 기본 실행기는 실행 계획을 기록한다.
사본은 통제 실험용이다. 전체 비교는 `make experiment-run`으로 실행한다.
ZIP 내부 문서/CSV와 가구 단위 표본은 재배포하지 않는다.
''')

    print('Generated profiling documents and results/profile/summary.json, week_alignment.csv')


if __name__ == '__main__':
    main()
