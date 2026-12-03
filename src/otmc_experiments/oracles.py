"""Independent research oracles. Never import model/contract arithmetic."""
import csv
import io
import zipfile
from collections import defaultdict
from decimal import Decimal, ROUND_HALF_EVEN, localcontext

from .io import ROOT, load, sorted_cells


def oracle_o1(archive,manifest,sample_lines=()):
    """Direct ZIP scan + native key map + independent Decimal.quantize.

    Full original rows, no date/household filter. Required key projection only
    bounds memory; all causal rows are inspected. No B/C output is consulted.
    """
    members = {m['basename']:m for m in manifest['members']}
    spec = load(ROOT/'research/experiment_protocol.json')
    flags = {}
    samples = set(sample_lines)
    transaction_samples = {}
    selected_keys = set()
    causal_samples = defaultdict(list)
    def records(z,name):
        with z.open(members[name]['path']) as raw:
            reader = csv.DictReader(io.TextIOWrapper(raw,encoding='utf-8-sig',newline=''))
            for line,row in enumerate(reader,2):
                if reader.line_num!=line:
                    raise ValueError('Unexpected multiline CSV changes the physical lineage definition')
                yield line,row
    def key(r):
        return (int(r['PRODUCT_ID']),int(r['STORE_ID']),int(r['WEEK_NO']))
    with zipfile.ZipFile(archive) as z:
        for line,row in records(z,'transaction_data.csv'):
            k = key(row)
            flags[k] = (0,False)
            if line in samples:
                transaction_samples[line] = row
                selected_keys.add(k)
        causal_rows = 0
        allowed_display = set(spec['relation']['display_domain'])
        allowed_mailer = set('0ACDFHJLPXZ')
        for line,row in records(z,'causal_data.csv'):
            causal_rows += 1
            if row['display'] not in allowed_display or row['mailer'] not in allowed_mailer:
                raise ValueError('Unknown original promotion code')
            k = key(row)
            previous = flags.get(k)
            if previous is not None:
                flags[k] = (previous[0]+1,previous[1] or row['display']!='0')
            if k in selected_keys:
                causal_samples[k].append({'physical_line':line,'raw':row})
        products = defaultdict(lambda:[0,0])
        weeks = defaultdict(lambda:[0,0,0,0,0])  # amount, n, matched, qualified amount, qualified n
        money = {m:{'raw_exact_dollars':Decimal(0),'rounded_cents':0} for m in [
            'SALES_VALUE','RETAIL_DISC','COUPON_DISC','COUPON_MATCH_DISC']}
        traces = []
        with localcontext() as ctx:
            ctx.prec = spec['money']['decimal_precision']
            for line,row in records(z,'transaction_data.csv'):
                decimals = {name:Decimal(row[name]) for name in money}
                if not all(d.is_finite() for d in decimals.values()):
                    raise ValueError('Non-finite source amount')
                converted = {name:int(d.quantize(Decimal('.01'),rounding=ROUND_HALF_EVEN)*100)
                             for name,d in decimals.items()}
                for name in money:
                    money[name]['raw_exact_dollars'] += decimals[name]
                    money[name]['rounded_cents'] += converted[name]
                k = key(row)
                n,qualified = flags[k]
                value = converted['SALES_VALUE']
                products[k[0]][0] += value
                products[k[0]][1] += 1
                w = weeks[k[2]]
                w[0] += value
                w[1] += 1
                w[2] += n>0
                w[3] += value if qualified else 0
                w[4] += qualified
                if line in samples:
                    strata = []
                    strata.append('causal_matches_gt_1' if n>1 else 'causal_matches_eq_1' if n==1 else 'causal_matches_eq_0')
                    if int(row['QUANTITY'])==0:
                        strata.append('quantity_eq_0')
                    if decimals['RETAIL_DISC']>0:
                        strata.append('raw_retail_disc_gt_0')
                    if any(d!=d.quantize(Decimal('.01'),rounding=ROUND_HALF_EVEN) for d in decimals.values()):
                        strata.append('any_money_noncent')
                    traces.append({'physical_line':line,'transaction':row,
                        'promotions':causal_samples[k],'eligible_strata':sorted(strata),
                        'sales_value_cents':value,'has_display':bool(qualified) if n else None})
        total = [sum(w[i] for w in weeks.values()) for i in range(5)]
        def cell(consumer,metric,grain,group,value,count,scope,matched=None):
            return {'consumer':consumer,'metric':metric,'grain':grain,'group_key':str(group),
                    'cents':value,'row_count':count,'unique_rows':count,'scope_rows':scope,
                    'matched_rows':matched,'unmatched_rows':None if matched is None else scope-matched}
        cells = [cell('sales','S1','all','all',total[0],total[1],total[1]),
                 cell('promotion','S1','all','all',total[0],total[1],total[1],total[2]),
                 cell('promotion','C3','all','all',total[3],total[4],total[1],total[2])]
        for week,w in weeks.items():
            cells.append(cell('sales','S1','WEEK_NO',week,w[0],w[1],w[1]))
            cells.append(cell('promotion','C3','WEEK_NO',week,w[3],w[4],w[1],w[2]))
        for product,(amount,count) in products.items():
            cells.append(cell('product','P1','PRODUCT_ID',product,amount,count,count))
        for m in money.values():
            m['raw_exact_dollars'] = str(m['raw_exact_dollars'])
        return {'cells':sorted_cells(cells),'money_diagnostics':money,
                'traces':sorted(traces,key=lambda r:r['physical_line']),
                'transaction_rows':total[1],'causal_rows':causal_rows}


def oracle_o2(con):
    # The adapter only serializes SQL outputs. The SQL is separate and reads
    # original staging, not a model membership view or O1 key map.
    from .consumers import cells_from_queries
    return cells_from_queries(con,ROOT/'sql/experiments/oracle_o2.sql')
