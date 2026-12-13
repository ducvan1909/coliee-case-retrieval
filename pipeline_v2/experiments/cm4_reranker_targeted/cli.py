"""Prepare locally; AG runs existing 4B/8B helpers, then evaluates shortlist coverage."""
import argparse
import json
from pathlib import Path
from . import core,replay

def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command',choices=['prepare','validate','run','collect','evaluate','status'])
    parser.add_argument('--root',type=Path,default=core.root_default())
    parser.add_argument('--gold',type=Path)
    parser.add_argument('--baseline-only',action='store_true')
    args=parser.parse_args(argv);root=args.root.resolve();base=replay.canonical(root)
    if args.command=='prepare':
        payload=core.build(root);core.validate(payload,root)
        base.mkdir(parents=True,exist_ok=False);core.write(base/'input.json',payload)
        print(json.dumps({'binding':payload['binding'],'requests':3,'passages':232}));return
    if args.command=='status':print(json.dumps(replay.status(root),indent=2));return
    payload=core.read(base/'input.json');core.validate(payload,root)
    if args.command=='validate':print(json.dumps({'status':'PASS_OFFLINE','binding':payload['binding'],'requests':3,'passages':232}));return
    if args.command=='run':replay.run(payload,root);return
    if args.command=='collect':print(json.dumps(replay.collect(payload,root),indent=2));return
    scores={'baseline':{r['id']:r['baseline_scores'] for r in payload['requests']}}
    if not args.baseline_only:scores.update(replay.load_scores(payload,root))
    gold=core.read(args.gold or root/'data/task1_train_files_2026/clean_task1_train_labels_2026.json')['016438.txt']
    report=core.comparison(payload,scores,gold)
    report['source_requests']={}
    for r in payload['requests']:
        prepared=core.read(root/core.SOURCE/'work/waves'/core.WAVE/'items'/r['id']/'prepared.json')
        report['source_requests'][r['id']]={'query_case':'016438.txt',
            'source_target_span':prepared['need']['a_anchor']['span_bytes'],
            'writer_request_id':prepared['need'].get('query_source_context',{}).get('writer_request_id'),
            'source_need_ref':prepared['need'].get('source_gate_ref')}
    report['execution_status']=replay.status(root)
    report['usage_receipts']=[core.read(p) for p in sorted((base/'execution').glob('*-receipt.json'))]
    destination=base/('baseline-evaluation.json' if args.baseline_only else 'evaluation.json')
    if destination.exists():
        if core.read(destination)!=report:raise ValueError('Evaluation exists with different content; preserve it')
    else:core.write(destination,report)
    print(json.dumps(report,indent=2))

if __name__=='__main__':main()
