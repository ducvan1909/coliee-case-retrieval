"""Offline resource serialization and fail-before-extraction scratch admission."""
from contextlib import redirect_stdout
import io
import json
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from modal._resources import convert_fn_config_to_resources_config
from pipeline_v2.deployments.modal_cm4_runtime.app import execute, check_scratch_space
from .test_image_graph import original


class ResourceConfigurationTests(unittest.TestCase):
    def test_actual_function_uses_default_disk_and_preserves_cpu_memory(self):
        spec = original(execute)._spec
        self.assertIsNone(spec.ephemeral_disk)
        resource = convert_fn_config_to_resources_config(cpu=spec.cpu, memory=spec.memory,
                                                         gpu=None, ephemeral_disk=spec.ephemeral_disk)
        self.assertEqual(resource.ephemeral_disk_mb, 0)
        self.assertEqual(resource.milli_cpu, 4000)
        self.assertEqual(resource.memory_mb, 16384)

    def test_sdk_does_not_validate_the_old_server_rejected_disk_request(self):
        # Records why successful SDK import/conversion was not a server test.
        old = convert_fn_config_to_resources_config(cpu=4, memory=16384, gpu=None, ephemeral_disk=102400)
        self.assertEqual(old.ephemeral_disk_mb, 102400)

    def test_scratch_shortage_is_rejected_before_extraction(self):
        manifest = {'total_bytes': 12348825501, 'retrieval': {'points': 415693}}
        with patch('shutil.disk_usage', return_value=SimpleNamespace(free=63*1024**3)), redirect_stdout(io.StringIO()):
            with self.assertRaisesRegex(RuntimeError, 'before extraction'):
                check_scratch_space('/scratch', manifest)

    def test_scratch_probe_reports_real_capacity_and_conservative_floor(self):
        manifest = {'total_bytes': 12348825501, 'retrieval': {'points': 415693}}
        output = io.StringIO()
        with patch('shutil.disk_usage', return_value=SimpleNamespace(free=100*1024**3)), redirect_stdout(output):
            actual = check_scratch_space('/scratch', manifest)
        self.assertEqual(actual['scratch_required_floor_bytes'], 64*1024**3)
        self.assertEqual(actual['scratch_free_bytes'], 100*1024**3)
        self.assertEqual(actual, json.loads(output.getvalue()))


if __name__ == '__main__':
    unittest.main()
