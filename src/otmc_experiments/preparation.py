"""Deterministic source/fixture preparation; does not run E1/E2 comparisons."""
import csv
import hashlib
import heapq
import io
import json
import shutil
import zipfile
from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_EVEN, localcontext

from .io import ROOT, PREPARATION, PROTOCOL, code_hashes, connect_readonly, digest, guards, load, object_digest, save


def keep_smallest(heap,rank,tie,value,limit):
    entry = (-int(rank,16),*[-v for v in tie],value)
    if len(heap)<limit:
        heapq.heappush(heap,entry)
    elif entry>heap[0]:
        heapq.heapreplace(heap,entry)


def ranked_values(heap):
    return [e[-1] for e in sorted(heap,key=lambda e:tuple(-v for v in e[:-1]))]


def key_counts(con):
    con.executescript('''CREATE TEMP TABLE needed_keys (
      PRODUCT_ID INTEGER,STORE_ID INTEGER,WEEK_NO INTEGER,
      PRIMARY KEY(PRODUCT_ID,STORE_ID,WEEK_NO)) WITHOUT ROWID;
    INSERT INTO needed_keys SELECT DISTINCT PRODUCT_ID,STORE_ID,WEEK_NO FROM transaction_data;
    CREATE TEMP TABLE preparation_counts (
      PRODUCT_ID INTEGER,STORE_ID INTEGER,WEEK_NO INTEGER,n INTEGER,
      source_row INTEGER,display TEXT,mailer TEXT,
      PRIMARY KEY(PRODUCT_ID,STORE_ID,WEEK_NO)) WITHOUT ROWID;
    INSERT INTO preparation_counts
    SELECT k.PRODUCT_ID,k.STORE_ID,k.WEEK_NO,count(c.source_row),min(c.source_row),min(c.display),min(c.mailer)
    FROM needed_keys k LEFT JOIN causal_data c USING(PRODUCT_ID,STORE_ID,WEEK_NO)
    GROUP BY k.PRODUCT_ID,k.STORE_ID,k.WEEK_NO;''')


def select_overlay(con,spec):
    case = next(c for c in spec['e2_cases'] if c['id']=='M01')
    heaps = {False:[],True:[]}
    counts = {False:0,True:0}
    for r in con.execute('SELECT * FROM preparation_counts WHERE n=1'):
        key = tuple(r[k] for k in ['PRODUCT_ID','STORE_ID','WEEK_NO'])
        rank = hashlib.sha256(f'M01|{case["seed"]}|{key[0]}|{key[1]}|{key[2]}'.encode()).hexdigest()
        positive = r['display']!='0'
        counts[positive] += 1
        keep_smallest(heaps[positive],rank,key,{
            'key':list(key),'physical_line':r['source_row']+1,
            'original':{'display':r['display'],'mailer':r['mailer']},'selection_rank':rank},case['max_pairs'])
    positives,zeros = ranked_values(heaps[True]),ranked_values(heaps[False])
    pairs = []
    for a,b in zip(positives,zeros):
        pairs.append({'positive':{**a,'replacement':b['original']},
                      'zero':{**b,'replacement':a['original']}})
    return {'scenario':'M01','evidence':'SYN','seed':case['seed'],'max_pairs':case['max_pairs'],
            'selection_policy':case['selection'],'eligible_positive_keys':counts[True],
            'eligible_zero_keys':counts[False],'valid':bool(pairs),'pairs':pairs}


def write_changed_csv(original,target,overlay,expected_rows):
    changes = {p[side]['physical_line']:p[side] for p in overlay['pairs'] for side in ['positive','zero']}
    applied = set()
    h = hashlib.sha256()
    target.parent.mkdir(parents=True,exist_ok=True)
    buffer = bytearray()
    with original.open('rb') as source,target.open('wb') as out:
        for line,raw in enumerate(source,1):
            change = changes.get(line)
            if change is not None:
                ending = b'\r\n' if raw.endswith(b'\r\n') else b'\n' if raw.endswith(b'\n') else b''
                fields = raw.rstrip(b'\r\n').split(b',')
                if len(fields)!=5 or list(map(int,fields[:3]))!=change['key']:
                    raise ValueError('Overlay physical lineage/key mismatch')
                if fields[3].decode()!=change['original']['display'] or fields[4].decode()!=change['original']['mailer']:
                    raise ValueError('Overlay source payload mismatch')
                fields[3] = change['replacement']['display'].encode()
                fields[4] = change['replacement']['mailer'].encode()
                raw = b','.join(fields)+ending
                applied.add(line)
            buffer.extend(raw)
            if len(buffer)>=1024*1024:
                out.write(buffer); h.update(buffer); buffer.clear()
        out.write(buffer); h.update(buffer)
    if line-1!=expected_rows or applied!=set(changes):
        raise ValueError('Overlay changed row count or missed a registered physical row')
    return {'sha256':h.hexdigest(),'row_count':expected_rows,'changed_rows':len(applied),
            'bytes':target.stat().st_size,'only_changed_fields':['display','mailer']}


