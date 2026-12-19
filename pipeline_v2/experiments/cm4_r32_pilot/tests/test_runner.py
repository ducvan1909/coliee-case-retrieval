"""Independent fault and isolation tests for the mock-only R3.2b.1 runner."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import multiprocessing
import subprocess
import sys
import os
import shutil
import unittest

from pipeline_v2.experiments.cm4_r32_pilot import core
from pipeline_v2.experiments.cm4_r32_pool.tests.full_compat_fixture import create

POLICY={'profile':'MOCK_ONLY','model':'fixture-model-v1','max_requests':4,'input_token_cap':1000,'output_token_cap':128}

def fixture(tmp):
    adapter,selector,_,_,_=create(Path(tmp)/'input',mode='dual-search-branch-action-null-v1')
    root=Path(tmp)/'pilot';result=core.setup(adapter,selector,root,POLICY)
    session=result['sessions'][0]['id']; manifest=core.read(root/'MANIFEST.json')
    selected=next(s for s in manifest['sessions'] if s['session_id']==session)
    action={'scope':selected['scope'],'variant':selected['variant'],'need_id':selected['scope']['need_id'],'model':POLICY['model'],'action':'conclude_candidate','args':{'reason':'synthetic mock'},'input_tokens':75,'output_tokens':0,'request_key':'stable-request-1'}
    return root,session,action

def _concurrent_attempt(args):
    root,session,action=args
    try:return ('ok',core.simulate(root,session,action,core.MockTransport())['request_id'])
    except Exception as exc:return (type(exc).__name__,str(exc))

class PilotIsolationTests(unittest.TestCase):
    def setUp(self):
        self.temp=TemporaryDirectory(prefix='p32b1-');self.addCleanup(self.temp.cleanup)
        self.root,self.session,self.action=fixture(self.temp.name)

    def test_two_distinct_ledgers_share_prefix_accounting_and_never_grant(self):
        status=core.status(self.root);self.assertEqual(status['profile'],'MOCK_ONLY');self.assertFalse(status['runtime_ready']);self.assertFalse(status['review_ready']);self.assertEqual(status['permission_grants'],[])
        sessions=core.read(self.root/'MANIFEST.json')['sessions'];self.assertEqual({x['variant'] for x in sessions},{'BASELINE','CONTEXT'});self.assertEqual(len({x['session_id'] for x in sessions}),2);self.assertEqual(len({x['prefix_id'] for x in sessions}),1);self.assertEqual(len(status['prefix_accounting']),1)
        self.assertEqual(sessions[0]['initial_state_binding'],sessions[1]['initial_state_binding'])
        raw=(self.root/'sessions'/sessions[0]['session_id']/'prefix.jsonl').read_bytes()
        for row in sessions:
            directory=self.root/'sessions'/row['session_id'];self.assertEqual((directory/'prefix.jsonl').read_bytes(),raw)
            events=core.Ledger(directory/'native').read();self.assertEqual(events[-1]['kind'],'pilot_observation_imported');self.assertEqual(events[-1]['permission_grants'],[])
            n=len(core.compat.events(raw));recorded=status['prefix_accounting'][row['prefix_id']]['usage']
            if recorded['status']=='KNOWN':self.assertEqual(recorded['usage'],core.RunState(events[:n]).usage())
            else:self.assertEqual(recorded['status'],'UNKNOWN')

    def test_scope_variant_model_action_and_transport_fences(self):
        wrong_variant='BASELINE' if self.action['variant']=='CONTEXT' else 'CONTEXT'
        for key,value in [('variant',wrong_variant),('model','other'),('action','search_corpus'),('need_id','foreign-need'),('scope',{**self.action['scope'],'search_query_id':'foreign-query'})]:
            with self.subTest(key=key),self.assertRaises(ValueError):core.simulate(self.root,self.session,{**self.action,key:value},core.MockTransport())
        with self.assertRaises(ValueError):core.simulate(self.root,self.session,self.action,lambda _: {})

    def test_timeout_after_egress_is_unknown_and_resume_never_resends(self):
        transport=core.MockTransport(fail=True)
        with self.assertRaises(TimeoutError):core.simulate(self.root,self.session,self.action,transport)
        self.assertEqual(len(transport.calls),1);first=core.resume(self.root);self.assertTrue(any(x['state']=='UNKNOWN' for x in first['attempts']))
        with self.assertRaises(ValueError):core.simulate(self.root,self.session,self.action,core.MockTransport())
        self.assertEqual(core.resume(self.root)['attempts'],first['attempts'])

    def test_unknown_outcome_blocks_the_other_variant_namespace_too(self):
        other=next(s['session_id'] for s in core.read(self.root/'MANIFEST.json')['sessions'] if s['session_id']!=self.session)
        with self.assertRaises(TimeoutError):core.simulate(self.root,self.session,self.action,core.MockTransport(fail=True))
        peer={**self.action,'scope':next(s['scope'] for s in core.read(self.root/'MANIFEST.json')['sessions'] if s['session_id']==other),
              'variant':next(s['variant'] for s in core.read(self.root/'MANIFEST.json')['sessions'] if s['session_id']==other)}
        with self.assertRaisesRegex(ValueError,'Unresolved request'):core.simulate(self.root,other,peer,core.MockTransport())

    def test_receipt_before_db_commit_recovers_but_stays_blocked(self):
        transport=core.MockTransport()
        with self.assertRaisesRegex(RuntimeError,'after_receipt'):core.simulate(self.root,self.session,self.action,transport,fault='after_receipt')
        row=core.resume(self.root)['attempts'][0];self.assertEqual(row['state'],'SUCCESS');self.assertEqual(len(transport.calls),1)
        self.assertEqual(core.simulate(self.root,self.session,self.action,core.MockTransport())['request_id'],row['id'])

    def test_each_admitted_crash_boundary_resumes_without_duplicate_send(self):
        for fault,want in [('after_admission','UNKNOWN'),('before_transport','UNKNOWN'),('after_transport','UNKNOWN'),('before_commit','RECEIPT')]:
            with self.subTest(fault=fault):
                root,session,action=fixture(Path(self.temp.name)/fault);transport=core.MockTransport()
                with self.assertRaises(RuntimeError):core.simulate(root,session,action,transport,fault=fault)
                row=core.resume(root)['attempts'][0];self.assertEqual(row['state'],'SUCCESS' if fault=='before_commit' else want)
                if fault=='before_commit':self.assertEqual(core.simulate(root,session,action,core.MockTransport())['request_id'],row['id'])
                else:
                    with self.assertRaises(ValueError):core.simulate(root,session,action,core.MockTransport())
                self.assertEqual(len(transport.calls),0 if fault in ('after_admission','before_transport') else 1)

    def test_pre_admission_crash_has_no_reservation_and_post_commit_is_idempotent(self):
        transport=core.MockTransport()
        with self.assertRaisesRegex(RuntimeError,'before_admission'):core.simulate(self.root,self.session,self.action,transport,fault='before_admission')
        self.assertEqual(core.status(self.root)['attempts'],[]);self.assertEqual(transport.calls,[])
        with self.assertRaisesRegex(RuntimeError,'after_commit'):core.simulate(self.root,self.session,self.action,transport,fault='after_commit')
        row=core.resume(self.root)['attempts'][0]['receipt'];
        row=json.loads(row);self.assertEqual(row['status'],'success');self.assertEqual(len(transport.calls),1)
        self.assertEqual(core.resume(self.root)['attempts'][0]['state'],'SUCCESS')
        self.assertEqual(core.simulate(self.root,self.session,self.action,core.MockTransport()),row)

    def test_process_exit_after_receipt_is_reconciled_from_durable_receipt(self):
        child=Path(self.temp.name)/'crash_after_receipt.py'
        code=('import os,sys; from pipeline_v2.experiments.cm4_r32_pilot import core; '
              'root,session,action=sys.argv[1],sys.argv[2],core.read(sys.argv[3]); '
              'core.fault_at=lambda actual,wanted: os._exit(73) if wanted=="after_receipt" and actual=="after_receipt" else None; '
              'core.simulate(root,session,action,core.MockTransport(),fault="after_receipt")')
        child.write_text(code,encoding='utf-8')
        action_file=Path(self.temp.name)/'action.json';action_file.write_text(json.dumps(self.action),encoding='utf-8')
        env=dict(os.environ);env['PYTHONPATH']=str(Path.cwd())+os.pathsep+env.get('PYTHONPATH','')
        result=subprocess.run([sys.executable,'-X','utf8','-B',str(child),str(self.root),self.session,str(action_file)],capture_output=True,env=env)
        self.assertEqual(result.returncode,73,result.stderr.decode(errors='replace'))
        attempts=core.resume(self.root)['attempts'];self.assertEqual(len(attempts),1);self.assertEqual(attempts[0]['state'],'SUCCESS')
        self.assertEqual(json.loads(attempts[0]['receipt'])['request_id'],attempts[0]['id'])

    def test_success_retry_is_idempotent_and_conclusion_closes_scope(self):
        action={**self.action,'request_key':'conclude'};transport=core.MockTransport()
        first=core.simulate(self.root,self.session,action,transport);self.assertEqual(core.simulate(self.root,self.session,action,transport),first);self.assertEqual(len(transport.calls),1)
        terminal={**self.action,'action':'conclude_search_query','request_key':'terminal'};core.simulate(self.root,self.session,terminal,core.MockTransport())
        with self.assertRaisesRegex(ValueError,'terminal'):core.simulate(self.root,self.session,{**action,'request_key':'after'},core.MockTransport())

    def test_source_tampering_blocks_before_transport(self):
        manifest=core.read(self.root/'MANIFEST.json');row=next(s for s in manifest['sessions'] if s['session_id']==self.session)
        prefix=self.root/'sessions'/self.session/'prefix.jsonl';prefix.write_bytes(prefix.read_bytes()+b' ')
        transport=core.MockTransport()
        with self.assertRaises(ValueError):core.simulate(self.root,self.session,self.action,transport)
        self.assertEqual(transport.calls,[])

    def test_observation_and_candidate_source_tampering_blocks_before_transport(self):
        directory=self.root/'sessions'/self.session
        observation=directory/'observation.json';saved=observation.read_bytes();observation.write_bytes(saved+b' ')
        transport=core.MockTransport()
        with self.assertRaises(ValueError):core.simulate(self.root,self.session,self.action,transport)
        self.assertEqual(transport.calls,[]);observation.write_bytes(saved)
        source_map=core.read(directory/'sources.json');source=directory/'sources'/next(iter(source_map.values()));saved=source.read_bytes();source.write_bytes(saved+b' changed')
        with self.assertRaises(ValueError):core.simulate(self.root,self.session,self.action,transport)
        self.assertEqual(transport.calls,[])

    def test_copied_namespace_cannot_become_a_second_pilot(self):
        copied=Path(self.temp.name)/'copied';shutil.copytree(self.root,copied)
        with self.assertRaisesRegex(ValueError,'Copied pilot root'):
            core.status(copied)

    def test_setup_rejects_output_inside_input_source_before_writing(self):
        source=Path(self.temp.name)/'source'
        adapter,selector,_,_,_=create(source,mode='dual-search-branch-action-null-v1')
        capture=core.read(adapter)['capture_inventory']['root'];output=Path(capture)/'pilot-output'
        with self.assertRaises(ValueError):core.setup(adapter,selector,output,POLICY)
        self.assertFalse(output.exists())

    def test_two_processes_for_same_request_share_one_registry_receipt(self):
        with multiprocessing.get_context('spawn').Pool(2) as pool:results=pool.map(_concurrent_attempt,[(str(self.root),self.session,self.action)]*2)
        self.assertGreaterEqual(sum(r[0]=='ok' for r in results),1)
        for kind, detail in results:
            if kind != 'ok':
                self.assertIn(kind, ('OperationalError', 'HarnessError'))
                accepted_busy = (kind == 'OperationalError' and 'locked' in detail.lower()) or (
                    kind == 'HarnessError' and 'another writer owns this run' in detail.lower())
                self.assertTrue(accepted_busy, (kind, detail))
        self.assertEqual(len(core.status(self.root)['attempts']),1)

    def test_five_separate_synthetic_fixture_runs_create_ten_mock_sessions(self):
        sessions=[];sent=0
        for i in range(5):
            root,_,_=fixture(Path(self.temp.name)/f'scope-{i}')
            status=core.status(root);manifest=core.read(root/'MANIFEST.json');sessions.extend(status['sessions'])
            for row in manifest['sessions']:
                action={'scope':row['scope'],'variant':row['variant'],'need_id':row['scope']['need_id'],'model':POLICY['model'],'action':'conclude_candidate','args':{},'input_tokens':10,'output_tokens':0,'request_key':f'pilot-{i}-{row["variant"]}'}
                core.simulate(root,row['session_id'],action,core.MockTransport());sent+=1
        self.assertEqual(len(sessions),10)
        self.assertEqual(sent,10)
        self.assertEqual(sum(row['state']=='ACTIVE' for row in sessions),10)

if __name__=='__main__':unittest.main()
