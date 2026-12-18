"""Decision B is a single replacement, never an unsent classification."""
import json,shutil,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from pipeline_v2.experiments.cm4_controlled_rerank import continuation as c
from pipeline_v2.experiments.cm4_controlled_rerank.contracts import read
from pipeline_v2.experiments.cm4_controlled_rerank.legacy_snapshot import file_inventory
from pipeline_v2.experiments.cm4_controlled_rerank.transport import MockTransport
from pipeline_v2.reviews.cm4_quality_r2_7e.make_fixture import clone_fixture,scores
from pipeline_v2.reviews.cm4_quality_r2_7e1.fixture import configure,create_fixture


class ApprovedBindingTests(unittest.TestCase):
    def test_independent_timeline_and_schemas(self):
        from pipeline_v2.experiments.cm4_controlled_rerank.replacement import APPROVED, DECISION_COMMIT
        # Expected ID from ATTEMPT_101_TIMELINE.json, verified against the pinned bundle.
        expected = '0486319e32f70c94f05f87754a383b752b8d8c52321f51dfa0be7d01af255d49'
        self.assertEqual(APPROVED['request_id'], expected)
        self.assertEqual(DECISION_COMMIT, 'ada4de121ace11b1b5adeb8991e060ab46b1de0d')
        root = Path(__file__).resolve().parents[3] / 'reviews' / 'cm4_quality_r2_7e1'
        for name in ('RECONCILIATION', 'LATE_ORIGINAL'):
            props = read(root / (name + '.schema.json'))['properties']
            for field in ('attempt_id', 'logical_id', 'request_id'):
                self.assertEqual(props[field]['const'], APPROVED[field])
            if name == 'RECONCILIATION':
                self.assertEqual(props['decision_commit']['const'], DECISION_COMMIT)


class ReplacementTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory(prefix='r27e1s-');cls.seed=Path(cls.tmp.name)/'s';create_fixture(cls.seed)
    @classmethod
    def tearDownClass(cls):cls.tmp.cleanup()
    def setUp(self):
        self.tmpcase=tempfile.TemporaryDirectory(prefix='r27e1c-');self.addCleanup(self.tmpcase.cleanup)
        self.root=Path(self.tmpcase.name);self.fixture=clone_fixture(self.seed,self.root/'f')
        self.config=configure(self.fixture);self.child=self.root/'child'
    def test_complete_oracle_replay_parent_unchanged(self):
        before=file_inventory(self.fixture/'parent');c.initialize(self.config,self.child)
        result=c.execute(self.config,self.child);self.assertEqual(result['merged_arms'],153)
        self.assertEqual(result['initial_child_allowance']['raw_tokens'],765476)
        self.assertEqual(result['known_raw_tokens'],3590028)
        self.assertEqual(result['child_success'],24);self.assertEqual(result['unknown_usage'],1)
        self.assertEqual(result['initial_child_allowance']['parent_intent_disposition'],'UNKNOWN_REPLACED')
        db,state,resolution,rows,merged,_=c.open_child(self.config,self.child);db.close()
        self.assertEqual(rows[0]['logical'],state['unresolved'][0]['logical'])
        intent=read(self.child/'attempts'/rows[0]['id']/'intent.json')
        self.assertEqual(intent['replacement_for'],state['unresolved'][0]['id'])
        for logical,value in merged.items():self.assertEqual(value['receipt']['scores'],scores(state['arms'][logical]))
        with patch.object(MockTransport,'submit',side_effect=AssertionError('Duplicate')):c.execute(self.config,self.child)
        self.assertEqual(before,file_inventory(self.fixture/'parent'))
    def test_reject_every_reconciliation_field(self):
        path=self.fixture/'replacement_reconciliation.json';record=read(path)
        for key in record:
            with self.subTest(key=key):
                changed=dict(record);changed[key]='WRONG';path.write_text(json.dumps(changed))
                with self.assertRaises(ValueError):c.load_context(self.config)
        path.write_text(json.dumps(record))
    def test_mock_cannot_claim_real(self):
        value=read(self.config);value['replacement_b']['mode']='real';self.config.write_text(json.dumps(value))
        with self.assertRaises(ValueError):c.load_context(self.config)
    def test_changed_registry_and_child_and_proof_block(self):
        c.initialize(self.config,self.child)
        with self.assertRaises(ValueError):c.initialize(self.config,self.root/'other')
        with self.assertRaises(ValueError):c.initialize(self.fixture/'config_unsent.json',self.child)
        policy=self.fixture/'policy.json';value=read(policy);value['registry_root']=str(self.root/'new');policy.write_text(json.dumps(value))
        with self.assertRaises(ValueError):c.initialize(self.config,self.child)
    def test_replacement_failure_blocks_all_pending(self):
        c.initialize(self.config,self.child)
        class Failing(MockTransport):
            count=0
            def submit(self,*args):self.count+=1;raise TimeoutError('uncertain')
        transport=Failing({})
        with self.assertRaises(TimeoutError):c.execute(self.config,self.child,transport=transport)
        self.assertEqual(transport.count,1)
        with self.assertRaises(ValueError):c.execute(self.config,self.child,transport=transport)
        self.assertEqual(transport.count,1)
        with self.assertRaises(ValueError):c.evaluate(self.config,self.child,self.root/'MUST_NOT_READ_GOLD')
    def test_fence_crash_blocks_replay(self):
        c.initialize(self.config,self.child);original=c.durable
        def stop(path,value):
            if Path(path).name=='intent.json':raise RuntimeError('crash after fence')
            return original(path,value)
        with patch.object(c,'durable',side_effect=stop):
            with self.assertRaises(RuntimeError):c.execute(self.config,self.child)
        with patch.object(MockTransport,'submit',side_effect=AssertionError('Duplicate')):
            with self.assertRaisesRegex(ValueError,'fence'):c.execute(self.config,self.child)
    def test_extra_parent_file_rejected(self):
        (self.fixture/'parent/extra').write_text('x')
        with self.assertRaises(ValueError):c.load_context(self.config)

    def test_late_original_never_unblocks_replacement_failure(self):
        c.initialize(self.config,self.child)
        class ReceiptThenTimeout(MockTransport):
            def submit(self,*args):super().submit(*args);raise TimeoutError('receipt before commit')
        with self.assertRaises(TimeoutError):c.execute(self.config,self.child,transport=ReceiptThenTimeout({}))
        _,state,_=c.load_context(self.config);original=state['unresolved'][0]
        row=next((self.child/'attempts').iterdir());late=read(row/'raw_receipt.json')
        late.update(attempt_id=original['id'],call_id='mock-original',scores=[.01]*len(late['scores']))
        path=self.root/'late.json';path.write_text(json.dumps(late))
        archived=c.collect_late_original(self.config,self.child,path)
        self.assertEqual(archived['selected_winner'],'replacement')
        with self.assertRaises(ValueError):c.execute(self.config,self.child)
        self.assertEqual(c.status(self.config,self.child)['child_intents'],1)
        c.collect(self.config,self.child)
        status=c.execute(self.config,self.child);self.assertEqual(status['merged_arms'],153)
        db,_,_,_,result,_=c.open_child(self.config,self.child);db.close()
        self.assertNotEqual(result[original['logical']]['receipt']['scores'],late['scores'])
    def test_before_fence_crash_can_resume(self):
        c.initialize(self.config,self.child);original=c.dispatch_fences
        def stop(*args,**kwargs):
            if len(args)>3 or kwargs.get('event') is not None:raise RuntimeError('before fence')
            return original(*args,**kwargs)
        with patch.object(c,'dispatch_fences',side_effect=stop):
            with self.assertRaises(RuntimeError):c.execute(self.config,self.child)
        self.assertEqual(c.status(self.config,self.child)['child_intents'],0)
        self.assertEqual(c.execute(self.config,self.child)['merged_arms'],153)
    def test_missing_parent_file_rejected(self):
        path=next((self.fixture/'parent').rglob('intent.json'));path.unlink()
        with self.assertRaises(ValueError):c.load_context(self.config)
    def test_root_and_reconciliation_modified_together_rejected(self):
        policy=self.fixture/'policy.json';value=read(policy);value['registry_root']=str(self.root/'new');policy.write_text(json.dumps(value))
        packet=self.fixture/'replacement_reconciliation.json';record=read(packet);record['registry_root']=value['registry_root'];packet.write_text(json.dumps(record))
        with self.assertRaises(ValueError):c.load_context(self.config)

    def test_real_pinned_manifest_guard_before_snapshot_access(self):
        from pipeline_v2.experiments.cm4_controlled_rerank.replacement import real_audit
        manifest=self.root/'bad_manifest.json';manifest.write_text('{}')
        checkpoint=self.root/'checkpoint.json';checkpoint.write_text('{}')
        config={'replacement_b':{'mode':'real','reconciliation':'unused','snapshot_manifest':str(manifest),'checkpoint':str(checkpoint)}}
        with self.assertRaisesRegex(ValueError,'hash mismatch'):real_audit(config)
    def test_real_and_proof_parent_keys_canonical_and_root_fixed(self):
        from pipeline_v2.experiments.cm4_controlled_rerank.replacement import APPROVED,REAL_REGISTRY_ROOT,enforce_real_registry
        state={'bundle':{'mode':'real'},'unresolved':[{'id':APPROVED['attempt_id']}],
               'policy':{'registry_root':str(REAL_REGISTRY_ROOT)},'parent_key':'arbitrary-inventory-format'}
        enforce_real_registry(state);key=state['parent_key'];state['parent_key']='different-proof-format'
        enforce_real_registry(state);self.assertEqual(state['parent_key'],key)
        state['policy']['registry_root']=str(self.root/'newroot')
        with self.assertRaises(ValueError):enforce_real_registry(state)
    def test_two_processes_share_one_replacement(self):
        import subprocess,sys,time
        c.initialize(self.config,self.child)
        args=[sys.executable,'-X','utf8','-B','-m','pipeline_v2.experiments.cm4_controlled_rerank.continuation_cli','execute','--config',str(self.config),'--child',str(self.child)]
        first=subprocess.Popen(args,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        second=subprocess.run(args,capture_output=True,timeout=180)
        first.communicate(timeout=180)
        status=c.status(self.config,self.child)
        self.assertEqual(status['child_intents'],24)
        self.assertEqual(status['merged_arms'],153)

class RealDecisionGuards(unittest.TestCase):
    def test_real_decision_synthetic_state_and_every_record_binding(self):
        from hashlib import sha256
        from pipeline_v2.experiments.cm4_controlled_rerank import replacement as b
        with tempfile.TemporaryDirectory(prefix='r27e1real-') as tmp:
            root=Path(tmp);directory=root/'measurement/attempts'/b.APPROVED['attempt_id'];directory.mkdir(parents=True)
            (directory/'intent.json').write_text('{}')
            manifest=root/'manifest.json';manifest.write_text(json.dumps({'generated_utc':'2026-01-01T00:00:00Z'}))
            evidence=root/'evidence.txt';evidence.write_text('SYNTHETIC_ONLY')
            arm={k:b.APPROVED[k] for k in ('run_id','query_case_id','search_query_id','variant')};arm['pair_tokens']=[25219]
            original={'id':b.APPROVED['attempt_id'],'logical':b.APPROVED['logical_id'],'state':'INTENT'}
            arms={original['logical']:arm};rows=[original];success={}
            for index in range(100):
                key=str(index);variant='BASELINE' if index<41 else ('PROPOSITION' if index<81 else 'CONTEXT')
                arms[key]={'variant':variant};rows.append({'logical':key,'state':'SUCCESS'})
                success[key]={'receipt':{'input_tokens':28245+(52 if index==0 else 0)}}
            state={'snapshot':str(root),'parent_digest':'a'*64,'unresolved':[original],'arms':arms,'rows':rows,'success':success,'bundle':{'scorer':{}}}
            record=dict(schema='CM4_REPLACEMENT_REAL_V1',mode='real',decision_commit=b.DECISION_COMMIT,
                manifest_sha256=b.APPROVED['manifest_sha256'],checkpoint_sha256=b.APPROVED['checkpoint_sha256'],
                parent_digest='a'*64,attempt_id=original['id'],logical_id=original['logical'],request_id=b.APPROVED['request_id'],
                registry_root=str(b.REAL_REGISTRY_ROOT.resolve()),writer_stopped=True,backend_checked=True,active=False,
                admission_found=False,submission_found=False,receipt_found=False,runner_stopped=True,registry_checked=True,call_id_found=False,
                checked_utc='2026-12-18T00:00:00Z',conclusion='INTENT_ONLY_UNKNOWN_ACCEPTED_B',coverage_limitations=['SYNTHETIC incomplete listing'],
                evidence_refs={str(evidence):sha256(evidence.read_bytes()).hexdigest()})
            packet=root/'reconciliation.json';config={'replacement_b':{'reconciliation':str(packet),'snapshot_manifest':str(manifest)}}
            reservation={'pairs':89,'batches':12,'tokens':39735}
            with patch.object(b,'validate_real_forecast'),patch.object(b,'request_id',return_value=b.APPROVED['request_id']),patch('pipeline_v2.experiments.cm4_controlled_rerank.contracts.costs',return_value=reservation):
                packet.write_text(json.dumps(record));self.assertEqual(b.real_decision(config,state)['status'],'REPLACEMENT_AUTHORIZED')
                for key in record:
                    with self.subTest(binding=key):
                        changed=dict(record);changed[key]=1 if isinstance(record[key],bool) else 'WRONG';packet.write_text(json.dumps(changed))
                        with self.assertRaises((ValueError,TypeError,KeyError)):b.real_decision(config,state)
