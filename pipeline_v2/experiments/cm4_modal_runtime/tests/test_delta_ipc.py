"""Real worker checkpoint IPC/registration with a fake provider-free execute."""
from contextlib import closing
import json
from pathlib import Path
import sqlite3
import sys
from tempfile import TemporaryDirectory
from threading import Thread
from time import monotonic,sleep
import unittest
from unittest.mock import patch

from pipeline_v2.agent_harness.ledger import Ledger
from pipeline_v2.deployments.modal_cm4_runtime.delta_checkpoints import DeltaCheckpoints
from pipeline_v2.experiments.cm4_modal_runtime import worker,native
from pipeline_v2.experiments.cm4_modal_runtime.bundle import write_once,digest


class IPCTests(unittest.TestCase):
    def test_worker_exports_changes_before_ack_and_terminal_result_before_finish(self):
        with TemporaryDirectory(dir=Path.cwd()/'cache')as temporary:
            root=Path(temporary);work=root/'work';work.mkdir();ipc=root/'ipc';ipc.mkdir()
            manifest=root/'manifest.json';write_once(manifest,{'fixture':True})
            spec=root/'spec.json';write_once(spec,{'data_root':str(Path.cwd()),'workdir':str(work),
                'manifest_sha256':digest(manifest),'checkpoint_format':'delta-v1'})
            cp=DeltaCheckpoints(root/'state',{'work':work},lambda:None,{'run':'ipc'});cp.write('base')
            server_errors=[];observed=[]
            def server():
                try:
                    deadline=monotonic()+10;request=ipc/'00000001.request.json'
                    while not request.exists():
                        if monotonic()>deadline:raise TimeoutError('No worker barrier IPC')
                        sleep(.01)
                    payload=json.loads(request.read_bytes());observed.append(payload)
                    result=cp.write(payload['reason'],payload['changes'])
                    # Raw write avoids re-entering the worker registry lock in
                    # this same-process test; actual parent is another process.
                    (ipc/'00000001.ack.json').write_text(json.dumps({'ok':True,'checkpoint':result}))
                except BaseException as exc:server_errors.append(exc)
            thread=Thread(target=server,daemon=True);thread.start()
            def execute(spec,data_root,workdir,checkpoint,**kwargs):
                ledger=Ledger(work/'native/session')
                with ledger.writer()as db:Ledger.append(db,'fixture',value='committed')
                write_once(work/'frozen-request.json',{'request_id':'fixture'})
                checkpoint('provider_attempt:fixture')
                self.assertTrue((ipc/'00000001.ack.json').exists())
                return {'status':'partial','new_model_calls':0}
            argv=['worker','--spec',str(spec),'--spec-sha256',digest(spec),'--manifest',str(manifest),'--ipc',str(ipc)]
            with patch.object(sys,'argv',argv),patch.object(native,'validate_native_spec'),patch.object(worker,'execute',side_effect=execute):
                worker.main()
            thread.join(timeout=10)
            self.assertFalse(thread.is_alive());self.assertEqual(server_errors,[])
            self.assertTrue(observed[0]['changes']['writer_quiescent'])
            self.assertTrue(observed[0]['changes']['stores'])
            terminal=json.loads((ipc/'terminal-changes.json').read_bytes())
            self.assertIn({'path':'work/native-result.json','replace':False},terminal['files'])
            cp.write('native_finished',terminal)
            restored=root/'restored';DeltaCheckpoints(root/'state',{'work':restored},lambda:None,cp.binding).restore()
            self.assertEqual(json.loads((restored/'native-result.json').read_bytes())['new_model_calls'],0)
            with closing(sqlite3.connect(restored/'native/session/events.sqlite3'))as db:
                self.assertEqual(db.execute('SELECT COUNT(*) FROM events').fetchone()[0],1)


if __name__=='__main__':unittest.main()
