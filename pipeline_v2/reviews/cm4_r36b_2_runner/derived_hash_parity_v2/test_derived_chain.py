import copy,json,unittest
from verify_session import fp,normalize_chain,timestamp_event
class DerivedChainTests(unittest.TestCase):
 def fixture(self,clock):
  clock='2026-12-24T01:02:03+00:00' if clock=='cold-time' else '2026-12-24T01:02:04+00:00'
  events=[dict(seq=1,kind='run_started',at_utc='historical',payload={'at_utc':'literal user evidence'})];targets={}
  for step in range(2):
   m=dict(request_id='request'+str(step),source_revision=fp(events),payload_sha256=fp({'text':'evidence','at_utc':'literal user evidence'}),schema={},excerpts=[],wire_aliases={});payload={'text':'evidence','at_utc':'literal user evidence'};seq=len(events)+1;targets[seq]=(m,payload);events.append(dict(seq=seq,kind='request_admitted',at_utc=clock,request_id=m['request_id'],payload=json.dumps(payload,ensure_ascii=False,sort_keys=True,separators=(',',':')),cm_manifest_sha256=fp(m)));events.append(dict(seq=len(events)+1,kind='request_result',at_utc=clock,request_id=m['request_id'],latency_ms=step+len(clock),transport_metadata={'http_elapsed_ms':step,'payload':{'latency_ms':'semantic'}}))
  return events,targets
 def test_sequential_dependency_recomputation_keeps_derived_fields(self):
  a,at=self.fixture('cold-time');b,bt=self.fixture('warm-clock-long');an,trace=normalize_chain(a,at,1);bn,_=normalize_chain(b,bt,1);self.assertEqual(fp(an),fp(bn));self.assertEqual(len(trace),2);self.assertNotEqual(trace[1]['raw_manifest_sha256'],trace[1]['normalized_manifest_sha256']);self.assertIn('cm_manifest_sha256',an[1]);self.assertEqual(an[0]['at_utc'],'historical');self.assertEqual(an[0]['payload']['at_utc'],'literal user evidence');self.assertEqual(an[2]['transport_metadata']['payload']['latency_ms'],'semantic')
 def test_raw_manifest_source_prefix_proof_fail_closed(self):
  for field in ('source_revision','payload_sha256','schema','excerpts','wire_aliases'):
   events,targets=self.fixture('x');targets[2][0][field]='tampered'
   with self.subTest(field=field),self.assertRaises(ValueError):normalize_chain(events,targets,1)
 def test_semantic_mutations_not_erased(self):
  for field in ('payload','evidence','span','grant','action','verdict','accounting'):
   events,targets=self.fixture('x');normalized,_=normalize_chain(events,targets,1);changed=copy.deepcopy(events);changed[-1][field]={'at_utc':'meaningful','latency_ms':123}
   value,_=normalize_chain(changed,targets,1);self.assertNotEqual(fp(normalized),fp(value))
 def test_unknown_kind_timing_fields_remain_semantic(self):
  event=dict(seq=2,kind='custom_semantic_record',at_utc='literal',latency_ms='literal');self.assertEqual(timestamp_event(event),event)
 def test_approved_latency_paths_only(self):
  for kind in ('request_result','request_reconciled'):
   event=dict(seq=2,kind=kind,provider_latency_ms=1,http_elapsed_ms=2,latency_ms=3,payload={'latency_ms':'literal'},transport_metadata={'http_elapsed_ms':4,'latency_ms':5,'provider_latency_ms':6,'evidence':{'latency_ms':'literal'}});out=timestamp_event(event)
   self.assertIsNone(out['provider_latency_ms']);self.assertIsNone(out['transport_metadata']['latency_ms']);self.assertEqual(out['payload']['latency_ms'],'literal');self.assertEqual(out['transport_metadata']['evidence']['latency_ms'],'literal')
 def test_invalid_timing_and_admission_inventory_block(self):
  for invalid in (True,'123',{},[],float('nan'),float('inf'),-1):
   with self.subTest(invalid=repr(invalid)),self.assertRaises(ValueError):timestamp_event(dict(kind='request_result',latency_ms=invalid))
  for invalid in ('no-time','2026-12-24T01:02:03',123):
   with self.assertRaises((ValueError,TypeError)):timestamp_event(dict(kind='request_result',at_utc=invalid))
  events,targets=self.fixture('x')
  for changed in ({},dict(targets,**{'bad':({}, {})})):
   with self.assertRaises(ValueError):normalize_chain(events,changed,1)
  duplicate=events+[dict(events[-1])]
  with self.assertRaises(ValueError):normalize_chain(duplicate,targets,1)
 def test_historical_derived_fields_untouched(self):
  event=dict(seq=1,kind='request_admitted',at_utc='old',cm_manifest_sha256='historical-commitment',payload='{}');out,_=normalize_chain([event],{},1);self.assertEqual(out[0]['cm_manifest_sha256'],'historical-commitment')
if __name__=='__main__':unittest.main()
