"""Local service boundaries; these tests invoke no provider or deployment."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from pipeline_v2.experiments.cm4_modal_runtime import live_checkpoint as core
from pipeline_v2.experiments.cm4_modal_runtime.bundle import read_json
from pipeline_v2.deployments.modal_cm4_runtime import live_checkpoint_service as service


ROOT=Path(__file__).resolve().parents[4]


class LiveServiceTests(unittest.TestCase):
    def test_paid_allowance_bytes_and_seal_are_carried_together(self):
        from pipeline_v2.experiments.cm4_modal_runtime.compute import storage
        source=ROOT/'cache/b412/restored/work'
        source_m3=ROOT/'cache/b412/restored/m3'
        if not(source/'cloud-spec.json').is_file():self.skipTest('Actual source unavailable')
        with TemporaryDirectory(dir=ROOT/'cache')as directory:
            work=Path(directory)/'work';work.mkdir()
            m3=Path(directory)/'m3';m3.mkdir()
            core.carry_paid_state(source,source_m3,work,m3)
            for name in ('helper-allowance.json','helper-allowance.json.sha256'):
                self.assertEqual((work/name).read_bytes(),(source/name).read_bytes())
            self.assertEqual(storage.read(work/'helper-allowance.json'),storage.read(source/'helper-allowance.json'))

    def test_empty_m3_root_is_created_after_restore(self):
        contract={'source_tip':{'ordinal':412,'sha256':'a'*64}}
        class Checkpoints:
            def __init__(self,*a,**k):self.roots=a[1]
            def latest(self):return contract['source_tip']
            def restore(self):self.roots['work'].mkdir(parents=True)
        with TemporaryDirectory(dir=ROOT/'cache')as directory:
            destination=Path(directory)/'source'
            with patch.object(core,'validate_contract'),patch.object(service,'DeltaCheckpoints',Checkpoints):
                work=service.restore_source(Path(directory)/'state',destination,contract)
            self.assertTrue(work.is_dir())
            self.assertTrue((destination/'m3_runtime').is_dir())
            self.assertEqual(core.inventory(destination/'m3_runtime'),{})

    def test_actual_launch_retains_caps_and_checks_all_grants(self):
        path=ROOT/'cache/lc412/source-contract.json'
        if not path.is_file():self.skipTest('Actual approved source contract unavailable')
        contract=read_json(path)
        config=service.launch('b'*64,contract)
        self.assertEqual(config['max_new_controller_calls'],1014)
        self.assertFalse(config['allowance_reset'])
        self.assertEqual(contract['source_helper_limits']['embedding']['max_requests'],23)
        self.assertEqual(contract['source_helper_limits']['reranker']['max_requests'],24)
        self.assertEqual(contract['remaining_helper_requests'],{'embedding':5,'reranker':6})
        self.assertEqual(service.validate_config(config,'b'*64,core.TARGET),config)
        owners=dict(contract['source_grants'])
        service.verify_owner(owners,contract)
        old_terminal='survey-b-resume-terminal:'+core.original.SOURCE_RUN
        owners[old_terminal]={'status':'complete'}
        with self.assertRaisesRegex(RuntimeError,'Retained source owner/grant changed'):
            service.verify_owner(owners,contract)


if __name__=='__main__':unittest.main()
