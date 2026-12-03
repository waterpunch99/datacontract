"""Run comparison software tests on small fixtures."""
import json
import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))

if __name__=='__main__':
    suite = unittest.defaultTestLoader.discover(str(ROOT/'tests'),pattern='test_experiments.py')
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    report = {'scope':'synthetic comparison software fixtures',
              'executed_at_utc':datetime.now(timezone.utc).isoformat(),
              'tests_run':result.testsRun,'failures':len(result.failures),'errors':len(result.errors),
              'passed':result.wasSuccessful()}
    directory = ROOT/'results/implementation'
    directory.mkdir(parents=True,exist_ok=True)
    (directory/'unit_tests.json').write_text(json.dumps(report,indent=2)+'\n')
    with (directory/'test_runs.jsonl').open('a') as f:
        f.write(json.dumps(report)+'\n')
    raise SystemExit(0 if result.wasSuccessful() else 1)
