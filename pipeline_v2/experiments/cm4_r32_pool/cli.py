"""Offline inspection only; never executes retrieval or Review."""
import argparse,json
from .core import inspect
def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('operation',choices=['inspect']);parser.add_argument('--manifest',required=True);parser.add_argument('--output',required=True)
    parser.add_argument("--no-ledger-cache",action="store_true",help="Disable per-inspect ledger cache for equivalence checks")
    args=parser.parse_args(argv)
    try:
        result=inspect(args.manifest,args.output,ledger_cache=not args.no_ledger_cache);print(json.dumps(result));return 0 if result['status']=='RECONSTRUCTED' else 3
    except Exception as error:
        print(json.dumps({'status':'INVALID','reason':str(error),'permission_grants':[],'review_ready':False}));return 2
