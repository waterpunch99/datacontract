"""Contract policy helpers. Independent research oracles must not import these."""
import hashlib
import json
from decimal import Decimal, InvalidOperation, ROUND_HALF_EVEN, localcontext
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CONTRACT_PATH = ROOT/'contracts/common-v1.0.0.json'
MONEY = ('SALES_VALUE','RETAIL_DISC','COUPON_DISC','COUPON_MATCH_DISC')


class ContractViolation(ValueError):
    pass


def load_contract():
    return json.loads(CONTRACT_PATH.read_text(encoding='utf-8'))


def sha(path):
    with Path(path).open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()


def to_cents(raw):
    if not isinstance(raw,str) or not raw.strip():
        raise ContractViolation('Amount must be nonempty original decimal text')
    try:
        with localcontext() as ctx:
            ctx.prec = 50
            value = Decimal(raw)
            if not value.is_finite():
                raise ContractViolation('Non-finite amount')
            result = int(value.quantize(Decimal('0.01'),rounding=ROUND_HALF_EVEN)*100)
            if not -(2**63) <= result < 2**63:
                raise ContractViolation('Amount exceeds SQLite integer range')
            return result
    except InvalidOperation as exc:
        raise ContractViolation('Invalid decimal amount') from exc


def validate_metric_totals(bundles, contract=None):
    """Validate caller-provided partitions, without computing consumer metrics.

    Scope identifiers must bind input version, money policy and identical filters.
    Each bundle has metric_id, grain, scope_id, values (unique group_key, cents).
    This checks partition consistency, not correctness against an external oracle.
    """
    spec = (contract or load_contract())['metric_contracts']
    totals = {}
    for b in bundles:
        metric = b['metric_id']
        if metric not in spec or b['grain'] not in spec[metric]['grains']:
            raise ContractViolation('Unregistered metric identity/grain')
        if not b['scope_id']:
            raise ContractViolation('Missing scope identity')
        values = b['values']
        keys = [v['group_key'] for v in values]
        if len(keys)!=len(set(keys)) or not values:
            raise ContractViolation('Empty result or repeated group identity')
        if b['grain']=='all' and len(values)!=1:
            raise ContractViolation('All-grain result must have exactly one cell')
        if any(type(v['cents']) is not int for v in values):
            raise ContractViolation('Final numeric results require integer cents; blocked is not zero')
        key = (spec[metric]['family'],b['scope_id'])
        total = sum(v['cents'] for v in values)
        if key in totals and totals[key]!=total:
            raise ContractViolation('Same-family same-scope partition totals disagree')
        totals[key] = total
    return True
