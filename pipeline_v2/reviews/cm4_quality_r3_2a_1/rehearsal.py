"""R3.2a.1 synthetic end-to-end CLI rehearsal; no real measurement or provider."""
from pathlib import Path
from copy import deepcopy
from hashlib import sha256
import json,sys,tempfile,subprocess
from jsonschema import Draft202012Validator
from pipeline_v2.experiments.cm4_r32_pool import core,compat,state
from pipeline_v2.experiments.cm4_r32_pool.tests.full_compat_fixture import create

ROOT=Path(__file__).resolve().parents[3]
HERE=Path(__file__).resolve().parent
def read(path):return json.loads(Path(path).read_text(encoding='utf-8'))
def cli(module,*args):
    result=subprocess.run([sys.executable,'-X','utf8','-B','-m',module,*map(str,args)],cwd=ROOT,capture_output=True,text=True,encoding='utf-8')
    assert result.returncode==0,(result.returncode,result.stdout,result.stderr)
    return json.loads(result.stdout)

def main():
    for mode in ('dual-search-branch-action-null-v1','compute-cache-null-v1'):
        with tempfile.TemporaryDirectory(prefix='r32a1-rehearsal-') as temp:
            root=Path(temp);adapter,selector,proof,events,sources=create(root/'input',mode=mode,recovery=True)
            manifest=read(adapter);capture=Path(manifest['capture_inventory']['root']);original=Path(manifest['original_inventory']['root'])
            initial_capture=core.verified_inventory(capture,manifest['capture_inventory']['files']);initial_original=core.verified_inventory(original,manifest['original_inventory']['files'])
            original_manifest_sha=core.r31.digest(manifest['original_manifest']['path'])
            packet=read(capture/'packet.json')
            cases=[('PROVENANCE',proof),('CAPTURE',packet),('CAMPAIGN_MAPPING',read(capture/proof['campaign_manifest']['path'])),('STATE_SELECTOR_V2',read(selector))]
            for name,value in cases:
                schema=read(HERE/(name+'.schema.json'));Draft202012Validator.check_schema(schema);Draft202012Validator(schema).validate(value)
            summary=cli('pipeline_v2.experiments.cm4_r32_pool','inspect','--manifest',adapter,'--output',root/'static')
            assert summary['scopes']==1 and summary['observations']==2 and summary['review_ready'] is False
            observations=read(root/'static/OBSERVATIONS.json');evaluation=read(capture/manifest['evaluation']['path'])['per_search_query'][0]
            for row in observations:
                expected=evaluation['baseline_refs' if row['variant']=='BASELINE' else 'variant_refs']
                assert [h['hit_ref'] for h in row['observation']['hits']]==expected
                assert all(branch['action_id'] is None for branch in row['observation']['dual_retrieval']['branches'].values())
            diff=read(root/'static/RAW_DIFF.json')[0]
            assert diff['raw_differences']==[]
            assert all(row['classification']=='DERIVED' and row['observed_action_id'] is None for row in diff['branch_provenance'].values())
            report=cli('pipeline_v2.experiments.cm4_r32_pool.state','--manifest',adapter,'--state-manifest',selector,'--output',root/'state')
            assert report['status']=='DIAGNOSTIC_ONLY' and report['review_ready'] is False
            row=read(root/'state/STATE_READINESS.json')['rows'][0]
            assert row['classification']=='SIMULATED' and row['identity_mapping']['campaign_id']!=row['identity_mapping']['ledger_run_id']
            boundary=row['boundary'];assert boundary['prefix_last_seq']<boundary['request_admitted_seq']
            raw_prefix,mapping,proof_boundary=compat.boundary(capture,initial_capture,packet['provenance_path'],packet['scope'])
            assert proof_boundary==boundary and raw_prefix.endswith(b'\r\n')
            assert boundary['prefix_sha256']==sha256(raw_prefix).hexdigest()
            prefix_events=compat.events(raw_prefix)
            assert prefix_events[-1]['action_id']==next(e['action_id'] for e in prefix_events if e.get('action',{}).get('action')=='complete_source_survey')
            branches=state.fork_states(raw_prefix,boundary['prefix_sha256'],packet['scope'],{r['variant']:r['observation'] for r in observations},sources,mapping)
            left,right=branches['BASELINE'],branches['CONTEXT']
            assert left.initial_binding==right.initial_binding
            assert left.initial_recovery==right.initial_recovery and left.initial_recovery['suffix_count']>0
            other_digest=right.state._response_recovery_suffix.copy().hexdigest();other_context=deepcopy(right.context);other_events=deepcopy(right.events)
            left.state._response_recovery_suffix.update(b'private-left-only');left.state.catalog.clear();left.context['private']='mutation';left.events.append({'kind':'fixture-only'})
            assert right.state._response_recovery_suffix.copy().hexdigest()==other_digest and right.context==other_context and right.events==other_events
            assert right.state.catalog and row['actual_read_permissions']=='UNKNOWN' and row['modern_visibility_receipt']=='UNKNOWN'
            assert core.verified_inventory(capture,initial_capture)==initial_capture and core.verified_inventory(original,initial_original)==initial_original
            assert core.r31.digest(manifest['original_manifest']['path'])==original_manifest_sha
            print('PASS',mode,'schemas4/staticCLI2obs/orderedrefs/null-preserved/DERIVED/mapping/state-v2/boundary/recovery/isolation/source-immutable')
    print('PASS R3.2a.1 rehearsal; real provider/retrieval/rerank/DB/prepare calls=0; runtime BLOCKED_RUNTIME; ReviewREADY=false')

if __name__=='__main__':main()
