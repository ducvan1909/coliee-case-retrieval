"""Offline CLI. No database, provider or inference operations."""
import argparse,json
from .core import reconstruct,audit_refs

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('operation',choices=('reconstruct','refs-audit'));p.add_argument('--manifest');p.add_argument('--evaluation');p.add_argument('--output',required=True);a=p.parse_args(argv)
    try:
        if a.operation=='reconstruct':
            if a.evaluation:raise ValueError('Comparison evaluation must be bound in manifest')
            if not a.manifest:raise ValueError('--manifest required')
            value=reconstruct(a.manifest,a.output)
        else:
            if a.manifest:raise ValueError('--manifest not accepted for refs-audit')
            if not a.evaluation:raise ValueError('--evaluation required')
            value=audit_refs(a.evaluation,a.output)
        print(json.dumps(value,ensure_ascii=False));return 3 if value.get('ordered_refs_status')=='MISMATCH' else 0
    except Exception as e:
        print(json.dumps({'status':'INVALID','reason':str(e),'error_type':type(e).__name__}));return 2
