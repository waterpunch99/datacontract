# 최종 재현성·품질 점검

이 문서는 `python3 scripts/check_portfolio.py`가 생성한다.
선택 실행 `20261109T162719408588Z`, 문서/지문/링크/원본 보존 검사 90개,
통과 90개. [전체 판정](../results/portfolio/final_checks.json).
이 검사 수는 연구의 실험 분모가 아니다.

| 요구 | 상태와 근거 |
|---|---|
| 외부 URL·제목·접근일·사용 위치 | [최종 출처 원장](../research/source_references.json), 동봉 가이드의 멤버 해시는 source_manifest |
| 원본 파일·크기·체크섬·범위·건수 | [원본 manifest](../results/profile/source_manifest.json), 최종 점검에서 ZIP 해시 재확인 |
| 원본·개별 행·DB·사본·대용량 파일 | .gitignore 정책과 공개 후보 파일 크기를 점검했다. |
| 환경 고정·단계별 명령 | [README](../README.md), [전체 재현](../report/FINAL_REPORT.md#reproduction), Python/시스템 버전 파일 |
| 독립 검산 | [실험 후속 검산](../results/analysis/validation.json), ZIP/Python·원천 SQL 합의·고정 표본 |
| 문서 수치 자동 생성·지문 | [보고서 manifest](../results/portfolio/report_manifest.json), 값/표·결정적 재생성 확인 |
| 정상 지표 차이·위험·주입 구분 | 최종 보고서에 근거 등급·영 효과·차단 NULL·미탐·분모 명시 |
| 실패/반례 보존 | 안전한 A 동률·C3 영 효과·M01 미탐·중단 시도와 실행기 수정 기록 유지 |
| 가설/데이터의 사후 변경 방지 | 고정 프로토콜과 실행 코드 지문, 공개본 해시 이력 확인 |
| 이용 조건과 공식 체크섬 | 집계물의 게시 권한과 공식 서버의 독립 체크섬은 확인이 필요하다. [출처 원장](00_sources.md) |
| 새 환경의 전체 실행 | 기존 전체 실행의 증거와 현재 문서 재생성 결과를 보존한다. 별도 머신의 전체 실행은 검증 범위 밖에 있다. |

최종 보고서는 [FINAL_REPORT.md](../report/FINAL_REPORT.md), [재현성 기록](08_reproducibility.md)과 [공개본 변경 이력](09_publication_changes.md)에서 근거를 확인할 수 있다.
자료가 없는 결제/노출 사실을 만들거나 불확실한 권리를 완료로 바꾸지 않았다.