def sample_selection(con,spec,member_sha):
    policy = spec['samples']
    heaps = {s:[] for s in policy['strata']}
    candidates = dict.fromkeys(heaps,0)
    with localcontext() as ctx:
        ctx.prec = spec['money']['decimal_precision']
        for r in con.execute('''SELECT t.*,k.n FROM transaction_data t
              JOIN preparation_counts k USING(PRODUCT_ID,STORE_ID,WEEK_NO)'''):
            flags = ['causal_matches_gt_1' if r['n']>1 else 'causal_matches_eq_1' if r['n']==1 else 'causal_matches_eq_0']
            values = [Decimal(r[m]) for m in ['SALES_VALUE','RETAIL_DISC','COUPON_DISC','COUPON_MATCH_DISC']]
            if r['QUANTITY']==0:
                flags.append('quantity_eq_0')
            if values[1]>0:
                flags.append('raw_retail_disc_gt_0')
            if any(v!=v.quantize(Decimal('.01'),rounding=ROUND_HALF_EVEN) for v in values):
                flags.append('any_money_noncent')
            line = r['source_row']+1
            rank = hashlib.sha256(f'sample-v1|{member_sha}|{line}'.encode()).hexdigest()
            for flag in flags:
                candidates[flag] += 1
                keep_smallest(heaps[flag],rank,(line,),line,policy['per_stratum'])
    labels = {}
    for flag,heap in heaps.items():
        for line in ranked_values(heap):
            labels.setdefault(line,[]).append(flag)
    return {'policy':policy,'candidate_counts':candidates,
            'selected':[{'physical_line':line,'selected_for':sorted(flags)} for line,flags in sorted(labels.items())],
            'review_status':'trace_review_required'}


def source_traces(con,archive,manifest,selection):
    members = {m['basename']:m for m in manifest['members']}
    lines = {r['physical_line'] for r in selection['selected']}
    transactions = {}
    with zipfile.ZipFile(archive) as z,z.open(members['transaction_data.csv']['path']) as raw:
        reader = csv.DictReader(io.TextIOWrapper(raw,encoding='utf-8-sig',newline=''))
        for line,row in enumerate(reader,2):
            if line in lines:
                transactions[line] = row
    traces = []
    for line,t in sorted(transactions.items()):
        key = tuple(int(t[k]) for k in ['PRODUCT_ID','STORE_ID','WEEK_NO'])
        promotions = []
        for r in con.execute('''SELECT source_row,PRODUCT_ID,STORE_ID,WEEK_NO,display,mailer
                  FROM causal_data WHERE PRODUCT_ID=? AND STORE_ID=? AND WEEK_NO=? ORDER BY source_row''',key):
            promotions.append({'physical_line':r['source_row']+1,
                'raw':{k:str(r[k]) for k in ['PRODUCT_ID','STORE_ID','WEEK_NO','display','mailer']}})
        n = len(promotions)
        eligible = ['causal_matches_gt_1' if n>1 else 'causal_matches_eq_1' if n==1 else 'causal_matches_eq_0']
        with localcontext() as ctx:
            ctx.prec = 50
            money = {m:Decimal(t[m]) for m in ['SALES_VALUE','RETAIL_DISC','COUPON_DISC','COUPON_MATCH_DISC']}
            if int(t['QUANTITY'])==0:
                eligible.append('quantity_eq_0')
            if money['RETAIL_DISC']>0:
                eligible.append('raw_retail_disc_gt_0')
            if any(v!=v.quantize(Decimal('.01'),rounding=ROUND_HALF_EVEN) for v in money.values()):
                eligible.append('any_money_noncent')
            cents = int(money['SALES_VALUE'].quantize(Decimal('.01'),rounding=ROUND_HALF_EVEN)*100)
        traces.append({'physical_line':line,'transaction':t,'promotions':promotions,
                       'eligible_strata':sorted(eligible),'sales_value_cents':cents,
                       'has_display':any(p['raw']['display']!='0' for p in promotions) if n else None})
    if set(transactions)!=lines:
        raise ValueError('Selected source rows not found')
    return traces


