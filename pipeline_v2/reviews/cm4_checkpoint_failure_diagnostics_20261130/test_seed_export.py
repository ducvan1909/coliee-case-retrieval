from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase,main

from .seed_export import seed


class SeedTests(TestCase):
    def setUp(self):
        self.temp=TemporaryDirectory();self.addCleanup(self.temp.cleanup);self.root=Path(self.temp.name)

    def inventory(self,label,files,present=None):
        folder=self.root/label;folder.mkdir()
        meta={'files':{n:{'sha256':sha256(raw).hexdigest(),'bytes':len(raw)}for n,raw in files.items()}}
        raw=json.dumps(meta).encode();pin=sha256(raw).hexdigest()
        (folder/'generation.json').write_bytes(raw);(folder/'generation.sha256').write_text(pin)
        for name,value in files.items():
            if present is not None and name not in present:continue
            path=folder/'restored'/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(value)
        return folder,pin

    def test_hash_reuse_under_different_relative_path_and_missing_report(self):
        target,pin=self.inventory('target',{'work/new/a':b'same','work/missing':b'new'})
        old,oldpin=self.inventory('old',{'old/a':b'same'})
        value=seed(self.root/'out',target,[(old,'restored',oldpin)],target_sha=pin)
        self.assertEqual((value['copied_files'],value['missing_files'],value['missing_bytes']),(1,1,3))
        self.assertEqual((self.root/'out/restored/work/new/a').read_bytes(),b'same')
        (self.root/'out/restored/work/new/a').write_bytes(b'edit')
        self.assertEqual((old/'restored/old/a').read_bytes(),b'same')

    def test_corrupt_reuse_fails_without_changing_original(self):
        target,pin=self.inventory('target',{'a':b'same'})
        old,oldpin=self.inventory('old',{'a':b'same'});path=old/'restored/a';path.write_bytes(b'evil')
        with self.assertRaisesRegex(ValueError,'reuse file differs'):
            seed(self.root/'out',target,[(old,'restored',oldpin)],target_sha=pin)
        self.assertEqual(path.read_bytes(),b'evil')
        self.assertFalse((self.root/'out/prefill-result.json').exists())

    def test_existing_export_and_bad_seal_refused(self):
        target,pin=self.inventory('target',{'a':b'a'})
        out=self.root/'out';out.mkdir()
        with self.assertRaisesRegex(ValueError,'Fresh'):seed(out,target,[],target_sha=pin)
        with self.assertRaisesRegex(ValueError,'pin differs'):seed(self.root/'other',target,[],target_sha='0'*64)

    def test_unsafe_target_path_refused_before_output(self):
        folder,pin=self.inventory('target',{'../escape':b'a'},present=[])
        with self.assertRaises(ValueError):seed(self.root/'out',folder,[],target_sha=pin)
        self.assertFalse((self.root/'out').exists())


if __name__=='__main__':main()
