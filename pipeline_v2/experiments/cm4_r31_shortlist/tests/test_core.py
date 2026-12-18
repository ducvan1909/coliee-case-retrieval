import csv,json,os,shutil,subprocess,sys,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from pipeline_v2.agent_harness.contracts import fingerprint
from pipeline_v2.experiments.cm4_controlled_rerank.contracts import read,logical_id
from pipeline_v2.experiments.cm4_controlled_rerank.engine import signature
from pipeline_v2.experiments.cm4_controlled_rerank.replacement import DECISION_COMMIT
from pipeline_v2.experiments.cm4_r31_shortlist import core
from .fixture import make_tree,sha,ordered_refs,ROOT,ORIGINAL

class ReconstructionTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(prefix='r31-test-');self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)/'source';self.manifest=make_tree(self.root);self.out=Path(self.tmp.name)/'out'
    def test_full_synthetic_profile_replays_refs_and_outputs_provenance(self):
        summary=core.reconstruct(self.manifest,self.out)
        self.assertEqual(summary['groups'],51)
        self.assertEqual(summary['ordered_refs_status'],'MATCH')
        self.assertTrue((self.out/'HITS.csv').exists());self.assertTrue((self.out/'PAIR_DELTA.csv').exists())
        self.assertTrue((self.out/'REPLAY_READINESS.json').exists());self.assertTrue((self.out/'SUMMARY.json').exists())
        with (self.out/'HITS.csv').open(encoding='utf-8',newline='') as stream: rows=list(csv.DictReader(stream))
        self.assertEqual(len(rows),1020)
        self.assertEqual({r['variant'] for r in rows},{'BASELINE','CONTEXT'})
        ready=json.loads((self.out/'REPLAY_READINESS.json').read_text())
        self.assertTrue(all(ready[layer]['status']=='UNKNOWN' for layer in ('observation','read_permissions','fitted_bytes','review_receipt','pre_review_state','reuse')))
        self.assertIs(summary.get('gold_used'),False)
        summary_text=json.dumps(summary).lower()
        self.assertNotIn('verdict',summary_text)
    def test_reconstruction_is_deterministic_and_source_immutable(self):
        before={p.name:sha(p) for p in self.root.iterdir() if p.is_file()}
        first=core.reconstruct(self.manifest,self.out);out1={p.name:sha(p) for p in self.out.iterdir() if p.is_file()}
        with self.assertRaises(ValueError):core.reconstruct(self.manifest,self.out)
        out2=Path(self.tmp.name)/'out2';second=core.reconstruct(self.manifest,out2)
        self.assertEqual(first,second);self.assertEqual(out1,{p.name:sha(p) for p in out2.iterdir() if p.is_file()})
        self.assertEqual(before,{p.name:sha(p) for p in self.root.iterdir() if p.is_file()})
    def test_source_inventory_rejects_extra_missing_and_tampered_file(self):
        for mode in ('extra','missing','tamper'):
            root=Path(self.tmp.name)/mode;manifest=make_tree(root,evaluation=False)
            if mode=='extra':(root/'extra.json').write_text('{}')
            elif mode=='missing':(root/'bundle.json').unlink()
            else:(root/'bundle.json').write_text('{}')
            with self.subTest(mode=mode),self.assertRaises(ValueError):core.load(manifest)

    def test_inventory_rejects_junction_and_resolved_path_escape_before_hashing(self):
        root=Path(self.tmp.name)/'path-boundaries';root.mkdir();junction=root/'junction-entry';junction.mkdir()
        with patch.object(Path,'is_junction',new=lambda path:path==junction,create=True):
            with self.assertRaises(ValueError):core.inventory(root)
        escaped_file=root/'escaped.json';escaped_file.write_text('{}')
        original_resolve=Path.resolve;outside=root.parent/'outside-escaped.json'
        def escaped_resolve(path,*args,**kwargs):
            return outside if path==escaped_file else original_resolve(path,*args,**kwargs)
        with patch.object(Path,'is_junction',new=lambda path:False,create=True),patch.object(Path,'resolve',new=escaped_resolve):
            with self.assertRaises(ValueError):core.inventory(root)

    def test_safe_rejects_windows_alternate_data_stream_path(self):
        with self.assertRaises(ValueError):core.safe(self.root,'receipt.json:unlisted-stream')

    def test_referenced_source_artifacts_must_be_in_inventory_before_read(self):
        for missing_name in ('bundle.json',None):
            with self.subTest(missing_name=missing_name):
                root=Path(self.tmp.name)/('missing-listed-'+str(missing_name));manifest_path=make_tree(root,evaluation=False);manifest=read(manifest_path)
                if missing_name is None:
                    missing_name=manifest['selections'][0]['receipt']
                manifest['files'].pop(missing_name);manifest_path.write_text(json.dumps(manifest))
                real_read=core.read;manifest_abs=manifest_path.resolve();source_root=Path(manifest['source_root']).resolve()
                def only_listed_reads(path):
                    resolved=Path(path).resolve()
                    if resolved==manifest_abs:return real_read(path)
                    relative=resolved.relative_to(source_root).as_posix()
                    if relative not in manifest['files']:
                        raise AssertionError('unlisted source artifact was opened: '+relative)
                    return real_read(path)
                with patch.object(core,'inventory',return_value=manifest['files']),patch.object(core,'read',side_effect=only_listed_reads):
                    with self.assertRaises(ValueError):core.load(manifest_path)
    def test_wrong_replacement_attempt_and_original_attempt_101_rejected(self):
        manifest=make_tree(Path(self.tmp.name)/'winner',evaluation=False)
        data=read(manifest);row=data['selections'][0];receipt=read(Path(data['source_root'])/row['receipt'])
        receipt['attempt_id']=ORIGINAL;receipt_path=Path(data['source_root'])/row['receipt'];receipt_path.write_text(json.dumps(receipt))
        data['files'][row['receipt']]=sha(receipt_path);write=Path(manifest);write.write_text(json.dumps(data))
        with self.assertRaises(ValueError):core.load(manifest)
    def test_lock_binding_and_receipt_vector_are_verified(self):
        manifest_path=make_tree(Path(self.tmp.name)/'lock',evaluation=False);manifest=read(manifest_path);root=Path(manifest['source_root'])
        lock=root/'results_lock.json';value=read(lock);value['binding']='0'*64;lock.write_text(json.dumps(value));manifest['files']['results_lock.json']=sha(lock)
        manifest_path.write_text(json.dumps(manifest))
        with self.assertRaises(ValueError):core.load(manifest_path)
    def test_missing_context_arm_rejected_even_with_adjusted_counts(self):
        manifest_path=make_tree(Path(self.tmp.name)/'missing',evaluation=False);manifest=read(manifest_path);manifest['selections'].pop()
        manifest_path.write_text(json.dumps(manifest))
        with self.assertRaises(ValueError):core.load(manifest_path)
    def test_output_cannot_overlap_source(self):
        with self.assertRaises(ValueError):core.reconstruct(self.manifest,self.root/'inside')
    def test_alias_provenance_corruption_rejected(self):
        manifest_path=make_tree(Path(self.tmp.name)/'alias',evaluation=False);manifest=read(manifest_path);row=next(r for r in manifest['selections'] if r['alias_of'])
        row['alias_of']='not-a-source';manifest_path.write_text(json.dumps(manifest))
        with self.assertRaises(ValueError):core.load(manifest_path)

    def test_score_vector_nan_bool_and_wrong_length_rejected(self):
        for bad in ('nan','bool','short'):
            root=Path(self.tmp.name)/('vector-'+bad);manifest=make_tree(root,evaluation=False);data=read(manifest)
            row=data['selections'][0];receipt_path=root/row['receipt'];receipt=read(receipt_path)
            if bad=='nan':receipt['scores'][0]=float('nan')
            elif bad=='bool':receipt['scores'][0]=True
            else:receipt['scores'].pop()
            receipt_path.write_text(json.dumps(receipt,allow_nan=True))
            data['files'][row['receipt']]=sha(receipt_path)
            # Re-seal selected result lock, so the independent failure is score-vector validation.
            arms={logical_id(a,read(root/'bundle.json')['scorer']):a for a in read(root/'bundle.json')['arms']}
            from pipeline_v2.agent_harness.contracts import fingerprint
            result={}
            for selection in data['selections']:
                raw=read(root/selection['receipt'])
                result[selection['logical_id']]={'receipt':raw,'origin':selection['origin'],'attempt_id':selection['attempt_id']}
            if bad!='nan':
                lock=root/'results_lock.json';lock.write_text(json.dumps({'binding':fingerprint(result),'parent_digest':data['parent_digest']}))
                data['files']['results_lock.json']=sha(lock)
                manifest.write_text(json.dumps(data))
            with self.subTest(bad=bad),self.assertRaises(ValueError):core.load(manifest)

    def test_scope_key_keeps_run_and_search_query_dimensions(self):
        a={'run_id':'run1','query_case_id':'case','search_query_id':'sq1','need_id':'same'}
        b={'run_id':'run2','query_case_id':'case','search_query_id':'sq2','need_id':'same'}
        self.assertNotEqual(core.scope(a),core.scope(b))
        self.assertEqual(core.scope(a),('run1','case','sq1','same'))

    def test_mock_bundle_cannot_be_relabelled_as_real_b2(self):
        manifest_path=make_tree(Path(self.tmp.name)/'profile',evaluation=False);manifest=read(manifest_path)
        manifest['profile']='b2';manifest_path.write_text(json.dumps(manifest))
        with self.assertRaises(ValueError):core.load(manifest_path)

    def test_b2_replacement_winner_accepts_only_bound_physical_child(self):
        manifest_path=make_tree(Path(self.tmp.name)/'b2-positive',evaluation=False);manifest=read(manifest_path);root=Path(manifest['source_root'])
        bundle=read(root/'bundle.json');bundle['mode']='real';(root/'bundle.json').write_text(json.dumps(bundle));manifest['profile']='b2'
        target=next(row for row in manifest['selections'] if row['alias_of'] is None)
        arm=next(a for a in bundle['arms'] if logical_id(a,bundle['scorer'])==target['logical_id'])
        target['origin']='child';target['replacement_intent']='replacement-intent.json'
        raw_path=root/target['receipt'];raw=read(raw_path);raw['request_id']='test-request-fingerprint';raw_path.write_text(json.dumps(raw))
        for row in manifest['selections']:
            if row['alias_of']==target['logical_id']:row['origin']='child'
        intent={'decision_commit':DECISION_COMMIT,'replacement_for':ORIGINAL,'logical_id':target['logical_id'],'attempt_id':target['attempt_id'],'signature':signature(arm,bundle)}
        (root/'replacement-intent.json').write_text(json.dumps(intent))
        result={}
        for row in manifest['selections']:
            result[row['logical_id']]={'receipt':read(root/row['receipt']),'origin':row['origin'],'attempt_id':row['attempt_id']}
        lock=root/'results_lock.json';lock.write_text(json.dumps({'binding':fingerprint(result),'parent_digest':manifest['parent_digest']}))
        manifest['results_lock']='results_lock.json';manifest['files']={p.relative_to(root).as_posix():sha(p) for p in root.rglob('*') if p.is_file()}
        manifest['expected_counts']=None
        approved={'logical_id':target['logical_id'],'request_id':'test-request-fingerprint'}
        manifest_path.write_text(json.dumps(manifest))
        # Isolate the R3.1 B2 branch from real protocol/measurement validation. Receipts and all
        # replacement provenance are synthetic; no real B2 source data is involved.
        with patch.object(core,'APPROVED',approved),patch.object(core,'validate',lambda _:None),patch.object(core,'validate_receipt',lambda *args:None):
            self.assertEqual(len(core.load(manifest_path)[3]),51)

    def test_sidecar_preserves_attribution_origins_and_open_ref_and_rejects_leak(self):
        manifest=read(make_tree(Path(self.tmp.name)/'metadata',evaluation=False));root=Path(manifest['source_root'])
        bundle=read(root/'bundle.json');arm=bundle['arms'][0];logical=logical_id(arm,bundle['scorer']);wanted=set(ordered_refs(arm,read(root/next(r['receipt'] for r in manifest['selections'] if r['logical_id']==logical))));passage=next(p for p in arm['passages'] if p['hit_ref'] in wanted)
        metadata={'rows':[{'logical_id':logical,'hit_ref':passage['hit_ref'],'candidate_case_id':passage['case_id'],'source_hash':passage['source_hash'],'span_bytes':passage['span_bytes'],'attribution':'DIRECT','origins':[{'open_ref':{'case_id':passage['case_id'],'source_hash':passage['source_hash']}}],'open_ref':{'case_id':passage['case_id'],'source_hash':passage['source_hash']}}]}
        sidecar=root/'metadata.json';sidecar.write_text(json.dumps(metadata));manifest['passage_metadata']='metadata.json';manifest['files']['metadata.json']=sha(sidecar);mp=Path(self.tmp.name)/'metadata-manifest.json';mp.write_text(json.dumps(manifest))
        out=Path(self.tmp.name)/'metadata-out';core.reconstruct(mp,out)
        with (out/'HITS.csv').open(encoding='utf-8',newline='') as stream: hits=list(csv.DictReader(stream))
        chosen=next(h for h in hits if h['hit_ref']==passage['hit_ref'] and h['variant']==arm['variant'] and all(h[k]==arm[k] for k in ('run_id','query_case_id','search_query_id','need_id')))
        self.assertEqual(chosen['attribution'],'DIRECT');self.assertIn('open_ref',chosen);self.assertIn('origins',chosen)
        metadata['rows'][0]['gold_verdict']='TP';sidecar.write_text(json.dumps(metadata));manifest['files']['metadata.json']=sha(sidecar);mp.write_text(json.dumps(manifest))
        with self.assertRaises(ValueError):core.load(mp)

    def test_evidence_metadata_comparison_uses_only_projected_provenance(self):
        manifest=read(make_tree(Path(self.tmp.name)/'metadata-pairs',evaluation=False));root=Path(manifest['source_root'])
        bundle=read(root/'bundle.json');arms={logical_id(a,bundle['scorer']):a for a in bundle['arms']}
        selected={r['logical_id']:r for r in manifest['selections']}
        scopes={}
        for logical,arm in arms.items():
            scopes.setdefault(core.scope(arm),{})[arm['variant']]=(logical,arm)
        variants_by_scope=[v for v in scopes.values() if {'BASELINE','CONTEXT'} <= set(v)]
        rows=[]
        for variants in variants_by_scope:
            for variant in ('BASELINE','CONTEXT'):
                logical,arm=variants[variant];receipt=read(root/selected[logical]['receipt']);wanted=set(ordered_refs(arm,receipt))
                for passage in arm['passages']:
                    if passage['hit_ref'] not in wanted:continue
                    rows.append({'logical_id':logical,'hit_ref':passage['hit_ref'],'candidate_case_id':passage['case_id'],'source_hash':passage['source_hash'],'span_bytes':passage['span_bytes'],'attribution':'DIRECT','origins':[],'open_ref':{'case_id':passage['case_id'],'source_hash':passage['source_hash']}})
        metadata={'rows':rows};sidecar=root/'metadata.json';sidecar.write_text(json.dumps(metadata));manifest['passage_metadata']='metadata.json';manifest['files']['metadata.json']=sha(sidecar);mp=Path(self.tmp.name)/'metadata-pairs-manifest.json';mp.write_text(json.dumps(manifest))
        out=Path(self.tmp.name)/'metadata-pairs-out';core.reconstruct(mp,out)
        with (out/'PAIR_DELTA.csv').open(encoding='utf-8',newline='') as stream:deltas=list(csv.DictReader(stream))
        identical=next((d for d in deltas if d['change']=='IDENTICAL' and d['baseline_refs']==d['context_refs'] and d['baseline_refs']!='[]'),None)
        self.assertIsNotNone(identical,'synthetic paired cohort should include a candidate with unchanged refs, order, and scores')
        self.assertEqual(identical['evidence_metadata_status'],'UNCHANGED')
        common_ref=json.loads(identical['baseline_refs'])[0]
        chosen_scope=tuple(identical[k] for k in ('run_id','query_case_id','search_query_id','need_id'))
        variants=next(v for scope,v in scopes.items() if core.scope(v['BASELINE'][1])==chosen_scope)
        base_logical=variants['BASELINE'][0]
        changed_row=next(r for r in rows if r['logical_id']==base_logical and r['hit_ref']==common_ref)
        # Change attribution on exactly one paired selected passage while leaving scores/refs intact.
        changed_row['attribution']='INFERRED';sidecar.write_text(json.dumps(metadata));manifest['files']['metadata.json']=sha(sidecar);mp.write_text(json.dumps(manifest))
        changed_out=Path(self.tmp.name)/'metadata-pairs-changed-out';core.reconstruct(mp,changed_out)
        with (changed_out/'PAIR_DELTA.csv').open(encoding='utf-8',newline='') as stream:changed=list(csv.DictReader(stream))
        changed_pair=next(d for d in changed if d['baseline_refs']==identical['baseline_refs'] and d['candidate_case_id']==identical['candidate_case_id'] and tuple(d[k] for k in ('run_id','query_case_id','search_query_id','need_id'))==chosen_scope)
        self.assertEqual(changed_pair['evidence_metadata_status'],'CHANGED')
        self.assertEqual(changed_pair['change'],'EVIDENCE_METADATA_ONLY')

    def test_evaluation_ref_mismatch_reports_scope_and_variant(self):
        manifest_path=make_tree(Path(self.tmp.name)/'mismatch');manifest=read(manifest_path);root=Path(manifest['source_root']);evaluation=read(root/'evaluation.json')
        evaluation['per_search_query'][0]['baseline_refs'][0]='wrong-ref';(root/'evaluation.json').write_text(json.dumps(evaluation));manifest['files']['evaluation.json']=sha(root/'evaluation.json')
        manifest_path.write_text(json.dumps(manifest));out=Path(self.tmp.name)/'mismatch-out'
        result=core.reconstruct(manifest_path,out)
        self.assertEqual(result['ordered_refs_status'],'MISMATCH');self.assertTrue(result['mismatches'])
        self.assertIn('search_query_id',result['mismatches'][0]);self.assertIn('variant',result['mismatches'][0])

class RefsAuditTests(unittest.TestCase):
    def test_limited_refs_audit_never_claims_score_or_need(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);source_dir=root/'source';source_dir.mkdir();source=source_dir/'evaluation.json';output=root/'out'
            source.write_text(json.dumps({'per_search_query':[{'run_id':'r','query_case_id':'q','search_query_id':'s','variant':'CONTEXT','baseline_refs':['a','b'],'variant_refs':['b','c'],'gold':['leak'],'verdict':'TP'}]}))
            result=core.audit_refs(source,output)
            self.assertFalse(result['score_reproduced']);self.assertEqual(result['candidate_case_and_need'],'UNKNOWN_WITHOUT_BOUND_BUNDLE')
            rendered=json.dumps(result)+ (output/'HITS.csv').read_text() +(output/'SUMMARY.json').read_text()
            self.assertNotIn('leak',rendered);self.assertNotIn('TP',rendered)
            self.assertEqual(result['baseline_refs_removed'],1)

if __name__=='__main__':unittest.main()
