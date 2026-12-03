"""Registered source-copy application; never changes canonical artifacts."""
import copy
import shutil
import sqlite3

from .io import ROOT, digest, load, object_digest, save


def apply_payloads(con,overlay,csv_sha256):
    """Apply a verified fixture to a clone. Callers authorize the manifest first."""
    if overlay['scenario']!='M01' or overlay.get('evidence')!='SYN':
        raise ValueError('Unregistered fixture type')
    touched = set()
    for pair in overlay['pairs']:
        for side in ['positive','zero']:
            item = pair[side]
            line = item['physical_line']
            if line in touched:
                raise ValueError('Repeated overlay lineage')
            touched.add(line)
            raw = con.execute('''SELECT PRODUCT_ID,STORE_ID,WEEK_NO,display,mailer
               FROM promotion_record WHERE SOURCE_FILE_ID=3 AND SOURCE_LINE=?''',(line,)).fetchone()
            if raw is None or list(raw[:3])!=item['key'] or tuple(raw[3:])!=(item['original']['display'],item['original']['mailer']):
                raise ValueError('Overlay did not match its original source record')
            key = tuple(item['key'])
            count = con.execute('''SELECT record_count FROM promotion_key
               WHERE PRODUCT_ID=? AND STORE_ID=? AND WEEK_NO=?''',key).fetchone()
            if count is None or count[0]!=1:
                raise ValueError('M01 requires a transaction key with exactly one original source record')
            target = item['replacement']
            con.execute('UPDATE promotion_record SET display=?,mailer=? WHERE SOURCE_FILE_ID=3 AND SOURCE_LINE=?',
                        (target['display'],target['mailer'],line))
            con.execute('''UPDATE promotion_key SET record_count=1,display_variant_count=1,mailer_variant_count=1,has_display=?
                WHERE PRODUCT_ID=? AND STORE_ID=? AND WEEK_NO=?''',(int(target['display']!='0'),*key))
    con.execute('UPDATE source_file SET member_path=?,sha256=? WHERE SOURCE_FILE_ID=3',
                ('SYN/M01/causal_data.csv',csv_sha256))
    con.execute("INSERT OR REPLACE INTO model_metadata VALUES('source_mode','SYN:M01')")
    con.execute("INSERT OR REPLACE INTO model_metadata VALUES('overlay_digest',?)",(object_digest(overlay),))
    con.commit()
    return len(touched)


def authorize_fixture(preparation):
    policy = load(ROOT/'contracts/experiment-input-v1.0.0.json')
    entry = preparation['files'].get('changed_causal_csv')
    overlay_entry = preparation['files']['overlay']
    overlay = load(ROOT/overlay_entry['path'])
    spec = load(ROOT/'research/experiment_protocol.json')
    case = next(c for c in spec['e2_cases'] if c['id']=='M01')
    base = load(ROOT/'research/baseline_evidence.json')
    base_member = next(m for m in base['source_manifest']['members'] if m['basename']=='causal_data.csv')
    if policy['allowed_variant']!='M01' or overlay['scenario']!='M01':
        raise ValueError('No generic unpinned input bypass')
    if overlay['base_archive_sha256']!=spec['input']['sha256'] or overlay['seed']!=case['seed']:
        raise ValueError('Fixture version/seed mismatch')
    if overlay['base_causal_sha256']!=base_member['sha256']:
        raise ValueError('Fixture original causal member differs from the pinned version')
    if overlay['selection_policy']!=case['selection'] or overlay['max_pairs']!=case['max_pairs']:
        raise ValueError('Fixture selection policy changed')
    if digest(ROOT/overlay_entry['path'])!=overlay_entry['sha256']:
        raise ValueError('Overlay changed after registration')
    if overlay['valid']!=bool(overlay['pairs']):
        raise ValueError('Fixture validity contradicts the registered pair list')
    if not overlay['valid']:
        return None,overlay
    if entry is None or digest(ROOT/entry['path'])!=entry['sha256']:
        raise ValueError('Changed CSV changed after fixture registration')
    if len(overlay['pairs'])!=min(case['max_pairs'],overlay['eligible_positive_keys'],overlay['eligible_zero_keys']):
        raise ValueError('M01 pair count differs from the fixed rule')
    if entry['changed_rows']!=2*len(overlay['pairs']):
        raise ValueError('M01 changed-row manifest mismatch')
    if entry['row_count']!=base['table_rows']['causal_data']:
        raise ValueError('M01 must preserve the complete source population')
    for pair in overlay['pairs']:
        a,b = pair['positive'],pair['zero']
        if a['original']['display']=='0' or b['original']['display']!='0':
            raise ValueError('M01 strata mismatch')
        if a['replacement']!=b['original'] or b['replacement']!=a['original']:
            raise ValueError('M01 must swap the complete display/mailer payload')
    return entry,overlay


def materialize_m01(preparation,destination):
    entry,overlay = authorize_fixture(preparation)
    if entry is None:
        return None
    canonical = ROOT/'data/work/common.sqlite'
    destination.parent.mkdir(parents=True,exist_ok=True)
    if destination.exists():
        raise FileExistsError('Do not overwrite a previously registered fixture run')
    shutil.copyfile(canonical,destination)
    if digest(destination)!=preparation['source_guards']['model_sha256']:
        raise ValueError('Canonical clone differs before fixture application')
    with sqlite3.connect(destination) as con:
        con.execute('PRAGMA foreign_keys=ON')
        changed = apply_payloads(con,overlay,entry['sha256'])
    baseline = copy.deepcopy(load(ROOT/'research/baseline_evidence.json'))
    member = next(m for m in baseline['source_manifest']['members'] if m['basename']=='causal_data.csv')
    member.update(path='SYN/M01/causal_data.csv',sha256=entry['sha256'])
    report = {'scenario':'M01','evidence':'SYN','changed_rows':changed,
              'base_model_sha256':preparation['source_guards']['model_sha256'],
              'overlay_sha256':preparation['files']['overlay']['sha256'],
              'changed_csv_sha256':entry['sha256'],'model_sha256':digest(destination),
              'expected_source_change':'only causal member path/hash; all common checks active'}
    save(destination.with_suffix('.manifest.json'),report)
    return baseline,report
