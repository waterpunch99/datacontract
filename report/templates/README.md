# 소매 거래 데이터 모델과 공통 데이터 계약

**One Transaction, Multiple Consumers**

동일한 소매 거래 데이터를 매출, 상품 판매, 프로모션 분석에서 재사용할 수 있도록 공통 모델과 데이터 계약을 구현한 로컬 배치 프로젝트다. Python으로 원본을 적재하고 실행을 제어하며, SQLite SQL로 모델링·집계·검증을 수행한다. 계약에는 거래의 행 단위, 금액 의미, 유효 조인, 지표별 집계 규칙을 정의한다.

## 입력 데이터

입력은 dunnhumby **The Complete Journey** ZIP의 CSV 8개다. 거래 `transaction_data.csv` {{transaction_rows}}행과 프로모션 관측 `causal_data.csv` {{causal_rows}}행을 포함한다. 거래의 관측 범위는 `DAY {{min_day}}–{{max_day}}`이다. 전체 CSV를 프로파일링하고, 공통 모델에는 거래·상품·프로모션 관측 CSV 3개를 적재한다. 쿠폰·캠페인·가구 분류는 원본 프로파일링 범위에 포함된다. [데이터 출처](docs/00_sources.md) · [원본 프로파일](docs/01_data_profile.md)

## 데이터 흐름

```mermaid
flowchart LR
    ZIP[고정 ZIP] --> CSV[무결성 확인 및 CSV 추출]
    CSV --> STG[(profile.sqlite)]
    STG --> PROFILE[원본 프로파일링 및 검산]
    CSV --> BUILD[공통 모델 적재 및 계약 검증]
    CONTRACT[버전이 지정된 JSON 계약] --> BUILD
    BUILD --> MODEL[(common.sqlite)]
    MODEL --> SALES[매출 집계]
    MODEL --> PRODUCT[상품 판매 집계]
    MODEL --> PROMO[프로모션 집계]
```

1. **원본 준비** — ZIP의 고정 SHA-256과 멤버 CRC를 검사하고, 추출 파일의 해시와 경로를 매니페스트에 기록한다. 스테이징 DB에는 원본 열과 행 순번을 유지한다. [적재 코드](scripts/prepare.py) · [입력 매니페스트](results/profile/source_manifest.json)
2. **프로파일링** — 필드의 결측·범위·부호, 후보 키와 중복, 참조 관계, 조인 카디널리티를 확인한다. 실행 SQL과 집계 산출물을 기록한다. [프로파일 SQL](sql/profile.sql) · [검산 코드](scripts/verify.py)
3. **모델 생성** — 해시를 확인한 추출 CSV에서 별도의 SQLite DB를 빌드한다. 임시 DB를 검증한 뒤 모든 차단 규칙을 통과하면 `data/work/common.sqlite`로 교체한다. [모델 빌더](src/otmc/model.py)

## 공통 모델과 소비자 지표

| 모델 | 행 단위(Grain) | 기본 키 |
| --- | --- | --- |
| `fact_transaction` | 원본 영수증의 상품 구매 행 | `SOURCE_FILE_ID`, `SOURCE_LINE` |
| `dim_product` | 상품별 속성 | `PRODUCT_ID` |
| `promotion_record` | 원본 진열·광고 관측 행 | `SOURCE_FILE_ID`, `SOURCE_LINE` |
| `promotion_key` | 거래에서 관측된 상품·매장·주 조합별 요약 | `PRODUCT_ID`, `STORE_ID`, `WEEK_NO` |

`fact_transaction`은 `PRODUCT_ID`로 상품을 N:1 조회한다. `transaction_with_promotion` 뷰는 상품·매장·주 세 키로 `promotion_key`를 N:1 조회해 원본 거래당 한 행을 유지한다. `promotion_record`에는 같은 키의 복수 관측을 보존한다. `promotion_key`의 `has_display`는 비영 진열 기록 존재 시 `1`, 연결된 진열 코드가 모두 `0`이면 `0`, 연결 기록이 없으면 `NULL`이다. [스키마](sql/model_schema.sql) · [요약 및 뷰 SQL](sql/build_model.sql)

| 소비자 | 구현 지표 | 집계 단위 |
| --- | --- | --- |
| 매출 | S1 · 전체 거래의 소매업체 수취액 | 전체, 주별 |
| 상품 판매 | P1 · 전체 거래의 소매업체 수취액을 상품별로 집계 | 상품별 |
| 프로모션 | C3 · 비영 진열 기록이 있는 거래의 소매업체 수취액 | 전체, 주별 |

