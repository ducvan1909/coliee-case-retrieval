"""Offline fake-Volume tests; no Modal RPC, credential read, or model call."""
from dataclasses import replace
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import current_thread
from types import SimpleNamespace
from unittest import TestCase,main
from unittest.mock import patch

from pipeline_v2.experiments.cm4_modal_runtime.bundle import digest,read_json,write_once
from . import export_checkpoint as module


class FakeVolume:
    def __init__(self,files=None):
        self.files = files or {'work/a/one.txt':b'one','work/b/two.txt':b'two'}
        self.blobs = {sha256(raw).hexdigest():raw for raw in self.files.values()}
        self.meta = {'version':'cm4-cloud-checkpoint-v1','ordinal':88,
            'binding':{'bundle_sha256':module.SOURCE.bundle_sha256,'run_id':module.SOURCE.run_id},
            'files':{n:{'sha256':sha256(raw).hexdigest(),'bytes':len(raw)} for n,raw in self.files.items()}}
        self.raw = json.dumps(self.meta,sort_keys=True).encode()
        self.hash = sha256(self.raw).hexdigest()
        self.source = replace(module.SOURCE,generation_sha256=self.hash,files=len(self.files),bytes=sum(map(len,self.files.values())))
        self.reads=[]
        self.list_calls=0
        self.latest=88
        self.advance_at_end=False
        self.before_blob=None

    def listdir(self,path):
        self.list_calls+=1
        latest=89 if self.advance_at_end and self.list_calls>1 else self.latest
        return [SimpleNamespace(path=path+f'/{latest:020d}.json')]

    def read_file(self,path):
        self.reads.append(path)
        if path.endswith('/generations/00000000000000000088.json'):
            yield self.raw
        elif path.endswith('/generations/00000000000000000088.sha256'):
            yield self.hash.encode('ascii')
        elif '/blobs/' in path:
            if self.before_blob:self.before_blob(path)
            yield self.blobs[path.rsplit('/',1)[1]]
        else:raise AssertionError('Unexpected fake read '+path)

    def blob_reads(self):
        return [p for p in self.reads if '/blobs/' in p]


