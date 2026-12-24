"""Synthetic raw proof gates with real UTF-8 byte spans; no Engine/root history."""
import copy,hashlib,json,tempfile,unittest
from pathlib import Path
from verify_session import fp,read,verify_step

class StepProofTests(unittest.TestCase):
 def write(self,path,value):
  path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(json.dumps(value,ensure_ascii=False).encode('utf8'))
 def fixture(self,root):
  rid='request';sid='session';attempt_id=fp([sid,rid]);action={'action':'conclude_candidate','args':{'verdict':'unresolved'}}
  text='\u00e1 evidence \u03b2';source=root/'data/task1_train_files_2026/cases/candidate.txt';source.parent.mkdir(parents=True);raw=('before:'+text+':after').encode('utf8');source.write_bytes(raw);start=len(b'before:');end=start+len(text.encode('utf8'));record=dict(ref='canonical-span',case_id='candidate.txt',source_hash=hashlib.sha256(raw).hexdigest(),span_bytes=[start,end],text=text)
  wire={k:v for k,v in record.items() if k!='source_hash'};wire['ref']='e1';payload={'excerpts':[wire]};m=dict(request_id=rid,payload_sha256=fp(payload),schema={},schema_sha256=fp({}),excerpts=[record],excerpts_sha256=fp([record]),wire_aliases={'e1':'canonical-span'},source_revision='revision',coverage={'read':['canonical-span'],'cite':[]})
  receipt=dict(attempt_id=attempt_id,session_id=sid,native_request_id=rid,payload_binding=fp([sid,rid,payload,m]),status='success',received_response=True,unknown=False,action=json.dumps(action),metadata={},input_tokens=5,output_tokens=10,_registry_validated=True)
  admission=dict(seq=2,kind='request_admitted',request_id=rid,cm_manifest_path='manifests/request.json',cm_manifest_sha256=fp(m),admitted_input_tokens=5,output_token_cap=10,payload=json.dumps(payload,ensure_ascii=False,sort_keys=True,separators=(',',':')));aid=fp([rid,'action'])
  events=[dict(seq=1,kind='run_started'),admission,dict(seq=3,kind='request_result',request_id=rid,status='success',received_response=True,input_tokens=5,output_tokens=10,raw_model_reply=receipt['action'],transport_metadata={},action=action),dict(seq=4,kind='action_started',request_id=rid,action_id=aid,action=action),dict(seq=5,kind='action_result',action_id=aid,status='success')]
  attempt=dict(id=attempt_id,native_id=rid,payload_binding=receipt['payload_binding'],receipt=json.dumps(receipt),reservation=json.dumps({'input_tokens':5,'output_tokens':10}));folder=root/'attempts'/attempt_id
  self.write(folder/'prepared.json',dict(manifest=m,payload=payload,input_tokens=5));self.write(root/'native/manifests/request.json',m);self.write(folder/'receipt.json',{k:v for k,v in receipt.items() if k!='_registry_validated'})
  guard=dict(request_id=rid,payload_sha256=fp(payload),spec_sha256=fp(None),admission_sha256=fp(dict(admission,payload_sha256=m['payload_sha256'])),source_revision=m['source_revision'],schema_sha256=fp(m['schema']),canonical_sha256=fp(m['excerpts']),aliases_sha256=fp(m['wire_aliases']));self.write(folder/'guard.success',dict(binding=guard));body={'action':'mock'};self.write(root/'transport/openrouter_requests/request/attempt.json',dict(request_id=rid,body=body,body_sha256=fp(body),payload_sha256=fp(payload)));(root/'HTTP_MOCK.jsonl').write_bytes(json.dumps(dict(native_id=rid,attempt_id=attempt_id,wire_sha256='wire')).encode()+b'\n')
  step=dict(step=1,native_request_id=rid,registry_attempt_id=attempt_id,reservation={'input_tokens':5,'output_tokens':10},input_tokens=5,output_tokens=10,event_count=5,canonical_action_sha256=fp(action),raw_action_sha256=hashlib.sha256(receipt['action'].encode()).hexdigest(),action='conclude_candidate',sdk_body_sha256=fp(body),wire_sha256='wire',payload_sha256=fp(payload),schema_sha256=fp(m['schema']),canonical_evidence_sha256=fp(m['excerpts']),aliases_sha256=fp(m['wire_aliases']))
  return dict(step=step,index=1,attempt=attempt,events=events,directory=root,assets=root,plan={'manifest':{'files':{source.relative_to(root).as_posix():{'sha256':record['source_hash']}}}},sid=sid,allowed_cases={'candidate.txt'})
 def test_accepts_complete_nonempty_literal_alias_proof(self):
  with tempfile.TemporaryDirectory(prefix='proof-v2-') as td:
   values=self.fixture(Path(td));self.assertEqual(verify_step(**values)['seq'],2)
 def test_identity_endpoint_usage_action_receipt_tamper(self):
  for field in ('step','native_request_id','registry_attempt_id','event_count','input_tokens','output_tokens','reservation','canonical_action_sha256','raw_action_sha256','action','sdk_body_sha256','wire_sha256'):
   with self.subTest(field=field),tempfile.TemporaryDirectory(prefix='proof-v2-') as td:
    values=self.fixture(Path(td));values['step'][field]='tampered'
    with self.assertRaises(ValueError):verify_step(**values)
 def test_native_receipt_outcome_and_accounting_tamper(self):
  for key,value in [('status','error'),('received_response',False),('input_tokens',6),('output_tokens',9)]:
   with self.subTest(key=key),tempfile.TemporaryDirectory(prefix='proof-v2-') as td:
    values=self.fixture(Path(td));values['events'][2][key]=value
    with self.assertRaises(ValueError):verify_step(**values)
 def test_saved_receipt_or_registry_payload_binding_tamper(self):
  for case in ('saved','binding','attempt'):
   with self.subTest(case=case),tempfile.TemporaryDirectory(prefix='proof-v2-') as td:
    root=Path(td);values=self.fixture(root);folder=root/'attempts'/values['attempt']['id']
    if case=='saved':v=read(folder/'receipt.json');v['output_tokens']=9;self.write(folder/'receipt.json',v)
    elif case=='binding':values['attempt']['payload_binding']='wrong'
    else:values['attempt']['id']='wrong'
    with self.assertRaises(ValueError):verify_step(**values)
 def test_guard_sdk_grant_and_source_tamper(self):
  for case in ('guard_admission','guard_aliases','guard_canonical','sdk_body','source_bytes','case_scope'):
   with self.subTest(case=case),tempfile.TemporaryDirectory(prefix='proof-v2-') as td:
    root=Path(td);values=self.fixture(root);folder=root/'attempts'/values['attempt']['id']
    if case.startswith('guard_'):
     path=folder/'guard.success';v=read(path);key={'guard_admission':'admission_sha256','guard_aliases':'aliases_sha256','guard_canonical':'canonical_sha256'}[case];v['binding'][key]='wrong';self.write(path,v)
    elif case=='sdk_body':path=root/'transport/openrouter_requests/request/attempt.json';v=read(path);v['body']['action']='tampered';self.write(path,v)
    elif case=='source_bytes':(root/'data/task1_train_files_2026/cases/candidate.txt').write_bytes(b'wrong source')
    else:values['allowed_cases']={'other.txt'}
    with self.assertRaises(ValueError):verify_step(**values)
 def test_invalid_span_bounds_and_utf8_boundary_with_valid_hashes_fail(self):
  for span in ([-1,5],[0,9999],[False,5],[8,19]):
   with self.subTest(span=span),tempfile.TemporaryDirectory(prefix='proof-v2-') as td:
    root=Path(td);values=self.fixture(root);folder=root/'attempts'/values['attempt']['id'];prepared=read(folder/'prepared.json');m=prepared['manifest'];payload=prepared['payload'];m['excerpts'][0]['span_bytes']=span;payload['excerpts'][0]['span_bytes']=span;m['payload_sha256']=fp(payload);m['excerpts_sha256']=fp(m['excerpts']);admission=values['events'][1];admission['payload']=json.dumps(payload,ensure_ascii=False,sort_keys=True,separators=(',',':'));admission['cm_manifest_sha256']=fp(m)
    self.write(folder/'prepared.json',prepared);self.write(root/'native/manifests/request.json',m);binding=fp([values['sid'],values['attempt']['native_id'],payload,m]);values['attempt']['payload_binding']=binding;receipt=json.loads(values['attempt']['receipt']);receipt['payload_binding']=binding;values['attempt']['receipt']=json.dumps(receipt);self.write(folder/'receipt.json',{k:v for k,v in receipt.items() if k!='_registry_validated'})
    values['step']['payload_sha256']=fp(payload);values['step']['canonical_evidence_sha256']=fp(m['excerpts']);guard=read(folder/'guard.success');guard['binding'].update(payload_sha256=fp(payload),canonical_sha256=fp(m['excerpts']),admission_sha256=fp(dict(admission,payload_sha256=m['payload_sha256'])));self.write(folder/'guard.success',guard);path=root/'transport/openrouter_requests/request/attempt.json';sdk=read(path);sdk['payload_sha256']=fp(payload);self.write(path,sdk)
    with self.assertRaises(ValueError):verify_step(**values)
 def test_common_mode_registry_witness_budget_change_is_rejected(self):
  for key in ('input_tokens','output_tokens'):
   with self.subTest(key=key),tempfile.TemporaryDirectory(prefix='proof-v2-') as td:
    values=self.fixture(Path(td));reserve=json.loads(values['attempt']['reservation']);reserve[key]+=1;values['attempt']['reservation']=json.dumps(reserve);values['step']['reservation']=reserve
    with self.assertRaises(ValueError):verify_step(**values)
 def test_equivalent_but_changed_raw_payload_bytes_rejected(self):
  with tempfile.TemporaryDirectory(prefix='proof-v2-') as td:
   values=self.fixture(Path(td));values['events'][1]['payload']=json.dumps(json.loads(values['events'][1]['payload']),indent=2)
   with self.assertRaises(ValueError):verify_step(**values)
 def test_manifest_escape_rejected(self):
  with tempfile.TemporaryDirectory(prefix='proof-v2-') as td:
   values=self.fixture(Path(td));values['events'][1]['cm_manifest_path']='../../../outside.json'
   with self.assertRaises(ValueError):verify_step(**values)
if __name__=='__main__':unittest.main()
