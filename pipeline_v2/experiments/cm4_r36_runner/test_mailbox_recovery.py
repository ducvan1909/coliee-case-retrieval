"""Recovery control-flow probes with explicit mock proof; no historical root/Engine."""
import argparse,contextlib,hashlib,json,sqlite3,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from . import mailbox_recovery as recovery,persistent as p
class RecoveryFlowTests(unittest.TestCase):
 @contextlib.contextmanager
 def fixture(self):
  with tempfile.TemporaryDirectory(prefix='r36b1-recovery-') as td:
   root=Path(td);box=root/'worker_mailbox'
   for name in ('coordinator','worker_operation','worker_owner','worker_dispatch'):
    db=sqlite3.connect(root/(name+'.sqlite3'));db.close()
   command=dict(command_id='one',generation='g',session_id='s',backend='warm',worker_sha256='worker');reply=dict(status='PASS',command_id='one',worker_generation='g',session_id='s',backend='warm',executed_worker_sha256='worker',http_mock_calls=1,rows=[dict(committed=True)])
   p.write(box/'commands/one.json',command);p.write(box/'PENDING.json',command);p.write(box/'replies/one.json',reply);p.write(box/'acks/one.json',dict(command_id='one',generation='g',reply_sha256=p.sha(box/'replies/one.json')));native=root/'native-proof.bin';native.write_bytes(b'raw-native-mock-proof')
   registry=argparse.Namespace(status=lambda:{'fixed':'mock-proof'});args=argparse.Namespace(root=root,apply=False,result_output=None)
   def proof(*_):return dict(command=command,reply=reply,pending=p.read_optional(box/'PENDING.json'),ack=p.read_optional(box/'acks/one.json'),registry=registry,state=registry.status(),native_db=native,native_db_sha256=p.sha(native),lineage='MOCK_PROOF_NOT_NATIVE')
   yield root,box,args,proof
 def test_default_inspect_preserves_every_byte(self):
  with self.fixture() as (root,box,args,proof):
   before={str(f):f.read_bytes() for f in root.rglob('*') if f.is_file()}
   with patch.object(recovery,'validate',side_effect=proof):value=recovery.recover(args)
   self.assertEqual(value['status'],'RECOVERY_READY');self.assertEqual(before,{str(f):f.read_bytes() for f in root.rglob('*') if f.is_file()})
 def test_apply_ack_cleanup_idempotent_and_sidecar(self):
  with self.fixture() as (root,box,args,proof),tempfile.TemporaryDirectory(prefix='recovered-output-') as output:
   args.apply=True;args.result_output=Path(tempfile.gettempdir())/('mailbox-recovery-'+__import__('uuid').uuid4().hex+'.json');raw=(box/'replies/one.json').read_bytes();ack=(box/'acks/one.json').read_bytes()
   with patch.object(recovery,'validate',side_effect=proof):value=recovery.recover(args)
   self.assertEqual(value['new_http_mock_calls'],0);self.assertFalse((box/'PENDING.json').exists());self.assertEqual((box/'replies/one.json').read_bytes(),raw);self.assertEqual((box/'acks/one.json').read_bytes(),ack);self.assertTrue(args.result_output.exists());args.result_output.unlink();args.result_output=None
   with patch.object(recovery,'validate',side_effect=proof):self.assertEqual(recovery.recover(args)['status'],'RECOVERED_ACK_CLEANUP_ONLY')
 def test_apply_cleanup_blocked_reports_no_new_http(self):
  with self.fixture() as (root,box,args,proof):
   args.apply=True
   with patch.object(recovery,'validate',side_effect=proof),patch.object(p,'delete_matching_pending',side_effect=PermissionError(13,'held')),patch.object(p,'IO_ATTEMPTS',1):
    with self.assertRaises(p.MailboxCleanupError) as caught:recovery.recover(args)
   self.assertEqual(caught.exception.public_result['new_http_mock_calls'],0);self.assertEqual(caught.exception.public_result['historical_http_mock_calls'],1);self.assertTrue((box/'PENDING.json').exists())
 def test_live_owner_blocks_before_proof(self):
  with self.fixture() as (root,box,args,proof):
   with p.lock(root/'worker_owner.sqlite3'),patch.object(recovery,'validate') as validate:
    with self.assertRaises(sqlite3.OperationalError):recovery.recover(args)
    validate.assert_not_called()
   self.assertTrue((box/'PENDING.json').exists())
 def test_sidecar_cannot_overwrite_historical_root(self):
  with self.fixture() as (root,box,args,proof):
   args.result_output=root/'forbidden.json'
   with self.assertRaises(ValueError):recovery.recover(args)
