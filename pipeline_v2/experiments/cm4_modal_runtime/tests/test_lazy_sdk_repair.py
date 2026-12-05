"""Offline SDK compatibility and durable error quarantine regression."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import json
import subprocess
import sys
import unittest

from pipeline_v2.deployments.modal_cm4_runtime import paid_adoption_service as service
from pipeline_v2.deployments.modal_cm4_runtime.delta_checkpoints import DeltaCheckpoints
from pipeline_v2.deployments.modal_cm4_runtime.modal_call_bootstrap import KnownCall
from pipeline_v2.experiments.cm4_modal_runtime.effects import CallProxy
from pipeline_v2.experiments.cm4_modal_runtime import paid_adoption as core
from pipeline_v2.experiments.cm4_modal_runtime.bundle import write_once,read_json,digest

ROOT=Path(__file__).resolve().parents[4]


class LazySdkRepairTests(unittest.TestCase):
    def test_real_sdk_lazy_handle_uses_saved_id_without_hydration(self):
        import modal
        lazy=modal.FunctionCall.from_id('fc-01M8TYQVXFN6WXT4GFC0TSMAD4')
        with self.assertRaises(AttributeError):lazy.object_id
        with TemporaryDirectory(dir=ROOT/'cache')as folder:
            with patch.object(modal.FunctionCall,'hydrate',side_effect=AssertionError('No hydration')):
                proxy=CallProxy(lazy,None,Path(folder),call_id='fc-existing')
                bridge=KnownCall(lazy,'fc-existing')
                self.assertEqual(proxy.object_id,'fc-existing')
                self.assertEqual(bridge.object_id,'fc-existing')
        self.assertFalse(lazy.is_hydrated)

    def test_bootstrap_isolated_process_loads_old_bundle_imports(self):
        import tarfile
        source=ROOT/'cache/cm4-prepared/d70f011579431138b3a0f56b-887cc9818145/bundle'
        if not source.exists():self.skipTest('Old bundle unavailable')
        name='pipeline_v2/experiments/cm4_modal_runtime/effects.py'
        with tarfile.open(source/'overlay.tar')as archive:old=archive.extractfile(name).read()
        self.assertEqual(__import__('hashlib').sha256(old).hexdigest(),read_json(source/'manifest.json')['code'][name])
        with TemporaryDirectory(prefix='sdk bridge ',dir=ROOT/'cache')as directory:
            base=Path(directory);old_file=base/'root'/name;old_file.parent.mkdir(parents=True)
            old_file.write_bytes(old)
            worker=old_file.with_name('worker.py')
            # Execute the actual old proxy source; only its filesystem writer
            # import is redirected to a local stub. No solver logic is changed.
            worker.write_text('''import sys, types, json, importlib.util
from pathlib import Path
import modal
root=Path(__file__).resolve().parents[3]
module=types.ModuleType('historical.bundle');module.write_once=lambda *a:None
sys.modules['historical.bundle']=module
spec=importlib.util.spec_from_file_location('historical.effects',Path(__file__).with_name('effects.py'))
effects=importlib.util.module_from_spec(spec);spec.loader.exec_module(effects)
call=modal.FunctionCall.from_id('fc-01M8TYQVXFN6WXT4GFC0TSMAD4')
assert not call.original.is_hydrated
proxy=effects.CallProxy(call,None,Path('.'))
assert proxy.object_id=='fc-01M8TYQVXFN6WXT4GFC0TSMAD4'
assert str(Path(effects.__file__).resolve()).startswith(str(root))
print('PASS_OLD_PROXY_ISOLATED_BOOTSTRAP')
''',encoding='utf-8')
            launch=base/'spec.json';write_once(launch,{'data_root':str(base/'root')})
            bootstrap=ROOT/'pipeline_v2/deployments/modal_cm4_runtime/modal_call_bootstrap.py'
            result=subprocess.run([sys.executable,'-I','-B',str(bootstrap),'--spec',str(launch)],
                capture_output=True,text=True,timeout=30)
            self.assertEqual(result.returncode,0,result.stderr)
            self.assertIn('PASS_OLD_PROXY_ISOLATED_BOOTSTRAP',result.stdout)
            self.assertEqual(old_file.read_bytes(),old)

    def test_quarantine_survives_restore_without_tombstones_and_keeps_new_result(self):
        repair_path=ROOT/'cache/r145/repair.json'
        if not repair_path.exists():self.skipTest('Repair proof unavailable')
        repair=read_json(repair_path)
        failed={'status':'unknown','safe_to_resume':False,'prediction':None,
            'error':repair['error'],'cost':dict(input_tokens=None,output_tokens=None,latency_ms=None)}
        with TemporaryDirectory(dir=ROOT/'cache')as directory:
            base=Path(directory);work=base/'work';work.mkdir();m3=base/'m3';m3.mkdir()
            history=work/'repair-history/lazy-call-v1';history.mkdir(parents=True)
            files={}
            for name in('native-result.json','paid-adoption-result.json'):
                write_once(work/name,failed);write_once(history/name,failed)
                files[name]=digest(history/name)
            write_once(history/'prepared.json',{'version':'cm4-lazy-call-repair-v1',
                'repair':repair,'files':files})
            binding={'fixture':'repair'};cp=DeltaCheckpoints(base/'state',{'work':work,'m3_runtime':m3},lambda:None,binding)
            cp.write('error_seed')
            service.prepare_repair(work,m3,{'repair':repair},cp.write)
            self.assertFalse((work/'native-result.json').exists())
            restored=base/'restored';r=DeltaCheckpoints(base/'state',{'work':restored,'m3_runtime':base/'rm3'},lambda:None,binding)
            r.restore()
            self.assertTrue((restored/'native-result.json').exists(),'Old descriptor should resurrect')
            service.prepare_repair(restored,base/'rm3',{'repair':repair},r.write)
            self.assertFalse((restored/'native-result.json').exists())
            fresh={'status':'partial','prediction':None}
            write_once(restored/'native-result.json',fresh)
            r.write('fresh_terminal',changes={'files':[{'path':'work/native-result.json','replace':True}],
                'databases':[],'stores':[],'writer_quiescent':True})
            final=base/'final';f=DeltaCheckpoints(base/'state',{'work':final,'m3_runtime':base/'fm3'},lambda:None,binding)
            f.restore();service.prepare_repair(final,base/'fm3',{'repair':repair},f.write)
            self.assertEqual(read_json(final/'native-result.json'),fresh)
            self.assertFalse((final/'paid-adoption-result.json').exists())


if __name__=='__main__':unittest.main()
