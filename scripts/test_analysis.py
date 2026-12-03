"""Test result analysis and figure generation on software fixtures."""
import json
import unittest
from datetime import datetime,timezone
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
if __name__=='__main__':
    suite=unittest.defaultTestLoader.discover(str(ROOT/'tests'),pattern='test_analysis.py')
    result=unittest.TextTestRunner(verbosity=2).run(suite)
    record={'scope':'publication software fixtures only, not E1/E2 detection evidence',
            'executed_at_utc':datetime.now(timezone.utc).isoformat(),
            'tests_run':result.testsRun,'failures':len(result.failures),'errors':len(result.errors),
            'passed':result.wasSuccessful()}
    directory=ROOT/'results/analysis';directory.mkdir(parents=True,exist_ok=True)
    (directory/'analysis_tests.json').write_text(json.dumps(record,indent=2)+'\n')
    with (directory/'analysis_test_runs.jsonl').open('a') as f:f.write(json.dumps(record)+'\n')
    raise SystemExit(0 if result.wasSuccessful() else 1)
