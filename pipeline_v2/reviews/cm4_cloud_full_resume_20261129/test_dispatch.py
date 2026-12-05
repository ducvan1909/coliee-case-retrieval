from copy import deepcopy
from contextlib import nullcontext
from hashlib import sha256
import json
from pathlib import Path
from types import SimpleNamespace
import unittest
from tempfile import TemporaryDirectory
from unittest.mock import patch

from . import cli
from pipeline_v2.experiments.cm4_modal_runtime.bundle import read_json
from pipeline_v2.experiments.cm4_modal_runtime.bundle import write_once


class FakeVolume:
    def __init__(self, generation=20, corrupt=False, m3=False):
        self.generation = generation
        self.blob = json.dumps(read_json(cli.SMOKE)['result']['result']).encode()
        self.blob_sha = sha256(self.blob).hexdigest()
        self.meta = {'version': 'cm4-cloud-checkpoint-v1', 'ordinal': 20,
            'binding': {'bundle_sha256': '188d41bd41447fa4647d689a62ecbc3aedc8df75a5eb6e2049a05322d0a7103a',
                        'run_id': 'cpu-mount-20261129-201223'},
            'files': {'work/native-result.json': {'sha256': self.blob_sha, 'bytes': len(self.blob)}}}
        if m3:
            self.meta['files']['m3_runtime/unlinked-attempt'] = {'sha256': 'a'*64, 'bytes': 1}
        self.raw = json.dumps(self.meta).encode()
        self.seal = sha256(self.raw).hexdigest().encode()
        self.corrupt = corrupt

    def listdir(self, path):
        return [SimpleNamespace(path=path+f'/{self.generation:020d}.json')]

    def read_file(self, path):
        if path.endswith('.json'):
            return iter([self.raw])
        if path.endswith('.sha256'):
            return iter([b'0'*64 if self.corrupt else self.seal])
        return iter([self.blob])


class BindSourceTests(unittest.TestCase):
    def setUp(self):
        self.template = cli.source_checkpoint_contract(read_json(cli.SMOKE))

    def test_real_metadata_hash_is_read_not_invented_and_no_function_spawn(self):
        volume = FakeVolume()
        report = cli.inspect_source(volume, self.template)
        self.assertEqual(report['sha256'], sha256(volume.raw).hexdigest())
        self.assertEqual(report['provider_calls'], 0)
        self.assertEqual(report['generation'], 20)

    def test_later_generation_bad_seal_or_m3_state_rejects_binding(self):
        for volume in (FakeVolume(generation=21), FakeVolume(corrupt=True), FakeVolume(m3=True)):
            with self.subTest(volume=volume), self.assertRaises(ValueError):
                cli.inspect_source(volume, self.template)

    def make_local_dispatch(self, directory):
        # This is a fake dispatch plan; no claim that genuine cloud887 was read.
        manifest = read_json(cli.ROOT/'cache/cm4-modal-overlay-20261130-full-resume/manifest.json')
        plan = {'scope': cli.SCOPE, 'target_run_id': cli.TARGET_RUN,
            'bundle_id': 'synthetic-bundle', 'bundle': str(cli.ROOT/'cache/cm4-modal-overlay-20261130-full-resume'),
            'manifest_sha256': 'a'*64, 'source_native_grant': {'original': 'grant'}}
        config = {'source_contract': cli.source_checkpoint_contract(read_json(cli.SMOKE), checkpoint_sha256='b'*64)}
        write_once(directory/'full-launch.json', config)
        write_once(directory/'source-inspection.json', {'sha256': 'b'*64})
        return plan, manifest['files'][manifest['parent_spec']]['sha256']

    def test_one_native_successor_submission_admits_before_upload_and_spawn(self):
        with TemporaryDirectory(dir=cli.ROOT/'cache') as name:
            directory = Path(name)
            plan, parent_sha = self.make_local_dispatch(directory)
            seen = []
            def owner(key):
                return plan['source_native_grant'] if key == 'native-grant:'+parent_sha else None
            def upload(path, destination):
                self.assertTrue((directory/'admission.json').exists())
                seen.append('upload')
            def spawn(*args):
                self.assertTrue((directory/'config-upload.json').exists())
                self.assertEqual(args, (plan['bundle_id'], cli.TARGET_RUN, 'resume-native', cli.CONFIG_NAME))
                seen.append('spawn')
                return SimpleNamespace(object_id='fc-synthetic-successor')
            function = SimpleNamespace(object_id=cli.CPU_FUNCTION, spawn=spawn)
            function.hydrate = lambda: function
            volume = SimpleNamespace(batch_upload=lambda **kw: nullcontext(SimpleNamespace(put_file=upload)))
            with patch.object(cli, 'check', return_value=plan), patch(
                    'pipeline_v2.deployments.modal_cm4_runtime.resume_service.validate_config', side_effect=lambda config, *a: config), patch(
                    'modal.Dict.from_name', return_value=SimpleNamespace(get=owner)), patch(
                    'modal.Function.from_name', return_value=function), patch('modal.Volume.from_name', return_value=volume):
                cli.submit(directory)
                with self.assertRaises(ValueError):
                    cli.submit(directory)
            self.assertEqual(seen, ['upload', 'spawn'])

    def test_existing_successor_or_changed_original_grant_has_zero_admissions(self):
        with TemporaryDirectory(dir=cli.ROOT/'cache') as name:
            directory = Path(name)
            plan, parent_sha = self.make_local_dispatch(directory)
            for failure in ('old-grant', 'successor'):
                def owner(key):
                    if key == 'native-grant:'+parent_sha:
                        return {'different': 'grant'} if failure == 'old-grant' else plan['source_native_grant']
                    return {'exists': True} if key == 'native-successor:'+parent_sha else None
                with self.subTest(failure=failure), patch.object(cli, 'check', return_value=plan), patch(
                        'pipeline_v2.deployments.modal_cm4_runtime.resume_service.validate_config', side_effect=lambda config, *a: config), patch(
                        'modal.Dict.from_name', return_value=SimpleNamespace(get=owner)):
                    with self.assertRaises(RuntimeError):
                        cli.submit(directory)
                self.assertFalse((directory/'admission.json').exists())

    def test_failed_collection_preserves_scope_and_unknown_usage_same_call(self):
        with TemporaryDirectory(dir=cli.ROOT/'cache') as name:
            directory = Path(name)
            write_once(directory/'submission.json', {'scope': cli.SCOPE, 'run_id': cli.TARGET_RUN,
                'call_id': 'fc-synthetic-successor'})
            with patch('modal.FunctionCall.from_id', return_value=object()) as lookup, patch(
                    'pipeline_v2.agent_harness.modal_qwen.ModalQwenTransport._wait_for_result',
                    side_effect=RuntimeError('fixture wait failure')):
                with self.assertRaises(RuntimeError):
                    cli.collect(directory)
            lookup.assert_called_once_with('fc-synthetic-successor')
            failure = read_json(directory/'collect-failure-0001.json')
            self.assertEqual(failure['scope']['controller_max_calls'], 1105)
            self.assertIsNone(failure['model_usage'])
            self.assertFalse(failure['resubmission_authorized'])


if __name__ == '__main__':
    unittest.main()
