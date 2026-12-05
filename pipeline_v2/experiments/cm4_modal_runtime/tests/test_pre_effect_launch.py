"""Local launch/restore/ownership guards; never invoke Modal."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from contextlib import contextmanager,nullcontext
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from pipeline_v2.deployments.modal_cm4_runtime import pre_effect_service as s
from pipeline_v2.experiments.cm4_modal_runtime import pre_effect as p
from pipeline_v2.experiments.cm4_modal_runtime.bundle import write_once
from pipeline_v2.reviews.cm4_pre_effect_continuation_20261130 import run
from .test_resume_service import MemoryOwners


class LaunchTests(unittest.TestCase):
    def test_restore_refuses_newer_tip_without_reading_or_writing_source_blobs(self):
        with TemporaryDirectory()as directory:
            root=Path(directory);source=root/'runs'/p.RUN/'generations';source.mkdir(parents=True)
            (source/'00000000000000000089.json').write_bytes(b'newtip')
            with patch.object(s.Checkpoints,'restore',side_effect=AssertionError('No restore')):
                with self.assertRaisesRegex(RuntimeError,'tip changed'):s.restore_source(root,root/'out')
            self.assertFalse((root/'out').exists())
            self.assertEqual((source/'00000000000000000089.json').read_bytes(),b'newtip')

    def test_restore_refuses_corrupt_tip_without_rewind(self):
        with TemporaryDirectory()as directory:
            root=Path(directory);source=root/'runs'/p.RUN/'generations';source.mkdir(parents=True)
            (source/'00000000000000000088.json').write_bytes(b'corrupt')
            (source/'00000000000000000088.sha256').write_text(p.GEN)
            with self.assertRaisesRegex(RuntimeError,'seal differs'):s.restore_source(root,root/'out')

    def test_old_grant_is_not_deleted_to_issue_source_successor(self):
        with TemporaryDirectory()as directory:
            root=Path(directory);prior={'key':'old-account-grant','value':{'target_run_id':p.RUN,
                'target_manifest_sha256':p.BUNDLE,'allowance_reset':False}}
            write_once(root/'account-migration-ready.json',{'grant':prior})
            owners=MemoryOwners({prior['key']:deepcopy(prior['value'])})
            proof={'controller_baseline':{'requests':426}}
            config={'target_run_id':s.TARGET,'manifest_sha256':'c'*64,'source_contract':{}}
            with patch.object(p,'abort_fields',return_value={'abort':{'abort_id':'d'*64}}):
                result=s.claim_successor(owners,config,root,proof)
                with self.assertRaises(RuntimeError):s.claim_successor(owners,{**config,'target_run_id':'different'},root,proof)
            self.assertEqual(owners.get(prior['key']),prior['value'])
            self.assertEqual(result['key'],'native-pre-effect:'+p.GEN)

    def test_submit_with_existing_admission_never_reaches_modal(self):
        with TemporaryDirectory()as directory:
            root=Path(directory);write_once(root/'admission.json',{'call_id':'unknown'})
            with patch.object(run,'check',return_value=({},{})),patch.object(run,'client',side_effect=AssertionError('No remote')):
                with self.assertRaisesRegex(RuntimeError,'Already admitted'):run.submit(root)

    def test_uncertain_upload_is_not_repeated(self):
        class Volume:
            def batch_upload(self,**kwargs):raise AssertionError('No repeated upload')
        class Modal:
            class Volume:
                @staticmethod
                def from_name(*args,**kwargs):return Volume()
        with TemporaryDirectory()as directory:
            root=Path(directory);write_once(root/'upload-admission-001.json',{'unknown':True})
            plan={'upload_items':[{'local_path':'a','remote_path':'b','sha256':'c','bytes':1}]}
            with patch.object(run,'check',return_value=(plan,{})),patch.object(run,'client',return_value=Modal):
                with self.assertRaisesRegex(RuntimeError,'uncertain'):run.upload(root)

    def test_evidence_upload_rejects_extra_files_and_keeps_fixed_base_pin(self):
        actual=run.evidence_files()
        self.assertEqual(len(actual),24)
        self.assertEqual(run.BASE_SHA,'7d14796aeb10e19f80c695306320a98da3693059d8fdd4aebdf77797a5590bea')
        with TemporaryDirectory()as directory:
            root=Path(directory)
            for path in actual:
                name=path.relative_to(run.EVIDENCE);target=root/name
                target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(b'fixture')
            self.assertEqual(len(run.evidence_files(root)),24)
            (root/'.env').write_bytes(b'fixture-not-a-credential')
            with self.assertRaisesRegex(ValueError,'closed 24-file'):run.evidence_files(root)

    def test_service_orchestration_claims_once_before_exact_worker_scope(self):
        # Real service orchestration and grant code, fake only external storage,
        # extraction, Qdrant and worker. No SDK/client/network operations.
        import modal
        from pipeline_v2.experiments.cm4_modal_runtime import runtime
        from pipeline_v2.experiments.cm4_modal_runtime.bundle import digest
        with TemporaryDirectory()as directory:
            root=Path(directory);inputs=root/'inputs';state=root/'state';scratch=root/'scratch';scratch.mkdir()
            evidence=inputs/'evidence';evidence.mkdir(parents=True);write_once(evidence/'proof.json',{'fixture':True})
            manifest_path=inputs/'bundles/x/manifest.json';write_once(manifest_path,{'retrieval':{'collection':'case'}})
            config={'version':s.VERSION,'manifest_sha256':digest(manifest_path),'target_run_id':s.TARGET,
                'source_contract':{'version':p.CONTRACT_VERSION,'source_checkpoint_sha256':p.GEN,
                    'source_manifest_sha256':p.BUNDLE,'source_run_id':p.RUN,'request_id':p.REQUEST,'source_event_count':1696},
                'evidence_relative':'evidence','allow_provider_execution':True,'max_new_controller_calls':903,
                'allow_materialization':True,'fresh_case_restart_authorized':False}
            write_once(inputs/'specs/launch.json',config)
            prior={'key':'original-grant','value':{'target_run_id':p.RUN,'target_manifest_sha256':p.BUNDLE,'allowance_reset':False}}
            owners=MemoryOwners({prior['key']:prior['value']});owners.pop=owners.entries.pop;boundaries=[]
            @contextmanager
            def scratch_factory(run):yield scratch
            def restore(_state,destination):
                work=destination/'restored/work';work.mkdir(parents=True)
                for name in ('helper-rpc','waves'):(work/name).mkdir()
                for name in ('helper-allowance.json','helper-allowance.json.sha256'):(work/name).write_text('fixture')
                write_once(work/'account-migration-ready.json',{'grant':prior});return destination
            class CP:
                def __init__(self,*args,**kwargs):pass
                def write(self,reason):boundaries.append(reason)
                def flush_telemetry(self):return {'status':'TELEMETRY_EXPORTED'}
            def run_worker(*args,**kw):
                self.assertIsNotNone(owners.get('global-cpu-owner'))
                self.assertIsNotNone(owners.get('native-pre-effect:'+p.GEN))
                self.assertEqual(kw['max_new_controller_calls'],903);self.assertTrue(kw['allow_materialization'])
                self.assertIn('pre_effect_source_initialized_before_provider',boundaries)
                return {'status':'partial','new_controller':{'requests':0}}
            def extracted(*args):
                path=scratch/'root';path.mkdir();return path
            with patch.object(modal.Workspace,'from_context',return_value=SimpleNamespace(hydrate=lambda:SimpleNamespace(name='vanmmm400'))),\
                    patch.object(modal.Function,'from_name',return_value=SimpleNamespace(hydrate=lambda:SimpleNamespace(object_id='fu-jFvyrwfnzo3v2gMypEmJzj'))),\
                    patch('pipeline_v2.deployments.modal_cm4_runtime.app.check_scratch_space'),\
                    patch('pipeline_v2.experiments.cm4_modal_runtime.archive_reference.resolve_archive',return_value=Path('fixture.tar')),\
                    patch('pipeline_v2.experiments.cm4_modal_runtime.bundle.extract_bundle',side_effect=extracted),\
                    patch.object(s,'restore_source',side_effect=restore),patch.object(s,'DeltaCheckpoints',CP),\
                    patch.object(p,'verified_source',return_value={'controller_baseline':{'requests':426},'execution_target':{}}),\
                    patch.object(p,'continued_spec',return_value={'provider_calls':0}),\
                    patch.object(p,'abort_fields',return_value={'abort':{'abort_id':'d'*64}}),\
                    patch('pipeline_v2.experiments.cm4_modal_runtime.account_migration.validate_target'),\
                    patch('pipeline_v2.experiments.cm4_modal_runtime.snapshots.find_verified_snapshot',return_value={'path':'snapshot'}),\
                    patch('pipeline_v2.deployments.modal_cm4_runtime.qdrant_service.sidecar',return_value=nullcontext()),\
                    patch('pipeline_v2.deployments.modal_cm4_runtime.qdrant_service.verify_snapshot_database'),\
                    patch.object(runtime,'run_native',side_effect=run_worker):
                result=s.execute_pre_effect('bundle',s.TARGET,'launch.json',manifest_path=manifest_path,
                    manifest={'retrieval':{'collection':'case'}},owners=owners,commit=lambda:None,
                    scratch_factory=scratch_factory,failure_factory=lambda *a:nullcontext(),inputs_root=inputs,state_root=state)
            self.assertEqual(result['stage'],'continue-pre-effect');self.assertIsNone(owners.get('global-cpu-owner'))
            self.assertEqual(owners.get(prior['key']),prior['value'])
            self.assertIsNotNone(owners.get('native-pre-effect:'+p.GEN))


if __name__=='__main__':unittest.main()
