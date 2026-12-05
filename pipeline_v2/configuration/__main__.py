"""Offline configuration inspection; never initializes a provider."""
import argparse
import json
import sys
from pathlib import Path
from . import ConfigurationError, load_configuration
from .bootstrap import run_module
from .core import canonical


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    raw=list(sys.argv[1:] if argv is None else argv)
    child=[]
    if '--' in raw:
        boundary=raw.index('--');child=raw[boundary+1:];raw=raw[:boundary]
    parser.add_argument('command',choices=['check','run','freeze'])
    parser.add_argument('--root',type=Path)
    parser.add_argument('--config')
    parser.add_argument('--env-file')
    parser.add_argument('--output',type=Path,help='Write-once resolved snapshot file for freeze')
    args=parser.parse_args(raw)
    try:
        config=load_configuration(args.root,config=args.config,env_file=args.env_file)
        if args.command=='run':
            if not child:
                raise ConfigurationError('Specify an allowed module after --')
            return run_module(config,child[0],child[1:],root=args.root)
        if child:
            raise ConfigurationError('check does not accept a child command')
        if args.command=='freeze':
            if args.output is None:
                raise ConfigurationError('freeze requires --output')
            if args.output.is_symlink() or any(p.is_symlink() for p in args.output.parents):
                raise ConfigurationError('Unsafe snapshot output path')
            try:
                args.output.parent.mkdir(parents=True,exist_ok=True)
                with args.output.open('xb') as stream:
                    stream.write(canonical(config.snapshot()))
            except OSError:
                raise ConfigurationError('Cannot create new snapshot output') from None
            print(json.dumps({'status':'snapshot_frozen','configuration_sha256':config.fingerprint}))
            return 0
        if args.output is not None:
            raise ConfigurationError('--output is only valid for freeze')
        print(json.dumps({'status':'local_configuration_only','network_requests':0,
                          'configuration':config.snapshot(),'provenance':config.provenance,
                          'fingerprint':config.fingerprint},sort_keys=True))
        return 0
    except ConfigurationError as exc:
        print(json.dumps({'status':'error','error':str(exc)}))
        return 2


if __name__=='__main__':
    raise SystemExit(main())
