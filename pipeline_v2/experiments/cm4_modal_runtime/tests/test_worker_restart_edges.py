"""Recovery namespace containment and a second interruption during quarantine."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase,main
from unittest.mock import patch

from pipeline_v2.deployments.modal_cm4_runtime.delta_checkpoints import DeltaCheckpoints,VERSION
from . import test_worker_restart as fixtures


class PublicationEdgeTests(TestCase):
    def fixture(self,base):
        cp,head,proof=fixtures.PublicationTests().fixture(base)
        tail=base/'state/generations/00000000000000000002.json'
        raw=json.dumps({'version':VERSION,'ordinal':2,'binding':cp.binding,
            'parent_sha256':head['sha256'],'kind':'delta'}).encode()
        tail.write_bytes(raw)
        return cp,head,proof,tail,raw

    def test_recovery_rejects_symlinked_metadata_and_forensic_paths_before_tail_removal(self):
        for target in ('generations','archive','evidence','saved','proof'):
            with self.subTest(target=target),TemporaryDirectory(dir=Path.cwd()/'cache',prefix='wre-')as d:
                base=Path(d);cp,head,proof,tail,raw=self.fixture(base)
                archive=base/'state/interrupted-publications'
                evidence=archive/(tail.stem+'-'+sha256(raw).hexdigest())
                guarded={'generations':tail.parent,'archive':archive,'evidence':evidence,
                    'saved':evidence/tail.name,'proof':evidence/'proof.json'}[target]
                original=Path.is_symlink
                def symlink(path):return path==guarded or original(path)
                with patch.object(Path,'is_symlink',symlink),self.assertRaises(ValueError):
                    cp.recover_interrupted_publication(proof)
                self.assertEqual(tail.read_bytes(),raw)
                self.assertEqual((tail.parent/'00000000000000000001.sha256').read_text().strip(),head['sha256'])

    def test_second_preemption_after_forensic_commit_keeps_first_proof_and_can_restore(self):
        with TemporaryDirectory(dir=Path.cwd()/'cache',prefix='wre-')as d:
            base=Path(d);cp,head,proof,tail,raw=self.fixture(base)
            def interrupted_commit():raise KeyboardInterrupt('fixture: forensic commit durable then interrupted')
            cp.commit=interrupted_commit
            with self.assertRaises(KeyboardInterrupt):cp.recover_interrupted_publication(proof)
            evidence=base/'state/interrupted-publications'/(tail.stem+'-'+sha256(raw).hexdigest())
            first_proof=(evidence/'proof.json').read_bytes()
            next_proof=deepcopy(proof);next_proof['identity']=fixtures.identity('ta-third')
            next_proof['previous_task']=fixtures.info(proof['identity']['task_id'],5)
            reader=DeltaCheckpoints(base/'state',{'work':base/'restored'},lambda:None,cp.binding)
            self.assertEqual(reader.recover_interrupted_publication(next_proof)['sha256'],head['sha256'])
            self.assertEqual((evidence/'proof.json').read_bytes(),first_proof)
            self.assertEqual((evidence/tail.name).read_bytes(),raw)
            self.assertTrue((evidence/'reentry-ta-third.json').is_file())
            self.assertFalse(tail.exists())
            reader.restore()
            self.assertEqual(json.loads((base/'restored/one.json').read_bytes()),{'value':1})


if __name__=='__main__':main()