def prepare():
    source_guards = guards()
    spec = load(PROTOCOL)
    fingerprints = code_hashes()
    prepare_id = object_digest({'sources':source_guards,'code':fingerprints})[:20]
    private = ROOT/'results/private/preparation'/prepare_id
    fixture_dir = ROOT/'data/work/experiment-input'/prepare_id
    private.mkdir(parents=True,exist_ok=True)
    baseline = load(ROOT/spec['input']['baseline'])
    members = {m['basename']:m for m in baseline['source_manifest']['members']}
    for name in ['causal_data.csv','transaction_data.csv']:
        if digest(ROOT/'data/extracted'/name)!=members[name]['sha256']:
            raise ValueError('Source CSV differs from the pinned archive')
    with connect_readonly(ROOT/'data/work/profile.sqlite') as con:
        print('Preparing original key multiplicities without money-based selection',flush=True)
        key_counts(con)
        overlay = select_overlay(con,spec)
        overlay.update(base_archive_sha256=source_guards['archive_sha256'],
                       base_causal_sha256=members['causal_data.csv']['sha256'],
                       logical_member_path='SYN/M01/causal_data.csv')
        overlay_path = private/'M01_overlay.json'
        save(overlay_path,overlay)
        csv_path = fixture_dir/'causal_data.csv'
        changed = None
        if overlay['valid']:
            print('Writing registered M01 source copy; original remains read-only',flush=True)
            changed = write_changed_csv(ROOT/'data/extracted/causal_data.csv',csv_path,overlay,baseline['table_rows']['causal_data'])
        print('Selecting fixed hash-ranked trace samples',flush=True)
        selection = sample_selection(con,spec,members['transaction_data.csv']['sha256'])
        if sum(selection['candidate_counts'][name] for name in ['causal_matches_gt_1','causal_matches_eq_1','causal_matches_eq_0'])!=baseline['table_rows']['transaction_data']:
            raise ValueError('Sample selection did not cover all original transaction rows')
        traces = source_traces(con,ROOT/spec['input']['archive'],baseline['source_manifest'],selection)
        selection_path,trace_path = private/'sample_selection.json',private/'sample_traces.json'
        save(selection_path,selection); save(trace_path,traces)
    if guards()!=source_guards:
        raise ValueError('Canonical artifacts changed during preparation')
    files = {name:{'path':str(path.relative_to(ROOT)),'sha256':digest(path)} for name,path in [
        ('overlay',overlay_path),('sample_selection',selection_path),('sample_traces',trace_path)]}
    if changed:
        files['changed_causal_csv'] = {'path':str(csv_path.relative_to(ROOT)),**changed}
    output = {'stage':'experiment input and trace preparation','protocol_id':spec['protocol_id'],
              'prepare_id':prepare_id,'created_at_utc':datetime.now(timezone.utc).isoformat(),
              'source_guards':source_guards,'code_hashes':fingerprints,'files':files,
              'M01':{'valid':overlay['valid'],'pairs':len(overlay['pairs']),
                     'eligible_positive_keys':overlay['eligible_positive_keys'],'eligible_zero_keys':overlay['eligible_zero_keys']},
              'sample_candidate_counts':selection['candidate_counts'],'selected_unique_samples':len(traces),
              'sample_trace_digest':object_digest(traces),'manual_review':'trace_review_required',
              'comparisons_executed':False}
    if PREPARATION.exists():
        previous = PREPARATION.read_bytes()
        previous_sha = hashlib.sha256(previous).hexdigest()
        history = PREPARATION.parent/'history'
        history.mkdir(parents=True, exist_ok=True)
        (history/f'{previous_sha}.json').write_bytes(previous)
    save(PREPARATION,output)
    print(f'Prepared {prepare_id}; no E1/E2 outcomes computed',flush=True)
    return output


def verify_preparation():
    manifest = load(PREPARATION)
    if manifest['code_hashes']!=code_hashes():
        raise ValueError('Implementation changed after fixture registration; prepare again and retain history')
    if manifest['source_guards']!=guards():
        raise ValueError('Canonical sources changed after preparation')
    for entry in manifest['files'].values():
        if digest(ROOT/entry['path'])!=entry['sha256']:
            raise ValueError('Registered preparation artifact was changed')
    return manifest
