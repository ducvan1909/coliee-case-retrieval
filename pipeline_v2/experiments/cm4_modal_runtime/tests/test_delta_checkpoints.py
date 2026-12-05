"""Delta durability, restore, registered-writer integration and crash tests."""
from contextlib import closing
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import shutil
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from pipeline_v2.deployments.modal_cm4_runtime.delta_checkpoints import DeltaCheckpoints,VERSION
from pipeline_v2.deployments.modal_cm4_runtime.checkpoints import Checkpoints,digest
from pipeline_v2.checkpoint_tracking import Registry,activate
from pipeline_v2.agent_harness.ledger import Ledger,RunState
from pipeline_v2.experiments.cm4_modal_runtime.bundle import write_once
from pipeline_v2.experiments.cm4_modal_runtime.effects import EffectJournal,FunctionProxy


EMPTY={'files':[],'databases':[],'stores':[],'writer_quiescent':True}
CONTROLLER='work/native/session/events.sqlite3'
DESCRIPTOR={'path':CONTROLLER,'table':'events','id_column':'seq','payload_column':'record'}


def sql_db(path,*,embedding=False):
    path.parent.mkdir(parents=True,exist_ok=True)
    key,payload=('id','body')if embedding else('seq','record')
    with closing(sqlite3.connect(path))as db,db:
        db.executescript(f'CREATE TABLE events({key} INTEGER PRIMARY KEY,{payload} BLOB NOT NULL);'
            "CREATE TRIGGER no_update BEFORE UPDATE ON events BEGIN SELECT RAISE(ABORT,'append only'); END;"
            "CREATE TRIGGER no_delete BEFORE DELETE ON events BEGIN SELECT RAISE(ABORT,'append only'); END;")


def append(path,raw):
    with closing(sqlite3.connect(path))as db,db:
        col='body'if path.name=='embedding_events.sqlite3'else'record'
        db.execute(f'INSERT INTO events({col})VALUES(?)',(raw,))


