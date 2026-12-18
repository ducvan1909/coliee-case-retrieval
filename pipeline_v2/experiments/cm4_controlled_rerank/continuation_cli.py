"""Isolated R2.7e CLI: defaults to read-only audit and never signs evidence."""
import argparse,json
from pathlib import Path
from . import continuation as c

def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('operation',choices=('audit','plan','dry-run','init','status','collect','execute','evaluate','collect-late-original'))
    parser.add_argument('--config',type=Path,required=True)
    parser.add_argument('--child',type=Path)
    parser.add_argument('--receipt',type=Path)
    parser.add_argument('--evidence',type=Path)
    parser.add_argument('--gold',type=Path)
    parser.add_argument('--allow-real',action='store_true')
    args=parser.parse_args(argv)
    try:
        if args.operation in ('audit','plan','dry-run'):
            config,state,resolution=c.load_context(args.config)
            if args.operation=='audit':
                value={'status':'AUDITED','parent_digest':state['parent_digest'],'parent_key':state['parent_key'],'counts':state['counts'],'resolution':resolution['status'],'new_calls':0}
            else:value=c.forecast(state,resolution)
        else:
            if args.child is None:raise ValueError('--child required')
            if args.operation=='init':value=c.initialize(args.config,args.child)
            elif args.operation=='status':value=c.status(args.config,args.child)
            elif args.operation=='collect-late-original':
                if args.receipt is None:raise ValueError('--receipt required')
                value=c.collect_late_original(args.config,args.child,args.receipt,evidence_path=args.evidence)
            elif args.operation=='collect':value=c.collect(args.config,args.child,receipt_path=args.receipt,allow_real=args.allow_real)
            elif args.operation=='execute':value=c.execute(args.config,args.child,allow_real=args.allow_real)
            else:
                if args.gold is None:raise ValueError('--gold required')
                value=c.evaluate(args.config,args.child,args.gold)
        print(json.dumps(value,ensure_ascii=False,indent=2))
        return 2 if value.get('status')=='BLOCKED_UNKNOWN' else 0
    except Exception as error:
        value={'status':'BLOCKED_UNKNOWN','error_type':type(error).__name__,'reason':str(error)}
        value['new_calls']=0 if args.operation in ('audit','plan','dry-run') else 'UNKNOWN_SEE_CHILD_JOURNAL'
        if args.child:value['child']=str(args.child)
        print(json.dumps(value))
        return 2
if __name__=='__main__':raise SystemExit(main())

