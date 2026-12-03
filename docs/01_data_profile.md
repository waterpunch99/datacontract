# 원본 데이터 프로파일과 도메인 사전

`scripts/render_docs.py`는 프로파일링 JSON·CSV에서 이 문서를 생성한다.
계산 결과 [OBS]는 고정 ZIP의 모든 행을 사용한다. 공식 의미는 [DOC: D2]와 쪽수,
추론은 [INF], 제안 정책은 [ASM]으로 구분한다. 출처 원장은 [00_sources.md](00_sources.md).
이 결과는 연구 범위 선택을 위한 예비 관측이며 A/B/C 비교 결과가 아니다.

## 입력 버전·무결성

- [OBS] ZIP `dunnhumby_The-Complete-Journey.zip`: 134,716,463 bytes.
- [OBS] SHA-256: `5e0a3d72fe8562fe0ab995f70fb58b74359e8ec4bbccd1521e2b137da0558f9a`. ZIP CRC 전체 통과; 원본 쓰기 없음.
- [INF] 동봉 가이드 ©2023 및 ZIP 패키징 시각에 근거한 고정판. 관측 달력 연도·의미 버전·서버 동일성은 미확정.
- 재현: `python3 scripts/prepare.py` → [manifest](../results/profile/source_manifest.json).

| 파일 | 바이트 [OBS] | SHA-256 [OBS] |
| --- | --- | --- |
| dunnhumby - The Complete Journey User Guide.pdf | 970,346 | `5a8f89ac4fce70dc69d083f03dadf33e9c5ba3c995de7bf2830b18dcef3ac61f` |
| campaign_desc.csv | 540 | `632535c6bcdd97b5681e84c2c0652ddc4eaca8a0f899a3bb37dae8dbdc089684` |
| campaign_table.csv | 95,874 | `a716f88953c9ddf8847e191d862e8d022afd19cf7419f52cbe6dde950a121f21` |
| causal_data.csv | 695,858,427 | `60ed7021fefc209c0caf36fcf95d1e93693775acfdac01fc9ee38273da88937a` |
| coupon.csv | 2,822,804 | `718f4d466df8a54bbff45f340e0b601049721b0715503394a601bac3093c727d` |
| coupon_redempt.csv | 54,108 | `70a98f3bfb28be0dd850f19c8d806d2a23e44014546651367b21538db6fba1f8` |
| hh_demographic.csv | 43,233 | `3764c70d5e38b5da1206ab6d60788236d2b2e31ae3168f6382ed5880a0101123` |
| product.csv | 6,429,896 | `7ecbcec41e0f1e5a51b43a359965cc50dc5586a2b900a378b64032750fedc949` |
| transaction_data.csv | 141,742,346 | `3a685c0729cef664d634486189f774518b84f53cde7cbf701a5963238692b476` |

## 테이블 Grain과 식별자

| 테이블 | 행 수 [OBS] | 행 Grain | 관측 후보 키 [OBS] |
| --- | --- | --- | --- |
| campaign_desc | 30 | 캠페인별 기간·유형 [DOC p.4] | CAMPAIGN |
| campaign_table | 7,208 | 가구가 수신한 캠페인 관계 [DOC p.4] | household_key, CAMPAIGN |
| coupon | 124,548 | 쿠폰·상품·캠페인 적용 가능 관계 [DOC p.5] | COUPON_UPC, PRODUCT_ID, CAMPAIGN |
| coupon_redempt | 2,318 | 가구·일·쿠폰·캠페인 상환 기록 [DOC p.5] | household_key, DAY, COUPON_UPC, CAMPAIGN |
| hh_demographic | 801 | 제공된 일부 가구의 분류 속성 [DOC p.4] | household_key |
| product | 92,353 | 상품별 속성 [DOC p.5] | PRODUCT_ID |
| transaction_data | 2,595,732 | 영수증 상품 구매 행 [DOC p.3] | BASKET_ID, PRODUCT_ID [OBS 유일; 미래 보장 아님] |
| causal_data | 36,786,524 | 상품·매장·주·display·mailer 속성 관측 [DOC p.6 + OBS] | 전 원본 열 조합만 유일 [OBS] |

[OBS] 거래는 2,500가구, 276,484장바구니,
92,339구매 상품, 582매장을 포함한다.
기간은 DAY 1–711, WEEK_NO 1–102다.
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

