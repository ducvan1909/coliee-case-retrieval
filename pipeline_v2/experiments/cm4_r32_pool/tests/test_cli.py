"""Independent CLI and input-integrity tests over sealed synthetic fixtures."""
import csv,json,tempfile,unittest,subprocess,sys,hashlib,copy
from pathlib import Path
from unittest.mock import patch
from .fixture import create,dump
from pipeline_v2.experiments.cm4_r31_shortlist import core as r31
from pipeline_v2.experiments.cm4_r32_pool import core

class PoolCliTests(unittest.TestCase):
    def run_cli(self,manifest,output):
        return subprocess.run([sys.executable,'-X','utf8','-B','-m','pipeline_v2.experiments.cm4_r32_pool','inspect','--manifest',str(manifest),'--output',str(output)],capture_output=True,text=True,encoding='utf-8')

    def test_full_cli_reconstructs_both_variants_from_locked_scored_pool(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);manifest=create(root/'input');outer=json.loads(manifest.read_text(encoding='utf-8'))
            original=Path(outer['original_inventory']['root']);capture=Path(outer['capture_inventory']['root'])
            before=(r31.inventory(original),r31.inventory(capture));out=root/'output'
            result=self.run_cli(manifest,out)
            self.assertEqual(result.returncode,0,result.stdout+result.stderr)
            summary=json.loads(result.stdout);self.assertEqual(summary['status'],'RECONSTRUCTED')
            self.assertEqual(summary['scopes'],1);self.assertEqual(summary['observations'],2)
            self.assertEqual(summary['permission_grants'],[]);self.assertFalse(summary['review_ready'])
            observations=json.loads((out/'OBSERVATIONS.json').read_text(encoding='utf-8'))
            self.assertEqual([row['variant'] for row in observations],['BASELINE','CONTEXT'])
            self.assertTrue(all(row['classification']=='SYNTHESIZED_FROM_LOCKED_B2_POOL' for row in observations))
            readiness=json.loads((out/'READINESS.json').read_text(encoding='utf-8'))
            self.assertTrue(all(row['state_initialization']=='UNKNOWN' and row['open_ref_permissions']=='UNKNOWN' for row in readiness))
            self.assertEqual(before,(r31.inventory(original),r31.inventory(capture)))

    def test_capture_inventory_hash_mismatch_is_rejected_without_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);manifest=create(root/'input');outer=json.loads(manifest.read_text(encoding='utf-8'))
            packet=Path(outer['capture_inventory']['root'])/'packet.json';data=packet.read_bytes()+b' '
            packet.write_bytes(data);out=root/'output'
            result=self.run_cli(manifest,out)
            self.assertEqual(result.returncode,2,result.stdout+result.stderr)
            self.assertIn('Independent inventory digest differs',result.stdout)
            self.assertFalse(out.exists())

    def test_context_expected_refs_are_independent_and_order_sensitive(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);manifest=create(root/'input');outer=json.loads(manifest.read_text(encoding='utf-8'))
            cap=Path(outer['capture_inventory']['root']);evaluation=json.loads((cap/'evaluation.json').read_text(encoding='utf-8'))
            evaluation['per_search_query'][0]['variant_refs'][0]='wrong-ref';dump(cap/'evaluation.json',evaluation)
            outer['capture_inventory']['files']=r31.inventory(cap);outer['evaluation']['sha256']=r31.digest(cap/'evaluation.json')
            dump(manifest,outer);out=root/'output';result=self.run_cli(manifest,out)
            self.assertEqual(result.returncode,3,result.stdout+result.stderr)
            self.assertIn('INCOMPLETE',result.stdout)
            self.assertFalse(any(row['variant']=='CONTEXT' for row in json.loads((out/'OBSERVATIONS.json').read_text(encoding='utf-8'))))

    def test_non_score_baseline_drift_is_reported_and_blocks_scope(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);manifest=create(root/'input');outer=json.loads(manifest.read_text(encoding='utf-8'))
            cap=Path(outer['capture_inventory']['root']);packet=json.loads((cap/'packet.json').read_text(encoding='utf-8'))
            packet['baseline_observation']['hits'][0]['preview']['text']='tampered preview'
            dump(cap/'packet.json',packet);outer['capture_inventory']['files']=r31.inventory(cap);dump(manifest,outer)
            out=root/'output';result=self.run_cli(manifest,out)
            self.assertEqual(result.returncode,3,result.stdout+result.stderr)
            rows=json.loads((out/'RAW_DIFF.json').read_text(encoding='utf-8'))
            drift=[d for d in rows if d['raw_differences']]
            self.assertTrue(drift)
            self.assertIn('/hits/0/preview/text', {change['path'] for change in drift[0]['raw_differences']})
            readiness=json.loads((out/'READINESS.json').read_text(encoding='utf-8'))
            self.assertEqual(readiness[0]['status'],'BLOCKED')

    def test_original_manifest_digest_mismatch_fails_before_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);manifest=create(root/'input');outer=json.loads(manifest.read_text(encoding='utf-8'))
            outer['original_manifest']['sha256']='0'*64;dump(manifest,outer)
            out=root/'output';result=self.run_cli(manifest,out)
            self.assertEqual(result.returncode,2,result.stdout+result.stderr)
            self.assertIn('Original manifest digest differs',result.stdout)
            self.assertFalse(out.exists())

    def test_branch_action_relabelled_to_another_search_blocks_scope(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);manifest=create(root/'input');outer=json.loads(manifest.read_text(encoding='utf-8'))
            cap=Path(outer['capture_inventory']['root']);packet=json.loads((cap/'packet.json').read_text(encoding='utf-8'))
            packet['baseline_observation']['dual_retrieval']['branches']['source']['action_id']='foreign-search-action'
            dump(cap/'packet.json',packet);outer['capture_inventory']['files']=r31.inventory(cap);dump(manifest,outer)
            out=root/'output';result=self.run_cli(manifest,out)
            self.assertEqual(result.returncode,3,result.stdout+result.stderr)
            self.assertEqual(json.loads((out/'READINESS.json').read_text(encoding='utf-8'))[0]['status'],'BLOCKED')

    def test_consistent_injected_permission_fields_are_rejected_not_copied(self):
        for injected in ('permission_grants','receipt','passage_session'):
            with self.subTest(injected=injected),tempfile.TemporaryDirectory() as tmp:
                root=Path(tmp);manifest=create(root/'input');outer=json.loads(manifest.read_text(encoding='utf-8'))
                cap=Path(outer['capture_inventory']['root']);packet=json.loads((cap/'packet.json').read_text(encoding='utf-8'))
                victim=packet['baseline_observation']['hits'][0]
                pool=next(row for row in packet['baseline_observation']['dual_retrieval']['scored_passages'] if row['hit_ref']==victim['hit_ref'])
                fake=[{'case_id':victim['case_id'],'source_hash':victim['source_hash'],'hit_ref':victim['hit_ref'],'role':'read_source'}]
                value=fake if injected=='permission_grants' else {'request_id':'not-sent'}
                victim[injected]=copy.deepcopy(value);pool[injected]=copy.deepcopy(value)
                dump(cap/'packet.json',packet);outer['capture_inventory']['files']=r31.inventory(cap);dump(manifest,outer)
                out=root/'output';result=self.run_cli(manifest,out)
                self.assertEqual(result.returncode,3,result.stdout+result.stderr)
                self.assertEqual(json.loads((out/'SUMMARY.json').read_text(encoding='utf-8'))['permission_grants'],[])
                self.assertEqual(json.loads((out/'READINESS.json').read_text(encoding='utf-8'))[0]['status'],'BLOCKED')
                self.assertEqual(json.loads((out/'OBSERVATIONS.json').read_text(encoding='utf-8')),[])

    def test_uninventoried_file_is_rejected_before_its_bytes_are_read(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);manifest=create(root/'input');outer=json.loads(manifest.read_text(encoding='utf-8'))
            capture=Path(outer['capture_inventory']['root']);listed=outer['capture_inventory']['files']
            rogue=capture/'rogue-secret.bin';rogue.write_bytes(b'not in manifest')
            original=Path.read_bytes
            def guarded(path):
                if Path(path)==rogue:raise AssertionError('Uninventoried bytes were read')
                return original(path)
            with patch.object(Path,'read_bytes',guarded):
                with self.assertRaisesRegex(ValueError,'missing/extra paths'):
                    core.verified_inventory(capture,listed)

    def test_score_difference_whitelist_excludes_order_and_identity(self):
        self.assertTrue(core.allowed_score_difference({'path':'/hits/0/score','before':0.2,'after':0.3}))
        self.assertFalse(core.allowed_score_difference({'path':'/hits/0/score','before':float('nan'),'after':0.3}))
        self.assertFalse(core.allowed_score_difference({'path':'/hits/0/score','before':float('inf'),'after':0.3}))
        for path in ('/hits/0/rank','/hits/0/hit_ref','/dual_retrieval/scored_passages/2/case_id'):
            self.assertFalse(core.allowed_score_difference({'path':path,'before':'a','after':'b'}))

    def test_nonfinite_saved_score_blocks_scope_with_finite_diagnostic(self):
        for path,value in (('score',float('nan')),('score',float('inf')),('preview',float('nan'))):
            with self.subTest(path=path,value=value),tempfile.TemporaryDirectory() as tmp:
                root=Path(tmp);manifest=create(root/'input');outer=json.loads(manifest.read_text(encoding='utf-8'))
                cap=Path(outer['capture_inventory']['root']);packet=json.loads((cap/'packet.json').read_text(encoding='utf-8'))
                if path=='score':packet['baseline_observation']['hits'][0]['score']=value
                else:packet['baseline_observation']['hits'][0]['preview']['metadata']=value
                dump(cap/'packet.json',packet);outer['capture_inventory']['files']=r31.inventory(cap);dump(manifest,outer)
                out=root/'output';result=self.run_cli(manifest,out)
                self.assertEqual(result.returncode,3,result.stdout+result.stderr)
                summary=(out/'SUMMARY.json').read_text(encoding='utf-8')
                self.assertNotIn('NaN',summary);self.assertNotIn('Infinity',summary)
                self.assertEqual(json.loads(summary)['permission_grants'],[])
                self.assertEqual(json.loads((out/'OBSERVATIONS.json').read_text(encoding='utf-8')),[])
                raw=(out/'RAW_DIFF.json').read_text(encoding='utf-8')
                self.assertNotIn('NaN',raw);self.assertNotIn('Infinity',raw)

    def test_score_only_baseline_difference_preserves_consumer_projection(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);manifest=create(root/'input');outer=json.loads(manifest.read_text(encoding='utf-8'))
            cap=Path(outer['capture_inventory']['root']);packet=json.loads((cap/'packet.json').read_text(encoding='utf-8'))
            for hit in packet['baseline_observation']['hits']:hit['score']+=100.0
            for hit in packet['baseline_observation']['dual_retrieval']['scored_passages']:hit['score']+=100.0
            dump(cap/'packet.json',packet);outer['capture_inventory']['files']=r31.inventory(cap);dump(manifest,outer)
            out=root/'output';result=self.run_cli(manifest,out)
            self.assertEqual(result.returncode,0,result.stdout+result.stderr)
            comparison=json.loads((out/'RAW_DIFF.json').read_text(encoding='utf-8'))[0]
            self.assertTrue(comparison['raw_differences'])
            self.assertTrue(all(core.allowed_score_difference(row) for row in comparison['raw_differences']))
            self.assertEqual(comparison['consumer']['status'],'SIMULATED_COMPILE_EQUIVALENT')

if __name__=='__main__':unittest.main()
