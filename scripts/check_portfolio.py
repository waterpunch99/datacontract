"""Final local portfolio integrity checks; no experiment rerun or publication."""
import json
import re
from pathlib import Path
from urllib.parse import unquote

from publication_integrity import MIGRATION_PATH
from render_report import ROOT,build,sha

OUT=ROOT/'results/portfolio'


def main():
    manifest=json.loads((OUT/'report_manifest.json').read_text())
    checks=[]
    def check(name,passed,**details):checks.append({'check':name,'passed':bool(passed),**details})
    for group in ['input_hashes','output_hashes']:
        for path,digest in manifest[group].items():
            check(group+':'+path,(ROOT/path).is_file() and sha(ROOT/path)==digest)
    migration=json.loads((ROOT/MIGRATION_PATH).read_text())
    registration=f"results/experiments/{manifest['run_id']}/run_manifest.json"
    historical=migration['historical_registrations']
    if registration in historical:
        check('historical_run_registration',sha(ROOT/registration)==historical[registration])
        analysis_path='results/analysis/analysis_manifest.json'
        if sha(ROOT/analysis_path)==historical[analysis_path]:
            for path,expected in historical.items():
                if path!=registration:
                    check('historical_registration:'+path,(ROOT/path).is_file() and sha(ROOT/path)==expected)
            for path,revision in migration['revised_files'].items():
                check('publication_revision:'+path,(ROOT/path).is_file() and sha(ROOT/path)==revision['after_sha256'])
    check('renderer_fingerprint',sha(ROOT/'scripts/render_report.py')==manifest['renderer_sha256'])
    documents,values,_=build(manifest['run_id'])
    for path,expected in documents.items():
        check('deterministic_render:'+path,(ROOT/path).read_text()==expected)
        check('resolved_values:'+path,not re.search(r'\{\{[a-z0-9_]+\}\}',expected))
    report=(ROOT/'report/FINAL_REPORT.md').read_text()
    check('ten_required_report_sections',re.findall(r'^## (\d+)\.',report,re.M)==[str(i) for i in range(1,11)])
    check('all_evidence_grades_present',all('['+s+']' in report for s in ['DOC','OBS','INF','ASM','SYN']))
    check('no_new_experiments_or_publication',manifest['external_publication'] is False and manifest['new_experiments_executed'] is False)
    # Check local targets and explicit fragment anchors, including image sources.
    for path in ['README.md','report/FINAL_REPORT.md','docs/08_reproducibility.md','docs/09_publication_changes.md','DECISIONS.md','data/README.md']:
        missing=[]
        for target in re.findall(r'!?\[[^\]]*\]\(([^)]+)\)',(ROOT/path).read_text()):
            if re.match(r'^[a-z]+:',target):continue
            parts=target.split('#',1);clean=unquote(parts[0])
            destination=(ROOT/path).parent/clean if clean else ROOT/path
            if not destination.exists():missing.append(target);continue
            if len(parts)>1 and parts[1] in ['job-fit','reproduction']:
                if 'id="'+parts[1]+'"' not in destination.read_text():missing.append(target)
        check('local_links:'+path,not missing,missing=missing)
    pin=json.loads((ROOT/'research/experiment_protocol.json').read_text())['input']
    check('original_ZIP_preserved',sha(ROOT/pin['archive'])==pin['sha256'])
    ignore=(ROOT/'.gitignore').read_text().splitlines()
    policies=['/data/raw/*','/data/extracted/','/data/work/','/results/private/','/results/experiments/*/*.csv']
    check('raw_private_large_exports_excluded_by_policy',all(p in ignore for p in policies),patterns=policies)
    # Publication candidates only. A size policy, not a statement about licensing.
    large=[]
    for folder in ['report','docs','research','contracts','src','scripts','tests','results']:
        for p in (ROOT/folder).rglob('*'):
            if not p.is_file() or 'results/private/' in str(p.relative_to(ROOT)):continue
            if p.suffix=='.csv' and p.parent.parent.name=='experiments':continue
            if p.stat().st_size>10*1024*1024:large.append(str(p.relative_to(ROOT)))
    check('no_large_unexcluded_public_candidates',not large,over_10_MiB=large,
          scope='local size audit; not Git tracking or publication authorization')
    for name in ['e1_errors','e1_weekly','e2_detection']:
        path=ROOT/'results/analysis/figures'/name
        check('standalone_figure:'+name,path.with_suffix('.png').read_bytes().startswith(b'\x89PNG\r\n\x1a\n')
              and '<svg' in path.with_suffix('.svg').read_text())
    check('all_saved_post_run_checks_passed',json.loads((ROOT/'results/analysis/validation.json').read_text())['passed'])
    result={'run_id':manifest['run_id'],'scope':'public documentation, source and artifact integrity',
            'checker_sha256':sha(Path(__file__)),'checks':checks,'passed':all(c['passed'] for c in checks),
            'remaining_limits':['No independently matched official-server ZIP checksum',
                'Public publication rights unresolved; no external publication performed',
                'No clean-machine rerun or independent human source-sample certification']}
    (OUT/'final_checks.json').write_text(json.dumps(result,indent=2,ensure_ascii=False)+'\n')
    _checklist(result)
    print('Portfolio integrity checks:',sum(c['passed'] for c in checks),'/',len(checks))
    for row in checks:
        if not row['passed']:print(row)
    raise SystemExit(0 if result['passed'] else 1)


def _checklist(result):
    text=f'''# 최종 재현성·품질 점검

이 문서는 `python3 scripts/check_portfolio.py`가 생성한다.
선택 실행 `{result['run_id']}`, 문서/지문/링크/원본 보존 검사 {len(result['checks'])}개,
통과 {sum(c['passed'] for c in result['checks'])}개. [전체 판정](../results/portfolio/final_checks.json).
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
'''
    (ROOT/'docs/07_final_checklist.md').write_text(text,encoding='utf-8')


if __name__=='__main__':main()
