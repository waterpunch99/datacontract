# 비교 실험 결과와 검증

표와 그림은 `scripts/analyze_results.py --run-id 20261109T162719408588Z`가 저장된 실행 결과에서 생성한다.
선택 실행은 [20261109T162719408588Z](../results/experiments/20261109T162719408588Z/run_manifest.json), 데이터 버전은 SHA-256 `5e0a3d72fe8562fe0ab995f70fb58b74359e8ec4bbccd1521e2b137da0558f9a`다.
평가 기준은 [고정 프로토콜](04_experiment_protocol.md)을 따른다.

## 확인한 결과와 주장 범위

[OBS] B/C와 안전한 A_exists가 모든 같은 지표 셀에서 원천 기준과 일치했다. 직접 관계 조인의 오차 조건에서는 공통 사실 설계가 보존에 기여했지만, 안전한 독립 구현보다 수치가 개선되지는 않았다.
[OBS] 프로모션 소비자의 동일 S1은 A_direct에서 1,478.14달러의 오차
(0.018345%, 분모는 원천 수취액)를 보였다.
[OBS] C3 전체 오차도 영이었다. 관계 행 증가가 모든 조건부 지표의 금액 오류를 뜻하지 않는 반례다. 전체/주별 표를 함께 확인한다.
원본 프로파일에서 조인 증폭을 먼저 관측했고, 이 실험에서는 고정된 비교 규칙으로 같은 현상을 재현했다.

[SYN] M01은 검증을 통과했지만 원본 배정과 다른 source payload를 담았다. 선언된 내부 정합성만으로 원래 배정의 진실을 확인하지 못한 사례다.
C는 선언된 위반을 탐지해 게시를 차단한다. 차단한 결과의 금액은 NULL로 남긴다.

[ASM/OBS/SYN] 사전 H1의 조건부 판정은 `conditional_support_only`,
H2의 선언 위반 탐지·정상 통과 조건 충족은 `True`,
고정 M01의 사각지대 관측은 `True`다.
가설 원문·반증 조건은 [고정 프로토콜](04_experiment_protocol.md), 기계 판정은 [summary.json](../results/analysis/summary.json)에 연결한다.

## 자료·오라클·표본

- [OBS] 거래 2,595,732행, 프로모션 36,786,524행 전체 사용.
  기간·가구·매장·원천 행을 사후 필터링하지 않았다.
- [OBS] ZIP/Python O1과 원천 SQL O2가 92,546셀의 금액·키·행/매칭 수에서 일치했다.
  [oracle_validation.json](../results/experiments/20261109T162719408588Z/oracle_validation.json). B 출력이나 공통 변환 함수를 정답으로 복사하지 않았다.
- [OBS] 실행 기록은 고정 표본 16개의 원문 검토와 해시를 포함한다.
  [실행별 검토 기록](../results/experiments/20261109T162719408588Z/status.json) · [보관 및 기존 검토의 출처](08_reproducibility.md)
- [ASM] 행별 HALF_EVEN 센트, 정수 센트의 영 허용 오차. 원문 Decimal 합계·잔차는 오라클 결과에 별도 보존했다.
  소매업체 수취액과 고객 결제 승인액은 다르며 실제 결제/환불 원장은 없다 [DOC/INF].
  출처·가이드 위치는 [00_sources.md](00_sources.md), 지표 의미는 [소비자 요구](02_consumer_requirements.md)에 있다.
  원문 단위는 dollar이며 ISO 통화 코드를 추가로 가정하지 않는다.

## E1 — 같은 지표의 비교

| 경로 | 같은 지표 | 기준 $ | 추정 $ | 오차 $ | 상태 |
| --- | --- | --- | --- | --- | --- |
| A_direct | S1 | 8,057,463.08 | 8,058,941.22 | 1,478.14 | available |
| A_direct | C3 | 724,454.60 | 724,454.60 | 0.00 | available |
| A_exists | S1 | 8,057,463.08 | 8,057,463.08 | 0.00 | available |
| A_exists | C3 | 724,454.60 | 724,454.60 | 0.00 | available |
| B | S1 | 8,057,463.08 | 8,057,463.08 | 0.00 | available |
| B | C3 | 724,454.60 | 724,454.60 | 0.00 | available |
| C | S1 | 8,057,463.08 | 8,057,463.08 | 0.00 | available |
| C | C3 | 724,454.60 | 724,454.60 | 0.00 | available |