class NativeArtifactProofTests(unittest.TestCase):
 @contextlib.contextmanager
 def artifacts(self):
  with tempfile.TemporaryDirectory(prefix='r36b1-native-proof-') as td:
   root=Path(td);sid='synthetic-session';rid='synthetic-native';aid=recovery.fingerprint([rid,'action']);directory=root/'sessions'/sid;(directory/'native').mkdir(parents=True)
   plan=dict(settings=dict(budget={'max_output_tokens':1024}),manifest=dict(files={}));action={'action':'open_candidate_passages','args':{'candidate_ref':'r1'}};raw_action=json.dumps(action);metadata={}
   prefix=[dict(seq=1,kind='run_started',config={'cm23':{'run_binding':{'local_plan':plan}}})];publication=[dict(seq=2,kind='action_started',action_id=aid,request_id='publication',action={'action':'publish'}),dict(seq=3,kind='action_result',action_id=aid,status='success')]
   admission=dict(seq=4,kind='request_admitted',request_id=rid,cm_search_query_id='sq');received=dict(seq=5,kind='request_result',request_id=rid,status='success',received_response=True,action=action,raw_model_reply=raw_action,transport_metadata=metadata,input_tokens=5,output_tokens=10);events=prefix+publication+[admission,received,dict(seq=6,kind='action_started',request_id=rid,action_id=aid,action=action),dict(seq=7,kind='action_result',action_id=aid,status='success')]
   database=directory/'native/events.sqlite3';db=sqlite3.connect(database);db.execute('CREATE TABLE events(seq INTEGER PRIMARY KEY,record BLOB)');db.executemany('INSERT INTO events VALUES(?,?)',[(e['seq'],json.dumps({k:v for k,v in e.items() if k!='seq'})) for e in events]);db.commit();db.close();prefix_bytes=b''.join(recovery.encode(e)+b'\n' for e in prefix);(directory/'prefix.jsonl').write_bytes(prefix_bytes)
   desc=dict(prefix_sha256=hashlib.sha256(prefix_bytes).hexdigest(),scope={'search_query_id':'sq'},native_budget=plan['settings']['budget'],runtime='synthetic-runtime');command={'before_head':recovery.fingerprint(events[:3])};reply=dict(final_head=recovery.fingerprint(events),native_db_sha256=p.sha(database),native_event_count=len(events));attempt=dict(id=recovery.binding([sid,rid]),native_id=rid,native_head=reply['final_head'],session_id=sid);receipt=dict(action=raw_action,metadata=metadata,input_tokens=5,output_tokens=10);reserve=dict(input_tokens=5,output_tokens=1024);state=dict(sessions=[dict(id=sid,head=reply['final_head'])],attempts=[attempt]);args=argparse.Namespace(session=sid)
   payload={'excerpts':[]};manifest=dict(request_id=rid,schema={},excerpts=[],wire_aliases={},source_revision='source',payload_sha256=recovery.fingerprint(payload));folder=directory/'attempts'/attempt['id'];attempt['payload_binding']=recovery.fingerprint([sid,rid,payload,manifest]);receipt.update(payload_binding=attempt['payload_binding'],attempt_id=attempt['id'],session_id=sid,native_request_id=rid,_registry_validated=True);p.write(folder/'receipt.json',{k:v for k,v in receipt.items() if k!='_registry_validated'});p.write(folder/'prior.json',dict(event_count=3,head=command['before_head']));p.write(folder/'prepared.json',dict(payload=payload,manifest=manifest));guard=dict(request_id=rid,payload_sha256=recovery.fingerprint(payload),schema_sha256=recovery.fingerprint({}),canonical_sha256=recovery.fingerprint([]),aliases_sha256=recovery.fingerprint({}),spec_sha256=recovery.fingerprint(None),source_revision='source',admission_sha256=recovery.fingerprint(dict(admission,payload_sha256=manifest['payload_sha256'])));p.write(folder/'guard.success',dict(binding=guard));body={'model':'synthetic'};p.write(directory/'transport/openrouter_requests'/rid/'attempt.json',dict(request_id=rid,body=body,body_sha256=recovery.fingerprint(body),payload_sha256=guard['payload_sha256']));(directory/'HTTP_MOCK.jsonl').write_text(json.dumps(dict(native_id=rid,attempt_id=attempt['id']))+'\n',encoding='utf8');p.write(directory/'request.json',dict(assets_root='E:/r3b/as638',runtime_root='E:/r3b/ex638',runner_descriptor=desc,runtime_commit=desc['runtime']));p.write(directory/'PLAN.json',plan)
   yield dict(root=root,args=args,desc=desc,command=command,reply=reply,attempt=attempt,receipt=receipt,reserve=reserve,state=state),events,folder
 def test_real_sql_guard_hashes_accept_publication_action_collision(self):
  with self.artifacts() as (values,events,folder):
   before={str(f):f.read_bytes() for f in values['root'].rglob('*') if f.is_file()};proof=recovery.verify_native_artifacts(**values);self.assertEqual(proof['native_db_sha256'],values['reply']['native_db_sha256']);self.assertEqual(before,{str(f):f.read_bytes() for f in values['root'].rglob('*') if f.is_file()})
 def test_guard_tamper_rejected_without_mock_validator(self):
  with self.artifacts() as (values,events,folder):
   guard=p.read(folder/'guard.success');guard['binding']['aliases_sha256']='tampered';p.write(folder/'guard.success',guard)
   with self.assertRaises(ValueError):recovery.verify_native_artifacts(**values)
 def test_manifest_request_binding_rejected(self):
  with self.artifacts() as (values,events,folder):
   prepared=p.read(folder/'prepared.json');prepared['manifest']['request_id']='wrong';p.write(folder/'prepared.json',prepared)
   with self.assertRaises(ValueError):recovery.verify_native_artifacts(**values)
 def test_payload_binding_recomputed_even_if_both_metadata_fields_tampered(self):
  with self.artifacts() as (values,events,folder):
   values['attempt']['payload_binding']='wrong';values['receipt']['payload_binding']='wrong'
   with self.assertRaises(ValueError):recovery.verify_native_artifacts(**values)
 def test_saved_receipt_tamper_rejected(self):
  with self.artifacts() as (values,events,folder):
   receipt=p.read(folder/'receipt.json');receipt['output_tokens']=999;p.write(folder/'receipt.json',receipt)
   with self.assertRaises(ValueError):recovery.verify_native_artifacts(**values)
 def test_attempt_id_must_match_native_formula(self):
  with self.artifacts() as (values,events,folder):
   values['attempt']['id']='wrong-id';target=folder.parent/'wrong-id';folder.rename(target)
   with self.assertRaises(ValueError):recovery.verify_native_artifacts(**values)
 def test_command_id_paths_rejected_before_freeze_read(self):
  for cid in ('../escape','a/b','a\\b','', 'x'*81):
   with self.subTest(cid=cid),patch.object(recovery.p,'read',side_effect=AssertionError('Must reject before IO')):
    with self.assertRaises(ValueError):recovery.validate(argparse.Namespace(command_id=cid),Path('unused'))
 def test_historical_lineages_real_git_catalog_byte_hash(self):
  for commit in recovery.LINEAGES:
   raw=recovery.git_bytes(commit,'pipeline_v2/experiments/cm4_r36_runner/approved.json');self.assertEqual(hashlib.sha256(raw).hexdigest(),'f63e3c56b7b5d3f23da47579f25e6d662b4fa21e1b6c6f2b2445801485451623')

if __name__=='__main__':unittest.main()