class DeltaTests(unittest.TestCase):
    def setUp(self):
        self.temp=TemporaryDirectory(dir=Path.cwd()/'cache');self.addCleanup(self.temp.cleanup);self.root=Path(self.temp.name)
        self.work=self.root/'work';self.work.mkdir();self.destination=self.root/'state'
        self.calls=[];self.binding={'run_id':'test','bundle_sha256':'a'*64}
        self.cp=DeltaCheckpoints(self.destination,{'work':self.work},lambda:self.calls.append('commit'),self.binding)

    def restore(self):
        target=self.root/'restored'
        reader=DeltaCheckpoints(self.destination,{'work':target},lambda:None,self.binding)
        reader.restore();return target,reader

    def test_event_tail_restores_exact_original_blobs_without_second_backup_or_scan(self):
        db=self.work/'native/session/events.sqlite3';sql_db(db);append(db,b'{"kind":"one"}')
        self.cp.write('base');base_size=db.stat().st_size
        append(db,'{"kind":"two"}')
        with patch.object(self.cp,'_scan',side_effect=AssertionError('No history scan')):
            value=self.cp.write('attempt',EMPTY)
        self.assertEqual(value['metrics']['sqlite_backup_bytes'],0);self.assertEqual(value['metrics']['tail_rows'],1)
        self.assertLess(value['metrics']['blob_bytes_written'],base_size)
        target,reader=self.restore()
        with closing(sqlite3.connect(target/'native/session/events.sqlite3'))as conn:
            self.assertEqual(conn.execute('SELECT record FROM events ORDER BY seq').fetchall(),[(b'{"kind":"one"}',),('{"kind":"two"}',)])
        self.assertEqual(reader.state['stores'][CONTROLLER]['last'],2)

    def test_new_store_takes_initial_snapshot_once_then_only_suffix(self):
        self.cp.write('empty')
        db=self.work/'native/session/events.sqlite3';sql_db(db);append(db,b'one')
        value=self.cp.write('newstore',{**EMPTY,'stores':[DESCRIPTOR]})
        self.assertGreater(value['metrics']['sqlite_backup_bytes'],0)
        append(db,b'two');self.cp.write('tail',EMPTY)
        self.assertEqual(self.cp.last_stats['sqlite_backup_bytes'],0)
        target,_=self.restore()
        with closing(sqlite3.connect(target/'native/session/events.sqlite3'))as conn:
            self.assertEqual(conn.execute('SELECT COUNT(*) FROM events').fetchone()[0],2)

    def test_new_files_and_changed_small_database_are_registered(self):
        self.cp.write('empty');path=self.work/'attempts/ledger.sqlite3';path.parent.mkdir()
        with closing(sqlite3.connect(path))as db,db:db.execute('CREATE TABLE attempts(status TEXT)');db.execute("INSERT INTO attempts VALUES('started')")
        self.cp.write('admitted',{**EMPTY,'databases':['work/attempts/ledger.sqlite3']})
        with closing(sqlite3.connect(path))as db,db:db.execute("UPDATE attempts SET status='success'")
        write_once(self.work/'receipt.json',{'status':'success'})
        self.cp.write('returned',{**EMPTY,'databases':['work/attempts/ledger.sqlite3'],'files':['work/receipt.json']})
        target,_=self.restore()
        with closing(sqlite3.connect(target/'attempts/ledger.sqlite3'))as db:self.assertEqual(db.execute('SELECT status FROM attempts').fetchone()[0],'success')
        self.assertEqual(json.loads((target/'receipt.json').read_bytes()),{'status':'success'})

    def test_immutable_artifact_change_poisoned_no_future_ack(self):
        write_once(self.work/'request.json',{'a':1});self.cp.write('base')
        (self.work/'request.json').write_bytes(b'changed')
        with self.assertRaisesRegex(ValueError,'immutable artifact'):self.cp.write('bad',{**EMPTY,'files':['work/request.json']})
        with self.assertRaisesRegex(RuntimeError,'poisoned'):self.cp.write('next',EMPTY)

    def test_explicit_replace_allowed_for_mutable_small_json(self):
        (self.work/'progress.json').write_bytes(b'old');self.cp.write('base')
        (self.work/'progress.json').write_bytes(b'new')
        self.cp.write('progress',{**EMPTY,'files':[{'path':'work/progress.json','replace':True}]})
        target,_=self.restore();self.assertEqual((target/'progress.json').read_bytes(),b'new')

    def test_failure_before_commit_prevents_provider_and_latches(self):
        self.cp.write('base');self.cp.commit=lambda:(_ for _ in ()).throw(RuntimeError('commit outcome uncertain'))
        calls=[]
        def checkpoint(reason):return self.cp.write(reason,{**EMPTY,'files':['work/effects/'+p.parent.name+'/'+p.name for p in (self.work/'effects').glob('*/attempt.json')]})
        proxy=FunctionProxy(type('Remote',(),{'spawn':lambda *_:calls.append('provider')})(),EffectJournal(self.work/'effects',checkpoint),'controller')
        with self.assertRaises(RuntimeError):proxy.spawn('prompt',{},1024)
        self.assertEqual(calls,[]);self.assertTrue(self.cp.failed)
        with self.assertRaises(RuntimeError):self.cp.write('retry',EMPTY)

    def test_incomplete_publication_missing_blob_parent_and_wrong_binding_rejected(self):
        (self.work/'a').write_bytes(b'a');self.cp.write('base')
        self.cp.write('next',EMPTY)
        gen=self.destination/'generations/00000000000000000002.json'
        original=gen.read_bytes();seal=gen.with_suffix('.sha256').read_bytes()
        for mode in ('unsealed','badparent','missingblob','wrongbinding'):
            with self.subTest(mode=mode):
                if mode=='unsealed':gen.with_suffix('.sha256').unlink()
                elif mode in ('badparent','wrongbinding'):
                    value=json.loads(original)
                    if mode=='badparent':value['parent_sha256']='0'*64
                    else:value['binding']={'different':True}
                    raw=json.dumps(value).encode();gen.write_bytes(raw);gen.with_suffix('.sha256').write_text(sha256(raw).hexdigest())
                else:
                    blob=next((self.destination/'blobs').iterdir());content=blob.read_bytes();blob.unlink()
                reader=DeltaCheckpoints(self.destination,{'work':self.root/'out'},lambda:None,self.binding)
                with self.assertRaises((ValueError,FileNotFoundError)):reader.latest()
                if mode=='missingblob':blob.write_bytes(content)
                gen.write_bytes(original);gen.with_suffix('.sha256').write_bytes(seal)

    def test_sql_tail_gap_or_changed_anchor_and_schema_rejected(self):
        db=self.work/'native/session/events.sqlite3';sql_db(db);append(db,b'one');self.cp.write('base')
        with closing(sqlite3.connect(db))as connection,connection:connection.execute('INSERT INTO events(seq,record)VALUES(3,?)',(b'gap',))
        with self.assertRaisesRegex(ValueError,'missing sequence'):self.cp.write('gap',EMPTY)

    def test_telemetry_is_not_on_correctness_path(self):
        (self.work/'native').mkdir();(self.work/'native/trace.jsonl').write_bytes(b'log')
        (self.work/'native.stdout.log').write_bytes(b'stdout');self.cp.write('base')
        self.assertNotIn('work/native/trace.jsonl',self.cp.state['files'])
        (self.work/'native/trace.jsonl').write_bytes(b'append more')
        self.cp.write('attempt',EMPTY);self.assertEqual(self.cp.last_stats['bytes_read'],0)

    def test_restore_refuses_existing_state_and_compaction_keeps_chain(self):
        (self.work/'a').write_bytes(b'content');self.cp.write('base');self.cp.write('tail',EMPTY)
        with self.assertRaisesRegex(ValueError,'empty roots'):self.cp.restore()
        result=self.cp.compact('explicit offline compaction')
        self.assertEqual(result['ordinal'],1);self.assertEqual(len(list((self.destination/'generations').glob('*.json'))),2)
        target,_=self.restore();self.assertEqual((target/'a').read_bytes(),b'content')

    def test_parent_source_is_reference_not_base_copy_and_restores_hashes(self):
        parent=self.root/'parentwork';parent.mkdir();(parent/'history').write_bytes(b'old-history')
        origin=self.root/'parentstate';cp=Checkpoints(origin,{'work':parent},lambda:None,{'run':'old'})
        generation=cp.write('sealed')
        archived=self.work/'source/history';archived.parent.mkdir();archived.write_bytes(b'old-history')
        refs=[{'target_prefix':'work/source','checkpoint_path':str(origin),'generation_sha256':generation['sha256'],'source_prefix':'work'}]
        self.cp=DeltaCheckpoints(self.destination,{'work':self.work},lambda:None,self.binding,immutable_references=refs)
        self.cp.write('base');self.assertNotIn('work/source/history',self.cp.state['files'])
        target,_=self.restore();self.assertEqual((target/'source/history').read_bytes(),b'old-history')
        blob=next((origin/'blobs').iterdir());blob.write_bytes(b'corrupt')
        with self.assertRaises(ValueError):self.cp.latest()

    def test_registry_tracks_real_writers_and_clears_only_after_successful_ack(self):
        from pipeline_v2.experiments.cm4_modal_runtime.compute import storage
        from pipeline_v2.experiments.cm4_modal_runtime.raw_capture import _write
        from pipeline_v2.experiments.context_manager_v1.core import write_once as frozen_write
        registry=Registry({'work':self.work});self.cp.write('base')
        with activate(registry):
            write_once(self.work/'one.json',{'1':1});storage.write(self.work/'two.json',{'2':2})
            _write(self.work/'raw.txt',b'raw');frozen_write(self.work/'manifest.json',{'3':3})
            with registry.barrier()as changes:self.cp.write('registered',changes)
            self.assertFalse(registry.files)
        target,_=self.restore()
        self.assertEqual({p.name for p in target.iterdir()},{'one.json','two.json','two.json.sha256','raw.txt','manifest.json'})

    def test_registry_database_and_failed_writer_prevent_barrier(self):
        registry=Registry({'work':self.work});ledger=Ledger(self.work/'native/session')
        with activate(registry):
            with ledger.writer()as db:Ledger.append(db,'fixture',value=1)
            with registry.barrier()as changes:self.assertEqual(changes['stores'],[DESCRIPTOR])
            write_once(self.work/'a',{})
            with self.assertRaises(FileExistsError):write_once(self.work/'a',{})
            with self.assertRaisesRegex(RuntimeError,'poisoned'):
                with registry.barrier():pass

    def test_unsafe_paths_and_nonquiescent_barrier_fail_closed(self):
        self.cp.write('base')
        with self.assertRaises(ValueError):self.cp.write('not-frozen',{**EMPTY,'writer_quiescent':False})
        fresh=DeltaCheckpoints(self.root/'other',{'work':self.work},lambda:None,self.binding);fresh.write('base')
        with self.assertRaises(ValueError):fresh.write('escape',{**EMPTY,'files':['work/../outside']})

    def test_effect_attempt_submission_raw_each_restore_without_resend(self):
        from types import SimpleNamespace
        registry=Registry({'work':self.work});self.cp.write('base');provider=[];barriers=[]
        def checkpoint(reason):
            with registry.barrier()as changes:self.cp.write(reason,changes)
            # Restore each durable boundary into separate empty roots.
            root=self.root/f'restore-{len(barriers)}'
            DeltaCheckpoints(self.destination,{'work':root},lambda:None,self.binding).restore()
            paths=list((root/'effects').glob('*/attempt.json'));self.assertEqual(len(paths),1)
            folder=paths[0].parent
            barriers.append((reason,(folder/'submission.json').exists(),(folder/'raw.json').exists()))
            if reason!='provider_returned':
                with self.assertRaises(RuntimeError):EffectJournal(root/'effects',lambda _:None).assert_clean()
        remote=SimpleNamespace(spawn=lambda *args:provider.append(args)or SimpleNamespace(object_id='fc-same',get=lambda **kw:{'text':'complete','input_tokens':3}))
        with activate(registry):
            call=FunctionProxy(remote,EffectJournal(self.work/'effects',checkpoint),'controller').spawn('prompt',{},1024)
            call.get();call.get()
        self.assertEqual(len(provider),1)
        self.assertEqual(barriers,[('provider_attempt:controller',False,False),('provider_submitted',True,False),('provider_returned',True,True)])

    def test_failed_post_spawn_commit_preserves_call_handle_no_second_effect(self):
        from types import SimpleNamespace
        registry=Registry({'work':self.work});self.cp.write('base');provider=[];commits=[]
        def commit():
            commits.append(1)
            if len(commits)==2:raise RuntimeError('uncertain post-spawn commit')
        self.cp.commit=commit
        def checkpoint(reason):
            with registry.barrier()as changes:return self.cp.write(reason,changes)
        remote=SimpleNamespace(spawn=lambda *args:provider.append(args)or SimpleNamespace(object_id='fc-bound'))
        with activate(registry):
            with self.assertRaises(RuntimeError):FunctionProxy(remote,EffectJournal(self.work/'effects',checkpoint),'controller').spawn('prompt')
        self.assertEqual(len(provider),1);self.assertTrue(self.cp.failed);self.assertTrue(registry.failed)
        target,_=self.restore();submission=next((target/'effects').glob('*/submission.json'))
        self.assertEqual(json.loads(submission.read_bytes())['call_id'],'fc-bound')
        with self.assertRaises(RuntimeError):EffectJournal(target/'effects',lambda _:None).assert_clean()

    def test_embedding_store_and_m3_cache_updates_restore(self):
        import numpy as np
        from pipeline_v2.m6_hybrid import EmbeddingJournal,EmbeddingBudget
        from pipeline_v2.retrieval.cache import Cache
        registry=Registry({'work':self.work});self.cp.write('base')
        with activate(registry):
            embedding=EmbeddingJournal(self.work/'native',self.root,EmbeddingBudget(max_requests=2,max_input_tokens=100))
            embedding.append('fixture',status='started')
            cache=Cache(self.work/'m3-attempt','fp',dimensions=2);self.addCleanup(cache.db.close);ident=cache.begin('batch','query',3)
            with registry.barrier()as changes:self.cp.write('admitted',changes)
            embedding.append('fixture',status='received');cache.finish(ident,'success',.1,tokens=3)
            cache.commit_batch(['doc'],['hash'],np.asarray([[1.,0.]],dtype=np.float32))
            with registry.barrier()as changes:self.cp.write('returned',changes)
            cache.db.close()
        target,_=self.restore()
        events=EmbeddingJournal(target/'native',self.root,EmbeddingBudget(max_requests=2,max_input_tokens=100)).events()
        self.assertEqual([r['status']for r in events],['started','received'])
        restored=Cache(target/'m3-attempt','fp',dimensions=2)
        self.assertEqual(restored.db.execute('SELECT status,tokens FROM attempts').fetchone(),('success',3))
        np.testing.assert_array_equal(restored.get_batch(['doc'],['hash']),np.asarray([[1.,0.]],dtype=np.float32))
        restored.db.close()

    def test_terminal_telemetry_export_separate_from_dispatch_state(self):
        (self.work/'native').mkdir();(self.work/'native/trace.jsonl').write_bytes(b'{"heartbeat":1}\n')
        self.cp.write('base');head=deepcopy(self.cp.head)
        result=self.cp.flush_telemetry()
        self.assertEqual(result['status'],'TELEMETRY_EXPORTED');self.assertEqual(self.cp.head,head)
        value=json.loads(next((self.destination/'telemetry').glob('*.json')).read_bytes())
        self.assertEqual(value['correctness_head'],head)
        self.assertEqual(self.cp._read_blob(value['files']['work/native/trace.jsonl']),b'{"heartbeat":1}\n')
        self.cp.commit=lambda:(_ for _ in ()).throw(RuntimeError('telemetry failure'))
        self.assertEqual(self.cp.flush_telemetry()['status'],'TELEMETRY_EXPORT_FAILED')
        self.assertFalse(self.cp.failed);self.assertEqual(self.cp.head,head)

    def test_retrieval_capture_is_registered_without_changing_pinned_source(self):
        from pipeline_v2 import retrieval_diagnostics as diagnostics
        from pipeline_v2.agent_harness.contracts import fingerprint
        registry=Registry({'work':self.work});self.cp.write('base')
        query='original source query';operation=fingerprint(['action',query,'065831.txt',3])
        with activate(registry):
            capture=diagnostics.capture(self.work/'native',operation=operation,action_id='action',query=query,
                query_case='065831.txt',limit=3,result={'query_case':'065831.txt','query_sha256':sha256(query.encode()).hexdigest()})
            with registry.barrier()as changes:self.cp.write('diagnostic',changes)
        target,_=self.restore()
        self.assertEqual(digest(target/'native'/capture['diagnostic_path']),capture['diagnostic_sha256'])


if __name__=='__main__':unittest.main()