class ExportTests(TestCase):
    def setUp(self):
        self.temp=TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.output=Path(self.temp.name)/'export'
        self.volume=FakeVolume()

    def export(self,**kwargs):
        return module.export_checkpoint(self.output,self.volume,source=self.volume.source,**kwargs)

    def test_fresh_exact_inventory_and_read_only_receipt(self):
        value=self.export()
        self.assertEqual(value['status'],'EXPORTED_SEALED_GEN88_ALL_FILES')
        self.assertEqual((value['files'],value['bytes'],value['downloaded_files']),(2,6,2))
        self.assertFalse(value['source_modified'])
        self.assertEqual((value['new_inference_calls'],value['cpu_function_spawns']),(0,0))
        self.assertFalse(value['semantic_resume_authorized'])
        self.assertEqual(self.volume.list_calls,2)
        self.assertEqual((self.output/'generation.json').read_bytes(),self.volume.raw)
        unknown=value['reported_last_request_unvalidated']
        self.assertEqual(unknown['request_id'],'31a15d6dcb71916526cfaa2d92d57d56b249218a60a8dd10f692a39b40ec89b5')
        self.assertIsNone(unknown['call_id'])
        self.assertIsNone(unknown['provider_usage'])
        self.assertEqual((unknown['expected_input_tokens'],unknown['output_token_cap']),(2325,1024))
        self.assertFalse(unknown['resend_authorized'])
        self.assertEqual((value['source_workspace'],value['source_environment']),('vanmmm400','main'))
        self.assertEqual(read_json(self.output/'result.json'),value)
        with self.assertRaisesRegex(ValueError,'already exists'):self.export()

    def test_resume_only_missing_preserves_good_file_metadata_and_old_failure(self):
        self.export()
        kept=self.output/'restored/work/a/one.txt'
        missing=self.output/'restored/work/b/two.txt'
        missing.unlink()
        write_once(self.output/'failure.json',{'historical':'preserve'})
        paths=[kept,self.output/'generation.json',self.output/'generation.sha256',self.output/'failure.json']
        before={p:(p.read_bytes(),p.stat().st_mtime_ns) for p in paths}
        self.volume.reads.clear()
        value=self.export(resume=True)
        self.assertEqual((value['verified_existing_files'],value['downloaded_files'],value['downloaded_bytes']),(1,1,3))
        self.assertEqual(len(self.volume.blob_reads()),1)
        for p,expected in before.items():self.assertEqual((p.read_bytes(),p.stat().st_mtime_ns),expected)
        self.assertTrue((self.output/'resume-result-0001.json').exists())

    def test_corrupt_existing_rejected_without_overwrite_or_blob_read(self):
        self.export()
        bad=self.output/'restored/work/a/one.txt'
        bad.write_bytes(b'bad')
        before=bad.read_bytes()
        self.volume.reads.clear()
        with self.assertRaisesRegex(ValueError,'corrupt/partial'):self.export(resume=True)
        self.assertEqual(bad.read_bytes(),before)
        self.assertEqual(self.volume.blob_reads(),[])
        self.assertTrue((self.output/'resume-failure-0001.json').exists())

    def test_changed_local_metadata_never_rebound(self):
        self.export()
        path=self.output/'generation.json'
        path.write_bytes(b'{"different":"do not overwrite"}')
        before=path.read_bytes()
        self.volume.reads.clear()
        with self.assertRaisesRegex(ValueError,'no rebinding'):self.export(resume=True)
        self.assertEqual(path.read_bytes(),before)
        self.assertEqual(self.volume.blob_reads(),[])

    def test_latest_mismatch_before_export_creates_no_local_output(self):
        self.volume.latest=89
        with self.assertRaisesRegex(ValueError,'latest generation'):self.export()
        self.assertFalse(self.output.exists())
        self.assertEqual(self.volume.blob_reads(),[])

    def test_latest_advance_after_download_preserves_files_but_no_success(self):
        self.volume.advance_at_end=True
        with self.assertRaisesRegex(ValueError,'latest generation'):self.export()
        self.assertTrue((self.output/'failure.json').exists())
        self.assertFalse((self.output/'result.json').exists())
        for name,raw in self.volume.files.items():self.assertEqual((self.output/'restored'/name).read_bytes(),raw)

    def test_traversal_rejected_before_blob_download(self):
        self.volume=FakeVolume({'work/../../escape.txt':b'bad'})
        with self.assertRaisesRegex(ValueError,'escaped'):self.export()
        self.assertEqual(self.volume.blob_reads(),[])
        self.assertFalse((self.output.parent/'escape.txt').exists())
        self.assertEqual(read_json(self.output/'failure.json')['source_modified'],False)

    def test_path_checks_and_directory_creation_finish_before_pool_reads(self):
        original=module.contained
        def checked(root,name):
            self.assertEqual(current_thread().name,'MainThread')
            return original(root,name)
        def ready(_):
            for name in self.volume.files:self.assertTrue((self.output/'restored'/name).parent.is_dir())
        self.volume.before_blob=ready
        with patch.object(module,'contained',side_effect=checked):self.export(workers=4)

    def test_blob_corruption_is_preserved_as_failure_not_retried(self):
        key=sha256(b'one').hexdigest()
        self.volume.blobs[key]=b'corrupt'
        with self.assertRaisesRegex(ValueError,'Downloaded blob differs'):self.export()
        path=self.output/'restored/work/a/one.txt'
        self.assertEqual(path.read_bytes(),b'corrupt')
        before=digest(path)
        self.volume.reads.clear()
        with self.assertRaisesRegex(ValueError,'corrupt/partial'):self.export(resume=True)
        self.assertEqual(digest(path),before)
        self.assertEqual(self.volume.blob_reads(),[])

    def test_profile_gate_blocks_target_profile_and_secret_overrides(self):
        self.assertEqual(module.require_source_profile('vanmmm400',{}),'vanmmm400')
        with self.assertRaisesRegex(ValueError,'profile'):module.require_source_profile('new-account',{})
        for name in ('MODAL_TOKEN_ID','MODAL_TOKEN_SECRET'):
            with self.assertRaisesRegex(ValueError,'overrides'):
                module.require_source_profile('vanmmm400',{name:'not-a-real-token'})

    def test_profile_and_authenticated_workspace_environment_are_pinned(self):
        self.assertEqual(module.require_source_identity('vanmmm400','vanmmm400','main',{}),
                         {'profile':'vanmmm400','workspace':'vanmmm400','environment':'main'})
        for profile,workspace,environment in [('aitestvip1','vanmmm400','main'),
            ('vanmmm400','aitestvip1','main'),('vanmmm400','vanmmm400','other')]:
            with self.subTest(profile=profile,workspace=workspace,environment=environment),self.assertRaises(ValueError):
                module.require_source_identity(profile,workspace,environment,{})
        with self.assertRaisesRegex(ValueError,'Environment override'):
            module.require_source_identity('vanmmm400','vanmmm400','main',{'MODAL_ENVIRONMENT':'other'})

    def test_exact_production_source_pins_are_gen88_not_gen300(self):
        self.assertEqual(module.SOURCE.generation,88)
        self.assertEqual(module.SOURCE.files,5140)
        self.assertEqual(module.SOURCE.bytes,1149283953)
        self.assertEqual(module.SOURCE.run_id,'cpu-account-vanmmm400-20261130-01')
        self.assertEqual(module.SOURCE.cpu_call_id,'fc-01M8NKD0RB3AFSB1VXYZ7C71G6')
        self.assertEqual(module.SOURCE.generation_sha256,'44a54765d5b1e7f94362667a0a7fa7f43ecb51ae270f8def3d9e63e8bd77c444')
        self.assertEqual(module.SOURCE.bundle_sha256,'f1288b9994cdaf82415c1bd7fa005ad3659e3c09ab763f6efdc96844b963c68a')
        self.assertEqual(module.DEFAULT_OUTPUT,Path('cache/cm4-account-unknown-gen88-20261130'))


if __name__=='__main__':main()
