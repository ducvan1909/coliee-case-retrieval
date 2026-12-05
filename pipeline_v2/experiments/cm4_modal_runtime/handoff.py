"""Stable entry point: local prepare, then explicit AG inspect/upload/submit/collect."""
import argparse
import json
from pathlib import Path


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    commands=parser.add_subparsers(dest='command',required=True)
    prep=commands.add_parser('prepare',help='Local only: create or reuse a code overlay and sealed plan')
    prep.add_argument('--root',type=Path,default=Path.cwd())
    prep.add_argument('--request',type=Path)
    prep.add_argument('--output-root',type=Path)
    prep.add_argument('--fresh',action='store_true',help='Prepare the sole consolidated fresh profile; no deploy or inference')
    prep.add_argument('--matched',action='store_true',help='Prepare source-frozen T1 comparison, no provider calls')
    campaign=commands.add_parser('completion',help='Prepare or run the sealed T1 then T3 AG campaign')
    campaign.add_argument('action',choices=('prepare','run'))
    campaign.add_argument('--plan',type=Path)
    campaign.add_argument('--root',type=Path,default=Path.cwd())
    campaign.add_argument('--dry-run',action='store_true')
    campaign.add_argument('--retry',action='store_true',help='Prepare the fixed one-shot T1 relocation successor, retaining predecessor grants')
    campaign.add_argument('--pin-retry',action='store_true',help='Prepare fixed successor after the first helper handle-pin failure')
    campaign.add_argument('--query-upgrade',action='store_true',help='Prepare supplemented query variants diagnostic then fresh; no providers, not controlled ablation')
    for name in ('inspect','preflight','upload','submit','collect'):
        sub=commands.add_parser(name)
        sub.add_argument('--package',type=Path,required=True)
        sub.add_argument('--root',type=Path)
    args=parser.parse_args(argv)
    if args.command=='completion':
        from . import campaign
        if args.action=='prepare':
            if args.plan or args.dry_run:raise ValueError('Completion prepare is local and chooses its sealed path')
            result=campaign.prepare(args.root,retry=args.retry,pin_retry=args.pin_retry,query_upgrade=args.query_upgrade)
        else:
            if args.retry or args.pin_retry or args.query_upgrade:raise ValueError('Experiment/retry flags are preparation options; run the sealed plan unchanged')
            if args.plan is None:raise ValueError('Explicit sealed campaign plan required')
            result=campaign.run(args.plan,args.root,dry_run=args.dry_run)
        print(json.dumps(result,ensure_ascii=False,indent=2));return 0
    from .handoff_prepare import prepare,inspect_package
    if args.command=='prepare':
        request=args.request
        if args.fresh and args.matched:raise ValueError('Choose exactly one fresh or matched preparation')
        if args.matched:
            if request is not None:raise ValueError('--matched uses the canonical frozen comparison')
            from .handoff_prepare import matched_request
            request=matched_request(args.root)
        if args.fresh:
            if request is not None:raise ValueError('--fresh uses the single canonical profile; do not supply another request')
            from .handoff_prepare import consolidated_request
            request=consolidated_request(args.root)
        result=prepare(args.root,request,args.output_root)
    elif args.command=='inspect':result=inspect_package(args.package,root=args.root,require_worktree=True)
    else:
        from . import handoff_operator
        result=getattr(handoff_operator,args.command)(args.package,root=args.root)
    print(json.dumps(result,ensure_ascii=False,indent=2))
    return 0


if __name__=='__main__':raise SystemExit(main())
