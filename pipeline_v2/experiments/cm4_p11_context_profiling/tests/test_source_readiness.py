"""Light local P1.1a.1 metadata fixtures; no historical audit or Engine calls."""
from contextlib import closing
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import csv
import json
import os
import sqlite3
import subprocess
import sys
import unittest

from pipeline_v2.experiments.cm4_p11_context_profiling.readiness_fixture import make_source_fixture, _write
from pipeline_v2.experiments.cm4_p11_context_profiling.readiness_io import Reader, SourceError, parse_json, canonical, fingerprint, physical
from pipeline_v2.experiments.cm4_p11_context_profiling.source_readiness import check_source, structural_prefix_state, STATUSES

class SourceReadinessTests(unittest.TestCase):
    def setUp(self):
        self.temp=TemporaryDirectory();self.addCleanup(self.temp.cleanup);self.root=Path(self.temp.name)
    def make(self,scenario='positive',name=None):return make_source_fixture(self.root/(name or scenario),scenario)
    def check(self,fixture,label='result',**kwargs):
        return check_source(source_root=fixture['source_root'],runtime_checkout=fixture['runtime_checkout'],samples=fixture['samples'],output=self.root/label,**kwargs)
    def field(self,result,name):return next(item for item in result['samples'][0]['fields'] if item['field']==name)
    def mutate_manifest(self,fixture,mutate):
        path=Path(fixture['source_root'])/fixture['source_run']/'cases'/fixture['case']/'work/native/session/manifests'/str(fixture['request_id']+'.json')
        manifest=json.loads(physical(path).read_bytes());mutate(manifest);_write(path,manifest)
        ledger=path.parent.parent/'events.sqlite3'
        with closing(sqlite3.connect(ledger)) as db:
            seq,raw=db.execute("SELECT seq,record FROM events WHERE seq=2").fetchone();admission=json.loads(raw)
            admission['cm_manifest_sha256']=fingerprint(manifest)
            db.execute('UPDATE events SET record=? WHERE seq=?',(canonical(admission),seq));db.commit()

    def test_positive_source_sufficient_adapter_incompatible_timing_unknown(self):
        fixture=self.make();result=self.check(fixture)
        self.assertEqual(result['status'],'CHECKED')
        self.assertEqual(result['summary']['source_data_sufficient'],1)
        self.assertFalse(result['samples'][0]['adapter_supported'])
        self.assertFalse(result['parity_certified']);self.assertFalse(result['operational_ready'])
        unknown=self.field(result,'timing.original_process_residency')
        self.assertEqual(unknown['status'],'MISSING');self.assertFalse(unknown['required'])
        self.assertEqual(self.field(result,'cache.semantic_visibility')['status'],'DERIVABLE_WITH_PROVENANCE')
        self.assertEqual(self.field(result,'cache.semantic_visibility')['details']['ready_count'],0)
        self.assertTrue(result['source_unchanged'])
        from jsonschema import Draft202012Validator
        schema=json.loads((Path(__file__).parents[1]/'source-readiness.schema.json').read_bytes())
        Draft202012Validator(schema).validate(result)

    def test_positive_transition_joint_collision_warning_and_continuation(self):
        for scenario in ('mode_transition','prefix_collision','warning','continuation','clean_continuation'):
            with self.subTest(scenario=scenario):
                fixture=self.make(scenario);result=self.check(fixture,scenario+'-result')
                self.assertEqual(result['status'],'CHECKED',result['samples'][0]['source_blockers'])
                self.assertEqual(result['summary']['source_data_sufficient'],1)
                if scenario=='mode_transition':
                    mode=self.field(result,'expected_output_mode')['details']
                    self.assertEqual((mode['preturn_mode'],mode['postprepare_mode']),('query','query_span'))
                if scenario=='warning':self.assertFalse(self.field(result,'invocation.progress_warning')['details']['is_null'])
                if scenario=='continuation':self.assertTrue(self.field(result,'invocation.continuation')['details']['applies'])
                if scenario=='clean_continuation':self.assertFalse(self.field(result,'invocation.continuation')['details']['applies'])

    def test_negative_plan_cases_block_without_dropping_sample(self):
        for scenario in ('ambiguous_collision','wrong_mode','missing_manifest','wrong_pin','off_by_one','future_cache','corrupt'):
            with self.subTest(scenario=scenario):
                fixture=self.make(scenario);result=self.check(fixture,scenario+'-result')
                self.assertEqual(result['status'],'CHECKED_WITH_BLOCKERS')
                self.assertEqual(len(result['samples']),1)
                self.assertEqual(result['summary']['source_data_sufficient'],0)
                self.assertTrue(result['samples'][0]['source_blockers'])

    def test_preserve_48_original_rows_extras_duplicate_positions_and_bytehash(self):
        fixture=self.make();path=Path(fixture['samples']);document=json.loads(path.read_bytes())
        original=document['samples'][fixture['case']]['query'][0]
        document['samples']={f'{index:04d}-100001':{mode:[{**deepcopy(original),'extra_position':position,'unknown_key':{'value':index}} for position in range(3)]
            for mode in ('query','query_span','results','assessment')} for index in range(1,5)}
        raw=json.dumps(document,ensure_ascii=False,indent=3).encode();path.write_bytes(raw)
        result=self.check(fixture)
        self.assertEqual(len(result['samples']),48)
        expected=[row for modes in document['samples'].values() for values in modes.values() for row in values]
        self.assertEqual([row['original'] for row in result['samples']],expected)
        self.assertEqual(result['selection']['sha256'],sha256(raw).hexdigest())
        self.assertEqual(result['selection']['original'],document)
        self.assertTrue(result['summary']['comparability'][0]['repeated_boundary'])
        self.assertFalse(result['summary']['comparability'][0]['first_middle_last_source_comparable'])

    def test_corrupt_rows_are_reported_in_place(self):
        fixture=self.make();path=Path(fixture['samples']);document=json.loads(path.read_bytes())
        values=document['samples'][fixture['case']]['query'];values.extend([None,17,{'turn':True,'req_prefix':False,'retain':'yes'}])
        _write(path,document);result=self.check(fixture)
        self.assertEqual(len(result['samples']),4)
        self.assertEqual([sample['original'] for sample in result['samples']],values)
        self.assertEqual(result['summary']['source_data_sufficient'],1)

    def test_crossbound_tokenizer_api_counter_policy_not_hashlooking_only(self):
        for kind in ('tokenizer','api','counter','policy'):
            with self.subTest(kind=kind):
                fixture=self.make(name=kind)
                def mutate(manifest):
                    if kind=='tokenizer':manifest['cm_prompt_spec']['tokenizer_fingerprint']='a'*64
                    if kind=='api':manifest['cm_prompt_spec']['transport_fingerprint']='a'*64
                    if kind=='counter':manifest['counter_binding']='a'*64
                    if kind=='policy':manifest['cm_prompt_spec']['policy_fingerprint']='a'*64
                self.mutate_manifest(fixture,mutate)
                result=self.check(fixture,kind+'-result')
                self.assertEqual(result['summary']['source_data_sufficient'],0)

    def test_header_pin_subset_domain_is_valid_conflict_is_not(self):
        fixture=self.make();result=self.check(fixture)
        self.assertEqual(self.field(result,'pins.header_epoch')['status'],'AVAILABLE')
        self.assertEqual(self.field(result,'pins.header_epoch')['details']['pin_count'],1)
        conflict=self.make('wrong_pin');bad=self.check(conflict,'bad-result')
        self.assertFalse(bad['samples'][0]['source_data_sufficient'])

    def test_future_cache_and_missing_semantic_cache_block_but_timing_does_not(self):
        fixture=self.make('future_cache');result=self.check(fixture)
        self.assertEqual(self.field(result,'cache.semantic_visibility')['status'],'INCOMPATIBLE')
        self.assertIn('Future',self.field(result,'cache.semantic_visibility')['reason'])
        self.assertFalse(self.field(result,'timing.original_process_residency')['required'])

    def test_missing_guard_never_assumes_null_warning(self):
        fixture=self.make();trace=Path(fixture['source_root'])/fixture['source_run']/'cases'/fixture['case']/'work/native/trace.jsonl'
        values=[json.loads(row) for row in trace.read_bytes().splitlines()];trace.write_bytes(b'\n'.join(canonical(row) for row in values if row['event']!='progress_guard')+b'\n')
        result=self.check(fixture)
        self.assertEqual(result['summary']['source_data_sufficient'],0)

    def test_single_full_request_diagnostic_and_output_exists(self):
        fixture=self.make()
        result=check_source(source_root=fixture['source_root'],runtime_checkout=fixture['runtime_checkout'],output=self.root/'diagnostic',
            request_id=fixture['request_id'],source_run=fixture['source_run'],case=fixture['case'])
        self.assertEqual(result['status'],'CHECKED');self.assertEqual(result['selection']['kind'],'single_full_request_diagnostic')
        with self.assertRaises(SourceError):self.check(fixture,'diagnostic')
        with self.assertRaises(SourceError):self.check(fixture,request_id=fixture['request_id'])

    def test_sources_immutable_no_sidecars_no_runtime_imports_or_network(self):
        fixture=self.make();source=Path(fixture['source_root'])
        before={str(path.relative_to(source)):sha256(physical(path).read_bytes()).hexdigest() for path in source.rglob('*') if path.is_file()}
        modules=set(sys.modules)
        with patch('socket.create_connection',side_effect=AssertionError('network forbidden')):
            result=self.check(fixture)
        after={str(path.relative_to(source)):sha256(physical(path).read_bytes()).hexdigest() for path in source.rglob('*') if path.is_file()}
        self.assertEqual(before,after);self.assertTrue(result['source_unchanged'])
        self.assertFalse(any(name.endswith(('-wal','-journal','-shm')) for name in after))
        forbidden=('pipeline_v2.experiments.context_manager_v2','pipeline_v2.experiments.cm4_local_runtime','pipeline_v2.agent_harness','tokenizers','modal','requests')
        self.assertFalse(any(name.startswith(forbidden) for name in set(sys.modules)-modules))

    def test_no_credential_traversal_or_symlink_reads(self):
        fixture=self.make();reader=Reader(fixture['source_root'],fixture['runtime_checkout'])
        for relative in ('.env','.env.local','.aws/credentials','x/../.env','C:/secret'):
            with self.assertRaises(SourceError):reader.data('source',relative)

    def test_strict_json_duplicate_nonfinite_and_boolseq(self):
        for body in (b'{"x":1,"x":2}',b'{"x":NaN}',b'{"x":Infinity}'):
            with self.assertRaises(SourceError):parse_json(body)
        fixture=self.make();path=Path(fixture['source_root'])/'boolean-events.json';_write(path,[{'seq':True,'kind':'run_created'}])
        reader=Reader(fixture['source_root'],fixture['runtime_checkout'])
        with self.assertRaises(SourceError):reader.ledger('boolean-events.json')

    def test_sqlite_wal_journal_rejected_without_opening_database(self):
        fixture=self.make();relative=fixture['source_run']+'/cases/'+fixture['case']+'/work/native/session/events.sqlite3'
        reader=Reader(fixture['source_root'],fixture['runtime_checkout']);path=reader.path('source',relative)
        for suffix in ('-wal','-journal'):
            sidecar=Path(str(path)+suffix);sidecar.write_bytes(b'unbound')
            with self.assertRaises(SourceError):reader.ledger(relative)
            sidecar.unlink()

    def test_lifecycle_rejects_old_receipt_clearing_other_inflight(self):
        rows=[{'seq':1,'kind':'run_created'},{'seq':2,'kind':'request_admitted','request_id':'first'},
            {'seq':3,'kind':'request_result','request_id':'first','status':'error'},
            {'seq':4,'kind':'request_admitted','request_id':'second'},
            {'seq':5,'kind':'request_result','request_id':'first','status':'error'}]
        with self.assertRaises(SourceError):structural_prefix_state(rows)

    def test_clean_lineage_without_previous_receipt_is_not_false_blocked(self):
        fixture=self.make();plan=Path(fixture['source_root'])/fixture['source_run']/'cases'/fixture['case']/'PLAN.json'
        value=json.loads(plan.read_bytes());value['history_source']={'version':'synthetic-continuation-v1','original_case_code':value['manifest']['code']};value['fresh']=False
        _write(plan,value);result=self.check(fixture)
        self.assertEqual(result['status'],'CHECKED',result['samples'][0]['source_blockers'])
        self.assertFalse(self.field(result,'invocation.continuation')['details']['applies'])

    def test_typed_invalid_budget_adaptive_and_identity_are_not_available(self):
        from pipeline_v2.experiments.cm4_p11_context_profiling.source_readiness import valid_budget,valid_adaptive,valid_identity
        fixture=self.make();plan=json.loads((Path(fixture['source_root'])/fixture['source_run']/'cases'/fixture['case']/'PLAN.json').read_bytes())
        budget=plan['settings']['budget'];adaptive=plan['settings']['adaptive_config']
        self.assertTrue(valid_budget(budget));self.assertTrue(valid_adaptive(adaptive))
        for invalid in (-1,True,'8500'):
            self.assertFalse(valid_budget({**budget,'max_payload_tokens':invalid}))
        for invalid in ('fifty',False,0):self.assertFalse(valid_adaptive({**adaptive,'search_limit':invalid}))
        self.assertFalse(valid_identity({'query_id':'100001.txt','query_source_hash':'0'*64}))

    def test_needed_candidate_without_excerpt_is_not_silently_omitted(self):
        fixture=self.make();base=Path(fixture['source_root'])/fixture['source_run']/'cases'/fixture['case']
        ledger=base/'work/native/session/events.sqlite3'
        with closing(sqlite3.connect(ledger)) as db:
            values=[{'seq':seq,**json.loads(raw)} for seq,raw in db.execute('SELECT seq,record FROM events ORDER BY seq')]
            values[0]['initial_result']['candidates']=['200002.txt']
            prefix_hash=fingerprint(values[:1])
            manifest_path=base/'work/native/session/manifests'/str(fixture['request_id']+'.json')
            manifest=json.loads(physical(manifest_path).read_bytes());manifest['source_revision']=prefix_hash;_write(manifest_path,manifest)
            values[1]['cm_manifest_sha256']=fingerprint(manifest)
            for value in values:db.execute('UPDATE events SET record=? WHERE seq=?',(canonical({key:entry for key,entry in value.items() if key!='seq'}),value['seq']))
            db.commit()
        trace=base/'work/native/trace.jsonl';rows=[json.loads(raw) for raw in trace.read_bytes().splitlines()];rows[0]['ledger_prefix_sha256']=prefix_hash
        trace.write_bytes(b'\n'.join(canonical(row) for row in rows)+b'\n')
        result=self.check(fixture)
        self.assertFalse(result['samples'][0]['source_data_sufficient'])
        self.assertIn('raw_source.200002.txt',result['samples'][0]['source_blockers'])

    def test_empty_named_navigation_manifest_is_not_closure_evidence(self):
        fixture=self.make();plan_path=Path(fixture['source_root'])/fixture['source_run']/'cases'/fixture['case']/'PLAN.json'
        plan=json.loads(plan_path.read_bytes());name=plan['manifest']['retrieval']['full_run']+'/manifest.json'
        path=Path(fixture['source_root'])/name;_write(path,{})
        plan['manifest']['files'][name]={'sha256':sha256(path.read_bytes()).hexdigest(),'bytes':path.stat().st_size};_write(plan_path,plan)
        result=self.check(fixture)
        self.assertFalse(result['samples'][0]['source_data_sufficient'])
        self.assertIn('tools.navigation_assets',result['samples'][0]['source_blockers'])

    def test_cli_new_fixture_checker_old_help_and_old_inspect_available(self):
        command=[sys.executable,'-B','-m','pipeline_v2.experiments.cm4_p11_context_profiling']
        help_result=subprocess.run(command+['--help'],stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=False)
        self.assertEqual(help_result.returncode,0);self.assertIn(b'check-source',help_result.stdout);self.assertIn(b'profile',help_result.stdout)
        fixture=self.make();output=self.root/'cli-result'
        checked=subprocess.run(command+['check-source','--samples',fixture['samples'],'--source-root',fixture['source_root'],
            '--runtime-checkout',fixture['runtime_checkout'],'--output',str(output)],stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=False)
        self.assertEqual(checked.returncode,0,checked.stderr.decode())
        self.assertTrue((output/'CHECKSUMS.json').is_file())
        old=subprocess.run(command+['inspect','--help'],stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=False)
        self.assertEqual(old.returncode,0)

if __name__=='__main__':unittest.main()
