# 공개본 변경 이력

E1·E2의 프로토콜과 실행 기록을 연결해 보고서의 수치를 검증할 수 있도록 공개본을 정리했다. 최초 등록 정보와 표본 검토 범위는 재현성 문서에서 확인할 수 있다. [재현성 및 실험 증거](08_reproducibility.md)

| 변경 영역 | 이유 |
| --- | --- |
| `docs/03_experiment_scope.md`, `docs/04_experiment_protocol.md`, `DECISIONS.md` | 예비 관측, 설계 선택의 근거와 통제 조건을 명시했다. |
| `data/README.md`, `docs/00–08`, `scripts/render_*`, `scripts/analyze_results.py` | 각 명령이 담당하는 산출물을 명시했다. 프로파일과 비교 결과의 생성기가 README를 덮어쓰던 경로를 제거했다. |
| `research/experiment_protocol*.json`, `research/baseline_evidence.json`, `contracts/common-v1.0.0.json`, `scripts/freeze_protocol.py`, `scripts/author_contract.py` | 등록 전에 관측한 사실과 최초 등록 시각을 유지하며, 편집된 파일의 현재 해시를 명시했다. |
| `report/templates/FINAL_REPORT.md`, `report/FINAL_REPORT.md`, `scripts/publication_integrity.py`, `results/portfolio/` | 과거 실행 매니페스트와 수치 증거를 보존했다. 보고서와 문서 무결성 기록에 공개본 해시를 반영했다. |
| `results/experiments/*/status.json`, `results/analysis/run_selection.json` | 완료 상태의 표기를 실행기와 통일하고 중단 사유에 조회 문제를 기록했다. 경과 시간은 저장된 실행 기록을 사용한다. |
| `results/analysis/`, 프로토콜·출처 파일, 분석 스크립트·테스트·SQL | 파일의 역할을 이름에 드러내고 문서와 실행 경로에 반영했다. |

## SHA-256 확인 방법

[변경 매니페스트](../research/publication_migration.json)는 기준 Git 커밋, 과거 등록 파일의 SHA-256, 기존 검증에서 참조하던 변경 파일의 편집 전후 해시를 기록한다. 과거 등록의 해시는 실제 실행 당시 값이다. 예를 들어 프로토콜 편집 전 SHA-256은 `0c1b3bbdcf34f56c787a8dbf6b70bbb547b0c8478d767822389f8a666f47b077`이며, 현재 공개본 해시는 잠금 파일의 `frozen_files`에서 확인할 수 있다. [프로토콜 잠금 파일](../research/experiment_protocol_lock.json)

검증기는 과거 등록 파일의 해시가 일치하면 `renamed_paths`에 기록된 현재 경로를 찾아 원래 바이트 또는 등록된 공개본의 해시를 검사한다. 새 실행에서는 현재 경로와 계약·프로토콜·코드의 해시를 직접 등록하고 검사한다. 해시 기록에는 외부 시점 인증이 없다.

기준 커밋이 있는 Git 복제본에서는 `git show <baseline_commit>:<이전 경로> | sha256sum`과 `sha256sum <현재 경로>`로 기록된 편집 전후 지문을 비교할 수 있다. 원본 데이터 및 집계물 게시 권한과 공개할 Git 이력의 범위는 게시 전에 결정해야 한다.

## 공개본 검증 기록

- 소프트웨어 테스트 46개, 원본 프로파일 검산 61개, 프로토콜·문서 생성 경로 검사 33개가 통과했다.
- 별도 작업 복사본에서 원본 전체 모델을 다시 빌드했다. 빌드 검증과 읽기 전용 재검증은 각각 43개가 통과했다. 모델의 테이블별 행 수, M01 사본·오버레이·고정 원문 표본의 SHA-256은 기존 결과와 일치했다.
- 완료 실행의 사후 검산 119개가 통과했다. 다시 생성한 분석 CSV 5개와 PNG·SVG 6개의 SHA-256과 보고서의 모든 데이터 값은 기존 기록과 일치했다. README도 바이트 단위로 일치했다.
- 저장 산출물 검사 66개, 공개본 보고서 검사 81개가 통과했다. Git 메타데이터나 로컬 원본이 없는 작업 복사본에서도 저장 집계로 README와 보고서를 다시 생성했다.
- 원본 데이터로 새로운 전체 E1·E2 비교를 실행한 이력은 이번 편집 기록에 추가하지 않았다. 새 비교에 이전 프로토콜의 검토 기록을 건네면 오라클 실행 전 차단되는 것을 확인했다. 새 비교에는 현재 프로토콜에 연결된 실제 표본 검토가 필요하다.
