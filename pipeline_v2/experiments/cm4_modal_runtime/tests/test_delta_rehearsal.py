"""CPU rehearsal orchestration on fixture stores; no model or Modal calls."""
from contextlib import closing,contextmanager
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from pipeline_v2.deployments.modal_cm4_runtime import delta_rehearsal_service as s
from pipeline_v2.experiments.cm4_modal_runtime.bundle import write_once,digest
from pipeline_v2.reviews.cm4_delta_checkpoint_20261130 import run
from .test_resume_service import MemoryOwners


class RehearsalTests(unittest.TestCase):
    def test_service_runs_base_tail_restore_without_any_provider(self):
        with TemporaryDirectory(dir=Path.cwd()/'cache')as temporary:
            base=Path(temporary);state=base/'state';origin=state/'runs'/s.pre_effect.RUN
            (origin/'blobs').mkdir(parents=True);(origin/'generations').mkdir()
            db=base/'fixture.sqlite3'
            with closing(sqlite3.connect(db))as conn,conn:
                conn.execute('CREATE TABLE events(seq INTEGER PRIMARY KEY,record BLOB NOT NULL)')
                conn.executemany('INSERT INTO events VALUES (?,?)',[(i,json.dumps({'kind':'fixture','i':i}).encode())for i in range(1,1697)])
            dbhash=digest(db);db.rename(origin/'blobs'/dbhash)
            meta={'files':{'work/native/session/events.sqlite3':{'sha256':dbhash,'bytes':(origin/'blobs'/dbhash).stat().st_size}}}
            raw=json.dumps(meta).encode();genhash=sha256(raw).hexdigest()
            (origin/'generations/00000000000000000088.json').write_bytes(raw)
            (origin/'generations/00000000000000000088.sha256').write_text(genhash)
            manifest_path=base/'manifest.json';write_once(manifest_path,{'code':{}})
            owners=MemoryOwners({});owners.pop=owners.entries.pop;commits=[]
            @contextmanager
            def scratch(run_id):
                home=base/'scratch';home.mkdir();yield home
            with patch.object(s.pre_effect,'GEN',genhash),patch.object(s.pre_effect,'DB',dbhash),\
                    patch.object(s,'RunState',return_value=SimpleNamespace(usage=lambda:{'fixture':True},final={'prediction':['fixture']})):
                result=s.execute_rehearsal('bundle',s.RUN,manifest_path=manifest_path,manifest={'code':{}},
                    owners=owners,commit=lambda:commits.append(True),scratch_factory=scratch,state_root=state)
            self.assertEqual(result['status'],'PASS_CPU_DELTA_PERSIST_RESTORE_ACTUAL1696_EVENTS')
            self.assertTrue(result['raw_rows_exact']);self.assertEqual(result['new_model_calls'],0)
            self.assertIsNone(owners.get('global-cpu-owner'));self.assertEqual(len(commits),5)
            self.assertEqual(result['checkpoints'][1]['metrics']['tail_rows'],7)
            self.assertTrue(all(m['metrics']['sqlite_backup_bytes']==0 for m in result['checkpoints'][1:]))

    def test_real_inference_submit_blocked_before_cpu_gate(self):
        with TemporaryDirectory(dir=Path.cwd()/'cache')as temporary:
            directory=Path(temporary)
            with patch.object(run,'RUN',directory),patch.object(run.previous,'submit',side_effect=AssertionError('No inference before CPU gate')),\
                    patch.object(run.previous,'check',return_value=({'bundle_id':'current'},{})):
                with self.assertRaises(FileNotFoundError):run.submit()
                write_once(directory/'cpu-rehearsal/result.json',{'result':{'status':'failure'}})
                with self.assertRaises(RuntimeError):run.submit()

    def test_duplicate_rehearsal_admission_cannot_resend(self):
        with TemporaryDirectory(dir=Path.cwd()/'cache')as temporary:
            directory=Path(temporary);(directory/'cpu-rehearsal').mkdir()
            with patch.object(run,'RUN',directory),patch.object(run.previous,'check',return_value=({'upload_items':[]},{})),\
                    patch.object(run.previous,'client',side_effect=AssertionError('No resend')):
                with self.assertRaisesRegex(RuntimeError,'already admitted'):run.rehearse()


if __name__=='__main__':unittest.main()
