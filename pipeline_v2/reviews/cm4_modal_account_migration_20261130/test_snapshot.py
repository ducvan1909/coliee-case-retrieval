from pathlib import Path
from tempfile import TemporaryDirectory
from hashlib import sha256
from unittest import TestCase,main
from unittest.mock import patch
import json
from .export_snapshot import receive_file
from . import export_snapshot as module


class SnapshotStreamTests(TestCase):
    def test_prefix_resume_full_skip_and_metadata_not_rewritten(self):
        data=b'1234567890'
        class Volume:
            reads=0
            def read_file(self,path):
                self.reads+=1
                return iter([data[:4],data[4:8],data[8:]])
        volume=Volume()
        with TemporaryDirectory() as temporary:
            target=Path(temporary)/'snapshot';target.write_bytes(data[:5])
            result=receive_file(volume,'remote',target,sha256(data).hexdigest(),len(data))
            self.assertEqual(result['existing_bytes'],5)
            self.assertEqual(result['appended_bytes'],5)
            self.assertEqual(target.read_bytes(),data)
            before=target.stat().st_mtime_ns
            result=receive_file(volume,'remote',target,sha256(data).hexdigest(),len(data))
            self.assertEqual(volume.reads,1)
            self.assertEqual(result['network_payload_bytes'],0)
            self.assertEqual(target.stat().st_mtime_ns,before)

    def test_bad_prefix_and_bad_full_file_preserved(self):
        data=b'1234567890'
        volume=type('Volume',(),{'read_file':lambda self,path:iter([data])})()
        with TemporaryDirectory() as temporary:
            target=Path(temporary)/'snapshot';target.write_bytes(b'bad')
            with self.assertRaises(ValueError):receive_file(volume,'remote',target,sha256(data).hexdigest(),10)
            self.assertEqual(target.read_bytes(),b'bad')
            target.write_bytes(b'x'*10)
            with self.assertRaises(ValueError):receive_file(volume,'remote',target,sha256(data).hexdigest(),10)
            self.assertEqual(target.read_bytes(),b'x'*10)

    def test_interrupted_stream_retains_partial_bytes(self):
        class Volume:
            def read_file(self,path):
                yield b'1234'
                raise ConnectionError('synthetic interruption')
        with TemporaryDirectory() as temporary:
            target=Path(temporary)/'snapshot'
            with self.assertRaises(ConnectionError):receive_file(Volume(),'remote',target,'a'*64,10)
            self.assertEqual(target.read_bytes(),b'1234')


class SnapshotExportTests(TestCase):
    def make(self,root):
        snapshot=b'snapshot-test'
        manifest=b'{"synthetic":"manifest"}'
        proof=json.dumps({'snapshot_sha256':sha256(snapshot).hexdigest(),'bytes':len(snapshot),
            'manifest_sha256':sha256(manifest).hexdigest(),'verification':{'status':'PASS'}}).encode()
        record={'source_bundle_id':'synthetic','source_manifest_sha256':sha256(manifest).hexdigest(),
            'source_receipt_sha256':sha256(proof).hexdigest(),'data_key':'synthetic-key',
            'snapshot_sha256':sha256(snapshot).hexdigest(),'snapshot_bytes':len(snapshot)}
        receipt=root/'source-receipt.json'
        receipt.write_text(json.dumps({'result':{'snapshot_reuse':record}}))
        class Volume:
            def __init__(self,files):self.files=files;self.reads=[]
            def read_file(self,name):self.reads.append(name);return iter([self.files[name]])
        return receipt,Volume({'bundles/synthetic/manifest.json':manifest}),Volume({
            'verified-snapshots/synthetic/verified.json':proof,
            'verified-snapshots/synthetic/collection.snapshot':snapshot})

    def test_export_and_resume_keep_provenance_and_skip_full_snapshot(self):
        with TemporaryDirectory() as temporary:
            root=Path(temporary);receipt,inputs,state=self.make(root)
            with patch.object(module,'RECEIPT',receipt),patch.object(module,'EXPECTED_RECEIPT_SHA',sha256(receipt.read_bytes()).hexdigest()),patch.object(module,'data_binding',return_value={'data_key':'synthetic-key'}):
                result=module.export(root/'export',state,inputs)
                self.assertEqual(result['status'],'EXPORTED_VERIFIED_SNAPSHOT_WITH_PROVENANCE')
                before=(root/'export/verified.json').read_bytes()
                result=module.export(root/'export',state,inputs,resume=True)
                self.assertEqual(result['network_payload_bytes'],0)
                self.assertEqual(state.reads.count('verified-snapshots/synthetic/collection.snapshot'),1)
                self.assertEqual((root/'export/verified.json').read_bytes(),before)

    def test_changed_local_receipt_or_remote_proof_rejected_before_snapshot_stream(self):
        with TemporaryDirectory() as temporary:
            root=Path(temporary);receipt,inputs,state=self.make(root)
            expected=sha256(receipt.read_bytes()).hexdigest()
            original=receipt.read_bytes();receipt.write_bytes(b'{}')
            with patch.object(module,'RECEIPT',receipt),patch.object(module,'EXPECTED_RECEIPT_SHA',expected):
                with self.assertRaisesRegex(ValueError,'local snapshot'):module.export(root/'bad',state,inputs)
                self.assertEqual(inputs.reads,[]);self.assertEqual(state.reads,[])
                receipt.write_bytes(original)
                state.files['verified-snapshots/synthetic/verified.json']=b'{}'
                with self.assertRaisesRegex(ValueError,'manifest/receipt'):module.export(root/'bad',state,inputs)
                self.assertNotIn('verified-snapshots/synthetic/collection.snapshot',state.reads)


if __name__=='__main__':main()
