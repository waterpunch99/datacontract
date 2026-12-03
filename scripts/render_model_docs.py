"""Render the common model specification from the contract and validated build."""
import json
import sys
from datetime import datetime, timezone, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from otmc.contract import CONTRACT_PATH, load_contract
from publication_integrity import PublicationIntegrity


def table(headers, rows):
    escape = lambda value:str(value).replace('|','\\|').replace('\n',' ')
    return '\n'.join(['| '+' | '.join(headers)+' |','| '+' | '.join('---' for _ in headers)+' |']+
                     ['| '+' | '.join(escape(v) for v in row)+' |' for row in rows])


def main():
    contract = load_contract()
    report_path = ROOT/'results/model/build_report.json'
    report = json.loads(report_path.read_text())
    contract_path = CONTRACT_PATH.relative_to(ROOT).as_posix()
    integrity = PublicationIntegrity(ROOT, report_path)
    if not report['passed'] or not integrity.match(contract_path, report['code_hashes'][contract_path]):
        raise SystemExit('No successful build of the current contract; do not render stale success')
    tests_path = ROOT/'results/model/unit_tests.json'
    tests = json.loads(tests_path.read_text()) if tests_path.exists() else None
    validation_path = ROOT/'results/model/validation_report.json'
    latest = json.loads(validation_path.read_text()) if validation_path.exists() else None
    latest_matches = latest and latest.get('model_sha256')==report['model_sha256'] and latest.get('passed')
    validation_note = (f"[OBS] 저장 파일의 읽기 전용 재검증 {len(latest['checks'])}개도 통과했다. "
                       "[validation_report.json](../results/model/validation_report.json)에 최신 검증 코드 지문을 기록한다."
                       if latest_matches else '저장 파일의 별도 읽기 전용 재검증은 make model-check로 수행한다.')
    fields = []
    for name,spec in contract['tables'].items():
        fields.append(f'### {name}\n\nGrain: {spec["grain"]}.\n\n'+table(
            ['필드','타입 / Null','의미·단위','가산성','근거'],
            [(column,f'{f["type"]} / {"허용" if f["nullable"] else "불가"}',
              f'{f["meaning"]}; {f["unit"]}',f['additivity'],', '.join(f['evidence']))
             for column,f in spec['fields'].items()]))
    rules = table(['검사','심각도','위반 수 [OBS]','근거'],
                  [(c['rule'],c['severity'],f"{c['failures']:,}",', '.join(c['evidence'])) for c in report['checks']])
    counts = table(['테이블','행 수 [OBS]','Grain'],
                   [(name,f'{count:,}',contract['tables'][name]['grain']) for name,count in report['tables'].items()])
    test_text = ('소프트웨어 fixture 테스트 미실행.' if tests is None else
                 f"[OBS] 소프트웨어 단위 테스트 {tests['tests_run']}개, 실패 {tests['failures']}개, 오류 {tests['errors']}개; "
                 f"최종 통과 여부 `{tests['passed']}`. [unit_tests.json](../results/model/unit_tests.json).")
    manifest = json.loads((ROOT/'results/model/model_manifest.json').read_text())
    if manifest['model_sha256'] != report['model_sha256']:
        raise SystemExit('Build report does not match the model manifest')
    date = datetime.fromisoformat(manifest['built_at_utc']).astimezone(timezone(timedelta(hours=9))).date().isoformat()
    doc = f'''
# 최소 공통 모델과 실행 가능한 계약

모델 빌드일 {date}. 계약 **{contract['contract_id']} {contract['version']}** [ASM].
금액·관계 규칙은 [고정 실험 프로토콜](04_experiment_protocol.md)을 따른다.
이 문서는 모델 구현과 원본 적재·검증 결과를 다룬다.
`scripts/render_model_docs.py`는 계약과 빌드 보고서에서 표를 생성한다.

## 설계 선택과 원천 경계

- [ASM] 소비에 필요한 데이터 엔터티는 fact_transaction, dim_product, promotion_record, promotion_key로 한정한다.
  source_file/model_metadata는 기술 계보·버전 메타데이터다. 가구/매장 전체 차원·결제·캠페인 모델을 새로 만들지 않는다.
- [DOC: D2 pp.3,5,6] 거래·상품·프로모션 원문 의미는 [출처 원장](00_sources.md)을 따른다.
  [OBS] 거래 후보 키와 복수 프로모션 속성은 [프로파일](01_data_profile.md)에서 먼저 확인했다.
- [ASM] 이번 모델은 검증한 추출 CSV를 직접 읽어 별도 SQLite 파일로 만든다.
  프로파일링 DB를 수정하거나 그 중간 집계를 모델의 원천 진실로 복사하지 않는다.
  ZIP·멤버 해시를 적재 전후 확인한다. 원본 CSV는 읽기 전용으로 연다.
- [ASM] 원본 프로모션 전행을 별도 promotion_record에 보존한다.
  프로파일 DB와 저장 공간이 중복되지만 모델의 독립 실행·직접 계보·추출물 검산이 단순해진다.
  공간 절약을 위한 외부 DB 연결/압축은 후속 최적화로 남긴다.

## 원본 적재·모델 검증 결과

{counts}

[OBS] [build_report.json](../results/model/build_report.json)의 전체 차단 규칙 통과:
검사 {len(report['checks'])}개, 위반 있는 차단 규칙 {sum(not c['passed'] and c['severity']=='block' for c in report['checks'])}개.
이 값은 모델 적재 검증이며 등록된 N00 실험의 결과나 계약 효과율이 아니다.
기준 데이터는 고정 ZIP 해시 `{report['archive_sha256']}`다.

[OBS] 모델 파일 크기 {report['model_bytes']:,} bytes,
SHA-256 `{report['model_sha256']}`.
입력·계약·프로토콜·코드 해시는 [model_manifest.json](../results/model/model_manifest.json),
실행 당시 코드 지문은 빌드 보고서에 기록한다. 실행 시간도 재현 준비용으로만 기록하며 성능 효과로 해석하지 않는다.

{validation_note}
초기 빌드 이후 검증 구현에서 선언 PK·기술 계보 UNIQUE 검사도 보강했다.
원본·모델 데이터·계약 의미는 그대로이며, 생성 당시 코드와 최신 검사 코드 지문은 각 보고서에 구분한다.

```mermaid
erDiagram
    source_file ||--o{{ fact_transaction : lineage
    source_file ||--o{{ dim_product : lineage
    source_file ||--o{{ promotion_record : lineage
    dim_product ||--o{{ fact_transaction : product
    dim_product ||--o{{ promotion_record : product
    promotion_key ||--o{{ fact_transaction : exact_key_lookup
    promotion_key |o--o{{ promotion_record : relevant_raw_variants
```

위 마지막 관계는 전체 거래에 관측된 키에 대한 논리 조회다.
promotion_record에는 거래에 나타나지 않은 프로모션 키도 남아 있으므로,
전체 원본 프로모션을 promotion_key로 향하는 필수 외래키로 강제하지 않는다 [ASM].

## Grain·식별자·유효 조인

| 대상 | 키와 조건 [DOC/OBS/ASM] |
|---|---|
| fact_transaction | 기술 PK `(SOURCE_FILE_ID,SOURCE_LINE)`. BASKET_ID+PRODUCT_ID는 이 입력 버전의 관측 후보 키 검사이며 영구 사업 PK로 선언하지 않음 |
| dim_product | PRODUCT_ID는 가이드의 식별자와 관측 유일성을 근거로 PK. 기술 계보도 유일하게 유지 |
| promotion_record | 기술 PK만 선언. PRODUCT_ID+STORE_ID+WEEK_NO에 유일성 제약을 두지 않고 모든 display/mailer 변형 보존 |
| promotion_key | 전체 거래의 서로 다른 PRODUCT_ID+STORE_ID+WEEK_NO에 대해 한 행. 원본 미매칭 키도 기록 수 영·has_display NULL로 표현 |
| 거래 → 상품 | PRODUCT_ID, N:1. 미매칭은 행 삭제 대신 후보 전체 중지 |
| 거래 → promotion_key | 세 공통 키 모두 사용한 N:1 조회. transaction_with_promotion 뷰는 원천 거래당 한 행이어야 함 |
| promotion_key → promotion_record | 같은 세 키로 영 개 이상의 원본 관계. 직접 펼친 결과의 금액 합산은 거래 지표 계약이 허용하지 않음 |

원본 계보는 source_file.sha256과 SOURCE_LINE을 결합해 역추적한다.
SOURCE_LINE은 헤더를 포함한 물리 행 번호이며 입력 CSV의 여러 줄 레코드 여부도 적재 때 확인한다.
SOURCE_FILE_ID는 모델 안의 기술 번호이며 업무 식별자가 아니다 [ASM].
고유 행 수나 전체 합계만 같아도 다른 행의 누락/복제가 상쇄될 수 있어,
공통 뷰와 향후 소비 결과에는 계보별 다중도·누락·추가를 각각 검사한다.

## 프로모션의 다중성과 관측 불가 상태

[ASM] promotion_key는 원본 관계를 요약하는 조회 모델이다.
record_count는 해당 키의 원본 행 수, variant_count는 각 코드의 종류 수다.
has_display는 비영 진열 코드의 **기록 존재**이며 실제 상태의 정답·개인 노출을 뜻하지 않는다.
단일 코드를 임의 우선순위로 선택하지 않고 원래 변형은 promotion_record에서 조회한다.

| 원본 연결 | has_display | promotion_state | 해석 |
|---|---|---|---|
| 일치 기록 없음 | NULL | unmatched | 미상; 진열 없음으로 치환 금지 |
| 기록은 있고 display가 모두 영 코드 | 영 | matched_zero_only | 제공 기록의 진열 없음 코드 |
| 유효한 비영 display 기록 존재 | 참 | matched_display | 해당 기록 존재; 영/비영 혼합도 원본 변형 유지 |

거래 모집단을 줄이지 않고 거래 키로 요약 범위를 투영한다.
허용 도메인은 계약 JSON과 가이드 p.6에 명시하며 문자 코드도 그대로 보존한다.
요약을 원본 관계와 재대조하지만, 원본 내부에서 일관된 잘못된 속성 배정의 외부 진실까지 확인하지는 못한다 [INF].

## 금액·수량·Null·범위 정책

- [DOC] SALES_VALUE는 소매업체 수취액이다. ISO 통화 코드·세금·결제 승인/취소를 보충하지 않는다.
- [ASM] 금액 문자열은 원문 TEXT로 보존하고 별도 *_CENTS를 행별 HALF_EVEN으로 파생한다.
  원문을 반올림 값으로 덮어쓰거나 Float로 합산하지 않는다. 변환 정확도는 원문 재계산으로 검사한다.
- [ASM] 금액은 같은 의미·서로 겹치지 않는 거래 계보에서만 가산한다.
  관계 행으로 금액을 가중하거나 고객 부담 후보를 수취액에 같게 맞추지 않는다.
- [OBS/ASM] 영수량·영액·양수 RETAIL_DISC·공백 분류는 보존한다. 수량 나눗셈으로 가격을 계산하지 않는다.
  QUANTITY를 모든 상품에 대해 '개'로 합산하지 않는다. 알려지지 않은 단위 환산을 추가하지 않는다.
- [ASM] 필수 키/필드 Null·잘못된 타입·미지 프로모션 코드는 차단한다.
  소스가 바뀌면 먼저 버전·의미를 재검토한다. 고정판의 관측 범위는 일반 법칙과 분리해 일부 경고로 둔다.
- [OBS/ASM] TRANS_TIME은 정수 적재 시 앞자리 영 표시가 사라지지만 원문 ZIP과 물리 행으로 복원 가능하다.
  DAY/WEEK_NO의 정렬은 이 고정판 관측일 뿐 달력 시작일·요일·시간대를 부여하지 않는다.

## 필드 사전·타입·단위·가산성

계약 원본은 [common-v1.0.0.json](../contracts/common-v1.0.0.json),
물리 DDL은 [model_schema.sql](../sql/model_schema.sql)이다. 아래 표는 JSON에서 생성한다.
필수 Null 정책과 물리 타입 선택은 [ASM]; 원문 필드의 의미 근거는 [DOC]다.
단위 표의 code_or_identifier는 원문 코드/식별자 표현이라는 뜻이다.
DAY는 상대 일, WEEK_NO는 원본 주 번호, TRANS_TIME은 HHmm 인코딩이며 지속시간이나 달력 시각으로 합산하지 않는다.

{chr(10).join(fields)}

### 기술 메타데이터

source_file의 SOURCE_FILE_ID는 PK, member_path·sha256은 유일 필수 TEXT,
archive_sha256은 필수 TEXT, row_count·header_lines는 필수 INTEGER다.
member_path는 ZIP 내부 경로이며 row_count는 해당 멤버 전체 행 수다.
model_metadata의 key는 필수 TEXT PK, value는 필수 TEXT다.
계약 버전·계약/프로토콜/입력/코드 해시·빌드 시각을 보존한다.
이 기술 필드의 의미·단위·가산성 선택은 [ASM]이며 업무 지표로 집계하지 않는다.

## 실행 가능한 계약과 실패 처리

JSON에는 각 SQL 규칙의 심각도·증거 등급·의미가 있고,
[validate_model.sql](../sql/validate_model.sql)에 같은 ID의 실행 쿼리가 있다.
스키마/Null/타입·외래키·원천 행 수/계보 범위·금액 변환·요약 일관성·조회 계보/합계·파일 지문을 검사한다.
표의 failures는 해당 규칙의 위반 행/그룹/조건 수이며 서로 단위가 달라 합산 피해 규모로 해석하지 않는다.

{rules}

[ASM] block 위반은 후보 빌드/소비 실행을 중지한다. 마지막 유효 모델을 부분 적재로 덮어쓰지 않는다.
로컬 임시 DB에 적재·검증한 뒤 성공한 경우만 common.sqlite로 교체한다.
실패의 행/배치 위치는 `results/private/model_rejection.json`에 보존하고 원문은 ZIP에서 추적한다.
부분 후보 DB는 제거하며 결과 보고서에는 실패와 이전 유효 산출물 보존을 기록한다.
warn은 기록 후 원천을 그대로 유지하며 자동 삭제·대체·부호 반전을 하지 않는다.

`validate_join`은 일반 결과 관계뿐 아니라 계보별 다중도 ledger도 검증할 수 있다.
이는 큰 조인 결과를 펼치지 않고도 각 원천 행의 중복/누락을 확인하는 기능이며,
등록된 J01 오류 주입을 실행한 결과는 아니다.

## 지표 계약·호환성·변경 검증

[ASM] S1/P1은 같은 retailer_all 계열, C3는 retailer_display 계열,
고객 부담 후보는 별도 의미 계열이다.
`validate_metric_totals`는 호출자가 준 셀의 정수 센트·중복 그룹·같은 계열/범위의 분할 합계를 확인한다.
다른 지표 계열이나 다른 범위를 강제로 같게 만들지 않는다. NULL/blocked를 영으로 대체하지 않는다.
범위 ID는 입력 버전·금액 정책·필터를 묶어야 하며 호출자가 그 의미를 잘못 붙이는 문제를 자동 이해하지 못한다.
원천 그룹 모집합의 완전성·독립 오라클 대조는 비교 실행기의 소비 결과 검증으로 수행한다.

현재 버전의 변경 규칙은 계약 JSON compatibility를 따른다.
필수 필드 이름/타입·Grain·의미 변경은 major, 검토된 선택 Null 허용 필드 추가는 minor,
의미 변경 없는 수정은 patch다. 구조 검사에서 허용해도 계약/코드 지문과 리뷰 이력을 남겨야 한다.
입력 ZIP 해시 변경은 구조 호환성과 별도로 차단하고 출처 및 원본 프로파일 재검토를 요구한다.
선택 열 추가·필수 열 이름 변경은 작은 소프트웨어 검사만 하며 별도 스키마 변경 실험으로 확대하지 않는다.
이번 계약은 canonical 입력만 허용한다. 비교 실험의 SYN overlay는 고정 프로토콜에 따른 별도 fixture 버전으로 명시해야 한다.
일반 입력 검사를 끄거나 원본을 새 값으로 교체하는 방식으로 M01을 만들지 않는다.

## 소프트웨어 검증·재현·한계

{test_text}
전체 이력은 [test_runs.jsonl](../results/model/test_runs.jsonl)에 보존했다.
초기 실행의 필수 열 이름 변경 테스트는 '누락 필수 열+추가 필수 열'을 동시에 세는 정상 동작을
하나만 예상해 실패했다. 정확한 수 대신 차단 여부를 확인하도록 수정했으며 그 실패도 삭제하지 않았다.
이 fixture는 [SYN] 소프트웨어 단위 검증이며 E2 시나리오/탐지율의 분모에 넣지 않는다.

```bash
# 원본 준비와 프로파일 재현
make reproduce
# 공통 모델 생성, 원본 검증, 문서 생성
make model
# 저장된 모델을 읽기 전용으로 다시 검증
make model-check
# 작은 소프트웨어 fixture 검증
make contract-test
make model-docs
```

기존 프로파일링 결과와 추출 CSV가 있으면 make reproduce를 반복하지 않고 make model부터 실행할 수 있다.
파일 지문이 다르면 자동 중단한다. 새 환경은 README의 고정 Python 환경을 사용한다.
원본·추출물·공통 DB·개별 원천 진단은 기존 .gitignore 규칙으로 제외한다.

남은 한계: 입력이 내부적으로 일관된 잘못된 속성을 담는 경우, 미정의 의미,
실제 노출/결제/쿠폰 귀속, 호출자가 거짓으로 붙인 지표/범위 라벨은 이 검증만으로 해결되지 않는다.
원본 자체의 프로모션 상태 진실을 확정하거나 운영 장애 예방률을 측정한 결과가 아니다.
소비자별 집계와 검증의 탐지 범위는 [실험 결과](06_results_and_validation.md)에 기록했다.
'''
    (ROOT/'docs/05_contract_and_model.md').write_text(doc.strip()+'\n',encoding='utf-8')
    print('Generated docs/05_contract_and_model.md from the validated common model build and contract')


if __name__=='__main__':
    main()
