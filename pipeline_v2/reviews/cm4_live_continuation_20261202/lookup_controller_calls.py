"""Read controller call metadata only; timestamps never serve as payload proof."""
from pathlib import Path
import json
import sys

ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT))
from pipeline_v2.experiments.cm4_modal_runtime.handoff_operator import client
from pipeline_v2.experiments.cm4_modal_runtime.bundle import read_json,write_once


def main():
    from modal._utils.async_utils import synchronizer
    from modal.client import _Client
    from modal_proto import api_pb2
    work=ROOT/'cache/b412/restored/work'
    spec=read_json(work/'cloud-spec.json')
    attempt=read_json(work/'effects/000082-36df2f1ed7924a18/attempt.json')
    expected=spec['options']['controller_function_id']
    client({'profile':'vanmmm400','workspace':'vanmmm400','environment':'main'})
    @synchronizer.create_blocking
    async def query():
        c=await _Client.from_env()
        response=await c.stub.FunctionCallList(api_pb2.FunctionCallListRequest(function_id=expected))
        return [{field.name:getattr(row,field.name)for field in row.DESCRIPTOR.fields}for row in response.function_calls]
    rows=query();created=attempt['created_at']
    known={read_json(p).get('call_id')for p in(work/'effects').glob('*/submission.json')}
    window=[row for row in rows if abs(row['created_at']-created)<300]
    candidates=[row for row in window if row['function_call_id']not in known]
    result={'function_id':expected,'source_effect_payload_sha256':attempt['payload_sha256'],
        'source_effect_created_at':created,'returned_records':len(rows),'window':window,
        'candidate_metadata_only':candidates,'exact_payload_binding_verified':False,
        'absence_is_not_pre_effect_proof':True,'new_model_calls':0,'remote_mutations':0}
    write_once(ROOT/'cache/b412/controller-call-metadata.json',result)
    print(json.dumps(result,indent=2))


if __name__=='__main__':main()
