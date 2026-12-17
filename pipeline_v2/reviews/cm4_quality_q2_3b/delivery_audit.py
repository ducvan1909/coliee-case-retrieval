"""Audit Q2.3b scope, immutable base modules and tested/benchmarked hashes."""
from hashlib import sha256
import ast
import json
from pathlib import Path
import subprocess

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
BASE='c8ee13725e8323381e3830f68d7b6c4e5db3caa1'
ALLOWED={
    'pipeline_v2/experiments/context_manager_v2/case_profile_projection.py',
    'pipeline_v2/experiments/context_manager_v2/engine.py',
    'pipeline_v2/experiments/context_manager_v2/model_view.py',
    'pipeline_v2/experiments/context_manager_v2/prompt_profiles.py',
    'pipeline_v2/experiments/context_manager_v2/tests/test_compact_profile_integration.py',
    'pipeline_v2/experiments/context_manager_v2/tests/test_case_identity_refinement.py',
    'pipeline_v2/docs/CM4_CURRENT.md',
}


def main():
    differences=subprocess.check_output(['git','diff','--name-only',BASE,'--'],cwd=ROOT).decode().splitlines()
    unexpected=[p for p in differences if p not in ALLOWED and not p.startswith('pipeline_v2/reviews/cm4_quality_q2_3b/')]
    protected={}
    for name in ('case_identity_profile.py','case_identity_rules.py','whole_case_source_index.py','input_compaction.py',
                 'action_contract.py','evidence_packet.py','source_gate.py','query_review.py','passage_review.py','generation_recovery.py'):
        path='pipeline_v2/experiments/context_manager_v2/'+name
        old=subprocess.check_output(['git','show',BASE+':'+path],cwd=ROOT)
        current=(ROOT/path).read_bytes()
        protected[path]=dict(sha256=sha256(current).hexdigest(),unchanged=current==old)
    q23a=subprocess.check_output(['git','diff','--name-only',BASE,'--','pipeline_v2/reviews/cm4_quality_q2_3a'],cwd=ROOT).decode().splitlines()
    hashes={p:sha256((ROOT/p).read_bytes()).hexdigest() for p in sorted(ALLOWED) if (ROOT/p).exists()}
    result=dict(base=BASE,unexpected_changes=unexpected,current_sha256=hashes,protected_modules=protected,
        q23a_changes=q23a,provider_transport_changes=subprocess.check_output(['git','diff','--name-only',BASE,'--','pipeline_v2/agent_harness/modal_qwen.py','pipeline_v2/agent_harness/openrouter_qwen.py'],cwd=ROOT).decode().splitlines())
    test_path='pipeline_v2/experiments/context_manager_v2/tests/test_case_identity_refinement.py'
    old_test=ast.parse(subprocess.check_output(['git','show',BASE+':'+test_path],cwd=ROOT))
    new_test=ast.parse((ROOT/test_path).read_bytes())
    for tree in (old_test,new_test):
        for node in ast.walk(tree):
            if isinstance(node,ast.FunctionDef) and node.name=='test_version_bump_makes_pre_refinement_profile_and_ref_stale':
                node.body=[]
    result['historical_test_only_allowed_function_changed']=ast.dump(old_test)==ast.dump(new_test)
    meta=HERE/'BENCHMARK_META.json'
    if meta.exists():
        benchmark=json.loads(meta.read_text(encoding='utf-8'))
        result['benchmark_matches_current']=all(hashes.get(p)==h for p,h in benchmark['production_sha256'].items())
    (HERE/'DELIVERY_AUDIT.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(result))
    if unexpected or q23a or not all(p['unchanged'] for p in protected.values()) or result['provider_transport_changes'] or not result.get('benchmark_matches_current',False) or not result['historical_test_only_allowed_function_changed']:
        raise SystemExit(1)


if __name__=='__main__':main()
