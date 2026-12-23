"""Strict verification of original-only fields omitted by the pinned SDK recovery path."""
from pipeline_v2.agent_harness.contracts import fingerprint
ORIGINAL_ONLY=frozenset({'status','error_code','retry_index','transport_fingerprint','output_token_cap'})
def require(ok,message):
 if not ok:raise ValueError(message)
def verify_recovered_receipt(guarded,stored,admission,attempt,api,expected_cap):
 # Inspect copies so original incurred receipt/accounting remains immutable.
 recovered=dict(guarded['native_receipt']);original=stored['metadata']
 require(recovered.pop('recovered_without_post',None) is True,'Recovery marker missing')
 for public,old in (('raw_model_reply','action'),('input_tokens','input_tokens'),('output_tokens','output_tokens')):
  require(guarded.get(public)==stored.get(old) and type(guarded.get(public)) is type(stored.get(old)),'Recovered action/usage differs')
 missing=set(original)-set(recovered);extra=set(recovered)-set(original)
 require(not extra and missing<=ORIGINAL_ONLY,'Unknown recovered metadata omission/addition')
 require(original.get('status')=='received' and original.get('error_code') is None,'Original receipt not received')
 require(type(original.get('retry_index')) is int and original['retry_index']==0,'Original retry index differs')
 require(type(expected_cap) is int and expected_cap>0,'Expected output cap missing')
 for cap in (original.get('output_token_cap'),admission.get('output_token_cap'),attempt.get('body',{}).get('max_tokens')):
  require(type(cap) is int and cap==expected_cap,'Recovered output cap binding differs')
 require(original.get('transport_fingerprint')==attempt.get('transport_fingerprint')==fingerprint(api),'Recovered transport binding differs')
 common_original={k:v for k,v in original.items() if k not in missing}
 require(fingerprint(recovered)==fingerprint(common_original),'Recovered common telemetry differs')
 return True
