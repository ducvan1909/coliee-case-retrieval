"""No-network CPU-gate protocol regression on fixture stores."""
from contextlib import closing,contextmanager
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from pipeline_v2.deployments.modal_cm4_runtime import gen272_rehearsal_service as s
from pipeline_v2.experiments.cm4_modal_runtime.bundle import digest,write_once
from .test_resume_service import MemoryOwners


class Gen272RehearsalTests(unittest.TestCase):
    def setUp(self):
        self.temp=TemporaryDirectory(dir=Path.cwd()/'cache');self.addCleanup(self.temp.cleanup)
        self.base=Path(self.temp.name);self.state=self.base/'state';self.source=self.state/'runs'/s.SOURCE_RUN
        (self.source/'blobs').mkdir(parents=True);(self.source/'generations').mkdir()
        db=self.base/'source.sqlite3'
        with closing(sqlite3.connect(db))as conn,conn:
            conn.execute('CREATE TABLE events(seq INTEGER PRIMARY KEY,record BLOB NOT NULL)')
            conn.executemany('INSERT INTO events VALUES (?,?)',[(i,json.dumps({'kind':'fixture','i':i}).encode())for i in range(1,2054)])
        self.dbhash=digest(db);self.dbbytes=db.stat().st_size;db.rename(self.source/'blobs'/self.dbhash)
        self.global_owner={'run_id':s.SOURCE_RUN,'bundle_id':s.BUNDLE[:24],'stage':'continue-pre-effect','nonce':'e'*32}
        prior={'key':'account-migration-source:'+'b'*64,'value':{'allowance_reset':False}}
        grant={'key':'native-pre-effect:'+'a'*64,'value':{'allowance_reset':False,
            'target_run_id':s.SOURCE_RUN,'target_manifest_sha256':s.BUNDLE,'prior_grant':prior}}
        ready={'status':'PASS_PRE_EFFECT_CONTINUATION_SOURCE','manifest_sha256':s.BUNDLE,
            'source_checkpoint_sha256':'a'*64,'grant':grant}
        files={'work/native/session/events.sqlite3':{'sha256':self.dbhash,'bytes':self.dbbytes}}
        for name,value in [('work/pre-effect-ready.json',ready),
                ('work/pre-effect-source/restored/work/account-migration-ready.json',{'grant':prior})]:
            raw=json.dumps(value).encode();h=sha256(raw).hexdigest()
            (self.source/'blobs'/h).write_bytes(raw);files[name]={'sha256':h,'bytes':len(raw)}
        self.meta={'version':'cm4-cloud-checkpoint-v1','ordinal':272,'reason':'stage_failed',
            'binding':{'run_id':s.SOURCE_RUN,'bundle_sha256':s.BUNDLE},'files':files}
        raw=json.dumps(self.meta).encode();self.genhash=sha256(raw).hexdigest()
        self.generation=self.source/'generations/00000000000000000272.json'
        self.generation.write_bytes(raw);self.generation.with_suffix('.sha256').write_text(self.genhash)
        self.owners=MemoryOwners({'global-cpu-owner':self.global_owner,prior['key']:prior['value'],grant['key']:grant['value']})
        self.initial_owners=deepcopy(self.owners.entries)
        self.code={str(Path('pipeline_v2/deployments/modal_cm4_runtime')/name).replace('\\','/'):
            digest(Path('pipeline_v2/deployments/modal_cm4_runtime')/name)
            for name in ('gen272_rehearsal_service.py','app.py','delta_checkpoints.py')}
        self.manifest=self.base/'manifest.json';write_once(self.manifest,{'code':self.code})
        self.bundle=digest(self.manifest)[:24]
        self.graph=[{'function_call_id':s.SOURCE_CALL,'input_id':s.SOURCE_INPUT,'status':'TERMINATED'}]
        self.summary={'usage':{'requests':515,'actions':509,'charged_input_tokens':2296777,'charged_output_tokens':52664},
            'citation':{'prediction':['004268.txt']},'verified_pre_provider_aborts':{'old':'preserved'},'final':None}
        self.patch=patch.multiple(s,GEN=self.genhash,DB=self.dbhash,DB_BYTES=self.dbbytes,FILES=len(files),
            BYTES=sum(v['bytes']for v in files.values()))
        self.patch.start();self.addCleanup(self.patch.stop)
        self.commits=[]

    @contextmanager
    def scratch(self,run_id):
        target=self.base/'scratch';target.mkdir();yield target

    def execute(self,graph=None):
        return s.execute_rehearsal(self.bundle,s.RUN,manifest_path=self.manifest,manifest={'code':self.code},
            owners=self.owners,commit=lambda:self.commits.append(True),scratch_factory=self.scratch,
            state_root=self.state,terminal_loader=lambda:self.graph if graph is None else graph)

    def test_fixture2053_base_real_suffix_and_restore_without_any_provider(self):
        before={str(p):digest(p)for p in self.source.rglob('*')if p.is_file()}
        with patch.object(s,'summarize_rows',return_value=self.summary)as summarize:
            value=self.execute()
        self.assertEqual(value['status'],s.STATUS)
        self.assertEqual([len(call.args[0])for call in summarize.call_args_list],[2053,2053])
        self.assertTrue(value['raw_rows_exact']);self.assertTrue(value['state_projection_exact'])
        self.assertEqual(value['new_model_calls'],0);self.assertEqual(value['new_solver_function_inputs'],0)
        self.assertEqual(value['checkpoints'][1]['metrics']['tail_rows'],7)
        self.assertTrue(all(row['metrics']['sqlite_backup_bytes']==0 for row in value['checkpoints'][1:]))
        self.assertEqual(len(self.commits),5)
        for key,value in self.initial_owners.items():self.assertEqual(self.owners.get(key),value)
        self.assertIn(s.GATE_KEY,self.owners.entries)
        self.assertEqual(before,{str(p):digest(p)for p in self.source.rglob('*')if p.is_file()})

    def test_later_tip_bad_seal_or_blob_refused_before_claim(self):
        scenarios=('tip','seal','hash','blob')
        for scenario in scenarios:
            with self.subTest(scenario=scenario):
                if scenario=='tip':
                    extra=self.source/'generations/00000000000000000273.json';extra.write_bytes(b'{}')
                elif scenario=='seal':self.generation.with_suffix('.sha256').write_text('0'*64)
                elif scenario=='hash':
                    raw=self.generation.read_bytes();self.generation.write_bytes(raw+b' ')
                else:(self.source/'blobs'/self.dbhash).write_bytes(b'bad')
                with self.assertRaises((ValueError,RuntimeError)),patch.object(s,'summarize_rows',return_value=self.summary):
                    self.execute()
                self.assertEqual(self.owners.entries,self.initial_owners);self.assertFalse(self.commits)
                if scenario=='tip':extra.unlink()
                elif scenario=='seal':self.generation.with_suffix('.sha256').write_text(self.genhash)
                elif scenario=='hash':self.generation.write_bytes(raw)

    def test_wrong_call_input_or_pending_terminal_refused_before_claim(self):
        for field,value in [('function_call_id','fc-other'),('input_id','in-other'),('status','PENDING')]:
            graph=deepcopy(self.graph);graph[0][field]=value
            with self.subTest(field=field),self.assertRaises(ValueError):self.execute(graph)
            self.assertEqual(self.owners.entries,self.initial_owners)

    def test_owner_or_prior_grant_changed_refused_before_claim(self):
        self.owners.entries['global-cpu-owner']['run_id']='foreign'
        with self.assertRaises(ValueError):self.execute()
        self.assertNotIn(s.GATE_KEY,self.owners.entries)
        self.owners.entries=deepcopy(self.initial_owners)
        key=next(k for k in self.owners.entries if k.startswith('account-migration-source:'))
        self.owners.entries[key]['allowance_reset']=True
        with self.assertRaises(ValueError):self.execute()
        self.assertNotIn(s.GATE_KEY,self.owners.entries)

    def test_duplicate_gate_grant_refuses_cpu_effect(self):
        self.owners.entries[s.GATE_KEY]={'existing':'uncertain'}
        with patch.object(s,'summarize_rows',return_value=self.summary),self.assertRaisesRegex(RuntimeError,'already granted'):
            self.execute()
        self.assertFalse((self.state/'runs'/s.RUN).exists());self.assertFalse(self.commits)

    def test_changed_old_owner_after_checkpoint_fails_and_keeps_gate_claim(self):
        def commit():
            self.commits.append(True)
            self.owners.entries['global-cpu-owner']['nonce']='f'*32
        with patch.object(s,'summarize_rows',return_value=self.summary),self.assertRaisesRegex(RuntimeError,'changed during'):
            s.execute_rehearsal(self.bundle,s.RUN,manifest_path=self.manifest,manifest={'code':self.code},
                owners=self.owners,commit=commit,scratch_factory=self.scratch,state_root=self.state,
                terminal_loader=lambda:self.graph)
        self.assertIn(s.GATE_KEY,self.owners.entries)
        self.assertFalse((self.state/'runs'/s.RUN/'rehearsal-result.json').exists())

    def test_wrong_bundle_and_run_are_refused_before_metadata(self):
        with self.assertRaises(ValueError):
            s.execute_rehearsal('wrong',s.RUN,manifest_path=self.manifest,manifest={},owners=self.owners,
                commit=lambda:None,scratch_factory=self.scratch,state_root=self.state)
        self.assertEqual(self.owners.entries,self.initial_owners)

    def test_missing_implementation_pin_is_refused_before_metadata(self):
        with self.assertRaisesRegex(ValueError,'implementation pins'):
            s.execute_rehearsal(self.bundle,s.RUN,manifest_path=self.manifest,manifest={'code':{}},
                owners=self.owners,commit=lambda:None,scratch_factory=self.scratch,state_root=self.state)
        self.assertEqual(self.owners.entries,self.initial_owners)


if __name__=='__main__':unittest.main()
