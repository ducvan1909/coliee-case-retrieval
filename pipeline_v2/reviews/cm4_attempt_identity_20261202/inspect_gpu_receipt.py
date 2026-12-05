"""Read an already-submitted GPU call and lifecycle; never generate again."""
from pathlib import Path
import json
import sys

ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT))
from pipeline_v2.experiments.cm4_modal_runtime.bundle import read_json,write_once
from pipeline_v2.agent_harness.contracts import fingerprint
from pipeline_v2.experiments.cm4_modal_runtime.handoff_operator import client

CALL='fc-01M8TYQVXFN6WXT4GFC0TSMAD4'


def main():
    modal=client({'profile':'vanmmm400','workspace':'vanmmm400','environment':'main'})
    home=ROOT/'cache/r142';home.mkdir(exist_ok=True)
    raw=modal.FunctionCall.from_id(CALL).get(timeout=0)
    require=raw.get('input_tokens')==6778 and raw.get('output_tokens')==116 and raw.get('finish_reason')=='stop'
    if not require:raise AssertionError('Paid result differs from reported receipt')
    path=home/'paid-provider-result.json'
    if path.exists():
        if read_json(path)!=raw:raise AssertionError('Saved raw differs')
    else:write_once(path,raw)
    print(json.dumps({'call_id':CALL,'input_tokens':raw.get('input_tokens'),
        'output_tokens':raw.get('output_tokens'),'finish_reason':raw.get('finish_reason'),
        'model':raw.get('model'),'raw_canonical_sha256':fingerprint(raw),
        'new_model_calls':0,'remote_mutations':0},indent=2))


if __name__=='__main__':main()
