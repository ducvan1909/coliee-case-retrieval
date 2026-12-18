"""Full synthetic continuation and durable authority regressions."""
import shutil,tempfile,unittest,subprocess,sys,time
from pathlib import Path
from unittest.mock import patch
from pipeline_v2.reviews.cm4_quality_r2_7e.make_fixture import create_fixture,clone_fixture,scores,INTERRUPTED
from pipeline_v2.experiments.cm4_controlled_rerank import continuation as c
from pipeline_v2.experiments.cm4_controlled_rerank.legacy_snapshot import file_inventory
from pipeline_v2.experiments.cm4_controlled_rerank.contracts import read
from pipeline_v2.experiments.cm4_controlled_rerank.transport import MockTransport
from pipeline_v2.experiments.cm4_controlled_rerank.engine import execute as uninterrupted

class ContinuationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory(prefix='r27et-');cls.root=Path(cls.tmp.name)
        cls.seed=cls.root/'seed';create_fixture(cls.seed)
    @classmethod
    def tearDownClass(cls):cls.tmp.cleanup()
    def setUp(self):
        self.tmpcase=tempfile.TemporaryDirectory(prefix='r27ec-');self.addCleanup(self.tmpcase.cleanup)
        self.root=Path(self.tmpcase.name);self.fixture=clone_fixture(self.seed,self.root/'f')
        self.config=self.fixture/'config_unsent.json';self.child=self.root/'child'
    def test_unknown_has_no_child_or_send(self):
        with patch.object(MockTransport,'submit',side_effect=AssertionError('No send')):
            result=c.initialize(self.fixture/'config_unknown.json',self.child)
        self.assertEqual(result['status'],'BLOCKED_UNKNOWN');self.assertFalse(self.child.exists())
    def test_unsent_full_merge_matches_uninterrupted_oracle(self):
        parent=file_inventory(self.fixture/'parent');c.initialize(self.config,self.child)
        actual=c.execute(self.config,self.child)
        self.assertEqual(actual['status'],'COMPLETE');self.assertEqual(actual['merged_arms'],153)
        self.assertEqual(actual['child_success'],24);self.assertEqual(actual['child_reservations']['pairs'],1827)
        self.assertEqual(actual['child_reservations']['tokens'],1005272)
        self.assertEqual(actual['accounted_padded_tokens'],4896535)
        c.execute(self.config,self.child)
        db,state,resolution,rows,result,recovered=c.open_child(self.config,self.child)
        db.close()
        self.assertEqual(len(rows)+len(state['rows']),125)
        for logical,value in result.items():self.assertEqual(value['receipt']['scores'],scores(state['arms'][logical]))
        oracle=uninterrupted(state['bundle'],self.root/'oracle')
        self.assertEqual(len(oracle['attempts']),124);self.assertEqual(oracle['cache_hits'],29)
        self.assertEqual(oracle['known_input_tokens'],actual['known_raw_tokens'])
        self.assertEqual(oracle['reserved']['tokens'],actual['accounted_padded_tokens'])
        self.assertEqual(parent,file_inventory(self.fixture/'parent'))
    def test_missing_ready_child_database_not_repaired(self):
        c.initialize(self.config,self.child);(self.child/'continuation.sqlite3').unlink()
        with self.assertRaises(ValueError):c.initialize(self.config,self.child)
    def test_missing_both_registry_authorities_not_recreated(self):
        c.initialize(self.config,self.child)
        registry=self.fixture/'registry'
        for path in registry.glob('*'):
            if path.name!='process.lock':path.unlink()
        with self.assertRaises(ValueError):c.initialize(self.config,self.root/'other')
    def test_external_dispatch_fence_blocks_child_only_rollback(self):
        c.initialize(self.config,self.child);backup=self.root/'backup';shutil.copytree(self.child,backup)
        class FailSecond(MockTransport):
            count=0
            def submit(self,*args):
                self.count+=1
                if self.count==2:raise TimeoutError('mock interruption')
                return super().submit(*args)
        with self.assertRaises(TimeoutError):c.execute(self.config,self.child,transport=FailSecond({}))
        self.assertTrue(self.child.resolve().is_relative_to(self.root.resolve()))
        shutil.rmtree(self.child);shutil.copytree(backup,self.child)
        with patch.object(MockTransport,'submit',side_effect=AssertionError('No resend')):
            with self.assertRaisesRegex(ValueError,'fence'):c.execute(self.config,self.child)
    def test_receipt_recovered_continuation_sends_only_23(self):
        fresh=self.root/'receipt_fixture';create_fixture(fresh,'after-receipt')
        config=fresh/'config_collect.json';child=self.root/'recovered'
        before=file_inventory(fresh/'parent');c.initialize(config,child)
        c.collect(config,child,receipt_path=fresh/'backend'/(INTERRUPTED+'.json'))
        actual=c.execute(config,child)
        self.assertEqual(actual['status'],'COMPLETE')
        self.assertEqual(actual['child_success'],23)
        self.assertEqual(actual['child_reservations']['pairs'],1738)
        self.assertEqual(actual['child_reservations']['tokens'],965537)
        self.assertEqual(actual['accounted_padded_tokens'],4896535)
        self.assertEqual(before,file_inventory(fresh/'parent'))

    def test_unattested_local_receipt_is_not_imported(self):
        config=self.fixture/'config_collect.json';c.initialize(config,self.child)
        path=self.root/'invented.json';path.write_text('{}')
        with self.assertRaisesRegex(ValueError,'checksum'):c.collect(config,self.child,receipt_path=path)

    def test_two_processes_same_continuation_do_not_duplicate(self):
        c.initialize(self.config,self.child)
        command=[sys.executable,'-X','utf8','-B','-m','pipeline_v2.experiments.cm4_controlled_rerank.continuation_cli','execute','--config',str(self.config),'--child',str(self.child)]
        first=subprocess.Popen(command,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,encoding='utf-8')
        deadline=time.monotonic()+20
        while not list((self.child/'attempts').glob('*/intent.json')) and time.monotonic()<deadline:time.sleep(.02)
        second=subprocess.run(command,capture_output=True,text=True,encoding='utf-8',timeout=90)
        out,err=first.communicate(timeout=90)
        self.assertEqual(first.returncode,0,out+err)
        self.assertEqual(second.returncode,2,second.stdout+second.stderr)
        result=c.status(self.config,self.child)
        self.assertEqual(result['child_success'],24)
        self.assertEqual(result['merged_arms'],153)
        self.assertEqual(result['child_reservations']['requests'],24)

    def test_crash_after_manifest_resumes_only_same_child(self):
        original=c.durable
        def interrupted(path,value):
            original(path,value)
            if Path(path).name=='manifest.json':raise SystemExit('mock process crash')
        with patch.object(c,'durable',side_effect=interrupted):
            with self.assertRaises(SystemExit):c.initialize(self.config,self.child)
        self.assertEqual(c.initialize(self.config,self.child)['merged_arms'],123)
        with self.assertRaises(ValueError):c.initialize(self.config,self.root/'other')
    def test_crash_after_external_fence_before_db_blocks_without_send(self):
        c.initialize(self.config,self.child);original=c.durable
        def interrupted(path,value):
            original(path,value)
            if Path(path).name=='intent.json':raise SystemExit('mock crash after durable intent')
        with patch.object(c,'durable',side_effect=interrupted),patch.object(MockTransport,'submit',side_effect=AssertionError('must not submit')):
            with self.assertRaises(SystemExit):c.execute(self.config,self.child)
        with self.assertRaisesRegex(ValueError,'fence'):c.execute(self.config,self.child)
    def test_child_receipt_before_db_commit_collects_without_resend(self):
        c.initialize(self.config,self.child)
        class CrashReceipt(MockTransport):
            calls=0
            def submit(self,*args):
                self.calls+=1;value=super().submit(*args)
                raise SystemExit('mock crash after receipt before DB success')
        transport=CrashReceipt(read(self.fixture/'parent/bundle.json')['mock_plan'])
        with self.assertRaises(SystemExit):c.execute(self.config,self.child,transport=transport)
        with self.assertRaises(ValueError):c.execute(self.config,self.child)
        self.assertEqual(c.collect(self.config,self.child)['status'],'CHILD_RECEIPT_COLLECTED')
        done=c.execute(self.config,self.child)
        self.assertEqual(done['child_success'],24);self.assertEqual(done['merged_arms'],153)
        self.assertEqual(transport.calls,1)

    def test_crash_after_success_or_alias_commit_never_resends(self):
        for phase in ('success','alias'):
            fixture=clone_fixture(self.seed,self.root/('cut_'+phase))
            config=fixture/'config_unsent.json';child=self.root/('child_'+phase)
            c.initialize(config,child)
            original=c.child_database;control={'crashed':False}
            class Proxy:
                pending=False
                def __init__(self,db):self.db=db
                def __getattr__(self,key):return getattr(self.db,key)
                def execute(self,sql,*args):
                    target="UPDATE attempts SET state='SUCCESS'" if phase=='success' else 'INSERT INTO aliases'
                    if sql.startswith(target):self.pending=True
                    return self.db.execute(sql,*args)
                def commit(self):
                    self.db.commit()
                    if self.pending and not control['crashed']:
                        self.pending=False;control['crashed']=True
                        raise SystemExit('mock crash after '+phase+' DB commit')
            class Counting(MockTransport):
                calls=0
                def submit(self,*args):self.calls+=1;return super().submit(*args)
            transport=Counting(read(fixture/'parent/bundle.json')['mock_plan'])
            with patch.object(c,'child_database',side_effect=lambda path:Proxy(original(path))):
                with self.assertRaises(SystemExit):c.execute(config,child,transport=transport)
            done=c.execute(config,child,transport=transport)
            self.assertTrue(control['crashed'])
            self.assertEqual(transport.calls,24)
            self.assertEqual(done['merged_arms'],153)
            db=c.child_database(child)
            try:self.assertEqual(db.execute('SELECT count(*) FROM aliases').fetchone()[0],6)
            finally:db.close()

    def test_orphan_recovered_receipt_requires_independent_hash(self):
        from pipeline_v2.experiments.cm4_controlled_rerank.contracts import logical_id
        from pipeline_v2.agent_harness.contracts import fingerprint
        import json
        from hashlib import sha256
        from pipeline_v2.reviews.cm4_quality_r2_7e.make_fixture import sign,write
        config=self.fixture/'config_collect.json'
        packet=read(self.fixture/'proof_collect.json')
        bundle=read(self.fixture/'parent/bundle.json')
        target=packet['resolution']['payload']['logical_id']
        arm=next(a for a in bundle['arms'] if logical_id(a,bundle['scorer'])==target)
        receipt=dict(logical_id=target,attempt_id=INTERRUPTED,mode='mock',
            call_id=packet['resolution']['payload']['records']['call_id'],
            request_id=packet['resolution']['payload']['request_id'],scores=scores(arm),
            pair_tokens=arm['pair_tokens'],model=bundle['scorer']['model'],
            revision=bundle['scorer']['revision'],input_tokens=sum(arm['pair_tokens']),output_tokens=0)
        raw=json.dumps(receipt,indent=4).encode()
        packet['resolution']['payload']['records']['local_receipt_sha256']=sha256(raw).hexdigest()
        key=(self.fixture/'trust/mock.key').read_bytes()
        packet['resolution']=sign(packet['resolution']['payload'],key)
        write(self.fixture/'proof_collect.json',packet)
        c.initialize(config,self.child)
        forged=dict(receipt,scores=list(receipt['scores']))
        forged['scores'][0]+=0.01
        recovery=self.child/'recovered_receipt.json';recovery.write_text(json.dumps(forged),encoding='utf-8')
        with patch.object(MockTransport,'submit',side_effect=AssertionError('No send')):
            with self.assertRaisesRegex(ValueError,'independent checksum'):c.status(config,self.child)
        # The legitimate separately authenticated bytes recover file-before-meta.
        recovery.write_bytes(raw)
        actual=c.status(config,self.child)
        self.assertEqual(actual['merged_arms'],124)
        self.assertEqual(actual['current_child_remaining']['requests'],23)

    def test_incomplete_merge_cannot_read_gold(self):
        c.initialize(self.config,self.child)
        with patch('pipeline_v2.experiments.cm4_controlled_rerank.evaluation.read',side_effect=AssertionError('gold opened')):
            with self.assertRaisesRegex(ValueError,'incomplete'):c.evaluate(self.config,self.child,self.root/'gold.json')

if __name__=='__main__':unittest.main()
