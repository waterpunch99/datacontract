# 재현성 및 실험 증거

입력은 SHA-256으로 고정한 dunnhumby ZIP이다. Python 3.14.4와 SQLite 3.46.1을 사용했고 그림은 Cairo와 DejaVu Sans로 출력했다. 원본 ZIP, 추출물, 데이터베이스, 개별 행 진단과 전 그룹 비교 CSV는 로컬에 보관한다. [원본과 이용 조건](00_sources.md) · [데이터 보관 정책](../data/README.md) · [전체 재현 명령](../report/FINAL_REPORT.md#reproduction)

| 재현 단위 | 근거 | 검증 경계 |
| --- | --- | --- |
| 원본 준비와 프로파일 | [ZIP 매니페스트](../results/profile/source_manifest.json) · [프로파일과 도메인 사전](01_data_profile.md) · [독립 검산](../results/profile/verification.json) | 원본 해시·CRC, 전체 행 수와 원문 금액을 대조한다. 공식 서버의 독립 체크섬은 확보하지 못했다. |
| 실험 등록 | [프로토콜](04_experiment_protocol.md) · [잠금 파일](../research/experiment_protocol_lock.json) · [기준 관측](../research/baseline_evidence.json) | 조인 증폭은 등록 전에 관측했다. 로컬 등록 해시에는 외부 시점 인증이 없다. |
| 공통 모델과 계약 | [모델 명세](05_contract_and_model.md) · [빌드 보고서](../results/model/build_report.json) · [읽기 전용 검증](../results/model/validation_report.json) · [테스트 이력](../results/model/test_runs.jsonl) | 원본 행과 계보, 금액 정밀도, 유효 조인, 차단·경고를 검증한다. 이전 코드의 빌드 지문은 해당 모델 결과와 함께 보존한다. |
| 실험 준비 | [비교 구현](04_execution_implementation.md) · [준비 매니페스트](../results/preparation/manifest.json) · [테스트 이력](../results/implementation/test_runs.jsonl) | 고정 표본과 M01 사본의 해시를 등록한다. 소형 합성 테스트는 E1·E2의 탐지 분모에 들어가지 않는다. |
| 전체 비교와 결과 검증 | [실행 선택](../results/analysis/run_selection.json) · [비교 보고서](06_results_and_validation.md) · [사후 검산](../results/analysis/validation.json) | 원본 데이터를 사용한 완료 실행은 `20261109T162719408588Z`다. 검산 전용 실행과 인덱스 문제로 중단한 비교도 보존한다. |
| 보고서와 그림 | [최종 보고서](../report/FINAL_REPORT.md) · [분석 매니페스트](../results/analysis/analysis_manifest.json) · [보고서 매니페스트](../results/portfolio/report_manifest.json) | 보고서 수치는 저장된 검증 결과에서 읽는다. README는 별도 템플릿에서 생성한다. |

## 고정 표본의 검토 출처

공개 검토 기록은 고정 표본 16개의 원문·계보·계산 점검을 설명하고, 원본 ZIP·등록 당시 프로토콜·표본·비공개 검토 파일의 SHA-256을 담는다. 공개 기록에서는 검토자 식별 정보를 가렸다. 별도의 독립적인 사람 검토나 제3자 시점 인증은 기록돼 있지 않다. ZIP/Python과 원천 SQL의 독립성은 구현 경로의 독립성을 뜻한다. [등록 검토 기록](../research/sample_review_attestation.json) · [오라클 검증](../results/experiments/20261109T162719408588Z/oracle_validation.json)

새 비교에서는 원문 표본을 검토한 뒤 입력·프로토콜·표본의 해시와 검토 주체 및 확인 범위를 검토 기록에 남긴다.

## 저장된 실행과 새 실행

저장된 비교의 사후 검산에는 그 실행에 등록된 ZIP과 작업 DB, 전 그룹 CSV 및 비공개 진단이 필요하다. 분석 산출물 검사에도 해당 로컬 CSV가 필요하다. 저장된 실행의 보고서 생성에는 버전 관리된 집계·매니페스트·템플릿을 사용한다. `check_portfolio.py`는 보고서에 더해 로컬 ZIP도 검증한다. [보고서 재생성](../report/FINAL_REPORT.md#reproduction)

새 실행의 모델·프로파일·분석은 `results/`의 현재 매니페스트를 갱신한다. 기존 증거와 대조할 때는 별도 작업 복사본에서 현재 프로토콜과 계약으로 모델을 다시 빌드하고 입력 준비를 새로 등록한다. 공개본의 파일 편집 이력과 과거 실행의 해시를 검증하는 조건은 변경 기록에 있다. [공개본 변경 이력](09_publication_changes.md)

이 연구는 고정 스냅샷과 제한된 합성 사례를 사용했다. 결제·노출·쿠폰 귀속의 실제 상태, 일반 운영에서의 장애 빈도와 효과, 새 환경의 실행 시간은 별개의 검증이 필요하다. 데이터 제공 조건과 공개하려는 집계물의 배포 범위는 게시 전에 확인해야 한다. [출처 원장](00_sources.md) · [최종 점검](07_final_checklist.md)
