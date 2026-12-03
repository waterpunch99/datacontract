"""Render implementation/preparation facts, never comparative outcomes."""
import json
import sys
from pathlib import Path
from datetime import datetime, timezone, timedelta

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from otmc_experiments.io import PREPARATION, code_hashes, digest, load
from publication_integrity import PublicationIntegrity


def table(headers,rows):
    esc = lambda value:str(value).replace('|','\\|').replace('\n',' ')
    return '\n'.join(['| '+' | '.join(headers)+' |','| '+' | '.join('---' for _ in headers)+' |']+
                     ['| '+' | '.join(esc(v) for v in row)+' |' for row in rows])


def main():
    prep = load(PREPARATION)
    integrity = PublicationIntegrity(ROOT, PREPARATION)
    current_paths = code_hashes().keys()
    if (prep['code_hashes'].keys() != current_paths
            or any(not integrity.match(path, expected) for path, expected in prep['code_hashes'].items())):
        raise SystemExit('Implementation changed after preparation; preserve history and prepare again')
    tests = load(ROOT/'results/implementation/unit_tests.json')
    if not tests['passed']:
        raise SystemExit('Do not render an implementation-ready claim with failing tests')
    plan = load(ROOT/'results/implementation/execution_plan.json')
    if plan['preparation_sha256'] != digest(PREPARATION) or plan['code_hashes'] != prep['code_hashes']:
        raise SystemExit('Execution plan does not match the preparation manifest')
    spec = load(ROOT/'research/experiment_protocol.json')
    rows = [(s,f'{n:,}') for s,n in prep['sample_candidate_counts'].items()]
    changed = prep['files'].get('changed_causal_csv')
    fixture = ('M01의 적격 쌍이 없어 불성립/NA로 준비했다.' if changed is None else
               f"[SYN/OBS 생성] 실제 준비된 M01 쌍 {prep['M01']['pairs']:,}개, payload 변경 행 {changed['changed_rows']:,}개. "
               f"별도 CSV {changed['bytes']:,} bytes, SHA-256 `{changed['sha256']}`.")
    output_table = table(['소비자','지표','Grain'],[(o['consumer'],o['metric'],o['grain']) for o in spec['primary_outputs']])
    date = datetime.fromisoformat(prep['created_at_utc']).astimezone(timezone(timedelta(hours=9))).date().isoformat()
    doc = f'''
# 비교 실험 구현과 입력 준비

입력 준비 기록일 {date}. `src/otmc_experiments/`, `sql/experiments/`와 준비·실행 스크립트는 [고정 프로토콜](04_experiment_protocol.md)을 구현한다.
이 문서는 실행기 구현, 원본 기반 입력 준비, 소프트웨어 검사 결과를 다룬다.
전체 E1/E2 판정은 [결과 보고서](06_results_and_validation.md)에 있다.

모든 관측 숫자는 `scripts/render_experiment_docs.py`가
[준비 manifest](../results/preparation/manifest.json)와 [소프트웨어 검사](../results/implementation/unit_tests.json)에서 생성한다.
[ASM] 정책은 고정 프로토콜, [OBS] 원본/실행 관측, [SYN] 사본 변경/소프트웨어 fixture로 구분한다.

## 준비 산출물과 검사

- [OBS] 원본 ZIP·프로파일 DB·공통 모델의 해시를 확인하고 실제 입력을 읽어 고정 규칙의 표본/사본을 준비했다.
  원본과 canonical 모델은 변경하지 않았다. 읽기 전용 main DB에서 임시 키 집합만 만들었다.
- [OBS] 준비 ID `{prep['prepare_id']}`. 코드·SQL·계약·소스 해시는 준비 manifest에 기록했다.
  그 이후 코드나 입력/사본이 바뀌면 실행 계획 검사가 중단된다. 이전 준비 manifest는 history에 보존한다.
- [SYN 소프트웨어] 단위/통합 검사 {tests['tests_run']}개, 실패 {tests['failures']}개, 오류 {tests['errors']}개, 최종 통과.
  초기/후속 실행 기록은 [test_runs.jsonl](../results/implementation/test_runs.jsonl)에 남겼다.
  통합 검사는 작은 합성 ZIP·DB·출력을 임시 폴더에만 만들고 원본 전체 실행으로 간주하지 않는다.
- 기본 CLI는 [실행 계획](../results/implementation/execution_plan.json)만 기록한다.
  이 계획의 비교 실행 결과 존재 여부는 `{plan['comparison_results_exist']}`다.

## A/B/C의 구현 경계

| 경로 | 실제 입력·규칙 [ASM] | 코드/쿼리 |
|---|---|---|
| A_direct | 원천 스테이징. 매출은 무프로모션 조인, 상품은 원천 상품 N:1 조회. 프로모션만 세 키 직접 LEFT JOIN | a_direct.sql |
| A_exists | 같은 원천 매출·상품 규칙. 프로모션은 독립 EXISTS로 자격 판정 후 원천 행당 한 번 합산 | a_exists.sql |
| B | 공유 거래 사실·상품·기록 존재 요약 사용 | b.sql |
| C | B와 **같은 후보 객체**를 계산한 뒤 공통 계약·그룹 모집합·분할 합계·계보 검사. 실패하면 금액 NULL/blocked | runtime.c_gate |

A에 불필요한 프로모션 조인을 추가하지 않았고, 안전한 A_exists를 유지했다.
C는 B 후보의 해시를 보존하며 값을 고치지 않는다.
같은 의미의 전체 수취액/상품 분할 합계는 모델 내부 사실과 대조하지만 외부 오라클을 C에 주입하지 않는다.
합계/행 수가 같아도 누락·복제된 계보가 있는지 따로 검사한다.

{output_table}

지표 의미·금액 정책·전체 기간은 고정 프로토콜을 따른다. 수취액은 원문 dollar의 행별 HALF_EVEN 센트이며,
고객 결제 승인액으로 바꾸지 않는다. 실제 진열/개인 노출의 진실도 주장하지 않는다.
모든 관측 주를 유지하고 자격 집합이 빈 C3 주도 영 합계와 미매칭 범위를 함께 출력한다.

## 독립 오라클과 결과 모집합

O1은 ZIP의 거래 CSV를 스캔해 필요한 키 집합을 만들고 원본 프로모션 전행을 스캔한 뒤,
거래 CSV를 다시 읽어 Python Decimal.quantize와 네이티브 키 맵으로 집계한다.
공통 모델·금액 변환·진열 판정 함수를 import하지 않는다. 원문 Decimal 합계와 센트 합계도 별도로 남긴다.
O2는 원천 스테이징의 무프로모션/EXISTS SQL로 계산하며 B/C 테이블이나 O1 키 맵을 읽지 않는다.
공유 직렬화 어댑터는 SQL 값을 결과 형식으로 옮길 뿐 금액/자격을 계산하지 않는다.

전체 실행 시 O1/O2의 셀 금액·그룹 키뿐 아니라 포함 원천 행/매칭 범위도 대조한다.
불일치하면 특정 구현을 정답으로 선택하지 않고 해당 실행을 실패/미승격으로 남긴다.
결과 그룹은 원천 주/상품 집합으로 고정하며 누락·추가 그룹을 기록한다.
C의 내부 일관성 검사는 의미 라벨이나 외부 실제 상태의 진실까지 보장하지 않는다.

## 등록된 주입과 입력 버전 [SYN]

| 사례 | 구현·예정 평가 |
|---|---|
| N00 | canonical B/C 결과 재사용. 정상 복수 속성·영수량·양수 소매 할인·다른 지표 의미를 한 정상 사례 안에서 검사 |
| J01 | 공유 키별 관계 조인에서 STORE_ID만 누락. 키별 다중도 ledger로 같은 결과를 계산하고 원천 계보당 가중치를 검사 |
| M01 | 거래가 있고 원본 causal 행이 단일인 비영/영 display 키를 고정 해시 순위로 짝지어 display+mailer 전체 교환 |

{fixture}
이 숫자는 **주입 파일을 만든 규모**이며 탐지율·장애·금액 효과가 아니다.
시드·상한·순위 규칙은 고정 프로토콜에서 읽는다. 판매액·오차·탐지 여부를 보고 쌍을 선택하지 않는다.
원래 적격 집합·선택 정보는 private overlay, 공개 manifest에는 건수와 해시만 남긴다.

M01은 실제 별도 CSV 사본을 만들고, 전체 행 수·원래 키·물리 행 위치를 보존한다.
변경된 payload 외의 원문 바이트는 그대로 복사한다. 원본 ZIP/추출 CSV는 덮어쓰지 않는다.
비교 실행기는 canonical 모델을 해당 run의 별도 SQLite로 복사하고 등록된 payload/요약만 갱신한다.
원본 데이터의 실제 결함으로 표현하지 않는다.

[experiment-input-v1.0.0.json](../contracts/experiment-input-v1.0.0.json)은 이 **실험 입력 버전**의 명시적 허용 정책이다.
base ZIP·원래 causal 멤버·코드·overlay·사본 해시·전체 행 수·선택 정책을 확인한다.
source_file의 causal 경로/해시만 사본 버전에 맞게 기대값을 바꾸고 공통 계약의 나머지 검사는 유지한다.
이는 canonical 입력 해시를 일반적으로 완화하는 기능이 아니다. 미등록 입력 버전은 계속 차단한다.

특히 M01은 '등록된 입력 안의 잘못된 배정'을 모사한다.
canonical 모드라면 원본과 다른 해시 자체를 차단할 수 있지만, 이 실험은 사전에 명시한 SYN 사본을 입력으로 받아
키/참조/계보/코드가 일관돼도 원래 의미 배정까지 알아낼 수 있는지를 본다.
이 조건을 숨긴 일반 보안 우회·운영 장애 미탐률로 확대하지 않는다.
M01을 놓치게 만들기 위해 필요한 공통 검사를 제거하지 않았고, 예상 밖 탐지도 결과로 남길 구현이다.

J01의 weighted 결과는 소형 fixture에서 실제 펼친 조인의 행 수/합계와 대조했다.
실제 전체 입력에서의 다중도 위반 성립·차단 여부는 전체 비교의 저장 결과에서 판단한다.
사례가 불성립하면 NA로 남기며 금액 효과가 큰 다른 사례로 교체하지 않는다.

## 고정 표본·원문 역추적 준비

{table(['층','실제 원본 후보 행 수 [OBS]'],rows)}

[OBS] 층별 해시 순위 선택을 합친 고유 표본은 {prep['selected_unique_samples']}개다.
층이 겹치면 계보를 중복 저장하지 않고 선택 라벨을 모두 남긴다.
원천 물리 행·원문 거래·연결 프로모션 목록은 `results/private/preparation/`에만 둔다.
준비 시점의 표본 해시는 `{prep['sample_trace_digest']}`, 준비 매니페스트는 원문 검토가 필요한 상태를 기록한다.

`--oracles-only`는 독립 ZIP 스캔으로 이 표본을 다시 구성해 준비된 원문/코드/자격과 대조한다.
그다음 private sample_review.md의 원문 금액·센트·수량·할인 부호·진열 코드·미매칭을 실제로 점검한다.
검토 후 별도의 검토 기록 파일에 입력/프로토콜/표본 해시·검토 수·reviewer·status를 기록한다.
검토 기록에는 검토 주체와 범위를 밝히고 행 값이나 가구 ID는 넣지 않는다. 저장된 실행의 검토 기록은 [등록 검토 기록](../research/sample_review_attestation.json)에 있다. 이는 검토 이력이며 제3자의 시점/진실 인증이 아니다.
같은 입력으로 재현한 trace 해시가 다르면 기존 검토를 재사용할 수 없다.
최종 실행은 이 검토 기록이 없거나 해시가 다르면 오라클/비교 계산 전에 중지한다.

## 결과·차단·탐지 분모의 구현

- 셀별 금액은 정수 센트, 상대 오차는 원천 기준 절댓값을 분모로 계산한다. 기준 영이면 상대 오차 NA.
- 비교 CSV에는 실험·사례·variant·OBS/SYN·게시 상태를 붙이고 후보 행/고유 계보·매칭 범위도 남긴다.
- 원천 오라클 셀 수를 그룹 분모로 유지한다. 누락/불일치 참조 그룹과 추가 그룹은 별도 계산한다.
  추가 그룹으로 분모를 늘리지 않는다. 차단·미관측 금액을 영 오차로 바꾸지 않는다.
- B와 C 검증 전 후보의 해시를 대조한다. C 차단 후 금액은 NULL이며 후보 정확성과 차단 효과를 분리한다.
- E2는 J01/M01을 넓은 양성, N00을 음성으로 TP/FN/FP/TN/NA를 보고한다.
  선언한 위반 J01만의 분모도 별도로 기록하며 M01을 넓은 표에서 숨기지 않는다.
- N00의 정상 데이터 거부는 원본 고유 계보 분모와 전체 차단 여부를 기록한다.
  정상 조건별 부분 검사를 독립 TN 사례로 부풀리지 않는다.
- 주·상품 셀은 독립 반복 실험이 아니므로 소비자/지표/Grain별로 요약한다.
  성공·실패·영 효과·예상 밖 탐지를 모두 유지하며 p값/운영 손실 추정은 만들지 않는다.

run_manifest는 실행 전에 코드/입력/정책 해시와 사례 목록을 기록한다.
원문 행은 private에만 보관하고 결과 그룹 키에서 원천 행으로 돌아가는 SQL 레시피도 남긴다.
실행 실패는 status.json에 남기고 부분 출력은 최종 결과로 승격하지 않는다.

## 재현 명령

```bash
# 소프트웨어 검사, 사본·표본 등록, 실행 계획
make experiment-test
make experiment-prepare
make experiment-plan
make implementation-docs
```

새 환경에서는 README대로 동일 ZIP을 준비하고 make reproduce, make model을 먼저 수행한다.
준비 후 실행 코드가 바뀌면 사본/코드 등록을 다시 만들고 기존 manifest 이력을 유지한다.

```bash
# 전체 입력의 독립 오라클과 비교 실행
make experiment-oracles
# 생성된 private 검산표를 실제 점검한 뒤 해시 결합 attestation 기록
make experiment-run REVIEW_ATTESTATION=results/private/review_attestation.json
```

기본 `python3 scripts/run_experiments.py`는 계획만 만든다. --execute/--oracles-only는 별도 명시 동작이다.
단일 스냅샷·빈번한 방문 가구 표본·원본 의미/권리 한계는 그대로 유지한다.
원본·사본·개별 행·실험 SQLite는 .gitignore로 제외하고 외부 게시하지 않는다.
'''
    (ROOT/'docs/04_execution_implementation.md').write_text(doc.strip()+'\n',encoding='utf-8')
    print('Generated comparison implementation and input preparation documentation')


if __name__=='__main__':
    main()