| 테이블 / 검사 | 고유 그룹 | 중복 그룹 | 관련 행 | 초과 행 | 최대 중복도 |
| --- | --- | --- | --- | --- | --- |
| campaign_desc / campaign | 30 | 0 | 0 | 0 | 1 |
| campaign_desc / all_original_columns | 30 | 0 | 0 | 0 | 1 |
| campaign_table / household_campaign | 7,208 | 0 | 0 | 0 | 1 |
| campaign_table / all_original_columns | 7,208 | 0 | 0 | 0 | 1 |
| coupon / coupon_product_campaign | 119,384 | 1,824 | 6,988 | 5,164 | 19 |
| coupon / coupon_campaign | 1,397 | 1,340 | 124,491 | 123,151 | 14,477 |
| coupon / all_original_columns | 119,384 | 1,824 | 6,988 | 5,164 | 19 |
| coupon_redempt / household_day_coupon_campaign | 2,318 | 0 | 0 | 0 | 1 |
| coupon_redempt / all_original_columns | 2,318 | 0 | 0 | 0 | 1 |
| hh_demographic / household | 801 | 0 | 0 | 0 | 1 |
| hh_demographic / all_original_columns | 801 | 0 | 0 | 0 | 1 |
| product / product | 92,353 | 0 | 0 | 0 | 1 |
| product / all_original_columns | 92,353 | 0 | 0 | 0 | 1 |
| transaction_data / basket_product | 2,595,732 | 0 | 0 | 0 | 1 |
| transaction_data / all_original_columns | 2,595,732 | 0 | 0 | 0 | 1 |
| causal_data / product_store_week | 36,771,279 | 15,245 | 30,490 | 15,245 | 2 |
| causal_data / all_original_columns | 36,786,524 | 0 | 0 | 0 | 1 |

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

| 참조 검사 | 자식 행 | 미매칭 행 | 일치율 |
| --- | --- | --- | --- |
| fk_campaign_desc | 7,208 | 0 | 100.000000% |
| fk_campaign_household | 7,208 | 0 | 100.000000% |
| fk_causal_product | 36,786,524 | 0 | 100.000000% |
| fk_coupon_campaign | 124,548 | 0 | 100.000000% |
| fk_coupon_product | 124,548 | 0 | 100.000000% |
| fk_demographic_household | 801 | 0 | 100.000000% |
| fk_redemption_campaign | 2,318 | 0 | 100.000000% |
| fk_redemption_coupon_campaign | 2,318 | 0 | 100.000000% |
| fk_redemption_household | 2,318 | 0 | 100.000000% |
| fk_redemption_household_campaign | 2,318 | 0 | 100.000000% |
| fk_transaction_product | 2,595,732 | 0 | 100.000000% |

근거: `fk_*.csv`; `scripts/profile.py`에 참조 열 조합 명시. Null/미매칭 발견 시 조용히 버리지 않는다 [ASM].

[OBS] COUPON_UPC 1,135개 중 171개가 여러 캠페인에 나타난다.
쿠폰 하나는 최대 14,477상품과 관계를 맺고,
상품·캠페인 조합 중 8,602개에는 여러 쿠폰이 연결된다.
따라서 UPC 단독을 전역 쿠폰 사건 PK로 두거나 적용 가능 관계를 구매 사실과 무조건 평탄화할 수 없다 [INF].
근거: [coupon_upc_scope.csv](../results/profile/coupon_upc_scope.csv),
[coupon_product_campaign_multiplicity.csv](../results/profile/coupon_product_campaign_multiplicity.csv).

### 동일 거래를 유지한 LEFT JOIN 검사

결합 전은 2,595,732행, 소매업체 수취액 진단 합계 8,057,463.08달러다.
모든 조인은 동일 전체 거래를 왼쪽에 두고 행 수·고유 원천 행·합계를 함께 대조했다 [OBS].

| LEFT JOIN | 결합 행 | 고유 원천 행 | 미매칭 원천 행 | 추가 행 | 수취액 $ | 증가액 $ |
| --- | --- | --- | --- | --- | --- | --- |
| join_product | 2,595,732 | 2,595,732 | 0 | 0 | 8,057,463.08 | 0.00 |
| join_demographic | 2,595,732 | 2,595,732 | 1,168,429 | 0 | 8,057,463.08 | 0.00 |
| join_coupon_product_only | 5,820,337 | 2,595,732 | 1,021,405 | 3,224,605 | 17,723,377.66 | 9,665,914.58 |
| join_causal_exact_keys | 2,596,590 | 2,595,732 | 2,031,958 | 858 | 8,058,941.22 | 1,478.14 |

