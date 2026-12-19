"""Offline observation inspection; no runtime grants or inference."""
import argparse,json
from .core import inspect
def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('operation',choices=['inspect']);p.add_argument('--manifest',required=True);p.add_argument('--output',required=True);a=p.parse_args(argv)
    try:
        value=inspect(a.manifest,a.output);print(json.dumps(value));return 0 if value['status']=='CAPTURED_INPUTS_REPLAYED' else 3
    except Exception as error:
        print(json.dumps({'status':'INVALID','reason':str(error),'error_type':type(error).__name__,'permission_grants':[],'review_ready':False}));return 2