집계에 사용하는 `SALES_VALUE`의 의미는 소매업체 수취액이다. 프로모션 집계에서는 전체 거래 모집단의 보존을 확인하기 위해 전체 S1도 계산한다. C3의 조건은 상품·매장·주 단위의 진열 기록 존재 여부다. [소비자 집계 SQL](sql/experiments/b.sql) · [필드 및 지표 사전](docs/05_contract_and_model.md)

## 데이터 계약과 품질 검증

[OTMC-common {{contract_version}}](contracts/common-v1.0.0.json)은 스키마, 유효 조인, 금액 정책, 검증 규칙의 심각도와 지표별 집계 단위를 정의한다. Python과 SQL이 다음 규칙을 실행한다.

- **금액 정밀도** — 수취액과 할인 금액의 원문 문자열을 보존하고, 행별 `ROUND_HALF_EVEN`으로 정수 센트를 파생해 합산한다.
- **원천 계보** — `SOURCE_FILE_ID`로 ZIP 멤버 경로와 해시를 조회하고, `SOURCE_LINE`으로 헤더를 포함한 원본 CSV의 물리 행을 찾는다.
- **모델 검증** — 스키마·키·타입·필수값, 원천 행 수, 프로모션 코드와 요약의 일치 여부를 확인한다. 조인 전후 계보별 중복·누락·추가와 수취액 합계도 검사한다. 차단 위반은 후보 모델의 교체를 막고 경고는 기록한다.
- **집계 검증** — 검증을 적용하는 소비자 실행 경로는 기대 그룹의 누락·중복·추가와 같은 지표 계열·범위의 분할 합계를 검사한다. 차단된 출력은 금액을 `NULL`로 기록한다. 별도 검산 경로는 ZIP 직접 스캔과 스테이징 원천 SQL로 거래 집계를 독립 계산한다.

[모델 검증 코드](src/otmc/validation.py) · [검증 SQL](sql/validate_model.sql) · [집계 검증 코드](src/otmc_experiments/consumers.py) · [독립 검산 코드](src/otmc_experiments/oracles.py)

## 로컬 실행

검증에 사용한 환경은 Python {{python_version}} 및 SQLite {{sqlite_version}}이며, Python 외부 패키지는 필요하지 않다. 그림 생성에는 Cairo와 DejaVu Sans를 사용한다. [Python 버전](.python-version) · [시스템 의존성](requirements-system.txt)

출처 문서를 기준으로 동일한 ZIP을 확보한 뒤 `data/raw/dunnhumby_The-Complete-Journey.zip`에 둔다. 입력의 SHA-256은 `{{zip_sha}}`이다. 추출 파일과 SQLite DB를 생성할 디스크 공간을 확보한다. [입력 준비 안내](data/README.md)

저장소 루트에서 실행한다.

```bash
make reproduce    # 원본 준비, 프로파일링, 검산 및 문서 생성
make model        # 계약 테스트, 공통 모델 생성 및 검증
make model-check  # 생성된 모델을 읽기 전용으로 재검증
```

`make contract-test`로 공통 계약을 별도로 검증할 수 있다. 전체 소비자 실행과 보고서 재생성 명령은 최종 보고서의 재현 절차에 있다. [Makefile](Makefile) · [전체 재현 절차](report/FINAL_REPORT.md#reproduction)

## 저장소 구성

| 경로 | 내용 |
| --- | --- |
| [`contracts/`](contracts/) | 공통 모델 계약 및 검증용 입력 변형 계약 |
| [`src/otmc/`](src/otmc/) · [`src/otmc_experiments/`](src/otmc_experiments/) | 모델 빌드·계약 검증, 소비자 집계·실행 제어·독립 검산 |
| [`sql/`](sql/) · [`scripts/`](scripts/) · [`tests/`](tests/) | 모델·프로파일·집계 SQL, 실행 진입점, 소프트웨어 테스트 |
| [`research/`](research/) · [`results/`](results/) | 고정 명세·기준 입력 정보, 매니페스트·집계·검증 산출물 |
| [`docs/`](docs/) · [`report/`](report/) | 데이터 사전·모델 명세·검증 문서, 최종 보고서 |

원본 ZIP, 추출 파일, 작업 DB 및 원천 행 단위 진단 자료는 로컬에 보관하며 Git 추적에서 제외한다. [데이터 보관 정책](data/README.md) · [Git 제외 규칙](.gitignore)
