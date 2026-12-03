"""Run reproducible software-fixture tests, not the E1/E2 experiments."""
import json
import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))

if __name__=='__main__':
    suite = unittest.defaultTestLoader.discover(str(ROOT/'tests'),pattern='test_contract.py')
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    target = ROOT/'results/model/unit_tests.json'
    target.parent.mkdir(parents=True,exist_ok=True)
    history = ROOT/'results/model/test_runs.jsonl'
    if target.exists() and not history.exists():
        previous = json.loads(target.read_text())
        previous['note'] = 'Initial run retained: required-column rename correctly yielded two violations; test incorrectly expected one.'
        history.write_text(json.dumps(previous)+'\n',encoding='utf-8')
    report = {
        'scope':'synthetic common contract software fixtures',
        'executed_at_utc':datetime.now(timezone.utc).isoformat(),
        'tests_run':result.testsRun,'failures':len(result.failures),'errors':len(result.errors),
        'passed':result.wasSuccessful()}
    target.write_text(json.dumps(report,indent=2)+'\n')
    with history.open('a',encoding='utf-8') as f:
        f.write(json.dumps(report)+'\n')
    raise SystemExit(0 if result.wasSuccessful() else 1)
