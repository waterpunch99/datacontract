"""Plan registered comparisons or explicitly execute oracles or comparisons."""
import argparse
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from otmc_experiments.io import ROOT, save
from otmc_experiments.runtime import execution_plan, run

if __name__=='__main__':
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--execute',action='store_true')
    mode.add_argument('--oracles-only',action='store_true')
    parser.add_argument('--review-attestation',type=Path)
    args = parser.parse_args()
    if args.execute or args.oracles_only:
        run(oracles_only=args.oracles_only,review_path=args.review_attestation)
    else:
        plan = execution_plan()
        save(ROOT/'results/implementation/execution_plan.json',plan)
        print('Wrote the registered comparison execution plan.')