근거: [e1_total_errors.csv](../results/analysis/e1_total_errors.csv),
원 셀은 해당 실행의 E1_*.csv, 전체 그룹 검사는 [e1_group_validation.csv](../results/analysis/e1_group_validation.csv).
서로 다른 S1/C3 기준값의 차이는 의미/필터의 정상 차이다.

![E1 동일 지표 금액 오차](../results/analysis/figures/e1_errors.png)

그림 단위는 원문 dollar, 비교 기준은 독립 O1/O2, 비교 범위는 같은 전체 원천 거래다.
원천 전체 수취액 대비 오차가 작다는 점도 함께 보고하며 업체의 피해 금액으로 해석하지 않는다.
[SVG](../results/analysis/figures/e1_errors.svg) · [그림 데이터](../results/analysis/e1_total_errors.csv).

### 모든 그룹과 정상적인 영 효과

| 경로 | 소비자/지표/Grain | 기준 그룹 | 불일치/누락 | 추가 | 차단 |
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

분모는 원천 오라클의 고정 그룹 집합이다. 누락/불일치와 추가 그룹을 별도 기록했다.
주·상품 셀은 같은 거래를 겹쳐 포함하므로 독립 표본처럼 합쳐 유의성/예방률을 계산하지 않는다.
안전한 A_exists와 B/C의 동률도 그대로 남긴다. C의 정상 입력 수치가 B보다 더 좋아야 한다고 요구하지 않는다.

[OBS] 영 효과의 사후 설명 진단: 복수 관계에 연결된 거래 858행에서
S1은 858행·1,478.14달러가 늘었지만,
각 키의 비영 display 기록 수 최댓값은 1개였다.
비영 display가 복수인 거래는 0행,
C3 추가 합계는 0.00달러다.
따라서 이번 자료에서는 C3 필터가 관계 중복을 다시 더하지 않았다 [INF].
이는 새 사전 가설이 아니라 영 결과를 설명하는 E1 진단이다.
[원문 SQL](../sql/e1_diagnostics.sql) · [진단 결과](../results/analysis/e1_diagnostics.json).

## 프로모션 관측 범위

[OBS] 프로모션 공통 키 매칭 거래는 563,774/2,595,732행 (21.719268%),
미매칭은 2,031,958행이다. 이는 원본 관계의 범위이며 실제 노출/활동 없음과 동일하지 않다.

![주별 C3 오차와 매칭 범위](../results/analysis/figures/e1_weekly.png)

주별 분모는 해당 WEEK_NO의 원천 거래 행 수다. 회색은 매칭 기록이 없는 구간으로,
C3의 영 합계를 실제 프로모션 부재로 단정하지 않는다.
[SVG](../results/analysis/figures/e1_weekly.svg) · [주별 데이터](../results/analysis/weekly_data.csv).

## E2 — 통제 주입과 C의 탐지/차단

| 사례 [SYN] | 경로 | 지표 | 원본 기준 $ | 사본/오류 후보 $ | 편차 $ | 상태 |
| --- | --- | --- | --- | --- | --- | --- |
| J01 | B | S1 | 8,057,463.08 | 77,657,992.09 | 69,600,529.01 | available |
| J01 | B | C3 | 724,454.60 | 9,793,457.72 | 9,069,003.12 | available |
| J01 | C | S1 | 8,057,463.08 | NA / blocked | NA / blocked | blocked |
| J01 | C | C3 | 724,454.60 | NA / blocked | NA / blocked | blocked |
| M01 | B | S1 | 8,057,463.08 | 8,057,463.08 | 0.00 | available |
| M01 | B | C3 | 724,454.60 | 724,545.50 | 90.90 | available |
| M01 | C | S1 | 8,057,463.08 | 8,057,463.08 | 0.00 | available |
| M01 | C | C3 | 724,454.60 | 724,545.50 | 90.90 | available |

