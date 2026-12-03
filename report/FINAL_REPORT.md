# 매장 데이터를 재사용하기 위한 공통 데이터 계약 연구

**One Transaction, Multiple Consumers**  
오프라인 매장 서비스의 데이터 소비 목적에 따른 공통 데이터 계약 및 의미적 일관성 설계

선택 실행 `20261109T162719408588Z`, 프로토콜 `OTMC-P2-v1.0`.
이 보고서의 수치·표는 [render_report.py](../scripts/render_report.py)가 저장된 실행 결과에서 생성한다.
입력·문장 변수·출력 지문은 [보고서 manifest](../results/portfolio/report_manifest.json)에 연결된다.

근거 표기: **[DOC]** 공식 문서/동봉 가이드, **[OBS]** 고정 원본에서 실행한 계산,
**[INF]** 해석, **[ASM]** 연구 정책, **[SYN]** 사본에 적용한 통제 변경이다.
[출처 원장](../docs/00_sources.md)과 [최종 확인 원장](../research/source_references.json)을 함께 사용한다.

## 1. 초록

동일한 매장 거래를 여러 소비자가 사용할 때 무엇을 공유해야 의미와 합계가 보존되는지 조사했다.
[OBS] dunnhumby 제공 ZIP의 거래 2,595,732행과 프로모션 36,786,524행 전체에서,
매출·상품 판매·쿠폰/프로모션 소비자의 독립 해석(A), 공통 사실 모델(B), 검증을 추가한 동일 계산(C)을 비교했다.
ZIP 직접 계산과 원천 SQL은 92,546셀에서 일치했다.

[OBS] 세 공통 키를 모두 사용한 직접 관계 조인은 전체 수취액을 1,478.14달러
(0.018345%, 분모 원천 수취액) 늘렸다. B/C는 이 오차를 피했지만,
안전한 독립 구현도 같은 기준과 일치했다. 직접 조인의 진열 기록 조건 지표 C3도 전체·주별 오차가 영이었다.
[SYN] C는 매장 조건 누락을 차단했으나, 허용된 입력 사본에서 속성을 교환한 사례는 통과시켰다.
후자는 원본 대비 C3가 90.90달러 달랐다.

[INF] 공통 계약의 가치는 명시한 Grain·금액 관점·유효 조인·불변조건을 재사용하는 데 있다.
안전한 독립 구현보다 항상 수치가 낫거나 계약만으로 의미적 진실을 보장한다는 주장은 지지되지 않았다.
이는 단일 공개 스냅샷과 연구자 작성 규칙의 결과다.
근거: [최종 요약](../results/analysis/summary.json), [E1](../results/analysis/e1_total_errors.csv),
[E2](../results/analysis/e2_amounts.csv).

## 2. 문제 정의

한 거래가 매출 분석에는 전체 금액, 프로모션 분석에는 조건부 금액, 상품 분석에는 상품별 기여로 사용된다.
[ASM] 중심 질문은 **여러 소비자가 동일 거래를 자신의 목적에 맞게 활용하면서 의미적 일관성과 정합성을 유지하려면
어떤 공통 데이터 계약과 모델이 필요한가**이다.

[INF] 같은 컬럼을 쓰는 것만으로 같은 사실을 세는 것은 보장되지 않는다.
관계 행을 판매 행으로 펼치면 계산 대상의 Grain이 바뀐다. 반대로 소비자가 의도적으로 다른 필터·관점을 택했다면
금액 차이가 정당할 수 있다. 따라서 공통 사실과 소비자 지표를 분리했다.

```mermaid
flowchart LR
    R[원문 금액과 거래 행 계보] --> F[공통 거래 사실]
    P[복수 프로모션 관측] --> K[키별 기록 존재 판정]
    F --> S[매출 S1]
    F --> I[상품별 P1]
    F --> C[조건부 C3]
    K --> C
    S --> V[같은 의미와 범위 안에서 검증]
    I --> V
    C --> V
```

[ASM] 비교는 같은 지표의 정확성과 선언 위반의 탐지로 한정했다.
반복 처리 표준화·재사용·신뢰성이라는 DE 업무 판단을 설명하되 회사 내부 구조나 실제 도입 효과를 가정하지 않는다.

## 3. 자료·근거

### 출처와 버전