각 행의 근거는 [results/profile/](../results/profile/)의 동명 CSV와 `sql/profile.sql`이다.
쿠폰 상품 단독 조인은 범위 제한 없는 **관계 증폭 진단**이며, 특정 캠페인 매출이나 정당한 A군 지표가 아니다 [ASM].
인구통계 INNER JOIN으로 범위를 축소하면 관측 가구 모집단 자체가 달라진다 [INF].
LEFT JOIN 미매칭을 원본 참조 무결성 결함과 동일시하지 않는다.

[OBS] 프로모션 파일은 115매장, WEEK_NO 9–101를 포함한다.
거래의 프로모션 공통 키 미매칭은 2,031,958행
(78.280732%)이다.
근거: [causal_overview.csv](../results/profile/causal_overview.csv), `join_causal_exact_keys.csv`.
[INF] 이 범위 차이 때문에 조인 미매칭을 표시/광고 미실시로 단정할 수 없다.

### 비자명한 위험: 모든 공통 키를 써도 프로모션 속성이 단일값이 아니다

[OBS] `(PRODUCT_ID, STORE_ID, WEEK_NO)` 중 15,245키는 복수 행이다.
전체 원본 열 중복은 없고, display가 다른 키 15,208개,
mailer가 다른 키 105개, 둘 다 다른 키 68개다.
원본의 원인/정답 상태는 확인되지 않는다. 이를 일괄 삭제하거나 임의 코드 우선순위로 고치지 않는다 [ASM].

[OBS] 정확한 공통 키 조인에서도 858원천 행이 복제되어
행 수가 858행, 수취액이 1,478.14달러 증가한다.
전체 수취액 대비 증가율은 0.018345%다.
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

| 성분 | 원문 Decimal 합계 ($) | 센트 진단 합계 ($) | 비센트 행 | 행별 최대 절대 잔차 ($) |
| --- | --- | --- | --- | --- |
| SALES_VALUE | 8057463.08000000000001620925645 | 8,057,463.08 | 29 | 1.776357E-15 |
| RETAIL_DISC | -1398334.839999999999999479585866 | -1,398,334.84 | 34 | 1.33227E-15 |
| COUPON_DISC | -42611.54 | -42,611.54 | 0 | 0 |
| COUPON_MATCH_DISC | -7575.81 | -7,575.81 | 0 | 0 |

[OBS] 실제 부호·범위는 아래 필드 프로파일을 따른다. 양수 RETAIL_DISC도 존재하므로
모든 할인은 음수라는 절대 계약은 부적절하다 [INF]. 원문 Decimal의 미소 양수와 반올림 영액을 구분한다.
[ASM] `*_cents`는 행별 Decimal HALF_EVEN으로 소수 둘째 자리까지 반올림한 **진단 전용** 열이다.
원문 TEXT를 보존하고 잔차를 기록한다. Float 오차의 원인을 입증한 것은 아니며,
관측 정밀도 흔적이 비즈니스 금액 차이와 얼마나 다른지 드러낸다.
재현: `prepare.py`의 money_diagnostics → `table_profile.json`.

[INF: D2 p.3 사례+OBS] `SALES_VALUE + COUPON_DISC`의 센트 진단 합계는
8,014,851.54달러다. 이 값과 수취액 차이는 제조사 쿠폰 성분이다.
하지만 이 파생식이 음수인 거래 행도 5,819개다.
실제 고객 결제 원장·배분·세금·과다할인 처리 정보가 없어 결제 금액 정답으로 삼지 않는다 [ASM].
수취액과 고객 부담 후보의 차이 자체는 정상적인 관점 차이이며 계약 오류로 판정하지 않는다.
가이드의 가격 공식 이름/예시의 불안정성 때문에 선반 가격 복원 실험도 보류한다.

## 수량·시간·쿠폰 해석의 경계

- [OBS] QUANTITY 범위 0–89,638,
  영수량 14,466행. 큰 값은 KIOSK-GAS 등 부서에 집중된다.
  [quantity_by_department.csv](../results/profile/quantity_by_department.csv).
  [INF] 개수 이외 수량 해석 가능성은 있으나 환산 단위는 알 수 없다. 모든 상품 수량을 '개'로 합산하지 않는다 [ASM].
- [OBS] TRANS_TIME의 HHmm 형식 범위 검사는 위반 0행.
  [DOC p.3] 거래 시각이라는 설명 이상으로 시간대·달력 일자·승인 시각을 만들지 않는다.
- [OBS] DAY/WEEK_NO 관측 쌍을 대상으로 오프셋 후보를 비교했다.
  근거: [observed_day_week_pairs.csv](../results/profile/observed_day_week_pairs.csv),
  [week_alignment.csv](../results/profile/week_alignment.csv).

