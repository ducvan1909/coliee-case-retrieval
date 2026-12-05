"""Real Modal CLI import metadata without deploy, client or network."""
from pathlib import Path
import socket
import sys
import unittest
from unittest.mock import patch

from modal.cli.import_refs import ImportRef,import_file_or_module
from .test_image_graph import original
from pipeline_v2.experiments.cm4_modal_runtime.handoff_prepare import _commands

ROOT=Path(__file__).resolve().parents[4]
MODULE='pipeline_v2.deployments.modal_cm4_runtime.app'


class DeployModuleIdentityTests(unittest.TestCase):
    def test_generated_module_deploy_registers_importable_package_identity(self):
        command=_commands(ROOT/'cache/test-only')['deploy_cpu']
        self.assertEqual(command[-2:],['-m',MODULE])
        with patch.object(socket.socket,'connect',side_effect=AssertionError('No network')):
            module=import_file_or_module(ImportRef(command[-1],True,command='modal deploy'))
        self.assertEqual(original(module.execute)._get_info().module_name,MODULE)
        self.assertTrue((ROOT/'pipeline_v2/deployments/modal_cm4_runtime/app.py').is_file())
        self.assertFalse((ROOT/'app.py').exists())

    def test_old_file_deploy_registers_bare_app_even_though_source_is_packaged(self):
        previous_path=list(sys.path);previous_module=sys.modules.get('app')
        try:
            with patch.object(socket.socket,'connect',side_effect=AssertionError('No network')):
                module=import_file_or_module(ImportRef(str(ROOT/'pipeline_v2/deployments/modal_cm4_runtime/app.py'),
                    False,command='modal deploy'))
            self.assertEqual(original(module.execute)._get_info().module_name,'app')
        finally:
            sys.path[:]=previous_path
            if previous_module is None:sys.modules.pop('app',None)
            else:sys.modules['app']=previous_module


if __name__=='__main__':unittest.main()
