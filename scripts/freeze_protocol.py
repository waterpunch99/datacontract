"""Register the comparison protocol once; reads existing evidence, runs no analysis."""
import csv
import hashlib
import json
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESEARCH = ROOT / 'research'


def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def read_json(path):
    return json.loads(path.read_text(encoding='utf-8'))


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')


def main():
    lock_path = RESEARCH / 'experiment_protocol_lock.json'
    baseline_path = RESEARCH / 'baseline_evidence.json'
    if lock_path.exists() or baseline_path.exists():
        raise SystemExit('Existing registration preserved. Amend with a new version; do not reseal v1.0.')
    profile = ROOT / 'results/profile'
    spec = read_json(RESEARCH / 'experiment_protocol.json')
    manifest = read_json(profile / 'source_manifest.json')
    if sha(ROOT / spec['input']['archive']) != spec['input']['sha256']:
        raise SystemExit('Pinned archive mismatch')
    if manifest['sha256'] != spec['input']['sha256']:
        raise SystemExit('Source evidence mismatch')
    verification = read_json(profile / 'verification.json')
    if not verification['passed'] or not all(c['passed'] for c in verification['checks']):
        raise SystemExit('Source profiling verification has not passed')

    evidence_names = ['transaction_overview', 'join_causal_exact_keys',
                      'join_causal_weight_check', 'causal_conflicting_attributes',
                      'redemption_join_ambiguity']
    observations = {}
    for name in evidence_names:
        with (profile / f'{name}.csv').open(newline='', encoding='utf-8') as f:
            observations[name] = {k: int(v) for k, v in next(csv.DictReader(f)).items()}
    tables = read_json(profile / 'table_profile.json')
    table_counts = {t['table']: t['rows'] for t in tables}
    evidence_paths = [profile / f'{name}.csv' for name in evidence_names]
    evidence_paths += [profile / name for name in [
        'table_profile.json', 'source_manifest.json', 'verification.json',
        'executed_queries.sql', 'query_log.json']]
    baseline = {
        'evidence': 'OBS',
        'meaning': 'Source profile evidence available before the comparison',
        'source_manifest': manifest,
        'table_rows': table_counts,
        'observations': observations,
        'phase1_verification_checks': len(verification['checks']),
        'original_evidence_hashes': {str(p.relative_to(ROOT)): sha(p) for p in evidence_paths},
        'hash_policy': 'Archival hashes; regenerated timings/logs may differ. Input pins and copied observations must agree.'
    }
    t = observations['transaction_overview']
    j = observations['join_causal_exact_keys']
    c = observations['causal_conflicting_attributes']
    d = lambda cents: f'{Decimal(cents)/100:,.2f}'
    md = '\n'.join([
        '| 실험 전에 확인한 기준 관측 [OBS] | 값 | 원 결과 |',
        '|---|---|---|',
        f"| 입력 버전 | `{manifest['sha256']}` | source_manifest.json |",
        f"| 입력 ZIP / 데이터 행 | {manifest['bytes']:,} bytes / 거래 {t['rows']:,}, 프로모션 {table_counts['causal_data']:,}행 | manifest / table_profile.json |",
        f"| 거래 관측 범위 | DAY {t['min_day']}–{t['max_day']}, WEEK_NO {t['min_week']}–{t['max_week']}, 가구 {t['households']:,}, 상품 {t['products']:,} | transaction_overview.csv |",
        f"| 기존 진단 수취액 / 직접 조인 합계 | {d(t['retailer_cents'])} / {d(j['joined_retailer_cents'])} dollars | transaction_overview / join_causal_exact_keys.csv |",
        f"| 직접 조인 추가 행 / 금액 | {j['joined_rows']-t['rows']:,}행 / {d(j['joined_retailer_cents']-t['retailer_cents'])} dollars | 동일 결과 차이 |",
        f"| 프로모션 공통 키의 복수 속성 | {c['duplicate_keys']:,}키 | causal_conflicting_attributes.csv |",
        f"| 기존 독립 검산 | {baseline['phase1_verification_checks']}검사 통과 | verification.json |",
        '',
        '위 숫자는 `scripts/freeze_protocol.py`가 기존 파일에서 복사·렌더링한 값이다.',
        '원 결과의 경로·등록 시 해시와 복사 값은 [기존 증거 고정본](../research/baseline_evidence.json)에 있다.',
        '기준 관측은 전체 원본 프로파일에 한정하며 C3·A/B/C·주입 결과는 별도의 실행에서 계산한다.'
    ])
    doc = ROOT / 'docs/04_experiment_protocol.md'
    text = doc.read_text(encoding='utf-8')
    before, tail = text.split('<!-- BASELINE_START -->', 1)
    _, after = tail.split('<!-- BASELINE_END -->', 1)
    doc.write_text(before + '<!-- BASELINE_START -->\n' + md + '\n<!-- BASELINE_END -->' + after,
                   encoding='utf-8')
    write_json(baseline_path, baseline)
    frozen = [doc, RESEARCH / 'experiment_protocol.json', baseline_path]
    lock = {
        'protocol_id': spec['protocol_id'],
        'original_sealed_at_utc': datetime.now(timezone.utc).isoformat(),
        'registration': 'local SHA-256 registration; no external timestamp certification',
        'known_data_policy': 'Source profiling observations were known before the design registration; this was an exploratory study',
        'frozen_files': {str(p.relative_to(ROOT)): sha(p) for p in frozen},
        'experiments_executed': False,
        'amendment_policy': 'Keep this version; record a new version and disclosed prior results for design changes.'
    }
    write_json(lock_path, lock)
    print(f"Sealed {spec['protocol_id']} at {lock['original_sealed_at_utc']}; experiments not run")


if __name__ == '__main__':
    main()
