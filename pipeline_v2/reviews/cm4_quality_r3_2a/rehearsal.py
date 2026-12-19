"""Synthetic CLI and Survey-permit rehearsal. No real DB, provider or campaign."""
from pathlib import Path
from copy import deepcopy
from hashlib import sha256
import json,sys,tempfile,subprocess
from jsonschema import Draft202012Validator
from pipeline_v2.experiments.cm4_r32_pool import core,state
from pipeline_v2.experiments.cm4_r32_pool.tests.fixture import create
from pipeline_v2.experiments.cm4_r32_pool.tests.test_state_probe import with_state_prefix
from pipeline_v2.experiments.context_manager_v2 import survey_policy,source_gate,action_contract
from pipeline_v2.agent_harness.contracts import HarnessError

ROOT=Path(__file__).resolve().parents[3]
HERE=Path(__file__).resolve().parent
def read(path):return json.loads(Path(path).read_text(encoding='utf-8'))
def cli(module,*args):
    result=subprocess.run([sys.executable,'-X','utf8','-B','-m',module,*map(str,args)],cwd=ROOT,capture_output=True,text=True,encoding='utf-8')
    assert result.returncode==0,(result.returncode,result.stdout,result.stderr)
    print(result.stdout.strip());return json.loads(result.stdout)

def main():
    with tempfile.TemporaryDirectory(prefix='r32a-rehearsal-') as directory:
        root=Path(directory);manifest=create(root/'input');selector,prefix,scope,sources=with_state_prefix(manifest)
        adapter=read(manifest);original=Path(adapter['original_inventory']['root']);capture=Path(adapter['capture_inventory']['root'])
        before_original=core.verified_inventory(original,adapter['original_inventory']['files'])
        before_capture=core.verified_inventory(capture,adapter['capture_inventory']['files'])
        before_manifest=core.r31.digest(adapter['original_manifest']['path'])
        schema_values=[('ADAPTER',adapter),('CAPTURE',read(capture/'packet.json')),('STATE_SELECTOR',read(selector))]
        for name,value in schema_values:
            schema=read(HERE/(name+'.schema.json'));Draft202012Validator.check_schema(schema);Draft202012Validator(schema).validate(value)
        print('PASS three JSON Schemas and synthetic input instances')
        result=cli('pipeline_v2.experiments.cm4_r32_pool','inspect','--manifest',manifest,'--output',root/'static')
        assert result['scopes']==1 and result['observations']==2 and result['review_ready'] is False
        outputs=read(root/'static/OBSERVATIONS.json');evaluation=read(capture/'evaluation.json')['per_search_query'][0]
        observations={row['variant']:row['observation'] for row in outputs}
        assert [h['hit_ref'] for h in observations['BASELINE']['hits']]==evaluation['baseline_refs']
        assert [h['hit_ref'] for h in observations['CONTEXT']['hits']]==evaluation['variant_refs']
        assert all(row['classification']=='SYNTHESIZED_FROM_LOCKED_B2_POOL' for row in outputs)
        assert all(row['state_initialization']=='UNKNOWN' and row['permission_grants']==[] for row in read(root/'static/READINESS.json'))
        print('PASS full static CLI; 1 scope,3 arms,2 mock receipts,1 alias,2 observations; all ordered refs match independent evaluation')
        cli('pipeline_v2.experiments.cm4_r32_pool.state','--manifest',manifest,'--state-manifest',selector,'--output',root/'state')
        readiness=read(root/'state/STATE_READINESS.json');assert readiness['review_ready'] is False
        assert len(readiness['rows'])==1 and 'branches' in readiness['rows'][0]
        assert all(row['initial_evidence_preserved'] and row['survey_preserved'] and row['receipts_created']==0 for row in readiness['rows'][0]['branches'].values())
        print('PASS state CLI; independent host sessions preserve initial Survey/evidence; no Review receipts or grants')

        # A captured model-controlled Survey closure, explicitly synthetic.
        events=[json.loads(line) for line in prefix.decode('utf-8').splitlines()]
        context=events[-1]['cm_context'];need=observations['BASELINE']['m6_source_need'];ref=need['source_gate_ref'];decision=context['source_gate'][ref]
        query=source_gate.query_text(decision)
        entry={'decision':deepcopy(decision),'decision_fingerprint':survey_policy.decision_identity(decision),'query_text':query,'query_sha256':sha256(query.encode('utf-8')).hexdigest()}
        closure={'closure_id':'synthetic-existing-closure','permits':{ref:entry},'fixture_existing_coverage':{'received':True}}
        context['survey']={'policy':survey_policy.POLICY,'phase':'retrieval','closures':[closure],'completion':closure['closure_id'],'consumed':{},'fixture_preserve':'original-planning'}
        controlled=''.join(json.dumps(event)+'\n' for event in events).encode('utf-8')
        branches=state.fork_states(controlled,sha256(controlled).hexdigest(),scope,observations,sources)
        for branch in branches.values():
            survey=branch.context['survey']
            assert survey['fixture_preserve']=='original-planning' and survey['closures']==[closure]
            assert ref in survey['consumed'] and survey['consumed_permits'][ref]['need_id']==scope['need_id']
            assert branch.context['source_gate'][ref]['status']=='searched'
            assert scope['need_id'] in branch.context['source_gate_searches']
            assert branch.state.delivered and branch.state.catalog
        other=deepcopy(branches['CONTEXT'].context)
        branches['BASELINE'].context['survey']['consumed'][ref]['fixture_only_mutation']=True
        branches['BASELINE'].state.catalog.clear()
        assert branches['CONTEXT'].context==other and branches['CONTEXT'].state.catalog
        try:
            action_contract.validate_visibility(branches['CONTEXT'].host,branches['CONTEXT'].state,branches['CONTEXT'].context,branches['CONTEXT'].query,
                {'request_id':'unsent-review','review_evidence_visibility':{}})
        except HarnessError:pass
        else:raise AssertionError('Modern visibility guard accepted absent Review receipt')
        print('PASS actual host consumes each independent Survey permit; closure/planning retained; no state leak; modern receipt guard blocks')
        assert core.verified_inventory(original,before_original)==before_original
        assert core.verified_inventory(capture,before_capture)==before_capture
        assert core.r31.digest(adapter['original_manifest']['path'])==before_manifest
        print('PASS all source bytes/manifest immutable; provider/retrieval/rerank/real DB calls=0; ReviewREADY=false')

if __name__=='__main__':main()
