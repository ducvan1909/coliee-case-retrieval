"""Offline production context profiler CLI; run --help before supplying historical inputs."""
import argparse
import json
import sys
from pathlib import Path
sys.dont_write_bytecode = True
SCENARIOS = ('query','survey','retrieval','review','review_policy','local_policy','unfit','exception')

def main(argv=None):
    parser = argparse.ArgumentParser(description='Offline Engine.prepare profiler. Synthetic fixture checks only for Codex; historical audit belongs to AG. Does not profile the broader live.py compile_context stage.')
    commands = parser.add_subparsers(dest='command', required=True)
    fixture = commands.add_parser('make-fixture', help='Create a synthetic pre-turn native Engine bundle, never a campaign')
    fixture.add_argument('--output', type=Path, required=True)
    fixture.add_argument('--scenario', choices=SCENARIOS, default='query')
    fixture.add_argument('--history-events', type=int, default=0, help='Synthetic no-op action-result rows, not real request history')
    check = commands.add_parser('inspect', help='Read-only revision/hash/constructor/pre-turn boundary validation; UNKNOWN excludes historical equivalence')
    check.add_argument('--spec', type=Path, required=True)
    check.add_argument('--prefix', type=int, action='append', help='Repeat for selected captured prefix counts')
    run = commands.add_parser('profile', help='Independent baseline/profiled copies; emits report.json, samples.csv, checksums.json')
    run.add_argument('--spec', type=Path, required=True)
    run.add_argument('--output', type=Path, required=True)
    run.add_argument('--prefix', type=int, action='append')
    run.add_argument('--repeats', type=int, default=1)
    run.add_argument('--modes', default='cold', help='Comma-separated: cold,resume,sync,steady (see README for definitions)')
    run.add_argument('--admit', action='store_true', help='Include actual manifest/admission writes inside isolated copies only; never sends inference')
    run.add_argument('--allocation', action='store_true', help='Separate heavy tracemalloc replay, excluded from primary timings')
    summary = commands.add_parser('summarize', help='Group valid paired results by revision/phase/mode/prefix; JSON and CSV')
    summary.add_argument('--inputs', type=Path, nargs='+', required=True)
    summary.add_argument('--output', type=Path, required=True)
    readiness = commands.add_parser('check-source', help='Metadata-only source readiness: no Engine/prepare/runtime import or replay bundle')
    selection = readiness.add_mutually_exclusive_group(required=True)
    selection.add_argument('--samples', type=Path, help='Original locked AG SAMPLE_LIST.json; all rows retained')
    selection.add_argument('--request-id', help='Single full request ID diagnostic; requires --source-run and --case')
    readiness.add_argument('--source-root', type=Path, required=True)
    readiness.add_argument('--runtime-checkout', type=Path, required=True, help='Independent historical runtime checkout; read only')
    readiness.add_argument('--output', type=Path, required=True, help='Fresh directory outside both input trees')
    readiness.add_argument('--source-run', help='Source run path relative to source-root; default from locked list')
    readiness.add_argument('--case', help='Diagnostic query case directory key')
    readiness_fixture = commands.add_parser('make-source-fixture', help='Create a small metadata-only synthetic source/runtime tree, never historical replay inputs')
    readiness_fixture.add_argument('--output', type=Path, required=True)
    readiness_fixture.add_argument('--scenario', default='positive')
    controlled_matrix = commands.add_parser('matrix', help='Plan fixed-policy OFAT controlled points; no fixture construction')
    controlled_matrix.add_argument('--output',type=Path,required=True)
    controlled_matrix.add_argument('--seed',type=int,default=1729)
    controlled_matrix.add_argument('--repeats',type=int,default=5)
    for name in ('build-matrix','run-matrix'):
        sub=commands.add_parser(name,help='Selected controlled fixture groups/points only')
        sub.add_argument('--matrix' if name=='build-matrix' else '--fixtures',type=Path,required=True)
        sub.add_argument('--output',type=Path,required=True)
        sub.add_argument('--groups',nargs='+')
        sub.add_argument('--points',nargs='+')
        if name=='run-matrix':
            sub.add_argument('--repeats',type=int)
            sub.add_argument('--allocation',action='store_true')
    sub=commands.add_parser('validate-matrix',help='Inspect controlled fixture hashes/revision/cutoff/counts')
    sub.add_argument('--fixtures',type=Path,required=True)
    sub=commands.add_parser('summarize-matrix',help='Summarize controlled paired results without merging covariates')
    sub.add_argument('--inputs',nargs='+',type=Path,required=True)
    sub.add_argument('--output',type=Path,required=True)
    sub=commands.add_parser('pair-plan',help='Lock accepted AG 25 PASS IDs and independent checkout pins')
    for name in ('matrix','metrics','output'):sub.add_argument('--'+name,type=Path,required=True)
    sub.add_argument('--points',nargs='+')
    sub.add_argument('--survey-extra',action='store_true')
    sub.add_argument('--repeats',type=int,default=5)
    for label in ('c0','c1'):
        for name in ('checkout','python','sha'):sub.add_argument('--'+label+'-'+name,required=True)
    sub=commands.add_parser('build-pair',help='Construct fixtures independently in each checkout')
    for name in ('plan','output'):sub.add_argument('--'+name,type=Path,required=True)
    for name in ('verify-pair','run-paired'):
        sub=commands.add_parser(name,help='Cross-branch semantic and admitting budget-path gates')
        for field in ('plan','fixtures','output'):sub.add_argument('--'+field,type=Path,required=True)
        sub.add_argument('--points',nargs='+')
        if name=='run-paired':
            sub.add_argument('--repeats',type=int)
            sub.add_argument('--allocation',action='store_true')
    sub=commands.add_parser('summarize-paired',help='Validate parity before paired medians')
    sub.add_argument('--inputs',type=Path,nargs='+',required=True)
    sub.add_argument('--output',type=Path,required=True)
    sub=commands.add_parser('pair-worker',help='Internal fixed-module checkout worker')
    for name in ('plan','fixtures','output'):sub.add_argument('--'+name,type=Path,required=True)
    sub.add_argument('--branch',choices=('C0','C1'),required=True)
    sub.add_argument('--point',required=True)
    sub.add_argument('--kind',choices=('verify','baseline','profiled','allocation'),default='verify')
    args = parser.parse_args(argv)
    try:
        if args.command in ('pair-plan','build-pair','verify-pair','run-paired','summarize-paired','pair-worker'):
            from .paired import pair_plan,build_pair,verify_pair,run_paired,summarize_paired,worker
            if args.command=='pair-plan':
                branches={label.upper():{name:getattr(args,label+'_'+name) for name in ('checkout','python','sha')} for label in ('c0','c1')}
                result=pair_plan(args.matrix,args.metrics,args.output,branches,args.points,args.survey_extra,args.repeats)
            elif args.command=='build-pair':result=build_pair(args.plan,args.output)
            elif args.command=='verify-pair':result=verify_pair(args.plan,args.fixtures,args.output,args.points)
            elif args.command=='run-paired':result=run_paired(args.plan,args.fixtures,args.output,args.points,args.repeats,args.allocation)
            elif args.command=='summarize-paired':result=summarize_paired(args.inputs,args.output)
            else:result=worker(args.plan,args.fixtures,args.branch,args.point,args.output,args.kind)
        elif args.command in ('matrix' ,'build-matrix','validate-matrix','run-matrix','summarize-matrix'):
            from .controlled import matrix,build_matrix,validate_matrix,run_matrix,summarize_matrix
            if args.command=='matrix':result=matrix(args.output,args.seed,args.repeats)
            elif args.command=='build-matrix':result=build_matrix(args.matrix,args.output,args.groups,args.points)
            elif args.command=='validate-matrix':result=validate_matrix(args.fixtures)
            elif args.command=='run-matrix':result=run_matrix(args.fixtures,args.output,args.groups,args.points,args.repeats,args.allocation)
            else:result=summarize_matrix(args.inputs,args.output)
        elif args.command == 'check-source':
            from .source_readiness import check_source
            report = check_source(source_root=args.source_root,runtime_checkout=args.runtime_checkout,output=args.output,samples=args.samples,request_id=args.request_id,source_run=args.source_run,case=args.case)
            result = {'status': report['status'], 'summary': report['summary'], 'report': str(args.output/'SOURCE_CHECK.json'), 'parity_certified':False,'operational_ready':False}
        elif args.command == 'make-source-fixture':
            from .readiness_fixture import make_source_fixture
            result = make_source_fixture(args.output,args.scenario)
        elif args.command == 'make-fixture':
            from .fixture import make_fixture
            result = make_fixture(args.output, args.scenario, args.history_events)
        elif args.command == 'inspect':
            from .replay import inspect
            result = inspect(args.spec, args.prefix)[0]
        elif args.command == 'profile':
            from .measurement import profile_spec
            report = profile_spec(args.spec, args.output, args.prefix, args.repeats, tuple(args.modes.split(',')), args.admit, args.allocation)
            result = {'status': report['status'], 'samples': len(report['samples']), 'blockers': report['blockers'], 'report': str(args.output / 'report.json')}
        else:
            from .measurement import summarize
            result = summarize(args.inputs, args.output)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print(json.dumps({'status': 'BLOCKED', 'reason': str(exc), 'type': type(exc).__name__}), file=sys.stderr)
        return 2
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result.get('status') not in ('BLOCKED', 'FAIL', 'CHECKED_WITH_BLOCKERS', 'INVALID') else 2

if __name__ == '__main__': raise SystemExit(main())