| 식: (DAY-1+offset)//7+1 의 offset | 불일치 거래 행 [OBS] |
| --- | --- |
| 0 | 694,450 |
| 1 | 362,370 |
| 2 | 0 |
| 3 | 463,204 |
| 4 | 899,140 |
| 5 | 1,250,823 |
| 6 | 1,573,402 |

[ASM] 위 관계는 관측 스냅샷 설명이며 달력 기준일/요일의 추정 또는 다른 시스템 공통 주차 규칙이 아니다.

- [DOC: D2 p.5] TypeA 개인별 수신 쿠폰은 관측 불가. TypeB/C는 캠페인 참여 가구가 해당 쿠폰을 수신한다는 설명이 있다.
  실제 광고 열람·개인 노출·개인별 발급 이벤트를 뜻하지 않는다.
- [OBS] 상환 2,318기록을 가구·DAY와 쿠폰 적용 가능 상품으로 대조하면
  거래 후보 없음 315, 단일 후보 1,225,
  복수 후보 778, 최대 후보 26행이다.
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

### campaign_desc

| 열 | 적재 타입 | 빈 문자열 | 공백만 | 정수 텍스트 변화 | 최솟값 | 최댓값 | 음수 / 영 / 양수 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| DESCRIPTION | TEXT | 0 | 0 | 0 | TypeA | TypeC | 해당 없음 |
| CAMPAIGN | INTEGER | 0 | 0 | 0 | 1 | 30 | 0 / 0 / 30 |
| START_DAY | INTEGER | 0 | 0 | 0 | 224 | 659 | 0 / 0 / 30 |
| END_DAY | INTEGER | 0 | 0 | 0 | 264 | 719 | 0 / 0 / 30 |

### campaign_table

| 열 | 적재 타입 | 빈 문자열 | 공백만 | 정수 텍스트 변화 | 최솟값 | 최댓값 | 음수 / 영 / 양수 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| DESCRIPTION | TEXT | 0 | 0 | 0 | TypeA | TypeC | 해당 없음 |
| household_key | INTEGER | 0 | 0 | 0 | 1 | 2500 | 0 / 0 / 7,208 |
| CAMPAIGN | INTEGER | 0 | 0 | 0 | 1 | 30 | 0 / 0 / 7,208 |

### coupon

| 열 | 적재 타입 | 빈 문자열 | 공백만 | 정수 텍스트 변화 | 최솟값 | 최댓값 | 음수 / 영 / 양수 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| COUPON_UPC | INTEGER | 0 | 0 | 0 | 10000085189 | 59986600074 | 0 / 0 / 124,548 |
| PRODUCT_ID | INTEGER | 0 | 0 | 0 | 25671 | 18148540 | 0 / 0 / 124,548 |
| CAMPAIGN | INTEGER | 0 | 0 | 0 | 1 | 30 | 0 / 0 / 124,548 |

### coupon_redempt

| 열 | 적재 타입 | 빈 문자열 | 공백만 | 정수 텍스트 변화 | 최솟값 | 최댓값 | 음수 / 영 / 양수 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| household_key | INTEGER | 0 | 0 | 0 | 1 | 2500 | 0 / 0 / 2,318 |
| DAY | INTEGER | 0 | 0 | 0 | 225 | 704 | 0 / 0 / 2,318 |
| COUPON_UPC | INTEGER | 0 | 0 | 0 | 10000085320 | 58978500076 | 0 / 0 / 2,318 |
| CAMPAIGN | INTEGER | 0 | 0 | 0 | 1 | 30 | 0 / 0 / 2,318 |

### hh_demographic

| 열 | 적재 타입 | 빈 문자열 | 공백만 | 정수 텍스트 변화 | 최솟값 | 최댓값 | 음수 / 영 / 양수 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| classification_1 | TEXT | 0 | 0 | 0 | Age Group1 | Age Group6 | 해당 없음 |
| classification_2 | TEXT | 0 | 0 | 0 | X | Z | 해당 없음 |
| classification_3 | TEXT | 0 | 0 | 0 | Level1 | Level9 | 해당 없음 |
| HOMEOWNER_DESC | TEXT | 0 | 0 | 0 | Homeowner | Unknown | 해당 없음 |
| classification_5 | TEXT | 0 | 0 | 0 | Group1 | Group6 | 해당 없음 |
| classification_4 | TEXT | 0 | 0 | 0 | 1 | 5+ | 해당 없음 |
| KID_CATEGORY_DESC | TEXT | 0 | 0 | 0 | 1 | None/Unknown | 해당 없음 |
| household_key | INTEGER | 0 | 0 | 0 | 1 | 2499 | 0 / 0 / 801 |