근거: [e2_amounts.csv](../results/analysis/e2_amounts.csv).
J01은 STORE_ID 누락, M01은 사전에 허용한 입력 사본의 payload 배정 교환이다 [SYN].
M01 편차는 원본 O1 기준과 비교한 값이며, 바뀐 입력에 대한 계산 자체가 잘못됐다는 뜻과 구분한다.
금액 편차가 상쇄되더라도 manifest가 증명하는 배정 변경 사례를 제거하지 않는다.
C의 blocked/NA는 금액 영·오차 영이 아니다. 사전 후보(B, 검증 비활성)와 C의 차단 상태를 별도로 읽는다.

| 사례 | 근거 | 진실 라벨 | 선언 범위 | 탐지 | 판정 |
| --- | --- | --- | --- | --- | --- |
| N00 | OBS+ASM | normal | control | False | TN |
| J01 | SYN | corrupted | covered | True | TP |
| M01 | SYN | corrupted | outside | False | FN |

분모: 고정 유효 주입 2사례, 정상 1사례,
선언 위반 범위의 양성 1사례다.
TP/FN/FP/TN/NA는 [E2_detection.json](../results/experiments/20261109T162719408588Z/E2_detection.json)의 시나리오 단위이며
원천 행 수를 탐지율 분모로 사용하지 않는다. 작은 사례 집합을 운영 탐지율로 일반화하지 않는다.

![E2 고정 사례 판정](../results/analysis/figures/e2_detection.png)

[SVG](../results/analysis/figures/e2_detection.svg) · [판정 데이터](../results/analysis/e2_detection.csv).

M01에서는 canonical 해시 차단을 무효화한 것이 아니라 사전 등록된 SYN 사본의 입력 버전을 명시적으로 허용했다.
원래 ZIP과 다른 미등록 파일은 계속 차단한다. 기대값 변경은 causal 멤버 경로/해시에 한정하고
스키마·타입·키·참조·금액·조인·지표 검사를 유지했다. 이 조건을 숨긴 일반 보안 우회/실제 장애 주장으로 확대하지 않는다.

## 실패·의미 오류·정상 차이 구분

| 분류 | 이번 증거 | 해석 |
|---|---|---|
| [OBS] 재현한 의미적 위험 | 같은 키의 관계 행을 직접 펼친 판매 금액 집계 | 원본 자체 불량/현업 사고라고 단정하지 않음 |
| [OBS] 정상 차이 | 수취액 8,057,463.08달러와 고객 부담 후보 8,014,851.54달러 | 제조사 쿠폰 관점 차이. 부담 후보는 실결제 오라클이 아님 |
| [OBS] 정상 차이 | 전체 S1과 진열 기록 조건 C3 | 같은 값으로 강제하지 않음 |
| [OBS] 원본 예외 보존 | 영수량 14,466행, 양수 소매 할인 36행 | 원인 미확정; 자동 삭제·부호 수정 없음 |
| [SYN] 통제 위반 | J01·M01 | 원본의 실제 장애/오류 발생 빈도로 표현하지 않음 |
| [OBS] 구현 실패 | 첫 전체 시도의 비인덱스 계보 조회 | 중단/미승격 보존. 데이터 의미·기간·시드 변경 없이 임시 PK 인덱스 표현으로 수정 |

정상 데이터 거부는 0/2,595,732원천 계보,
전체 차단 여부 `False`다. 이 원천 행들은 독립 정상 사례가 아니며 N00은 한 시나리오다.
정상 조건별 부분 검사를 여러 TN 사례로 부풀리지 않았다.

## 독립 재검산·계보·주입 충실도

