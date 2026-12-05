"""Offline reproduction of remote import layout; no Modal/GPU/network calls."""
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

ROOT=Path(__file__).resolve().parents[3]
MODULE='pipeline_v2.deployments.modal_qwen36_27b.app'
SOURCE=ROOT/'pipeline_v2/deployments/modal_qwen36_27b/app.py'

CODE=r'''
import importlib,importlib.util,json,socket,sys,types
sys.path.insert(0,sys.argv[1])
def forbidden(*a,**k):raise AssertionError('Network forbidden')
socket.socket.connect=forbidden
class Image:
    @classmethod
    def from_registry(cls,*a,**k):return cls()
    def env(self,*a,**k):return self
    def workdir(self,*a,**k):return self
    def add_local_file(self,*a,**k):return self
class App:
    def __init__(self,*a,**k):pass
    def cls(self,*a,**k):return lambda cls:cls
class Volume:
    @classmethod
    def from_name(cls,*a,**k):return cls()
stub=types.ModuleType('modal');stub.Image=Image;stub.App=App;stub.Volume=Volume
stub.enter=lambda *a,**k:lambda f:f
stub.method=lambda *a,**k:lambda f:f
sys.modules['modal']=stub
assert importlib.util.find_spec('app') is None
try:importlib.import_module('app')
except ModuleNotFoundError as exc:assert exc.name=='app'
else:raise AssertionError('File-mode module unexpectedly exists')
module=importlib.import_module('pipeline_v2.deployments.modal_qwen36_27b.app')
assert module.Qwen.__module__=='pipeline_v2.deployments.modal_qwen36_27b.app'
assert module.STRUCTURED_OUTPUTS_CONFIG=={'backend':'xgrammar','disable_any_whitespace':True}
print(json.dumps({'status':'PASS_REMOTE_LAYOUT_IMPORT_LOCAL_ONLY','file_mode_app_missing':True,
'module_mode_importable':True,'model_load_called':False,'provider_calls':0}))
'''


class PackagingTests(unittest.TestCase):
    def test_active_handoff_deploy_command_uses_module_mode(self):
        handoff=Path(__file__).with_name('AG_RUN.md').read_text(encoding='utf-8')
        commands=[line.strip() for line in handoff.splitlines()
                  if line.strip().startswith('.venv/Scripts/python.exe -m modal deploy')]
        self.assertEqual(commands,['.venv/Scripts/python.exe -m modal deploy -m '+MODULE])

    def test_only_mounted_package_layout_imports_actual_deployment(self):
        with TemporaryDirectory(prefix='pkt-',dir=ROOT/'cache') as temp:
            target=Path(temp)/'pipeline_v2/deployments/modal_qwen36_27b/app.py'
            target.parent.mkdir(parents=True);shutil.copyfile(SOURCE,target)
            result=subprocess.run([sys.executable,'-I','-B','-c',CODE,temp],capture_output=True,text=True)
            self.assertEqual(result.returncode,0,result.stderr)
            self.assertIn('PASS_REMOTE_LAYOUT_IMPORT_LOCAL_ONLY',result.stdout)


if __name__=='__main__':unittest.main()
