"""Post-run explanatory check of the original E1 relation; not a new experiment."""
import hashlib
import json
import sqlite3
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]


def diagnose(run_id):
    selected=json.loads((ROOT/'results/analysis/validation.json').read_text())
    if not selected['passed'] or selected['run_id']!=run_id:raise ValueError('Matching post-run checks must pass first')
    sql=ROOT/'sql/e1_diagnostics.sql'
    con=sqlite3.connect('file:'+str(ROOT/'data/work/common.sqlite')+'?mode=ro',uri=True)
    con.row_factory=sqlite3.Row
    row=dict(con.execute(sql.read_text()).fetchone());con.close()
    out={'evidence':'OBS; explanatory diagnostic of E1 zero effect, not an additional hypothesis',
         'run_id':selected['run_id'],'sql':'sql/e1_diagnostics.sql',
         'sql_sha256':hashlib.sha256(sql.read_bytes()).hexdigest(),'values':row}
    (ROOT/'results/analysis/e1_diagnostics.json').write_text(json.dumps(out,indent=2)+'\n')
    return out


if __name__=='__main__':
    run_id=json.loads((ROOT/'results/analysis/validation.json').read_text())['run_id']
    print(json.dumps(diagnose(run_id),indent=2))