[OBS] [validation.json](../results/analysis/validation.json)의 후속 검사 119개가 통과했다.
별도 코드가 결과 CSV 오차·비율·그룹 분모·분할 합계를 재계산했다.
실제 고정 원천 표본에서 J01의 가중 연산을 직접 펼친 조인과 대조했다.
M01은 사본 전체 바이트 차이가 등록된 payload 행에만 있는지, 원래 키/행 수를 보존했는지,
모델의 거래/상품 전행이 같은지, 실제 배정/진열 플래그가 바뀌었는지를 검산했다.
[OBS/SYN] M01의 배정/플래그 변경 키 256개가 원천 거래 287행에 연결된다.
결과 선택은 가설 성공을 요구하지 않으며 기계적 일치/출처/산식 검증과 가설 해석을 분리했다.
개별 계보와 원문은 `results/private/runs/`의 검산표·lineage_recipes.json으로 역추적한다.

### 실행 이력과 불완전 시도

| 실행 ID | 모드 | 상태 | 이번 결과 선택 |
| --- | --- | --- | --- |
| 20261109T161345206236Z | oracles_only | 오라클 합의·원문 검토 전 | False |
| 20261109T161827707962Z | final_comparisons | 실행 중단·결과 미채택 | False |
| 20261109T162719408588Z | final_comparisons | 비교 완료 | True |

첫 비교 시도는 source_row+1 계산식의 상관 서브쿼리가 인덱스를 사용하지 않는 실행 계획 때문에 중단했다.
EXPLAIN과 중단 이력은 해당 attempt의 implementation_failure.json에 보존했다.
임시 계보 테이블에 실제 PK를 주는 표현 수정만 했고, 원본·필터·지표·주입·시드는 유지했다.
회귀 검사를 추가해 SEARCH 계획을 확인한 뒤 코드 지문을 재등록했다.
최초 원문 검토 기록은 원본·프로토콜·표본 해시가 일치해 재사용했다.
불완전 시도의 부분 파일을 최종 결과로 섞거나 삭제하지 않았다.

## 재현과 남는 한계

```bash
# 동일 ZIP으로 원본 프로파일과 공통 모델 생성
make reproduce
make model
make experiment-prepare
# 독립 오라클 실행과 원문 표본 생성
make experiment-oracles
# 입력·프로토콜·표본 해시에 연결된 실제 검토 기록을 확인한다.
make experiment-run REVIEW_ATTESTATION=results/private/review_attestation.json
# 전체 비교를 새로 실행했다면 출력된 완료 ID를 사용한다.
run_id='20261109T162719408588Z'
python3 scripts/verify_results.py --run-id "$run_id"
python3 scripts/analyze_results.py --run-id "$run_id"
make analysis-test
make protocol-check
python3 scripts/check_analysis_artifacts.py
```

현재 선택은 `20261109T162719408588Z`이며 [run_selection.json](../results/analysis/run_selection.json)에 선택 이유와 모든 시도를 기록했다.
실행마다 시각/DB·코드 지문이 달라질 수 있으나 같은 고정 데이터·정의의 수치가 재생성돼야 한다.
그림은 설치된 Cairo SVG/PNG backend로 CSV에서 생성했다. Python plotting 패키지/gnuplot이 없어
기존 시스템 Cairo를 사용했으며 [analysis_environment.json](../results/analysis/analysis_environment.json)에 버전을 기록했다.
[시스템 패키지 고정 목록](../requirements-system.txt), [표/그림 소프트웨어 검사](../results/analysis/analysis_tests.json).
금액 계산은 정수/Decimal, 그림 좌표에만 double을 쓴다. 한국어 논의와 영문 그림 축을 함께 제공한다.

자료는 빈번한 방문 가구의 단일 공개 스냅샷이다. 계약 효과는 연구자가 고정한 규칙/주입에 조건부이며
실제 독립 팀의 행동·회사 운영 피해·일반 장애 예방률을 추정하지 않는다.
결제 원장·재고·개인 노출·쿠폰 귀속·실제 프로모션 상태는 여전히 관측 불가다.
원본/사본/개별 행/실험 DB를 공개 저장소에 배포하지 않고, 외부 게시 권한의 미확정도 유지한다.
결과와 반례를 종합한 내용은 [최종 보고서](../report/FINAL_REPORT.md)에 있다.
