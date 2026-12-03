"""Serialization/provenance only. No model or oracle arithmetic."""
import csv
import hashlib
import json
import re
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PROTOCOL = ROOT/'research/experiment_protocol.json'
PREPARATION = ROOT/'results/preparation/manifest.json'


def load(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def save(path,value):
    path = Path(path)
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')


def digest(path):
    with Path(path).open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()


def object_digest(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()).hexdigest()


def code_hashes():
    paths = [*sorted((ROOT/'src/otmc_experiments').glob('*.py')),
             *sorted((ROOT/'src/otmc').glob('*.py')),
             *sorted((ROOT/'sql/experiments').glob('*.sql')),
             ROOT/'sql/validate_model.sql',ROOT/'contracts/common-v1.0.0.json',
             ROOT/'contracts/experiment-input-v1.0.0.json',
             ROOT/'scripts/prepare_experiments.py',ROOT/'scripts/run_experiments.py']
    return {str(p.relative_to(ROOT)):digest(p) for p in paths}


def connect_readonly(path):
    con = sqlite3.connect(f'file:{Path(path)}?mode=ro',uri=True)
    con.row_factory = sqlite3.Row
    con.execute('PRAGMA cache_size=-200000')
    return con


def sql_sections(path):
    parts = re.split(r'-- @name (\w+)\s*\n',Path(path).read_text())
    return {parts[i]:parts[i+1].strip() for i in range(1,len(parts),2)}


def sorted_cells(cells):
    return sorted(cells,key=cell_key)


def cell_key(cell):
    return tuple(str(cell[k]) for k in ['consumer','metric','grain','group_key'])


def write_csv(path,rows):
    rows = list(rows)
    Path(path).parent.mkdir(parents=True,exist_ok=True)
    if not rows:
        raise ValueError('No rows to serialize')
    with Path(path).open('w',newline='',encoding='utf-8') as f:
        w = csv.DictWriter(f,fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def guards():
    """Verify canonical artifacts, without calculating experiment results."""
    spec = load(PROTOCOL)
    for name,wanted in load(ROOT/'research/experiment_protocol_lock.json')['frozen_files'].items():
        if digest(ROOT/name)!=wanted:
            raise ValueError('Frozen protocol changed: '+name)
    if digest(ROOT/spec['input']['archive'])!=spec['input']['sha256']:
        raise ValueError('Input archive version mismatch')
    model_manifest = load(ROOT/'results/model/model_manifest.json')
    protocol_sha = digest(PROTOCOL)
    if (model_manifest['protocol_sha256'] != protocol_sha
            or model_manifest['contract_sha256'] != digest(ROOT/'contracts/common-v1.0.0.json')):
        raise ValueError('Canonical model uses a different protocol or contract; rebuild the common model')
    if digest(ROOT/model_manifest['model_path'])!=model_manifest['model_sha256']:
        raise ValueError('Canonical model artifact mismatch')
    if not load(ROOT/'results/profile/verification.json')['passed']:
        raise ValueError('Source profiling verification has not passed')
    return {'archive_sha256':spec['input']['sha256'],
            'protocol_sha256':protocol_sha,
            'model_sha256':model_manifest['model_sha256'],
            'profile_sha256':digest(ROOT/'data/work/profile.sqlite')}
