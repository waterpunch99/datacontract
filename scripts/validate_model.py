"""Validate the built common model in read-only mode."""
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from otmc.contract import ContractViolation, load_contract, sha
from otmc.model import MODEL_PATH, open_model, save_json, verify_inputs
from otmc.validation import passed, validate_model


def main():
    started = time.monotonic()
    contract = load_contract()
    baseline = json.loads((ROOT/'research/baseline_evidence.json').read_text())
    verify_inputs(contract,baseline)
    manifest = json.loads((ROOT/'results/model/model_manifest.json').read_text())
    if sha(MODEL_PATH)!=manifest['model_sha256']:
        raise ContractViolation('Model bytes differ from the validated build artifact')
    with open_model() as con:
        checks = validate_model(con,baseline,contract)
    result = {'scope':'read-only common model validation',
              'contract_version':contract['version'],'checks':checks,'passed':passed(checks),
              'validation_code_hashes':{str(p.relative_to(ROOT)):sha(p) for p in [
                  Path(__file__),ROOT/'src/otmc/validation.py',ROOT/'src/otmc/contract.py',ROOT/'sql/validate_model.sql']},
              'seconds':round(time.monotonic()-started,3),'model_sha256':manifest['model_sha256']}
    save_json(ROOT/'results/model/validation_report.json',result)
    print(f"Model checks: {sum(c['passed'] for c in checks)}/{len(checks)} passed; experiments not run")
    if not result['passed']:
        raise SystemExit(1)


if __name__=='__main__':
    main()