[DOC] 공식 소개는 빈번히 방문하는 가구의 두 해 거래 표현을 연구·교육 자료로 설명한다.
[공식 Source Files](https://www.dunnhumby.com/source-files/)의 The Complete Journey / What's inside?를
2026-11-10에 다시 확인했다. 필드 의미는 동봉 가이드를 우선했다.

[OBS] 입력 파일은 `dunnhumby_The-Complete-Journey.zip`이다.
크기는 134,716,463 bytes, SHA-256은 `5e0a3d72fe8562fe0ab995f70fb58b74359e8ec4bbccd1521e2b137da0558f9a`, 기록된 CRC 판정은 `all members passed`다.
9개 멤버의 경로·크기·해시와 ZIP 시각은 [source_manifest.json](../results/profile/source_manifest.json)에 있다.
[INF] 가이드의 저작권 표기 2023와 패키징 시각은 관측 연도가 아니다.
이 연구의 버전 식별자는 ZIP 해시이며, 공식 릴리스 번호·서버 파일과의 바이트 동일성은 미확정이다.
Complete Journey 2.0·R 패키지·샘플을 섞지 않았다 [ASM].

[OBS] 가구 2,500, 장바구니 276,484, 구매 상품 92,339, 거래 매장 582개를 관측했다.
거래 범위는 DAY 1–711, WEEK_NO 1–102다.
프로모션 범위는 115매장, WEEK_NO 9–101다.
달력 기준일·연도·시간대를 보충하지 않았다.
근거: [거래 범위](../results/profile/transaction_overview.csv), [프로모션 범위](../results/profile/causal_overview.csv).

### 주요 테이블과 행 Grain

| 원본 테이블 | 행 수 [OBS] | 행 Grain [DOC/INF] | 검사한 열 조합 [OBS] |
| --- | --- | --- | --- |
| transaction_data | 2,595,732 | 영수증 상품 구매 행 | BASKET_ID + PRODUCT_ID (유일) |
| product | 92,353 | 상품별 속성 | PRODUCT_ID (유일) |
| causal_data | 36,786,524 | 상품·매장·주·display/mailer 관측 | PRODUCT_ID + STORE_ID + WEEK_NO (복수 15,245그룹; PK 아님) |
| campaign_desc | 30 | 캠페인별 기간·유형 | CAMPAIGN (유일) |
| campaign_table | 7,208 | 가구·캠페인 수신 관계 | household_key + CAMPAIGN (유일) |
| coupon | 124,548 | 쿠폰·상품·캠페인 적용 가능 관계 | COUPON_UPC + PRODUCT_ID + CAMPAIGN (복수 1,824그룹; PK 아님) |
| coupon_redempt | 2,318 | 가구·일·쿠폰·캠페인 상환 기록 | household_key + DAY + COUPON_UPC + CAMPAIGN (유일) |
| hh_demographic | 801 | 일부 가구의 일반화 분류 | household_key (유일) |

[DOC] 의미는 동봉 가이드 pp.3–6, [OBS] 행 수·유일성은 [table_profile.json](../results/profile/table_profile.json),
[key_profile.json](../results/profile/key_profile.json)에서 확인했다.
관계 이름은 유일성을 보장하지 않는다. 특히 coupon의 상품·쿠폰·캠페인 조합에도 전체 행 중복이 있어
일괄 정제하지 않았고, 이 테이블을 단순 차원으로 승격하지 않았다.
필드별 타입·Null/공백·부호·참조 검사 전체는 [데이터 사전](../docs/01_data_profile.md)에 남겼다.

### 이용 조건과 보관

[DOC] 사이트 약관 A.1은 연구·개인·비상업적 사용 조건과 권리 유보를 명시한다.
[Terms & Conditions](https://www.dunnhumby.com/terms-and-conditions/) (확인일 2026-11-10, A.1 및 B).
[INF] 사이트 일반 약관을 데이터별 재배포 허가로 확정하지 않는다. ZIP에 별도 재배포 허가 파일도 없었다 [OBS].
[ASM] 원본·추출 CSV/PDF·개별 계보·DB·주입 사본은 Git에서 제외하고 공개 전송하지 않았다.
집계 결과의 외부 게시 권한 역시 미확정이다. 공개 대상별 이용 조건은 출처 원장의 근거를 따른다.
전체 그룹 비교 CSV는 재생성 대상으로 Git 제외하고 작은 집계·검산·그림을 검토 경로로 제공한다.

## 4. 도메인 발견

### Grain·식별자·관계

[OBS] 이 스냅샷에서 `(BASKET_ID, PRODUCT_ID)`는 유일했고, 원본 거래 전체 행 중복도 없었다.
각 장바구니의 가구·매장·일·주·시각은 단일값이었다.
[ASM] 이를 미래 입력의 영구 PK로 일반화하지 않고, 파일 멤버 해시와 물리 행 번호로 원천 행을 추적한다.
[키 검사](../results/profile/key_profile.json) · [장바구니 검사](../results/profile/basket_consistency.csv).

[OBS] 반면 프로모션 `(PRODUCT_ID, STORE_ID, WEEK_NO)`의 15,245개 키는 복수 행이다.
전체 원본 열 중복은 없었다. 그러므로 중복 제거로 해결할 수 있는 동일 행 복제와 구분해야 한다 [INF].
거래에 실제 연결된 복수 관계는 858행이며, 직접 LEFT JOIN 후
2,596,590행으로 늘고 고유 거래 계보는 2,595,732개로 유지됐다.
전체 수취액은 8,057,463.08달러에서 8,058,941.22달러로 증가했다.
근거: [관계 속성](../results/profile/causal_conflicting_attributes.csv),
[직접 조인](../results/profile/join_causal_exact_keys.csv), [별도 가중 검산](../results/profile/join_causal_weight_check.csv).

[INF] 모든 조인 열을 정확히 나열해도 관계 다중성 때문에 합계가 달라질 수 있다는 점이 핵심 위험이다.
원본의 진열 상태가 잘못됐다는 증거나 실제 기업의 장애 기록은 아니다.
관측된 복수 속성을 보존하고, 금액을 합산하기 전에 거래당 포함 여부를 판정하는 선택을 했다 [ASM].

### 금액·할인·수량

[DOC] 동봉 가이드 p.3의 SALES_VALUE는 소매업체 수취액이다.
제조사 쿠폰 환급을 포함하는 관점이므로 고객 결제 승인액과 동일시하지 않는다.
RETAIL_DISC는 충성도 카드 할인, COUPON_DISC는 제조사 쿠폰 할인,
COUPON_MATCH_DISC는 소매업체의 제조사 쿠폰 매칭 할인 성분이다.
원문 단위는 dollar이며 ISO 통화 코드는 추가로 가정하지 않았다.

| 성분 | 행별 센트 합계 $ [OBS] | 음수 행(원문) | 영 행(원문) | 양수 행(원문) |
| --- | --- | --- | --- | --- |
| SALES_VALUE | 8,057,463.08 | 0 | 18,850 | 2,576,882 |
| RETAIL_DISC | -1,398,334.84 | 1,303,026 | 1,292,670 | 36 |
| COUPON_DISC | -42,611.54 | 36,422 | 2,559,310 | 0 |
| COUPON_MATCH_DISC | -7,575.81 | 17,449 | 2,578,283 | 0 |

[OBS] 원문 부호와 Decimal 정밀도는 [table_profile.json](../results/profile/table_profile.json),
센트 합계와 파생 후보는 [transaction_overview.csv](../results/profile/transaction_overview.csv)에서 계산했다.
표의 행 수는 원문 Decimal 부호 기준이며, 미소값을 센트로 반올림한 뒤의 영액 행 수와 구분한다.
원문 SALES_VALUE의 정확한 합계 `8057463.08000000000001620925645`는 반올림 후 합계와 구분한다.
RETAIL_DISC가 양수인 36행과 영수량 14,466행을 보존했다.
[INF] `SALES_VALUE + COUPON_DISC`의 고객 부담 후보 8,014,851.54달러는 제조사 쿠폰 관점의 차이를 보여 주지만,
이 파생식이 음수인 5,819행도 있어 실결제의 독립 정답으로 사용하지 않았다.
가이드의 가격 공식·예시 혼동과 실제 결제 원장 부재 때문에 선반 가격·결제 복원 실험을 제외했다 [ASM].

[ASM] 판매 금액은 이미 원천 행의 금액이므로 QUANTITY를 다시 곱하지 않는다.
수량은 품목별 원시 단위로만 해석하며 전체 상품의 합을 '개수'로 부르지 않는다.
TRANS_TIME은 관측 HHmm 범위와 원문을 보존하고 원본 DAY/WEEK_NO로 그룹화한다.
달력 변환이나 결제 승인 시각을 새로 만들지 않는다.

### 쿠폰·캠페인의 관측 경계

[DOC] 가이드 pp.4–5의 캠페인 수신 관계, 쿠폰 적용 가능 상품, 상환 기록은 서로 다른 관측이다.
TypeA는 가구별 구체적 수신 쿠폰을 식별할 수 없어 발급/수신율·미사용률을 계산하지 않았다 [ASM].
[OBS] 상환 파일에는 장바구니·사용 상품·상환 금액 필드가 없다.
가구·DAY·적용 가능 상품으로 대조한 2,318상환 중 단일 후보 1,225,
복수 후보 778, 후보 없음 315이었다.
단일 후보도 실제 사용 상품의 증명은 아니다 [INF].
[귀속 진단](../results/profile/redemption_join_ambiguity.csv).

| 관측 불가·불명확 | 연구 판단 [ASM] |
|---|---|
| 결제 승인/취소·주문 상태·세금/정산 원장 | 결제 복원·상태 전이 제외 |
| 재고·원가·포인트 | 재고·마진·적립 지표 제외 |
| 개인 노출·원래의 진열 상태·미매칭 이유 | 노출/증분 효과·미매칭의 실제 부재 주장 제외 |
| 인구통계 일반화 코드의 상세 의미 | 가이드 표 오류 때문에 역매핑 제외 |
| 상류 익명화/변환 이력·공식 서버 체크섬 | 제공 ZIP 보존과 공식 서버 인증을 구분 |

## 5. 연구 가설과 실험 설계

[ASM] 주요 E1과 보조 E2만 수행했다. 후보 평가는 [예비 관측과 실험 범위](../docs/03_experiment_scope.md),
가설·비교 단위·반증 조건·seed·필터는 [고정 프로토콜](../docs/04_experiment_protocol.md)에 있다.
금액 복원과 쿠폰 귀속은 독립 오라클 부재 때문에 탈락했다.
스키마 변경은 작은 소프트웨어 fixture의 호환성 검사만 남겼고 별도 연구 실험으로 세지 않았다.

| 가설 [ASM] | 비교·반증 기준 | 실제 판정 |
|---|---|---|
| H1: 공통 Grain 분리가 같은 지표/계보 보존에 기여 | B/C의 한 셀·계보라도 오라클 불일치면 실패. 안전한 A와 동률이면 그 비교의 개선 없음 | [OBS] 조건부 지지. 안전한 A보다 수치 개선 없음 |
| H2: 선언된 조인 위반 탐지와 의미 배정의 사각지대 | J01 미차단·N00 거부면 실패. M01 탐지면 해당 사각지대 예측 기각 | [SYN/OBS] J01 차단·N00 통과·M01 미탐. 고정 사례에 한정 |

[ASM] 같은 ZIP의 전체 거래를 사용했고 기간·가구·매장·원천 행 필터를 사후 추가하지 않았다.
비교 셀은 `consumer, metric, grain, group_key`가 같다.
행별 Decimal HALF_EVEN 센트 합계, 정밀도 50, 허용 오차 0센트를 고정했다.
원문 금액·정확한 Decimal 합계와 변환 잔차도 보존한다.

| 소비자/지표 [ASM] | 질문·집계·결과 Grain | 허용 차이/불변조건 |
| --- | --- | --- |
| 매출 / S1 | 전체 또는 WEEK_NO별 소매업체 수취액 센트 합; 전체 원천 거래 | 주별 합 = 동일 전체 S1 |
| 상품 / P1 | PRODUCT_ID별 같은 수취액 센트 합; 검증된 상품 N:1 조회 | 상품별 합 = 동일 전체 S1 |
| 프로모션 / S1 | 전체 수취액의 소비자 간 보존 검산 | 매출 S1과 같은 의미·범위 |
| 프로모션 / C3 | 같은 상품·매장·주의 비영 display 기록이 존재하는 거래의 센트 합; 전체/WEEK_NO | S1과 다름이 정상; 자격 판정 뒤 거래당 한 번 |

[ASM] 상품별 P1의 합과 주별 S1의 합은 동일 S1과 같아야 한다.
C3는 동일 C3 안에서 전체/주별 분할을 검증하며 S1과 같게 강제하지 않는다.
S2 장바구니당 수취액·C1 상환 기록 수·C2 쿠폰 표시 금액 비중·P2 장바구니 도달률은 후보로 남겼고 주 평가에 추가하지 않았다.
[소비자 요구](../docs/02_consumer_requirements.md).

| 경로 [ASM] | 매출/상품 | 프로모션 | 검증 역할 |
| --- | --- | --- | --- |
| A_direct | 원천 거래 직접 집계, 상품은 N:1 조회 | 세 공통 키 LEFT JOIN 관계 펼침 | 독립 구현의 결과 비교 |
| A_exists | 같은 안전한 원천 집계 | 원천 EXISTS 후 거래당 한 번 | 안전한 독립 해석의 대조군 |
| B | 공통 거래 사실/상품 차원 | 공유 키 요약으로 존재 판정 | 공통 사실의 재사용 |
| C | B와 같은 후보 | B와 같은 후보 | 출처/스키마/키/계보/집계 검증 후 게시 또는 차단 |

[ASM] A는 연구자가 작성한 가능한 규칙이며 실제 독립 개발팀의 오류 발생 확률을 대표하지 않는다.
매출·상품 소비자에 불필요한 프로모션 조인을 넣지 않았다.
C는 검증 전에 B와 동일한 후보를 받고 오류를 자동 수정하지 않는다.

[OBS/ASM] O1은 ZIP을 직접 읽는 Python Decimal·원문 관계 스캔,
O2는 원천 스테이징의 독립 SQL 집계/EXISTS다. B 출력이나 공통 변환 함수를 정답으로 복사하지 않았다.
둘의 금액·그룹·행/매칭 수 92,546셀 합의를 확인한 후 비교를 승격했다.
층별 해시 순위로 고른 원문 표본 16개의 행 계보와 계산을 대조했다.
실행별 검토 기록에서 검토 주체에 관한 기록과 해시를 확인할 수 있다.
[오라클 기록](../results/experiments/20261109T162719408588Z/oracle_validation.json) · [실행별 검토 기록](../results/experiments/20261109T162719408588Z/status.json) · [등록 검토의 출처](../docs/08_reproducibility.md)

[ASM] 평가 지표는 동일 지표의 금액 오차(후보−오라클), 절대/상대 절대 오차,
고정 원천 그룹의 불일치·누락·추가, 계보별 다중도, 정상 데이터 거부와 시나리오별 탐지다.
상대 오차 분모는 기준 금액 절댓값이며 기준 영이면 NA다.
주/상품 셀은 같은 거래를 중복 포함하므로 독립 반복 표본으로 합산하거나 p값을 계산하지 않았다.
원본 프로파일에서 S1의 조인 증폭을 관측한 뒤 평가 규칙을 로컬에서 고정했다.

## 6. 데이터 모델 및 계약

[ASM] 거래 사실·상품 차원·원본 프로모션 관계·거래 키별 요약만 도메인 엔터티로 채택했다.
별도 가구/매장/결제/캠페인 전체 모델을 추가하지 않았다.
모델 구현·DDL·필드 사전은 [모델 문서](../docs/05_contract_and_model.md),
[계약 JSON](../contracts/common-v1.0.0.json), [DDL](../sql/model_schema.sql)에서 확인한다.

| 모델 [ASM] | 실제 행 수 [OBS] | 키/보존 정책 |
| --- | --- | --- |
| fact_transaction | 2,595,732 | SOURCE_FILE_ID + SOURCE_LINE 기술 PK; 원문/센트 병행 |
| dim_product | 92,353 | PRODUCT_ID PK; 원천 계보 UNIQUE |
| promotion_record | 36,786,524 | SOURCE_FILE_ID + SOURCE_LINE 기술 PK; 전체 원본 관계 보존 |
| promotion_key | 2,370,784 | PRODUCT_ID + STORE_ID + WEEK_NO PK; 거래 미매칭도 포함 |

```mermaid
erDiagram
    source_file ||--o{ fact_transaction : lineage
    source_file ||--o{ promotion_record : lineage
    dim_product ||--o{ fact_transaction : product
    promotion_key ||--o{ fact_transaction : exact_key_lookup
```

[ASM] promotion_key는 전체 **거래에서 관측된 키**를 다룬다. 거래에 없는 원본 프로모션도 promotion_record에 보존하므로
후자의 모든 행에 promotion_key 외래키를 강제하지 않는다.
거래→상품, 거래→키 요약은 N:1이며, 키 요약→원본 관계는 다중 조회다.
금액 집계는 다중 관계를 펼친 행이 아닌 원천 거래 계보당 한 번만 수행한다.

[ASM] `has_display`는 미매칭 NULL, 매칭하나 모두 영 코드이면 false, 비영 코드 기록이 존재하면 true다.
임의 코드 우선순위나 원본 중복 삭제를 사용하지 않는다. NULL을 실제 '진열 없음'으로 바꾸지 않는다.
[OBS] 매칭 거래는 563,774/2,595,732행 (21.719268%)이며 미매칭은 2,031,958행이었다.
이 범위와 상태 해석을 함께 제공한다. [주별 분모](../results/analysis/weekly_data.csv).

| 계약 요소 | 실행 정책과 근거 |
|---|---|
| Grain/키/스키마 | [DOC/OBS/ASM] 문서 식별자·스냅샷 후보 키와 기술 PK를 구분. 필수 필드 타입/Null·계보 UNIQUE 검사 |
| 원천/금액 | [ASM] ZIP·멤버·코드 지문, 원문 TEXT와 행별 센트 변환·합계 대조 |
| 조인/참조 | [ASM] 유효 세 키·N:1 조회, 계보별 다중도·누락·추가 및 원천 참조 검사 |
| 지표 | [ASM] 같은 의미 계열·입력 범위·그룹의 분할 합계만 검증. 라벨의 의미적 진실을 자동 추론하지 않음 |
| 예외 | [OBS/ASM] 영수량·양수 할인·복수 속성·공백 보존. block은 후보 전체 중지, warn은 기록. 자동 삭제/반전 금지 |
| 버전/호환성 | [ASM] 필수 이름/타입·Grain/의미 변경은 major, 검토된 nullable 선택 열 추가는 minor, 의미 불변 수정은 patch |

[ASM] 입력 ZIP 해시 변경은 구조 호환성과 별도로 재프로파일링을 요구한다.
현재 계약 `1.0.0`의 선택 열 추가·필수 열 이름 변경 검사는 가상 소프트웨어 fixture다.
실제 과거 스키마 변경 이력의 증거로 사용하지 않는다.
모델 빌드는 임시 DB에서 성공한 후보만 교체하며 block 때 마지막 유효 모델을 유지한다.
모델 자체 검사 43개 통과는 적재 검증이며 연구 탐지율 분모가 아니다 [OBS].
[빌드 검증](../results/model/build_report.json).

## 7. 결과

### E1: 동일 지표 오차와 정상적인 동률

| 경로 [OBS] | 같은 프로모션 지표 | 기준 $ | 후보 $ | 오차 $ |
| --- | --- | --- | --- | --- |
| A_direct | S1 | 8,057,463.08 | 8,058,941.22 | 1,478.14 |
| A_direct | C3 | 724,454.60 | 724,454.60 | 0.00 |
| A_exists | S1 | 8,057,463.08 | 8,057,463.08 | 0.00 |
| A_exists | C3 | 724,454.60 | 724,454.60 | 0.00 |
| B | S1 | 8,057,463.08 | 8,057,463.08 | 0.00 |
| B | C3 | 724,454.60 | 724,454.60 | 0.00 |
| C | S1 | 8,057,463.08 | 8,057,463.08 | 0.00 |
| C | C3 | 724,454.60 | 724,454.60 | 0.00 |

[OBS] 프로모션 소비자의 전체 S1에서만 직접 조인의 1,478.14달러 오차가 관측됐다.
세 소비자 모든 고정 출력의 그룹별 결과는 다음과 같다.
각 행의 그룹 분모는 오라클이 정한 집합이며, 추가 그룹·차단을 별도 집계했다.

| 경로 [OBS] | 소비자/지표/Grain | 기준 그룹 | 불일치/누락 | 추가 | 차단 |
| --- | --- | --- | --- | --- | --- |
| A_direct | product/P1/PRODUCT_ID | 92,339 | 0 | 0 | 0 |
| A_direct | promotion/C3/WEEK_NO | 102 | 0 | 0 | 0 |
| A_direct | promotion/C3/all | 1 | 0 | 0 | 0 |
| A_direct | promotion/S1/all | 1 | 1 | 0 | 0 |
| A_direct | sales/S1/WEEK_NO | 102 | 0 | 0 | 0 |
| A_direct | sales/S1/all | 1 | 0 | 0 | 0 |
| A_exists | product/P1/PRODUCT_ID | 92,339 | 0 | 0 | 0 |
| A_exists | promotion/C3/WEEK_NO | 102 | 0 | 0 | 0 |
| A_exists | promotion/C3/all | 1 | 0 | 0 | 0 |
| A_exists | promotion/S1/all | 1 | 0 | 0 | 0 |
| A_exists | sales/S1/WEEK_NO | 102 | 0 | 0 | 0 |
| A_exists | sales/S1/all | 1 | 0 | 0 | 0 |
| B | product/P1/PRODUCT_ID | 92,339 | 0 | 0 | 0 |
| B | promotion/C3/WEEK_NO | 102 | 0 | 0 | 0 |
| B | promotion/C3/all | 1 | 0 | 0 | 0 |
| B | promotion/S1/all | 1 | 0 | 0 | 0 |
| B | sales/S1/WEEK_NO | 102 | 0 | 0 | 0 |
| B | sales/S1/all | 1 | 0 | 0 | 0 |
| C | product/P1/PRODUCT_ID | 92,339 | 0 | 0 | 0 |
| C | promotion/C3/WEEK_NO | 102 | 0 | 0 | 0 |
| C | promotion/C3/all | 1 | 0 | 0 | 0 |
| C | promotion/S1/all | 1 | 0 | 0 | 0 |
| C | sales/S1/WEEK_NO | 102 | 0 | 0 | 0 |
| C | sales/S1/all | 1 | 0 | 0 | 0 |

근거: [전체 금액 CSV](../results/analysis/e1_total_errors.csv),
[모든 소비자/그룹 검산 CSV](../results/analysis/e1_group_validation.csv).
[OBS] A_exists·B·C의 92,546셀은 모두 기준과 일치했다.
이는 공통 모델이 올바른 독립 구현의 수치를 추가 개선하지 않았다는 반례다.
C가 정상 입력의 수치를 B보다 개선했다는 결과도 없다.

![E1 동일 지표 금액 오차](../results/analysis/figures/e1_errors.png)

그림: [OBS] 전체 거래의 프로모션 소비자 S1/C3 각각에 대한 후보−독립 오라클 오차, 단위 원문 dollar.
분모·ZIP 해시는 그림/CSV에 있다. [SVG](../results/analysis/figures/e1_errors.svg).

[OBS] C3는 직접 조인에서도 전체 및 모든 주의 오차가 영이었다.
사후 설명 진단에서 복수 관계 키의 비영 display 기록 수 최댓값은 1개,
비영 기록이 복수인 거래는 0행이었다.
따라서 이번 자료에서는 C3 필터 뒤 거래 금액이 반복 합산되지 않았다 [INF].
새 가설로 소급하지 않고 영 결과의 설명으로 구분한다.
[실행 SQL](../sql/e1_diagnostics.sql) · [진단 결과](../results/analysis/e1_diagnostics.json).

![주별 C3 오차와 매칭 범위](../results/analysis/figures/e1_weekly.png)

그림: [OBS] 원본 WEEK_NO별 C3 오차와 매칭 거래/주별 전체 거래.
회색 미매칭 구간은 실제 프로모션 부재의 증거가 아니다.
[그림 데이터](../results/analysis/weekly_data.csv) · [SVG](../results/analysis/figures/e1_weekly.svg).

### E2: 차단 효과와 사각지대

[SYN] J01은 프로모션 조인의 STORE_ID만 빠뜨렸다.
원천 행별 다중도 ledger로 같은 조인의 가중 결과를 계산하고 고정 실제 표본의 펼친 조인과 대조했다.
M01은 고정 seed 20261109의 해시 순위로 128쌍, 원본 causal 256행의
display/mailer payload를 교환했다. 원래 키/행 수·거래/상품 전행은 유지했다.
이 변경은 거래 287행에 연결됐다.
판매액이나 최종 효과를 보고 쌍·seed를 바꾸지 않았다.
[준비 manifest](../results/preparation/manifest.json) · [전행 충실도 검산](../results/analysis/validation.json).

| 사례 [SYN] | 경로 | 지표 | 원본 기준 $ | 후보 $ | 편차 $ | 게시 상태 |
| --- | --- | --- | --- | --- | --- | --- |
| J01 | B | S1 | 8,057,463.08 | 77,657,992.09 | 69,600,529.01 | available |
| J01 | B | C3 | 724,454.60 | 9,793,457.72 | 9,069,003.12 | available |
| J01 | C | S1 | 8,057,463.08 | NULL / blocked | NULL / blocked | blocked |
| J01 | C | C3 | 724,454.60 | NULL / blocked | NULL / blocked | blocked |
| M01 | B | S1 | 8,057,463.08 | 8,057,463.08 | 0.00 | available |
| M01 | B | C3 | 724,454.60 | 724,545.50 | 90.90 | available |
| M01 | C | S1 | 8,057,463.08 | 8,057,463.08 | 0.00 | available |
| M01 | C | C3 | 724,454.60 | 724,545.50 | 90.90 | available |

[SYN] B는 해당 사례의 검증 비활성 후보를 뜻한다. C는 같은 후보를 검사하며 J01의 금액을 자동 수정하지 않았다.
`blocked`의 금액·오차는 NULL이며 영으로 간주할 수 없다.
M01의 편차는 원본 배정 오라클 기준이며, 변경된 입력에 대한 산술 계산 오류와 구분한다.
[금액/행 수 CSV](../results/analysis/e2_amounts.csv).

| 사례 | 근거 | 진실 라벨 | 선언 범위 | 탐지 | 판정 |
| --- | --- | --- | --- | --- | --- |
| N00 | OBS+ASM | normal | normal control | False | TN |
| J01 | SYN | corrupted | covered | True | TP |
| M01 | SYN | corrupted | outside | False | FN |

[ASM/SYN/OBS] 양성 분모는 유효 주입 2사례, 음성은 정상 1사례,
선언 위반 범위의 양성은 1사례다.
TP=1, FN=1, FP=0, TN=1, NA=0이며 원천 행이나 정상 부분 조건을 사례 수로 부풀리지 않았다.
정상 거부 계보는 0/2,595,732, 실행 전체 차단은 `False`다.
[판정 CSV](../results/analysis/e2_detection.csv) · [정상 대조](../results/experiments/20261109T162719408588Z/N00_normal_controls.json).

![고정 사례별 계약 판정](../results/analysis/figures/e2_detection.png)

그림: [SYN/OBS/ASM] 통제 변경과 정상 대조의 시나리오별 판정. [SVG](../results/analysis/figures/e2_detection.svg).

[ASM] M01은 등록된 **다른 입력 버전의 사본을 B/C 양쪽에 허용한 조건**이다.
canonical ZIP의 해시 검사를 일반적으로 해제하지 않았다.
사본의 causal 경로/해시 기대값만 바꾸고 타입·키·참조·금액·요약·조인·지표 검사는 유지했다.
허용한 원천이 내부적으로 일관되어도 원래 의미 배정과 다르다는 사실은 이 C만으로 보장하지 못했다 [INF].
일반 보안 우회나 실제 장애 빈도의 실험으로 해석하지 않는다.

### 검산·실패 이력

[OBS] 후속 검산 119개는 저장 CSV의 산식/분모/분할 합계를 다시 계산하고,
J01 표본 조인 및 M01 사본의 전체 변경 범위·거래/상품 보존을 확인했다.
원문 계보는 private에 보관한다. [validation.json](../results/analysis/validation.json).
소프트웨어 검사는 계약 15, 비교 실행기 27, 표/그림 3개이며,
각각의 합성 fixture를 E2 탐지 분모에 합치지 않았다.
[계약](../results/model/unit_tests.json) · [실행기](../results/implementation/unit_tests.json) · [그림](../results/analysis/analysis_tests.json).

[OBS] 첫 전체 비교 시도는 비인덱스 계보 상관 조회로 중단했고 최종 결과로 승격하지 않았다.
임시 계보 테이블의 실제 PK 인덱스로 표현을 고쳐 회귀 검사 후 코드 지문을 다시 등록했다.
지표 쿼리·가설·기간·seed·주입 선정은 유지했다.
수정 전 EXPLAIN과 중단 이력은 [실패 기록](../results/experiments/20261109T161827707962Z/implementation_failure.json),
모든 시도와 선택 이유는 [실행 선택](../results/analysis/run_selection.json)에 남겼다.
불완전 시도의 부분 결과를 유리한 결과로 섞거나 삭제하지 않았다.

## 8. 논의

[INF] B의 수치 보존은 관계 다중성을 처리한 계산 선택에서 나왔다.
안전한 A_exists도 같은 선택을 독립적으로 구현했다. 따라서 이 결과를 조직 전체의 독립 개발이 항상 실패한다거나
계약 문서만 작성하면 정확성이 개선된다는 증거로 사용할 수 없다.
공통 모델은 반복되는 사실 해석을 한곳에 두는 방법이고, 같은 설계를 각 소비자가 올바르게 구현할 수도 있다.

[INF] C는 선언된 위반이 있으면 결과 게시를 차단한다. M01처럼 계약에서 허용한 입력의 속성 배정이 달라진 경우,
이를 판별하려면 원래 배정을 확인할 외부 기준이 필요하다. 지표 이름·필터·범위가 잘못 지정돼도 내부 합계가 일관되면 통과할 수 있다.

| 구분 | 이번 결과 | 판단 |
|---|---|---|
| [OBS] 같은 지표의 결함 | 직접 조인 S1 증가 | 거래 Grain 보존과 존재 판정으로 회피 |
| [OBS] 정상 차이 | 수취액/고객 부담 후보, S1/C3 | 다른 관점·필터이므로 동일화 금지 |
| [OBS] 영 효과 | 안전한 A 동률, 직접 조인 C3 일치 | 제외하지 않고 개선 없음으로 보고 |
| [OBS] 원본의 원인 미확정 | 복수 속성·영수량·양수 할인 | 데이터 결함으로 단정하거나 삭제하지 않음 |
| [SYN] 통제 오류 | 매장 조건 누락·속성 교환 | 원본 장애나 운영 빈도로 확대하지 않음 |

[ASM/INF] 도입 판단에는 비용도 따른다. 원본 관계를 모델에 다시 보존해 저장 공간이 중복되고,
지문·키·전행 검산이 실행 시간을 사용한다. 규칙/코드/버전을 함께 유지하고 합리적인 예외를 검토해야 한다.
모델 파일의 관측 크기는 2,208,915,456 bytes다 [OBS: 빌드 보고서].
이 비용 대비 팀 생산성이나 실제 장애 감소는 측정하지 않았으므로 금전 편익으로 환산하지 않는다.
공유할 의미가 안정적이고 여러 소비자가 같은 사실을 반복 해석할 때 적용을 검토하되,
미정의 상태/금액을 공통값으로 강제하기 전에 도메인 근거를 확보해야 한다.

<a id="job-fit"></a>

## 9. POS 데이터 파이프라인 적용 범위

[DOC] 공개 [주문 개념 문서](https://docs.tossplace.com/reference/open-api/order/order-model.html)의
Order에는 lineItems·payments·orderState가 별도로 표현된다.
[Payment API](https://docs.tossplace.com/reference/open-api/payment.html)는 주문 참조·결제 상태·승인/취소 사건을 설명한다.
확인일 2026-11-10, 사용 절은 [최종 출처 원장](../research/source_references.json)의 T1/T2에 기록했다.

[INF] 이 공개 구분은 구매 내역과 결제 사건의 Grain·금액·상태를 따로 계약해야 한다는 개념 참고가 된다.
dunnhumby의 BASKET_ID를 주문/결제 ID로, SALES_VALUE를 해당 API의 청구/승인 금액으로 바로 매핑할 근거는 없다.
본 연구에서 주문·결제 원장이나 상태 이력을 새로 생성하지 않았다.

| 업무 관점 [ASM] | 이 프로젝트의 설계 선택 | 실제 적용 시 추가 확인 [INF] |
|---|---|---|
| 반복 처리 표준화 | 원문 금액·계보·관계 존재 판정과 지표 계약 분리 | 생산자/소비자별 실제 정의·소유자 합의 |
| 소비자 재사용 | 같은 사실에서 매출·상품·프로모션별 범위 제공 | 접근 권한·지연/수정·역사 버전 요구 |
| 신뢰성·정합성 | 독립 오라클·계보 다중도·게시 전 차단·정상 대조 | 실제 결제/취소/정산별 독립 기준 |
| 변경 대응 | 입력/코드/계약 지문과 호환성 정책, 실패 이력 | 실제 변경 사례·승인 절차·배포 기준 |

[ASM/INF] 공개 API는 설계에 참고할 개념을 제공한다. 내부 데이터 구조와 운영 효과는 검증 범위 밖에 있다. 로컬 배치는 고정 입력을 대상으로 SQL과 Python에서 검증 가능한 지표를 평가한다.

## 10. 결론·위협 요인·후속 연구·참고자료 및 재현 방법

[INF] 이 자료에서 재사용 가능한 공통 경계는 **원천 거래 Grain·금액 관점·계보·관계 다중성·허용 조인과 지표별 집계 제약**이었다.
계약은 명시한 조건 아래 수치 보존과 위반 탐지에 기여했다.
안전한 독립 구현의 동률, C3의 영 효과, M01 미탐이 그 주장 범위를 제한한다.
어떤 소비 목적에도 같은 금액을 강제하거나 계약만으로 관측 불가 사실을 복원할 수 있다는 결론은 내리지 않는다.

[INF] 외적 타당성은 단일 소매업체의 빈번한 방문 가구 표현, 제공 ZIP 고정판, 연구자 작성 경로와 작은 사례 집합에 제한된다.
조인 증폭은 설계 고정 전에 관측했다. 로컬 해시에는 외부 시점 인증이 없으며, 독립적인 사람 검토는 기록되지 않았다.
두 오라클은 같은 지표 정의를 사용하므로, 결과가 일치해도 그 정의의 업무상 타당성은 별도로 확인해야 한다.

[ASM] 후속 과제는 실제 독립 소비자가 작성한 규칙의 검토, 생산자가 제공하는 의미 배정/결제 오라클,
새 버전에서 후보 키·코드·주차 의미를 재검증하는 일이다. 추가 분석·주입·데이터 교체는 별도의 실험으로 등록한다.
성능 경쟁·인과 효과·쿠폰 귀속·프로모션 전체 분석·추가 시각화는 기본 범위 밖에 남긴다.

### 참고자료와 증거 추적

| 근거 | 자료·URL | 사용 위치 | 확인일 |
| --- | --- | --- | --- |
| D1 | [dunnhumby Source Files — The Complete Journey](https://www.dunnhumby.com/source-files/) | The Complete Journey / What's inside? / What's it for? | 2026-11-10 |
| D2 | [The Complete Journey User guide](https://www.dunnhumby.com/source-files/) | Bundled PDF: p.2 scope; p.3 transaction/discounts; p.4 campaign; p.5 product/coupon/redemption; p.6 display/mailer | 2026-11-09 |
| D3 | [dunnhumby Terms & Conditions](https://www.dunnhumby.com/terms-and-conditions/) | A.1 Copyright Information; B. Disclaimer | 2026-11-10 |
| T1 | [토스플레이스 주문 - 개념 상세](https://docs.tossplace.com/reference/open-api/order/order-model.html) | Types / Order / OrderLineItem / OrderState | 2026-11-10 |
| T2 | [토스플레이스 Payment API](https://docs.tossplace.com/reference/open-api/payment.html) | Types / Payment / PaymentState; Methods / 주문의 결제건 모두 조회; Events | 2026-11-10 |

[OBS/ASM] 계산 자료의 전체 입력 목록·SHA-256은 [report_manifest.json](../results/portfolio/report_manifest.json),
문장 변수/표는 [report_values.json](../results/portfolio/report_values.json)에 있다.
원본별 크기·스키마·체크섬은 [데이터 사전](../docs/01_data_profile.md),
사례별 계보/검산은 [결과와 검증](../docs/06_results_and_validation.md),
선택·대안·재검토 조건은 [DECISIONS.md](../DECISIONS.md)를 따른다.

<a id="reproduction"></a>

### 새 환경의 재현 순서

[ASM] 이용 조건을 확인한 동일 ZIP을 `data/raw/dunnhumby_The-Complete-Journey.zip`에 둔다.
공식 진입점은 [Source Files](https://www.dunnhumby.com/source-files/)다.
독립 확인되지 않은 직접 다운로드 URL을 쓰거나 다른 버전으로 조용히 대체하지 않는다.
고정 해시와 다르면 먼저 출처/범위를 다시 심사한다.

[OBS] 검증 환경은 Python 3.14.4, SQLite 3.46.1, Cairo 1.18.4와 DejaVu Sans다.
외부 Python 패키지는 없다. [Python 고정](../.python-version), [시스템 패키지](../requirements-system.txt),
[환경 원장](../results/analysis/analysis_environment.json).
관측 환경의 초기 준비/프로파일/검산은 약 7.2분, 모델 빌드는 약 7.3분,
전체 비교는 약 9.4분이었다. 모델/사본/후속 검산 등 각 단계 시간은 별도이며
새 환경의 실행 보장이나 처리량 연구 결과가 아니다.
[준비](../results/profile/environment.json) · [프로파일](../results/profile/profile_run.json) ·
[검산](../results/profile/verification.json) · [모델](../results/model/build_report.json) ·
[비교 파일 시각](../results/analysis/run_selection.json).
원본 외에 추출물·인덱스 DB·실험 사본을 위한 여유 디스크가 필요하다.

```bash
# 프로젝트 루트, Python 고정 버전과 시스템 Cairo/폰트 준비
make reproduce
make model
make experiment-prepare
make experiment-oracles
# 비공개 표본 원문을 검토한다. 입력·프로토콜·표본 해시가 일치해야 기존 기록을 재사용할 수 있다.
make experiment-run REVIEW_ATTESTATION=results/private/review_attestation.json
# 전체 비교를 새로 실행했다면 출력된 완료 ID를 사용한다.
run_id='20261109T162719408588Z'
make results-check RUN_ID="$run_id"
make results-analysis RUN_ID="$run_id"
make analysis-test
make protocol-check
python3 scripts/check_analysis_artifacts.py
python3 scripts/render_report.py --run-id "$run_id"
python3 scripts/check_portfolio.py
```

현재 완료 실행의 보고서만 재생성하려면 다음을 사용한다.

```bash
python3 scripts/render_report.py --run-id 20261109T162719408588Z
python3 scripts/check_portfolio.py
```

[ASM] `make reproduce`는 원본 준비부터 프로파일 문서 생성까지 수행한다.
`make model-check`, `make contract-test`, `make experiment-test`로 모델·계약·실행기를 각각 검증할 수 있다.
새 실행의 입력이나 표본 해시가 달라지면 다시 검토한다. 결과 해석이 달라진 경우 보고서 생성기가 중단된다.
