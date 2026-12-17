"""Q2.3c scope/semantic guard and final measured-code verification."""
import ast
from hashlib import sha256
import json
from pathlib import Path
import subprocess
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[2]
BASE='5bcc30c8adf4070f0f5e7729fdef32bb1af0dbb8'
ALLOWED={
 'pipeline_v2/experiments/cm4_local_runtime/__main__.py','pipeline_v2/experiments/cm4_local_runtime/plan.py',
 'pipeline_v2/experiments/cm4_local_runtime/runner.py','pipeline_v2/experiments/cm4_local_runtime/train_run.py',
 'pipeline_v2/experiments/cm4_modal_runtime/configured.py','pipeline_v2/experiments/cm4_modal_runtime/worker.py',
 'pipeline_v2/experiments/cm4_modal_runtime/compact_profile_telemetry.py',
 'pipeline_v2/experiments/context_manager_v2/engine.py','pipeline_v2/experiments/context_manager_v2/case_profile_projection.py',
 'pipeline_v2/experiments/cm4_local_runtime/tests/test_q23c_compact_profile_ops.py','pipeline_v2/docs/CM4_CURRENT.md'}


def main():
    differences=subprocess.check_output(['git','diff','--name-only',BASE,'--'],cwd=ROOT).decode().splitlines()
    differences+=subprocess.check_output(['git','ls-files','--others','--exclude-standard'],cwd=ROOT).decode().splitlines()
    unexpected=[p for p in differences if p not in ALLOWED and not p.startswith('pipeline_v2/reviews/cm4_quality_q2_3c/')]
    protected={}
    for name in ('case_identity_profile.py','case_identity_rules.py','whole_case_source_index.py','model_view.py','prompt_profiles.py',
                 'input_compaction.py','action_contract.py','evidence_packet.py','source_gate.py','query_review.py','passage_review.py','generation_recovery.py'):
        path='pipeline_v2/experiments/context_manager_v2/'+name
        old=subprocess.check_output(['git','show',BASE+':'+path],cwd=ROOT);now=(ROOT/path).read_bytes()
        protected[path]=dict(sha256=sha256(now).hexdigest(),unchanged=old==now)
    path='pipeline_v2/experiments/context_manager_v2/case_profile_projection.py'
    old=ast.parse(subprocess.check_output(['git','show',BASE+':'+path],cwd=ROOT));new=ast.parse((ROOT/path).read_bytes())
    funcs=lambda tree:{n.name:n for n in tree.body if isinstance(n,ast.FunctionDef)}
    before,after=funcs(old),funcs(new)
    guards={name:ast.dump(before[name])==ast.dump(after[name]) for name in ('validate_option','needed_fields','_safe','_visible_lines','_request_binding')}
    def predicates(function):
        result=[]
        for node in ast.walk(function):
            if isinstance(node,ast.If) and not any(isinstance(child,ast.Name) and child.id=='_observations' for child in ast.walk(node.test)):
                result.append(ast.dump(node.test))
        return sorted(result)
    guards['project_eligibility_predicates']=predicates(before['project'])==predicates(after['project'])
    guards['augment_decision_predicates']=predicates(before['augment'])==predicates(after['_augment'])
    old_artifacts=subprocess.check_output(['git','diff','--name-only',BASE,'--','pipeline_v2/reviews/cm4_quality_q2_3b','pipeline_v2/reviews/cm4_quality_q2_3a'],cwd=ROOT).decode().splitlines()
    proof=json.loads((HERE/'OPERATIONAL_PROOF.json').read_text(encoding='utf-8'))
    current={p:sha256((ROOT/p).read_bytes()).hexdigest() for p in sorted(ALLOWED) if (ROOT/p).exists()}
    measured=all(all(current.get(p)==h for p,h in capture['current_checkout_sha256'].items()) for capture in proof['captures'])
    result=dict(base=BASE,unexpected_changes=unexpected,protected_modules=protected,semantic_guards=guards,
        prior_review_changes=old_artifacts,measured_code_matches=measured,current_sha256=current)
    (HERE/'DELIVERY_AUDIT.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8');print(json.dumps(result))
    if unexpected or old_artifacts or not measured or not all(v['unchanged'] for v in protected.values()) or not all(guards.values()):raise SystemExit(1)


if __name__=='__main__':main()
