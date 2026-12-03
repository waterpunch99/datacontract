# 데이터 보관과 재현 입력

- `raw/`: 해시가 고정된 원본 ZIP. 원본은 읽기만 한다. Git에 넣지 않는다.
- `extracted/`: ZIP 멤버를 그대로 풀어 놓은 재생성 가능 파일. Git 제외.
- `work/`: 전행 프로파일링 SQLite·공통 모델 SQLite·임시 PDF 텍스트·실행 로그. Git 제외.
- `../results/private/`: 개별 원천 행 진단. 원본 배포와 같은 주의가 필요하므로 Git 제외.
- `work/experiment-input/`: 등록된 SYN CSV 사본. 원본과 분리하고 Git 제외.
- `../results/private/preparation/`: 고정 원천 표본·payload 교환 목록. 실제 행 값이 있으므로 Git 제외.
- `../results/profile/`: 집계/체크섬/실행 SQL. 게시 가능 권한까지 자동으로 인정하지 않는다.

입력: `raw/dunnhumby_The-Complete-Journey.zip`. 134,716,463 bytes.
SHA-256: `5e0a3d72fe8562fe0ab995f70fb58b74359e8ec4bbccd1521e2b137da0558f9a`.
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
