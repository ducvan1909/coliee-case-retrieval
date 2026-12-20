"""CLI foundation for AG; Codex validation uses fixtures and local HTTP mocks."""
import argparse
import json
from pathlib import Path
from .controller import Pilot, Worker, RUNTIMES, read


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    commands=parser.add_subparsers(dest='command',required=True)
    prepare=commands.add_parser('prepare')
    for name in ('adapter','selectors','policy','runtime-spec','data-assets-root','output'):
        prepare.add_argument('--'+name,required=True,type=Path)
    for name in ('preflight','verify','seal','resume','execute','status','stop'):
        command=commands.add_parser(name)
        command.add_argument('--root',required=True,type=Path)
        if name=='execute':command.add_argument('--session-id',required=True)
    args=parser.parse_args(argv)
    if args.command=='prepare':
        spec=read(args.runtime_spec)
        if set(spec)!=set(RUNTIMES):raise ValueError('All three runtime specifications required')
        if args.output.exists():raise ValueError('Output exists; restart must retain existing registry')
        workers={}
        try:
            for runtime in RUNTIMES:
                view=spec[runtime]
                workers[runtime]=Worker(view['executing_root'],view['assets_root'],runtime,view['code'])
            views={runtime:{k:spec[runtime][k] for k in ('executing_root','assets_root')} for runtime in RUNTIMES}
            result=workers[RUNTIMES[-1]]._exchange(dict(op='prepare',adapter=str(args.adapter.resolve()),selectors=str(args.selectors.resolve()),policy=read(args.policy),output=str(args.output.resolve()),assets_root=str(args.data_assets_root.resolve()),runtime_views=views))
        finally:
            for worker in workers.values():worker.close()
    elif args.command=='stop':
        root=args.root.resolve(strict=True)
        if not (root/'registry.sqlite3').is_file():raise ValueError('Missing durable pilot registry')
        path=root/'STOP.json'
        if not path.exists():
            with path.open('x',encoding='utf-8') as stream:json.dump(dict(stop_requested=True),stream)
        result=dict(status='STOP_REQUESTED')
    else:
        pilot=Pilot(args.root)
        try:
            if args.command in ('preflight','verify'):result=pilot.preflight()
            elif args.command=='seal':result=pilot.seal()
            elif args.command=='resume':result=pilot.resume()
            elif args.command=='execute':result=pilot.execute(args.session_id)
            else:result=pilot.status()
        finally:pilot.close()
    print(json.dumps(result,ensure_ascii=False,allow_nan=False))
    return 0
