"""Offline evidence collector tests; no SDK or provider operations."""
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase,main
from unittest.mock import patch

from . import quickcollect as q


class FakeVolume:
    def __init__(self,files):
        self.files=files
        self.meta={'binding':{'run_id':q.SOURCE.run_id,'bundle_sha256':q.SOURCE.bundle_sha256},
            'files':{n:{'bytes':len(raw),'sha256':sha256(raw).hexdigest()}for n,raw in files.items()}}
        self.raw=json.dumps(self.meta).encode();self.reads=[];self.corrupt_history=False;self.bad_binding=False

    def read_file(self,path):
        self.reads.append(path)
        if '/blobs/' in path:
            yield next(raw for raw in self.files.values()if sha256(raw).hexdigest()==path.rsplit('/',1)[1])
        else:
            generation=int(Path(path).stem)
            value={'ordinal':generation,'reason':'fixture','binding':self.meta['binding']}
            if self.bad_binding:value['binding']={}
            raw=json.dumps(value).encode()
            yield (('0'*64 if self.corrupt_history else sha256(raw).hexdigest()).encode()
                if path.endswith('.sha256')else raw)


class QuickTests(TestCase):
    def setUp(self):
        self.temp=TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.output=Path(self.temp.name)/'quick'
        self.effect='work/effects/000028-5ab037b4ec22e30e/'
        self.raw_path='work/native/raw_requests/'+q.REPORTED_LAST_REQUEST+'/receipt.json'
        self.volume=FakeVolume({self.effect+'attempt.json':b'attempt',self.raw_path:b'receipt',
            'work/account-source/'+self.effect+'attempt.json':b'historical',
            'work/native/session/events.sqlite3':b'not requested'})
        self.graph=SimpleNamespace(get_call_graph=lambda:[])
        self.metadata=patch.object(q,'_source_metadata',return_value=('runs/test',self.volume.raw,'fixture',self.volume.meta))
        self.metadata.start();self.addCleanup(self.metadata.stop)

    def collect(self,**kwargs):return q.collect(self.output,self.volume,self.graph,**kwargs)

    def test_select_current_effect_and_request_excludes_old_history_and_db(self):
        self.assertEqual(q.select_files(self.volume.meta),sorted([self.effect+'attempt.json',self.raw_path]))
        value=self.collect()
        self.assertEqual(value['selected_files'],2)
        self.assertEqual([v['ordinal']for v in value['recent_generations']],list(range(84,89)))
        self.assertEqual(value['new_provider_calls'],0)
        self.assertFalse(value['resend_authorized']);self.assertFalse(value['dispatch_performed'])
        self.assertEqual(value['call_graph_status'],'CAPTURED')

    def test_missing_current_attempt_fails(self):
        del self.volume.meta['files'][self.effect+'attempt.json']
        with self.assertRaisesRegex(ValueError,'attempt missing'):self.collect()
        self.assertEqual(self.volume.reads,[])

    def test_existing_requires_explicit_resume_and_resume_skips_verified(self):
        self.collect();self.volume.reads.clear()
        with self.assertRaisesRegex(ValueError,'exists'):self.collect()
        value=self.collect(resume=True)
        self.assertEqual((value['downloaded_files'],value['verified_existing_files']),(0,2))
        self.assertFalse(any('/blobs/'in p for p in self.volume.reads))
        self.assertTrue((self.output/'result-0001.json').exists())
        self.assertTrue((self.output/'result-0002.json').exists())

    def test_resume_corrupt_file_preserved(self):
        self.collect();path=self.output/'selected'/self.raw_path;path.write_bytes(b'bad')
        with self.assertRaisesRegex(ValueError,'differs'):self.collect(resume=True)
        self.assertEqual(path.read_bytes(),b'bad');self.assertFalse((self.output/'result-0002.json').exists())

    def test_history_seal_failure_no_success_receipt(self):
        self.volume.corrupt_history=True
        with self.assertRaisesRegex(ValueError,'seal differs'):self.collect()
        self.assertTrue((self.output/'failure-0001.json').exists())
        self.assertFalse((self.output/'result-0001.json').exists())

    def test_history_binding_failure(self):
        self.volume.bad_binding=True
        with self.assertRaisesRegex(ValueError,'lineage differs'):self.collect()

    def test_final_pin_change_fails_closed(self):
        with patch.object(q,'_source_metadata',side_effect=[('runs/test',self.volume.raw,'fixture',self.volume.meta),
                ('runs/test',b'changed','fixture',self.volume.meta)]):
            with self.assertRaisesRegex(ValueError,'latest changed'):self.collect()
        self.assertFalse((self.output/'result-0001.json').exists())

    def test_graph_unavailable_recorded_without_inference(self):
        def fail():raise RuntimeError('unavailable')
        self.graph.get_call_graph=fail
        value=self.collect();self.assertEqual(value['call_graph_status'],'UNAVAILABLE')
        self.assertFalse(value['resend_authorized'])

    def test_submission_marker_retained_without_inferred_submission_outcome(self):
        marker=self.effect+'submission.json';raw=b'{"call_id":"fc-fixture"}'
        self.volume.files[marker]=raw
        self.volume.meta['files'][marker]={'bytes':len(raw),'sha256':sha256(raw).hexdigest()}
        value=self.collect();self.assertEqual(value['effect28_submission_marker_paths'],[marker])
        self.assertEqual(value['provider_submission_outcome'],'not_assessed_from_marker_presence_alone')

    def test_path_traversal_rejected_before_blob_reads(self):
        self.volume.meta['files'][self.effect+'../../../escape.json']={'bytes':0,'sha256':'0'*64}
        with self.assertRaises(ValueError):self.collect()
        self.assertEqual(self.volume.reads,[])

    def test_metadata_changed_local_refused_on_resume(self):
        self.collect();path=self.output/'generation.json';path.write_bytes(b'changed')
        with self.assertRaisesRegex(ValueError,'metadata differs'):self.collect(resume=True)
        self.assertEqual(path.read_bytes(),b'changed')

    def test_graph_keeps_parent_and_call_ids(self):
        child=SimpleNamespace(input_id='child',function_call_id='fc-child',status=SimpleNamespace(name='SUCCESS'),
            function_name='generate',module_name='module',task_id='task',children=[])
        parent=SimpleNamespace(input_id='parent',function_call_id='fc-parent',status=SimpleNamespace(name='SUCCESS'),
            function_name='run_native',module_name='module',task_id='task',children=[child])
        rows=q.flatten_graph([parent]);self.assertEqual(rows[1]['parent_input_id'],'parent')
        self.assertEqual(rows[1]['function_call_id'],'fc-child')


if __name__=='__main__':main()