### product

| 열 | 적재 타입 | 빈 문자열 | 공백만 | 정수 텍스트 변화 | 최솟값 | 최댓값 | 음수 / 영 / 양수 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| PRODUCT_ID | INTEGER | 0 | 0 | 0 | 25671 | 18316298 | 0 / 0 / 92,353 |
| MANUFACTURER | INTEGER | 0 | 0 | 0 | 1 | 6477 | 0 / 0 / 92,353 |
| DEPARTMENT | TEXT | 0 | 15 | 0 |   | VIDEO RENTAL | 해당 없음 |
| BRAND | TEXT | 0 | 0 | 0 | National | Private | 해당 없음 |
| COMMODITY_DESC | TEXT | 0 | 15 | 0 |   | YOGURT | 해당 없음 |
| SUB_COMMODITY_DESC | TEXT | 0 | 15 | 0 |   | YOGURT NOT MULTI-PACKS | 해당 없음 |
| CURR_SIZE_OF_PRODUCT | TEXT | 0 | 30,607 | 0 |   | XLRG | 해당 없음 |

### transaction_data

| 열 | 적재 타입 | 빈 문자열 | 공백만 | 정수 텍스트 변화 | 최솟값 | 최댓값 | 음수 / 영 / 양수 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| household_key | INTEGER | 0 | 0 | 0 | 1 | 2500 | 0 / 0 / 2,595,732 |
| BASKET_ID | INTEGER | 0 | 0 | 0 | 26984851472 | 42305362535 | 0 / 0 / 2,595,732 |
| DAY | INTEGER | 0 | 0 | 0 | 1 | 711 | 0 / 0 / 2,595,732 |
| PRODUCT_ID | INTEGER | 0 | 0 | 0 | 25671 | 18316298 | 0 / 0 / 2,595,732 |
| QUANTITY | INTEGER | 0 | 0 | 0 | 0 | 89638 | 0 / 14,466 / 2,581,266 |
| SALES_VALUE | TEXT | 0 | 0 | 0 | 0 | 840 | 0 / 18,850 / 2,576,882 |
| STORE_ID | INTEGER | 0 | 0 | 0 | 1 | 34280 | 0 / 0 / 2,595,732 |
| RETAIL_DISC | TEXT | 0 | 0 | 0 | -180 | 3.99 | 1,303,026 / 1,292,670 / 36 |
| TRANS_TIME | INTEGER | 0 | 0 | 165,055 | 0 | 2359 | 0 / 443 / 2,595,289 |
| WEEK_NO | INTEGER | 0 | 0 | 0 | 1 | 102 | 0 / 0 / 2,595,732 |
| COUPON_DISC | TEXT | 0 | 0 | 0 | -55.93 | 0 | 36,422 / 2,559,310 / 0 |
| COUPON_MATCH_DISC | TEXT | 0 | 0 | 0 | -7.7 | 0 | 17,449 / 2,578,283 / 0 |

### causal_data

| 열 | 적재 타입 | 빈 문자열 | 공백만 | 정수 텍스트 변화 | 최솟값 | 최댓값 | 음수 / 영 / 양수 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| PRODUCT_ID | INTEGER | 0 | 0 | 0 | 26190 | 18244453 | 0 / 0 / 36,786,524 |
| STORE_ID | INTEGER | 0 | 0 | 0 | 286 | 34280 | 0 / 0 / 36,786,524 |
| WEEK_NO | INTEGER | 0 | 0 | 0 | 9 | 101 | 0 / 0 / 36,786,524 |
| display | TEXT | 0 | 0 | 0 | 0 | A | 해당 없음 |
| mailer | TEXT | 0 | 0 | 0 | 0 | Z | 해당 없음 |

## 검증과 재현

[OBS] [verification.json](../results/profile/verification.json)의 61검사 전부 통과.
원본 ZIP 멤버 해시, 별도 CSV 행 수, 원문 Decimal 합계, 독립 반올림 합계,
SQL 집계·주별 분할 합계·조인 가중 검산·행 계보 연속성·SQLite quick_check를 대조했다.
검산 후 원본 ZIP의 SHA-256도 다시 확인했다.

`make reproduce`는 원본 준비·프로파일링·검산·문서 생성을 수행한다. 실행 SQL과 출력 연결은
[query_log.json](../results/profile/query_log.json), [executed_queries.sql](../results/profile/executed_queries.sql).
개별 행 역추적 표본은 로컬 `results/private/`와 `data/work/profile.sqlite`에만 저장한다.
