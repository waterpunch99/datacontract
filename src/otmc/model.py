"""Build a self-contained SQLite common model from pinned, unmodified CSVs."""
import csv
import itertools
import json
import os
import sqlite3
import time
from datetime import datetime, timezone
from pathlib import Path

from .contract import ROOT, CONTRACT_PATH, MONEY, ContractViolation, load_contract, sha, to_cents
from .validation import passed, validate_model

MODEL_PATH = ROOT/'data/work/common.sqlite'


def save_json(path,value):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(value,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')


def open_model(path=MODEL_PATH):
    con = sqlite3.connect(f'file:{path}?mode=ro',uri=True)
    con.execute('PRAGMA foreign_keys=ON')
    con.execute('PRAGMA cache_size=-200000')
    return con


def verify_inputs(contract,baseline):
    protocol = json.loads((ROOT/'research/experiment_protocol.json').read_text())
    lock = json.loads((ROOT/'research/experiment_protocol_lock.json').read_text())
    for name,digest in lock['frozen_files'].items():
        if sha(ROOT/name)!=digest:
            raise ContractViolation('Frozen protocol changed: '+name)
    if contract['money_policy']!=protocol['money'] or contract['display_domain']!=protocol['relation']['display_domain']:
        raise ContractViolation('Contract changed registered money/relation policy')
    archive = ROOT/protocol['input']['archive']
    if sha(archive)!=contract['canonical_archive_sha256'] or baseline['source_manifest']['sha256']!=contract['canonical_archive_sha256']:
        raise ContractViolation('Canonical input version mismatch')
    members = {m['basename']:m for m in baseline['source_manifest']['members']}
    for spec in contract['tables'].values():
        if 'source_member' in spec:
            source = ROOT/'data/extracted'/spec['source_member']
            if sha(source)!=members[spec['source_member']]['sha256']:
                raise ContractViolation('Extracted source differs from ZIP member: '+source.name)


def _load(con,table,spec):
    path = ROOT/'data/extracted'/spec['source_member']
    raw_cols = spec['raw_columns']
    fields = ['SOURCE_FILE_ID','SOURCE_LINE',*raw_cols]
    if table=='fact_transaction':
        fields += [m+'_CENTS' for m in MONEY]
    placeholders = ','.join('?' for _ in fields)
    columns = ','.join('"'+f+'"' for f in fields)
    insert = f'INSERT INTO {table} ({columns}) VALUES({placeholders})'
    with path.open(newline='',encoding='utf-8-sig') as f:
        reader = csv.reader(f)
        if next(reader)!=raw_cols:
            raise ContractViolation('Source header mismatch: '+path.name)
        def parsed():
            for number,row in enumerate(reader,2):
                try:
                    if reader.line_num!=number or len(row)!=len(raw_cols):
                        raise ContractViolation('Source physical line or field-count mismatch')
                    values = []
                    for column,raw in zip(raw_cols,row):
                        if raw=='':
                            raise ContractViolation('Missing required source field')
                        values.append(int(raw) if spec['fields'][column]['type']=='INTEGER' else raw)
                    if table=='fact_transaction':
                        original = dict(zip(raw_cols,row))
                        values += [to_cents(original[m]) for m in MONEY]
                    yield (spec['source_file_id'],number,*values)
                except (ValueError,OverflowError) as exc:
                    save_json(ROOT/'results/private/model_rejection.json',{
                        'source_member':path.name,'physical_line':number,
                        'reason':type(exc).__name__,'policy':'stop; no deletion or imputation'})
                    raise ContractViolation(f'Source conversion failed at {path.name} physical line {number}') from exc
        iterator = parsed()
        total = 0
        while batch := list(itertools.islice(iterator,50000)):
            try:
                con.executemany(insert,batch)
            except sqlite3.IntegrityError as exc:
                save_json(ROOT/'results/private/model_rejection.json',{
                    'source_member':path.name,'physical_line_range':[batch[0][1],batch[-1][1]],
                    'reason':str(exc),'policy':'stop whole candidate; retain original; no row repair'})
                raise
            con.commit()
            total += len(batch)
            if total%5000000==0:
                print(f'{table}: {total:,} rows loaded',flush=True)
    print(f'{table}: {total:,} rows loaded',flush=True)
    return total


def build():
    started = time.monotonic()
    contract = load_contract()
    baseline = json.loads((ROOT/'research/baseline_evidence.json').read_text())
    verify_inputs(contract,baseline)
    MODEL_PATH.parent.mkdir(parents=True,exist_ok=True)
    candidate = MODEL_PATH.with_suffix('.building.sqlite')
    candidate.touch(exist_ok=False)
    con = None
    try:
        con = sqlite3.connect(candidate)
        con.execute('PRAGMA foreign_keys=ON')
        con.execute('PRAGMA journal_mode=OFF')
        con.execute('PRAGMA synchronous=OFF')
        con.execute('PRAGMA cache_size=-200000')
        con.executescript((ROOT/'sql/model_schema.sql').read_text())
        members = {m['basename']:m for m in baseline['source_manifest']['members']}
        for spec in contract['tables'].values():
            if 'source_member' not in spec:
                continue
            member = members[spec['source_member']]
            con.execute('INSERT INTO source_file VALUES(?,?,?,?,?,?)',(
                spec['source_file_id'],member['path'],member['sha256'],contract['canonical_archive_sha256'],
                baseline['table_rows'][spec['source_member'].removesuffix('.csv')],1))
        code_files = [CONTRACT_PATH,*sorted((ROOT/'src/otmc').glob('*.py')),
                      *[ROOT/'sql'/name for name in ['model_schema.sql','build_model.sql','validate_model.sql']]]
        code_hashes = {str(p.relative_to(ROOT)):sha(p) for p in code_files}
        meta = {'contract_version':contract['version'],'contract_sha256':sha(CONTRACT_PATH),
                'protocol_sha256':sha(ROOT/'research/experiment_protocol.json'),
                'archive_sha256':contract['canonical_archive_sha256'],
                'code_hashes':json.dumps(code_hashes,sort_keys=True),
                'source_mode':'canonical','built_at_utc':datetime.now(timezone.utc).isoformat()}
        con.executemany('INSERT INTO model_metadata VALUES(?,?)',meta.items())
        con.commit()
        for table in ['dim_product','fact_transaction','promotion_record']:
            _load(con,table,contract['tables'][table])
        print('Building relation index and transaction-key summary',flush=True)
        con.executescript((ROOT/'sql/build_model.sql').read_text())
        print('Validating model; no consumer or experimental metrics executed',flush=True)
        checks = validate_model(con,baseline,contract)
        report = {'stage':'common model build and validation',
                  'contract_id':contract['contract_id'],'contract_version':contract['version'],
                  'archive_sha256':contract['canonical_archive_sha256'],
                  'tables':{table:con.execute(f'SELECT count(*) FROM {table}').fetchone()[0] for table in contract['tables']},
                  'checks':checks,'passed':passed(checks),'code_hashes':code_hashes,
                  'seconds':round(time.monotonic()-started,3)}
        con.close()
        con = None
        if not report['passed']:
            save_json(ROOT/'results/model/last_build_failure.json',report)
            raise ContractViolation('Candidate model failed validation; previous model preserved')
        verify_inputs(contract,baseline)
        os.replace(candidate,MODEL_PATH)
        report['model_bytes'] = MODEL_PATH.stat().st_size
        report['model_sha256'] = sha(MODEL_PATH)
        save_json(ROOT/'results/model/build_report.json',report)
        save_json(ROOT/'results/model/model_manifest.json',{
            **meta,'model_sha256':report['model_sha256'],'model_bytes':report['model_bytes'],
            'model_path':str(MODEL_PATH.relative_to(ROOT))})
        print(f"Model validated: {len(checks)} checks; {report['seconds']:.1f}s; no E1/E2 execution",flush=True)
    except Exception as exc:
        save_json(ROOT/'results/model/last_build_attempt.json',{
            'passed':False,'stage':'common model build','reason':str(exc),
            'previous_valid_model_preserved':True,'partial_candidate_not_promoted':True})
        raise
    finally:
        if con is not None:
            con.close()
        if candidate.exists():
            candidate.unlink()
