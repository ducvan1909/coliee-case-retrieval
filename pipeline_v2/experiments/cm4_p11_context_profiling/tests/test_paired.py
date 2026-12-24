"""Local paired-protocol regressions, without AG matrix performance execution."""
from copy import deepcopy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from pipeline_v2.experiments.cm4_p11_context_profiling import paired as p
from pipeline_v2.experiments.cm4_p11_context_profiling.paired_semantics import canonical_evidence
from pipeline_v2.experiments.cm4_p11_context_profiling.controlled import matrix,build_matrix,seal
from pipeline_v2.experiments.cm4_p11_context_profiling.measurement import run_sample
from pipeline_v2.experiments.cm4_p11_context_profiling.replay import write_json,fingerprint


def evidence(binding):
    return {'events':[{'seq':1,'kind':'run_created','at_utc':'clock','config':{'cm23':{'code':binding}}}],
        'manifests':{},'result':{'status':'ready','payload':{'kind':'request_result','at_utc':'source-original','tokens':1}},
        'context':{'evidence':[{'ref':'source','permissions':['read']}]},'error':None,'usage':{'requests':0,'retries':0}}


class PairedTests(unittest.TestCase):
    def setUp(self):
        self.temp=TemporaryDirectory();self.addCleanup(self.temp.cleanup);self.root=Path(self.temp.name)

    def test_only_typed_paths_normalize_and_inputs_unchanged(self):
        first=evidence({'runtime':'old'});saved=deepcopy(first);other=evidence({'runtime':'new'});other['events'][0]['at_utc']='other clock'
        self.assertEqual(canonical_evidence(first,{'runtime':'old'}),canonical_evidence(other,{'runtime':'new'}));self.assertEqual(first,saved)
        for mutate in (
            lambda e:e['result']['payload'].update(at_utc='TAMPERED'),lambda e:e['result']['payload'].update(tokens=2),
            lambda e:e['context']['evidence'][0].update(ref='other'),lambda e:e['context']['evidence'][0].update(permissions=[]),
            lambda e:e['usage'].update(retries=1),lambda e:e.update(error={'type':'TypeError','message':'changed'}),
            lambda e:e['result'].update(status='paused'),lambda e:e['result'].update(schema={'new':'action'})):
            changed=deepcopy(first);mutate(changed)
            self.assertNotEqual(canonical_evidence(first,{'runtime':'old'}),canonical_evidence(changed,{'runtime':'old'}))
        with self.assertRaisesRegex(ValueError,'binding'):canonical_evidence(first,{'wrong':'binding'})

    def test_branch_difference_and_toolkit_gates(self):
        first={'label':'C0','toolkit_files':{'x':'same'},'runtime_files':{name:'old' for name in p.RUNTIME}}
        second={'label':'C1','toolkit_files':{'x':'same'},'runtime_files':{name:'new' for name in p.RUNTIME}}
        self.assertEqual(len(p.compare_bindings(first,second)),2)
        for mutate in (lambda s:s['toolkit_files'].update(x='changed'),lambda s:s['runtime_files'].update(extra='changed'),lambda s:s.update(label='C0')):
            changed=deepcopy(second);mutate(changed)
            with self.assertRaises(ValueError):p.compare_bindings(first,changed)

    def test_admitting_c0_path_probe(self):
        from pipeline_v2.experiments.context_manager_v2.runtime_snapshot import StateView
        label='C1' if hasattr(StateView,'request_budget_limits') else 'C0'
        result=p.budget_probe(label);self.assertEqual(result['request_budget_limits_calls']>0,label=='C1')
        self.assertGreater(result['usage_reason_calls'],0);self.assertTrue(result['separate_from_timing'])

    def test_local_reference_and_survey_semantics_and_profile_parity(self):
        matrix(self.root/'matrix',repeats=1)
        built=build_matrix(self.root/'matrix/MATRIX.json',self.root/'fixtures',points=['reference-review','phase-survey'])
        for point in built['points']:
            self.assertEqual(point['status'],'SUPPORTED',point['reason'])
            path=self.root/'fixtures'/point['spec'];spec=json.loads(path.read_bytes());events=json.loads((path.parent/'events.json').read_bytes());values=[]
            for instrumented in (False,True):
                run=run_sample(path,spec,events,len(events),point['controls']['lifecycle'],instrumented=instrumented,admit=True,paired_capture=True)
                self.assertIsNone(run['error']);self.assertEqual(run['status'],'ready')
                values.append(canonical_evidence(run['paired_evidence'],events[0]['config']['cm23']['code']))
            self.assertEqual(values[0],values[1])
            if point['point_id']=='phase-survey':
                self.assertEqual(point['actual']['phase'],'survey');self.assertEqual(spec['fixture']['controlled']['phase'],'survey')

    def test_alternating_repeat_orchestration(self):
        plan=self.root/'plan.json';write_json(plan,{});settings={'selected_ids':['reference-review'],'repeats':2};calls=[]
        def runners(plan,fixtures,plan_path,root,point,kind,order):
            calls.append((kind,list(order)))
            return {label:{'semantic':{},'sample':{'mode':'steady'},'budget_probe':{'status':'PASS'}} for label in order}
        with patch.object(p,'pair_inputs',return_value=(settings,{})),patch.object(p,'run_workers',side_effect=runners):
            result=p.run_paired(plan,self.root/'unused',self.root/'runs',allocation=True)
        self.assertEqual(result['status'],'PASS')
        self.assertEqual(calls[:4],[(k,['C0','C1']) for k in ('verify','baseline','profiled','allocation')])
        self.assertEqual(calls[4:],[(k,['C1','C0']) for k in ('verify','baseline','profiled','allocation')])

    def worker_document(self,label,kind):
        binding={'label':label,'source_revision':label*20,'toolkit_files':{'same':'same'},'runtime_files':{name:label for name in p.RUNTIME},'code_binding':{'runtime':label}}
        raw=evidence(binding['code_binding']);semantic=canonical_evidence(raw,binding['code_binding'])
        sample={'mode':'steady','status':'ready','error':None,'cleanup':{'restored':True},'prepare':{'wall_ns':100 if label=='C0' else 80,'cpu_ns':50,'rss_before_bytes':10,'rss_after_bytes':12,'rss_delta_bytes':2,'rss_peak_bytes':'UNKNOWN'},
            'profile':None,'allocation':{'python_traced_peak_bytes':20} if kind=='allocation' else 'UNKNOWN',
            'engine_initialization_resume':{'wall_ns':20},'warmup_prepare':{'wall_ns':5},'explicit_sync':{'wall_ns':'UNKNOWN'}}
        return {'version':p.VERSION,'status':'PASS','binding':binding,'point_id':'reference-review','kind':kind,'controls':{'seed':1729},'fixture_sha256':'same-fixture-'+label,'fixture_events_sha256':'same-events-'+label,'semantic':semantic,
            'semantic_sha256':fingerprint(semantic),'raw_evidence':raw,'sample':sample}

    def test_summary_allocation_dictionary_order_and_raw_tamper(self):
        root=self.root/'input';root.mkdir();workers={}
        for kind in ('allocation','baseline','profiled'):
            workers[kind]={}
            for label in ('C0','C1'):
                directory=root/kind/label;directory.mkdir(parents=True)
                write_json(directory/'WORKER.json',self.worker_document(label,kind));seal(directory);workers[kind][label]=str(directory/'WORKER.json')
        write_json(root/'PAIRED_RUNS.json',{'version':p.VERSION,'status':'PASS','plan_sha256':'x','allocation_separate':True,'samples':[
            {'status':'PASS','point_id':'reference-review','mode':'steady','seed':1729,'repeat':0,'execution_order':['C0','C1'],'workers':workers}]});seal(root)
        summary=p.summarize_paired([root/'PAIRED_RUNS.json'],self.root/'summary');self.assertEqual(len(summary['points']),3)
        for row in summary['points']:
            self.assertEqual(row['paired_delta_medians_C1_minus_C0']['wall_ns'],-20);self.assertEqual(row['wall_p95_ns']['C0'],'UNKNOWN')
        document=json.loads((root/'PAIRED_RUNS.json').read_bytes())
        for mutate in (lambda v:v.update(samples=[]),lambda v:v['samples'][0].update(point_id='wrong-point'),lambda v:v['samples'][0]['workers'].pop('profiled'),lambda v:v.update(status='BLOCKED')):
            changed=deepcopy(document);mutate(changed);write_json(root/'PAIRED_RUNS.json',changed);seal(root)
            with self.assertRaises(ValueError):p.summarize_paired([root/'PAIRED_RUNS.json'],self.root/'must-not-exist')
        write_json(root/'PAIRED_RUNS.json',document);seal(root)
        target=Path(workers['baseline']['C0']);value=json.loads(target.read_bytes());value['raw_evidence']['result']['payload']['tokens']=99
        write_json(target,value);seal(target.parent)
        with self.assertRaisesRegex(ValueError,'raw evidence'):p.checked_pair(target)

    def test_pair_plan_rejects_wrong_accepted_source(self):
        path=self.root/'input.json';write_json(path,{})
        with self.assertRaisesRegex(ValueError,'checksum'):p.pair_plan(path,path,self.root/'plan',{})

if __name__=='__main__':unittest.main()
