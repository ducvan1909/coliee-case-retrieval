"""Fail-closed native fixture boundary checks; no runtime imports or file writes."""
import hashlib,json
from pathlib import Path
from .checks import verify_prefix,validate_binding

def validate_fixture(request,plan,observation,prefix,selected_action,pins):
    required={'query_case_id','need_id','search_query_id','run_id'}
    scope=request.get('scope',{})
    if not required<=set(scope) or not all(isinstance(scope[k],str) and scope[k] for k in required):raise ValueError('Complete fixture scope proof required')
    if request.get('variant') not in ('BASELINE','CONTEXT'):raise ValueError('Unknown fixture variant')
    if not request.get('fixture'):raise ValueError('Isolated fixture attestation missing')
    if request.get('expected_plan_sha256')!=hashlib.sha256(json.dumps(plan,sort_keys=True,separators=(',',':')).encode()).hexdigest():raise ValueError('Original PLAN binding differs')
    if plan.get('query_id')!=scope['query_case_id']:raise ValueError('PLAN query case differs')
    if not request.get('expected_runtime_commit') or request.get('runtime_commit')!=request['expected_runtime_commit']:raise ValueError('Runtime commit differs')
    if not isinstance(pins,dict) or not pins or any(value is not True for value in pins.values()):raise ValueError('Runtime/source pin proof missing or different')
    last=request.get('prefix_last_seq')
    if type(last) is not int:raise ValueError('Exact prefix event boundary missing')
    # Append only a source-backed admission witness for verification; prefix itself remains unchanged.
    admission=request.get('admission_proof')
    if not isinstance(admission,dict):raise ValueError('Admission proof missing')
    if admission.get('seq')!=last+1:raise ValueError('Admission sequence differs')
    if admission.get('kind')!='request_admitted':raise ValueError('Admission kind differs')
    wrapped=prefix+((json.dumps(admission)+'\n').encode())
    _,events,actual=verify_prefix(wrapped,last,request['prefix_sha256'],last+1)
    binding=dict(scope,request_id=request.get('expected_request_id'))
    validate_binding(events,actual,binding,selected_action)
    need=observation.get('m6_source_need',{})
    if observation.get('query_case')!=scope['query_case_id'] or need.get('source_need_id')!=scope['need_id']:raise ValueError('Observation query case/need differs')
    if observation.get('cm4_passage_review') is not True or not isinstance(observation.get('hits'),list):raise ValueError('Observation Review contract differs')
    proof=request.get('observation_provenance',{})
    if proof.get('scope')!=scope or proof.get('variant')!=request['variant']:raise ValueError('Observation provenance scope/variant differs')
    if proof.get('observation_sha256')!=hashlib.sha256(json.dumps(observation,sort_keys=True).encode()).hexdigest():raise ValueError('Observation bytes/provenance differ')
    if not proof.get('receipt_sha256') or not proof.get('packet_sha256'):raise ValueError('Locked B2 receipt/packet proof missing')
    return {'status':'PASS','profile':'STRICT_OFFLINE_FIXTURE_PREFLIGHT_ONLY','native_engine_executed':False,'network_requests':0}
