"""Analyze verified comparison results and render tables and figures."""
import argparse
import csv
import hashlib
import json
import platform
import sqlite3
import sys
from datetime import datetime
from decimal import Decimal, localcontext
from pathlib import Path

from analysis_plots import detection_figure, error_bars, weekly_plot
from diagnose_e1 import diagnose

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'results/analysis'


def load(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def save(path,value):
    Path(path).parent.mkdir(parents=True,exist_ok=True)
    Path(path).write_text(json.dumps(value,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')


def sha(path):
    with Path(path).open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()


def money(value):
    return 'NA / blocked' if value is None else f'{Decimal(value)/100:,.2f}'


def percent(a,b):
    if b==0 or a is None:return 'NA'
    with localcontext() as ctx:
        ctx.prec=50
        return f'{Decimal(a)*100/abs(Decimal(b)):.6f}%'


def md_table(headers,rows):
    esc=lambda v:str(v).replace('|','\\|').replace('\n',' ')
    return '\n'.join(['| '+' | '.join(headers)+' |','| '+' | '.join('---' for _ in headers)+' |']+
                     ['| '+' | '.join(esc(v) for v in row)+' |' for row in rows])


def write_csv(path,rows):
    with Path(path).open('w',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)


def selected_rows(path):
    out=[]
    with Path(path).open(newline='',encoding='utf-8') as f:
        for row in csv.DictReader(f):
            if row['grain']=='all' or row['consumer']=='promotion' and row['grain']=='WEEK_NO':
                for field in ['estimate_cents','oracle_cents','error_cents','candidate_row_count','candidate_unique_rows','scope_rows','matched_rows','unmatched_rows']:
                    row[field]=None if row[field]=='' else int(row[field])
                out.append(row)
    return out


def all_metric(rows,consumer,metric):
    return next(r for r in rows if (r['consumer'],r['metric'],r['grain'])==(consumer,metric,'all'))


def main(run_id):
    run=ROOT/'results/experiments'/run_id
    status=load(run/'status.json'); registration=load(run/'run_manifest.json')
    validation=load(OUT/'validation.json')
    if not status.get('comparisons_executed') or not validation['passed'] or validation['run_id']!=run_id:
        raise ValueError('Only an explicitly selected executed and verified run can be analyzed')
    oracle=load(run/'oracle_validation.json')
    diagnostic=diagnose(run_id)
    detection=load(run/'E2_detection.json')
    normal=load(run/'N00_normal_controls.json')
    variants=['A_direct','A_exists','B','C']
    cells={v:selected_rows(run/f'E1_{v}.csv') for v in variants}
    summaries={v:load(run/f'E1_{v}_summary.json') for v in variants}
    metric_rows=[]
    accuracy={}
    for v in variants:
        accuracy[v]=all(s['mismatched_or_missing_reference_groups']==0 and s['extra_candidate_groups']==0 and s['blocked_reference_groups']==0 for s in summaries[v])
        for metric in ['S1','C3']:
            r=all_metric(cells[v],'promotion',metric)
            metric_rows.append({'experiment':'E1','evidence':'OBS query reproduction',
              'variant':v,'consumer':'promotion','metric':metric,'grain':'all',
              'oracle_cents':r['oracle_cents'],'estimate_cents':r['estimate_cents'],
              'error_cents':r['error_cents'],'publication_status':r['publication_status'],
              'reference_denominator_cents':abs(r['oracle_cents']),
              'original_transaction_rows':oracle['row_counts']['transaction'],
              'zip_sha256':registration['source_guards']['archive_sha256']})
    write_csv(OUT/'e1_total_errors.csv',metric_rows)
    slices=[]
    for v,groups in summaries.items():
        slices.extend({'variant':v,**s} for s in groups)
    write_csv(OUT/'e1_group_validation.csv',slices)
    direct=all_metric(cells['A_direct'],'promotion','S1')
    c3direct=all_metric(cells['A_direct'],'promotion','C3')
    baseline_s1=direct['oracle_cents'];baseline_c3=c3direct['oracle_cents']
    private_oracle=load(ROOT/'results/private/runs'/run_id/'oracle_o1.json')
    reference_weeks={r['group_key']:r for r in private_oracle['cells'] if r['consumer']=='promotion' and r['metric']=='C3' and r['grain']=='WEEK_NO'}
    weekly=[]
    for row in cells['A_direct']:
        if row['metric']=='C3' and row['grain']=='WEEK_NO':
            ref=reference_weeks[row['group_key']]
            with localcontext() as ctx:
                ctx.prec=50
                coverage=str(Decimal(ref['matched_rows'])/ref['scope_rows'])
            weekly.append({'WEEK_NO':int(row['group_key']),'oracle_c3_cents':row['oracle_cents'],
               'a_direct_error_cents':row['error_cents'],'scope_rows':ref['scope_rows'],
               'matched_rows':ref['matched_rows'],'unmatched_rows':ref['unmatched_rows'],
               'coverage_fraction':coverage,'evidence':'OBS','zip_sha256':registration['source_guards']['archive_sha256']})
    weekly.sort(key=lambda r:r['WEEK_NO']);write_csv(OUT/'weekly_data.csv',weekly)
    e2=[]
    for name in ['J01','M01']:
        for v in ['B','C']:
            path=run/f'E2_{name}_{v}.csv'
            if not path.exists():continue
            for metric in ['S1','C3']:
                r=all_metric(selected_rows(path),'promotion',metric)
                e2.append({'experiment':'E2','evidence':'SYN','case':name,'variant':v,'metric':metric,
                    'estimate_cents':r['estimate_cents'],'original_oracle_cents':r['oracle_cents'],
                    'error_cents':r['error_cents'],'publication_status':r['publication_status'],
                    'candidate_row_count':r['candidate_row_count'],'candidate_unique_rows':r['candidate_unique_rows']})
    write_csv(OUT/'e2_amounts.csv',e2)
    write_csv(OUT/'e2_detection.csv',detection['rows'])
    h1_preserved=all(accuracy[v] for v in ['A_exists','B','C'])
    h1='conditional_support_only' if h1_preserved and not accuracy['A_direct'] else 'no_observed_improvement' if h1_preserved else 'not_satisfied_investigate'
    cases={r['case']:r for r in detection['rows']}
    h2=(cases['J01']['valid'] and cases['J01']['detected'] and not cases['N00']['detected'])
    summary={'run_id':run_id,'data_version':registration['source_guards']['archive_sha256'],
       'evidence':'OBS for E1 and validation; SYN for E2 controlled changes',
       'oracle_cells':oracle['cells'],'row_counts':oracle['row_counts'],'manual_samples':oracle['samples'],
       'e1':{'all_primary_cells_match':accuracy,'retailer_receipts_cents':baseline_s1,
             'display_recorded_receipts_cents':baseline_c3,
             'direct_promotion_S1_error_cents':direct['error_cents'],'direct_C3_error_cents':c3direct['error_cents'],
             'H1_condition':h1,'safe_independent_A_improvement_cents':0 if accuracy['A_exists'] and accuracy['B'] else None},
       'e2':{'detection':detection,'H2_declared_detection_and_clean_condition':bool(h2),
             'M01_blind_spot_observed':cases['M01']['valid'] and not cases['M01']['detected'],
             'normal_data_rejected_rows':normal['rejected_original_lineage_rows'],
             'normal_data_denominator':normal['original_lineage_denominator']},
       'post_run_checks':len(validation['checks']),'post_run_passed':validation['passed'],
       'explanatory_E1_diagnostic':diagnostic['values'],
       'hypothesis_scope':'deterministic fixed snapshot/rules; join fanout was known from source profiling; no population/causal inference'}
    save(OUT/'summary.json',summary)
    metadata={'rows':oracle['row_counts']['transaction'],'zip_sha256':summary['data_version']}
    env=error_bars(OUT/'figures/e1_errors',metric_rows,metadata)
    weekly_plot(OUT/'figures/e1_weekly',weekly,metadata)
    detection_figure(OUT/'figures/e2_detection',detection,metadata)
    env.update(python=sys.version,sqlite=sqlite3.sqlite_version,platform=platform.platform(),
               numeric_rule='integer cents/Decimal; floating coordinates only in the plotting backend')
    save(OUT/'analysis_environment.json',env)
    # Keep all attempts in the selection record.
    attempts=[]
    for p in sorted((ROOT/'results/experiments').glob('*/run_manifest.json')):
        r=load(p);s=load(p.parent/'status.json') if (p.parent/'status.json').exists() else {'status':'in_progress_or_interrupted'}
        comparison_status = 'comparison_complete' if s.get('comparisons_executed') else s['status']
        attempts.append({'run_id':r['run_id'],'mode':r['mode'],'status':comparison_status,'selected':r['run_id']==run_id})
    registered=datetime.fromisoformat(registration['registered_at_utc']).timestamp()
    selection_path=OUT/'run_selection.json'
    previous=load(selection_path) if selection_path.exists() else {}
    same_run=previous.get('selected_run')==run_id
    elapsed=(previous['elapsed_seconds_from_file_metadata'] if same_run
             else round((run/'status.json').stat().st_mtime-registered,3))
    reason=previous['reason'] if same_run else 'explicitly selected verified comparison; prior attempts retained'
    save(selection_path,{'selected_run':run_id,'reason':reason,
                                 'elapsed_seconds_from_file_metadata':elapsed,
                                 'timing_limitation':'status file mtime minus registration; approximate preparation guidance only, not performance evaluation',
                                 'attempts':attempts})
    _write_doc(run_id,summary,metric_rows,summaries,e2,detection,normal,weekly,attempts,validation)
    sources = [*sorted(run.glob('*.json')), *sorted(run.glob('*.csv'))]
    historical_review = ROOT/'research/sample_review_attestation.json'
    if historical_review.is_file() and load(historical_review) == status.get('manual_review_attestation'):
        sources.append(historical_review)
    save(OUT/'analysis_manifest.json',{'selected_run_id':run_id,'run_manifest_sha256':sha(run/'run_manifest.json'),
       'source_result_hashes':{str(p.relative_to(ROOT)):sha(p) for p in sources},
       'analysis_code_hashes':{str(p.relative_to(ROOT)):sha(p) for p in [Path(__file__),ROOT/'scripts/verify_results.py', ROOT/'scripts/publication_integrity.py',ROOT/'scripts/analysis_plots.py',ROOT/'scripts/diagnose_e1.py',ROOT/'sql/e1_diagnostics.sql']},
       'figure_hashes':{str(p.relative_to(ROOT)):sha(p) for p in sorted((OUT/'figures').glob('*'))},
       'result_hashes':{str(p.relative_to(ROOT)):sha(p) for p in [*sorted(OUT.glob('*.csv')),OUT/'summary.json',OUT/'validation.json',OUT/'e1_diagnostics.json',OUT/'analysis_environment.json',ROOT/'docs/06_results_and_validation.md']},
       'environment_config_hashes':{str(p.relative_to(ROOT)):sha(p) for p in [ROOT/'.python-version',ROOT/'requirements.txt',ROOT/'requirements-system.txt',ROOT/'Makefile']},
       'external_publication':False})
    print('Generated comparison CSV/JSON, Cairo SVG/PNG figures and docs/06_results_and_validation.md')


def _write_doc(run_id,s,totals,summaries,e2,detection,normal,weekly,attempts,validation):
    url=f'../results/experiments/{run_id}/'
    labels = {'oracles_agree_manual_review_pending': '오라클 합의·원문 검토 전',
              'interrupted_not_promoted': '실행 중단·결과 미채택',
              'comparison_complete': '비교 완료'}
    total_table=md_table(['경로','같은 지표','기준 $','추정 $','오차 $','상태'],[
        (r['variant'],r['metric'],money(r['oracle_cents']),money(r['estimate_cents']),money(r['error_cents']),r['publication_status']) for r in totals])
    group_table=md_table(['경로','소비자/지표/Grain','기준 그룹','불일치/누락','추가','차단'],[
        (v,f"{r['consumer']}/{r['metric']}/{r['grain']}",f"{r['oracle_group_denominator']:,}",
          r['mismatched_or_missing_reference_groups'],r['extra_candidate_groups'],r['blocked_reference_groups'])
        for v,rows in summaries.items() for r in rows])
    e2_table=md_table(['사례 [SYN]','경로','지표','원본 기준 $','사본/오류 후보 $','편차 $','상태'],[
        (r['case'],r['variant'],r['metric'],money(r['original_oracle_cents']),money(r['estimate_cents']),money(r['error_cents']),r['publication_status']) for r in e2])
    detection_rows=md_table(['사례','근거','진실 라벨','선언 범위','탐지','판정'],[
        (r['case'],'OBS+ASM' if r['case']=='N00' else 'SYN',r['truth'],'covered' if r['covered'] else 'control' if r['case']=='N00' else 'outside',r['detected'],r['classification']) for r in detection['rows']])
    matched=sum(r['matched_rows'] for r in weekly);scope=sum(r['scope_rows'] for r in weekly)
    direct=s['e1']['direct_promotion_S1_error_cents'];c3=s['e1']['direct_C3_error_cents']
    conclusion=('B/C와 안전한 A_exists가 모든 같은 지표 셀에서 원천 기준과 일치했다. 직접 관계 조인의 오차 조건에서는 공통 사실 설계가 보존에 기여했지만, 안전한 독립 구현보다 수치가 개선되지는 않았다.'
       if s['e1']['H1_condition']=='conditional_support_only' else
       '모든 안전 경로의 기준 일치를 확인했지만 수치 개선은 관측되지 않았다.' if s['e1']['H1_condition']=='no_observed_improvement' else
       '사전 고정한 보존 조건을 모두 만족하지 못했다. 이를 실패로 남기고 정합성/구현 원인을 조사해야 한다.')
    c3_note=('C3 전체 오차도 영이었다. 관계 행 증가가 모든 조건부 지표의 금액 오류를 뜻하지 않는 반례다. 전체/주별 표를 함께 확인한다.'
             if c3==0 else f'C3 전체에서도 {money(c3)}달러의 편차가 관측됐다. 이 값은 진열 기록 조건의 같은 지표 비교이며 전체 수취액과 C3의 정상적인 정의 차이가 아니다.')
    m=next(r for r in detection['rows'] if r['case']=='M01')
    m_note=('M01은 검증을 통과했지만 원본 배정과 다른 source payload를 담았다. 선언된 내부 정합성만으로 원래 배정의 진실을 확인하지 못한 사례다.'
            if m['valid'] and not m['detected'] else 'M01은 탐지됐다. 사전 예상한 이 사례의 사각지대는 기각하며 검사 사유를 함께 읽어야 한다.' if m['valid'] else
            'M01이 불성립해 NA로 남겼다. 다른 주입으로 교체하지 않았으며 이 사례의 탐지 효과를 주장하지 않는다.')
    diag=s['explanatory_E1_diagnostic']
    fidelity=next(c for c in validation['checks'] if c['check']=='M01_actual_payload_and_membership_change')
    doc=f'''
# 비교 실험 결과와 검증

표와 그림은 `scripts/analyze_results.py --run-id {run_id}`가 저장된 실행 결과에서 생성한다.
선택 실행은 [{run_id}]({url}run_manifest.json), 데이터 버전은 SHA-256 `{s['data_version']}`다.
평가 기준은 [고정 프로토콜](04_experiment_protocol.md)을 따른다.

## 확인한 결과와 주장 범위

[OBS] {conclusion}
[OBS] 프로모션 소비자의 동일 S1은 A_direct에서 {money(direct)}달러의 오차
({percent(direct,s['e1']['retailer_receipts_cents'])}, 분모는 원천 수취액)를 보였다.
[OBS] {c3_note}
원본 프로파일에서 조인 증폭을 먼저 관측했고, 이 실험에서는 고정된 비교 규칙으로 같은 현상을 재현했다.

[SYN] {m_note}
C는 선언된 위반을 탐지해 게시를 차단한다. 차단한 결과의 금액은 NULL로 남긴다.

[ASM/OBS/SYN] 사전 H1의 조건부 판정은 `{s['e1']['H1_condition']}`,
H2의 선언 위반 탐지·정상 통과 조건 충족은 `{s['e2']['H2_declared_detection_and_clean_condition']}`,
고정 M01의 사각지대 관측은 `{s['e2']['M01_blind_spot_observed']}`다.
가설 원문·반증 조건은 [고정 프로토콜](04_experiment_protocol.md), 기계 판정은 [summary.json](../results/analysis/summary.json)에 연결한다.

## 자료·오라클·표본

- [OBS] 거래 {s['row_counts']['transaction']:,}행, 프로모션 {s['row_counts']['causal']:,}행 전체 사용.
  기간·가구·매장·원천 행을 사후 필터링하지 않았다.
- [OBS] ZIP/Python O1과 원천 SQL O2가 {s['oracle_cells']:,}셀의 금액·키·행/매칭 수에서 일치했다.
  [oracle_validation.json]({url}oracle_validation.json). B 출력이나 공통 변환 함수를 정답으로 복사하지 않았다.
- [OBS] 실행 기록은 고정 표본 {s['manual_samples']}개의 원문 검토와 해시를 포함한다.
  [실행별 검토 기록]({url}status.json) · [보관 및 기존 검토의 출처](08_reproducibility.md)
- [ASM] 행별 HALF_EVEN 센트, 정수 센트의 영 허용 오차. 원문 Decimal 합계·잔차는 오라클 결과에 별도 보존했다.
  소매업체 수취액과 고객 결제 승인액은 다르며 실제 결제/환불 원장은 없다 [DOC/INF].
  출처·가이드 위치는 [00_sources.md](00_sources.md), 지표 의미는 [소비자 요구](02_consumer_requirements.md)에 있다.
  원문 단위는 dollar이며 ISO 통화 코드를 추가로 가정하지 않는다.

## E1 — 같은 지표의 비교

{total_table}

근거: [e1_total_errors.csv](../results/analysis/e1_total_errors.csv),
원 셀은 해당 실행의 E1_*.csv, 전체 그룹 검사는 [e1_group_validation.csv](../results/analysis/e1_group_validation.csv).
서로 다른 S1/C3 기준값의 차이는 의미/필터의 정상 차이다.

![E1 동일 지표 금액 오차](../results/analysis/figures/e1_errors.png)

그림 단위는 원문 dollar, 비교 기준은 독립 O1/O2, 비교 범위는 같은 전체 원천 거래다.
원천 전체 수취액 대비 오차가 작다는 점도 함께 보고하며 업체의 피해 금액으로 해석하지 않는다.
[SVG](../results/analysis/figures/e1_errors.svg) · [그림 데이터](../results/analysis/e1_total_errors.csv).

### 모든 그룹과 정상적인 영 효과

{group_table}

분모는 원천 오라클의 고정 그룹 집합이다. 누락/불일치와 추가 그룹을 별도 기록했다.
주·상품 셀은 같은 거래를 겹쳐 포함하므로 독립 표본처럼 합쳐 유의성/예방률을 계산하지 않는다.
안전한 A_exists와 B/C의 동률도 그대로 남긴다. C의 정상 입력 수치가 B보다 더 좋아야 한다고 요구하지 않는다.

[OBS] 영 효과의 사후 설명 진단: 복수 관계에 연결된 거래 {diag['multiple_relation_transaction_rows']:,}행에서
S1은 {diag['extra_S1_join_rows']:,}행·{money(diag['extra_S1_cents'])}달러가 늘었지만,
각 키의 비영 display 기록 수 최댓값은 {diag['max_qualified_records_per_multiple_key']}개였다.
비영 display가 복수인 거래는 {diag['multiple_qualified_source_rows']:,}행,
C3 추가 합계는 {money(diag['extra_C3_cents'])}달러다.
따라서 이번 자료에서는 C3 필터가 관계 중복을 다시 더하지 않았다 [INF].
이는 새 사전 가설이 아니라 영 결과를 설명하는 E1 진단이다.
[원문 SQL](../sql/e1_diagnostics.sql) · [진단 결과](../results/analysis/e1_diagnostics.json).

## 프로모션 관측 범위

[OBS] 프로모션 공통 키 매칭 거래는 {matched:,}/{scope:,}행 ({percent(matched,scope)}),
미매칭은 {scope-matched:,}행이다. 이는 원본 관계의 범위이며 실제 노출/활동 없음과 동일하지 않다.

![주별 C3 오차와 매칭 범위](../results/analysis/figures/e1_weekly.png)

주별 분모는 해당 WEEK_NO의 원천 거래 행 수다. 회색은 매칭 기록이 없는 구간으로,
C3의 영 합계를 실제 프로모션 부재로 단정하지 않는다.
[SVG](../results/analysis/figures/e1_weekly.svg) · [주별 데이터](../results/analysis/weekly_data.csv).

## E2 — 통제 주입과 C의 탐지/차단

{e2_table}

근거: [e2_amounts.csv](../results/analysis/e2_amounts.csv).
J01은 STORE_ID 누락, M01은 사전에 허용한 입력 사본의 payload 배정 교환이다 [SYN].
M01 편차는 원본 O1 기준과 비교한 값이며, 바뀐 입력에 대한 계산 자체가 잘못됐다는 뜻과 구분한다.
금액 편차가 상쇄되더라도 manifest가 증명하는 배정 변경 사례를 제거하지 않는다.
C의 blocked/NA는 금액 영·오차 영이 아니다. 사전 후보(B, 검증 비활성)와 C의 차단 상태를 별도로 읽는다.

{detection_rows}

분모: 고정 유효 주입 {detection['positive_denominator']}사례, 정상 {detection['negative_denominator']}사례,
선언 위반 범위의 양성 {detection['covered_positive_denominator']}사례다.
TP/FN/FP/TN/NA는 [E2_detection.json]({url}E2_detection.json)의 시나리오 단위이며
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
| [OBS] 정상 차이 | 수취액 {money(normal['retailer_cents'])}달러와 고객 부담 후보 {money(normal['customer_burden_candidate_cents'])}달러 | 제조사 쿠폰 관점 차이. 부담 후보는 실결제 오라클이 아님 |
| [OBS] 정상 차이 | 전체 S1과 진열 기록 조건 C3 | 같은 값으로 강제하지 않음 |
| [OBS] 원본 예외 보존 | 영수량 {normal['zero_quantity_rows']:,}행, 양수 소매 할인 {normal['positive_retail_discount_rows']:,}행 | 원인 미확정; 자동 삭제·부호 수정 없음 |
| [SYN] 통제 위반 | J01·M01 | 원본의 실제 장애/오류 발생 빈도로 표현하지 않음 |
| [OBS] 구현 실패 | 첫 전체 시도의 비인덱스 계보 조회 | 중단/미승격 보존. 데이터 의미·기간·시드 변경 없이 임시 PK 인덱스 표현으로 수정 |

정상 데이터 거부는 {normal['rejected_original_lineage_rows']:,}/{normal['original_lineage_denominator']:,}원천 계보,
전체 차단 여부 `{normal['whole_run_blocked']}`다. 이 원천 행들은 독립 정상 사례가 아니며 N00은 한 시나리오다.
정상 조건별 부분 검사를 여러 TN 사례로 부풀리지 않았다.

## 독립 재검산·계보·주입 충실도

[OBS] [validation.json](../results/analysis/validation.json)의 후속 검사 {len(validation['checks'])}개가 통과했다.
별도 코드가 결과 CSV 오차·비율·그룹 분모·분할 합계를 재계산했다.
실제 고정 원천 표본에서 J01의 가중 연산을 직접 펼친 조인과 대조했다.
M01은 사본 전체 바이트 차이가 등록된 payload 행에만 있는지, 원래 키/행 수를 보존했는지,
모델의 거래/상품 전행이 같은지, 실제 배정/진열 플래그가 바뀌었는지를 검산했다.
[OBS/SYN] M01의 배정/플래그 변경 키 {fidelity['changed_keys']:,}개가 원천 거래 {fidelity['affected_transaction_rows']:,}행에 연결된다.
결과 선택은 가설 성공을 요구하지 않으며 기계적 일치/출처/산식 검증과 가설 해석을 분리했다.
개별 계보와 원문은 `results/private/runs/`의 검산표·lineage_recipes.json으로 역추적한다.

### 실행 이력과 불완전 시도

{md_table(['실행 ID','모드','상태','이번 결과 선택'],[(a['run_id'],a['mode'],labels.get(a['status'],a['status']),a['selected']) for a in attempts])}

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
run_id='{run_id}'
python3 scripts/verify_results.py --run-id "$run_id"
python3 scripts/analyze_results.py --run-id "$run_id"
make analysis-test
make protocol-check
python3 scripts/check_analysis_artifacts.py
```

현재 선택은 `{run_id}`이며 [run_selection.json](../results/analysis/run_selection.json)에 선택 이유와 모든 시도를 기록했다.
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
'''
    (ROOT/'docs/06_results_and_validation.md').write_text(doc.strip()+'\n',encoding='utf-8')


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--run-id',required=True)
    main(parser.parse_args().run_id)
