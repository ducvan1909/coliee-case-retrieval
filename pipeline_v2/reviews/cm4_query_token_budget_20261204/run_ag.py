"""AG entry point for the reviewed token-budget supplemented campaign; never called by Codex."""
import argparse
from pathlib import Path

from pipeline_v2.experiments.cm4_modal_runtime.bundle import read_json,digest
from pipeline_v2.experiments.cm4_modal_runtime import campaign

OUT=Path(__file__).resolve().parent
ROOT=OUT.parents[2]


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dry-run',action='store_true',help='Print exact steps only; no processes or RPC')
    args=parser.parse_args()
    ready=read_json(OUT/'READY.json')
    if ready.get('status')!='PASS_LOCAL_ONLY':raise ValueError('Local exact-package gate is not complete')
    for name,pin in ready['source_pins'].items():
        if digest(ROOT/name)!=pin:raise ValueError('Code changed after package gate: '+name)
    path=ROOT/ready['campaign']
    if digest(path)!=ready['campaign_sha256']:raise ValueError('Prepared campaign changed')
    return campaign.run(path,ROOT,dry_run=args.dry_run)


if __name__=='__main__':main()
