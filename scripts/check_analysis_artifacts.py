"""Check saved comparison artifact fingerprints and links without re-running data."""
import csv
import hashlib
import json
import re
from pathlib import Path

from publication_integrity import PublicationIntegrity

ROOT=Path(__file__).resolve().parents[1]


def main():
    manifest_path=ROOT/'results/analysis/analysis_manifest.json'
    manifest=json.loads(manifest_path.read_text())
    integrity=PublicationIntegrity(ROOT, manifest_path)
    checks=[]
    def add(name,passed,**details):
        checks.append({'check':name,'passed':bool(passed),**details})
    for section in ['source_result_hashes','analysis_code_hashes','figure_hashes','result_hashes','environment_config_hashes']:
        for path,digest in manifest[section].items():
            match=integrity.match(path,digest)
            add(section+':'+integrity.current_path(path),match is not None,match=match)
    for path,digest in json.loads((ROOT/'research/experiment_protocol_lock.json').read_text())['frozen_files'].items():
        add('frozen:'+path,hashlib.sha256((ROOT/path).read_bytes()).hexdigest()==digest)
    for path in ['README.md','docs/08_reproducibility.md','DECISIONS.md','docs/06_results_and_validation.md','data/README.md']:
        text=(ROOT/path).read_text();missing=[]
        for target in re.findall(r'!?\[[^\]]*\]\(([^)]+)\)',text):
            if re.match(r'^[a-z]+:',target) or target.startswith('#'):continue
            clean=target.split('#',1)[0]
            if clean and not (ROOT/path).parent.joinpath(clean).exists():missing.append(target)
        add('local_links:'+path,not missing,missing=missing)
    counts={}
    for name in ['e1_total_errors.csv','e1_group_validation.csv','weekly_data.csv','e2_amounts.csv','e2_detection.csv']:
        with (ROOT/'results/analysis'/name).open() as f:
            counts[name]=sum(1 for _ in csv.DictReader(f))
    add('expected_analysis_populations',counts=={'e1_total_errors.csv':8,'e1_group_validation.csv':24,
        'weekly_data.csv':102,'e2_amounts.csv':8,'e2_detection.csv':3},row_counts=counts)
    for file in ['results/analysis/analysis_tests.json','results/implementation/unit_tests.json',
                 'results/model/unit_tests.json','results/protocol/integrity_check.json','results/analysis/validation.json']:
        add('passing_validation:'+file,json.loads((ROOT/file).read_text())['passed'])
    audit={'run_id':manifest['selected_run_id'],
           'scope':'final artifact hashes, local links, output populations and saved validation checks; not hypothesis tests',
           'checker_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
           'checks':checks,'passed':all(c['passed'] for c in checks)}
    (ROOT/'results/analysis/artifact_audit.json').write_text(json.dumps(audit,indent=2,ensure_ascii=False)+'\n')
    print('Final artifact audit:',sum(c['passed'] for c in checks),'/',len(checks))
    for check in checks:
        if not check['passed']:print(check)
    raise SystemExit(0 if audit['passed'] else 1)


if __name__=='__main__':main()
