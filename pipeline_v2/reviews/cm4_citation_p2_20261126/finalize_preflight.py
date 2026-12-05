"""Verify prepared native subset and immutable history without provider lookup."""
import difflib
from hashlib import sha256
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT))
OUT=Path(__file__).resolve().parent


def read(path):return json.loads(path.read_bytes())
def save(name,value):
    (OUT/name).write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')


def main():
    from pipeline_v2.experiments.cm4_citation_p2 import live,core
    from pipeline_v2.agent_harness.ledger import Ledger,RunState
    from pipeline_v2.experiments.context_manager_v2 import survey_policy
    directory=ROOT/'cache/cm4-citation-p2-native-small-20261126'
    plan,snapshot=live.load_prepared(directory)
    full=read(directory/'full_import.json')
    preview=read(directory/'preview.json')
    state=RunState(Ledger(directory/'session').read())
    assert state.usage()['requests']==0 and state.final is None
    assert not state.in_flight and not state.pending_action and not state.active_action
    assert snapshot['survey']==full['survey']
    assert snapshot['experiment_scope']['out_of_scope_permits']==51
    assert snapshot['experiment_scope']['out_of_scope_pairs']==283
    assert len(snapshot['jobs'])==snapshot['imported_pairs']==7
    events=Ledger(directory/'session').read()
    context=next(e['cm_context'] for e in reversed(events) if e.get('cm_context'))
    assert not survey_policy.can_finish(context,[])
    assert not context.get('citation_edges')
    assert len(state.candidates)==1
    assert not state.delivered,'No raw exposure may be invented by host import or preview'
    historical=read(OUT/'historical_namespace_hashes.json')
    for name,expected in historical.items():
        base=Path(name)
        actual={str(p.relative_to(base)):sha256(p.read_bytes()).hexdigest() for p in base.rglob('*') if p.is_file()}
        assert actual==expected,('Historical namespace changed',name)
    diffs=[];changed=[]
    for before in sorted((OUT/'baseline_source').glob('*.py')):
        after=ROOT/'pipeline_v2/experiments/context_manager_v2'/before.name
        delta=list(difflib.unified_diff(before.read_text(encoding='utf-8').splitlines(True),
            after.read_text(encoding='utf-8').splitlines(True),fromfile=str(before),tofile=str(after)))
        if delta:diffs.extend(delta);changed.append(str(after.relative_to(ROOT)))
    (OUT/'native_alignment.patch').write_text(''.join(diffs),encoding='utf-8')
    save('preflight_validation.json',{
        'status':'LOCAL_PREPARED_MODEL_PENDING','run_dir':str(directory.relative_to(ROOT)),
        'provider_requests':0,'native_final':None,'raw_delivered_refs':0,'citation_edges':0,
        'input_tokens':preview['input_tokens'],'first_candidate_count':len(state.candidates),
        'full_permits':58,'full_pairs':290,'diagnostic_pairs':7,
        'diagnostic_unique_cases':snapshot['imported_unique_cases'],
        'diagnostic_passage_hits':snapshot['imported_passage_hits'],
        'full_closure_unchanged':True,'native_can_finish':False,
        'schema_policy':plan['schema_policy'],'citation_prompt_version':plan['citation_prompt_version'],
        'request_limit':plan['request_limit'],'controller':plan['controller'],
        'selected_pairs':snapshot['experiment_scope']['pairs'],
        'historical_namespaces_byte_unchanged':len(historical),
        'changed_alignment_files':changed,
        'other_change':'context_manager_v2/live.py optional safe-boundary callback; defaultNone',
        'plan_sha256':sha256((directory/'plan.json').read_bytes()).hexdigest(),
        'full_snapshot_sha256':plan['full_snapshot_sha256'],'derived_snapshot_sha256':plan['snapshot_sha256'],
        'code_binding':live.binding(),'actual_model':'not_run','remote_decoder':'not_run',
        'limits':'One ready first request plus separate scripted-path phase token checks; no semantic or F1 acceptance.'})
    print(json.dumps({'status':'PASS','input_tokens':preview['input_tokens'],'pairs':7,'provider_calls':0}))


if __name__=='__main__':main()
