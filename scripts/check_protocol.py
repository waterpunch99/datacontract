"""Check local design integrity and source identity, without running experiments."""
import csv
import hashlib
import json
import re
import shutil
import tempfile
from datetime import datetime, timezone
from pathlib import Path

import render_docs

ROOT = Path(__file__).resolve().parents[1]


def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def frozen_file_checks(root, lock):
    return [{'check': f'frozen:{name}', 'passed': (root/name).is_file() and sha(root/name)==expected}
            for name, expected in lock['frozen_files'].items()]


def main():
    load = lambda name: json.loads((ROOT/name).read_text(encoding='utf-8'))
    lock = load('research/experiment_protocol_lock.json')
    spec = load('research/experiment_protocol.json')
    base = load('research/baseline_evidence.json')
    checks = frozen_file_checks(ROOT, lock)

    def check(name, passed):
        checks.append({'check': name, 'passed': bool(passed)})

    check('protocol_id', lock['protocol_id']==spec['protocol_id'])
    check('original_zip_sha256', sha(ROOT/spec['input']['archive'])==spec['input']['sha256'])
    check('baseline_source_pin', base['source_manifest']['sha256']==spec['input']['sha256'])
    check('no_period_or_sample_filter', all(spec['input'][k] is None for k in ['date_filter','household_filter','row_filter']))
    check('four_comparison_paths', [v['id'] for v in spec['variants']]==['A_direct','A_exists','B','C'])
    check('frozen_scenario_list', [v['id'] for v in spec['e2_cases']]==['N00','J01','M01'])
    check('exact_cent_tolerance', spec['money']['absolute_tolerance_cents']==0)
    check('required_frozen_files', set(lock['frozen_files']) == {
        'docs/04_experiment_protocol.md', 'research/experiment_protocol.json',
        'research/baseline_evidence.json'})
    check('no_experiment_claim_at_registration', lock['experiments_executed'] is False)

    current = load('results/profile/table_profile.json')
    check('same_full_table_populations', {t['table']:t['rows'] for t in current}==base['table_rows'])
    for name, expected in base['observations'].items():
        with (ROOT/f'results/profile/{name}.csv').open(newline='', encoding='utf-8') as f:
            actual = {k:int(v) for k,v in next(csv.DictReader(f)).items()}
        check(f'known_baseline:{name}', actual==expected)

    # Prove that the integrity checker notices a change in a disposable copy.
    with tempfile.TemporaryDirectory(prefix='otmc-protocol-check-') as tmp:
        probe = Path(tmp)
        for name in lock['frozen_files']:
            dest = probe/name
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes((ROOT/name).read_bytes())
        check('unchanged_copy_accepted', all(c['passed'] for c in frozen_file_checks(probe, lock)))
        changed = 'docs/04_experiment_protocol.md'
        with (probe/changed).open('a', encoding='utf-8') as f:
            f.write('\nDisposable integrity probe.\n')
        probe_checks = frozen_file_checks(probe, lock)
        check('modified_copy_detected', [c['check'] for c in probe_checks if not c['passed']]==[f'frozen:{changed}'])

        # Regenerate with and without an existing README to check ownership at the CLI's entry point.
        saved_root, saved_out = render_docs.ROOT, render_docs.OUT
        protected = ['README.md', 'docs/03_experiment_scope.md',
                     'docs/08_reproducibility.md', 'docs/04_experiment_protocol.md']
        try:
            render_docs.ROOT = probe
            render_docs.OUT = probe/'results/profile'
            shutil.copytree(ROOT/'results/profile', render_docs.OUT)
            (probe/'data').mkdir()
            for name in ['Makefile', 'requirements.txt', '.python-version']:
                shutil.copyfile(ROOT/name, probe/name)
            for name in protected:
                shutil.copyfile(ROOT/name, probe/name)
            before = {name: sha(probe/name) for name in protected}
            render_docs.main()
            for name in protected:
                check(f'renderer_preserves:{name}', sha(probe/name) == before[name])
            (probe/'README.md').unlink()
            render_docs.main()
            check('renderer_leaves_missing_readme_to_report_renderer', not (probe/'README.md').exists())
            check('renderer_writes_profiling_docs', all((probe/name).is_file() for name in [
                'docs/01_data_profile.md', 'data/README.md', 'results/profile/summary.json']))
        finally:
            render_docs.ROOT, render_docs.OUT = saved_root, saved_out

    for name in ['README.md','DECISIONS.md','docs/02_consumer_requirements.md',
                 'docs/03_experiment_scope.md','docs/04_experiment_protocol.md',
                 'docs/08_reproducibility.md','docs/09_publication_changes.md']:
        path = ROOT/name
        missing = []
        for target in re.findall(r'\]\(([^)]+)\)', path.read_text(encoding='utf-8')):
            if '://' not in target and not target.startswith('#'):
                if not (path.parent/target.split('#')[0]).exists():
                    missing.append(target)
        check(f'local_links:{name}', not missing)
    result = {
        'scope': 'comparison protocol and profiling renderer integrity',
        'checked_at_utc': datetime.now(timezone.utc).isoformat(),
        'protocol_id': spec['protocol_id'],
        'validator_sha256': sha(Path(__file__)),
        'checks': checks,
        'passed': all(c['passed'] for c in checks)
    }
    target = ROOT/'results/protocol/integrity_check.json'
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(result, indent=2, ensure_ascii=False)+'\n', encoding='utf-8')
    print(f"Protocol integrity checks: {sum(c['passed'] for c in checks)}/{len(checks)} passed")
    if not result['passed']:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
