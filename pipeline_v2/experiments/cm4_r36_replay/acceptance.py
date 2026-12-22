"""Compose bounded R3.6a evidence; never authorizes operations or substitutes AG."""
import argparse,json,hashlib,csv
from pathlib import Path
from .checks import transition_gate

def read(p):return json.loads(p.read_text(encoding='utf8'))
def evidence_status(ok,reason):return dict(status='PASS' if ok else 'UNKNOWN',reason=reason)
def evaluate_scope(scope,engine,isolation):
    base=scope['layers'];members=[r for r in engine.get('sessions',[]) if r['scope']=={k:scope['scope'][k] for k in ('run_id','query_case_id','search_query_id','need_id')}]
    keys=('prefix_events_exact','prefix_usage_equal','native_state_equal','observation_applied','inherited_conclusions_preserved','observation_hit_order_exact','native_candidate_order_exact')
    native_ok=len(members)==2 and {r['variant'] for r in members}=={'BASELINE','CONTEXT'} and all(r.get('status')=='PASS' and all(r.get(k) is True for k in keys) for r in members)
    same=native_ok and len({r['initial_state_sha256'] for r in members})==1 and len({r['initial_context_sha256'] for r in members})==1
    authority=native_ok and all(r.get('delivery_before_admission_preserved') is True and r.get('delivery_only_from_admitted_excerpts') is True and set(r.get('native_offered_actions',[]))=={'open_candidate_passages','show_context_page'} and set(r.get('native_source_gate_negative_tests',{}).values())=={'PASS_REJECTED'} and set(r.get('native_source_gate_negative_tests',{}))=={'missing_gate','expired_gate','wrong_source_hash','wrong_action'} and r.get('native_new_suffix_kinds')==['action_started','action_result','request_admitted'] for r in members)
    clean=native_ok and all(not any(r['initial_pending'].values()) and r['usage'].get('unknown_receipts')==0 and r['usage'].get('unknown_input_token_requests')==0 and r['usage'].get('unknown_output_token_requests')==0 for r in members)
    budget=native_ok and all(all(k in r['budget'] and r['budget'][k] is None for k in ('max_requests','max_actions','max_input_tokens','max_total_tokens')) and r['budget'].get('max_payload_tokens')==8500 and r['budget'].get('max_output_tokens')==1024 and r['budget'].get('max_retries')==0 for r in members)
    isolation_keys={(r.get('scope',{}).get('search_query_id'),r.get('variant')) for r in isolation.get('sessions',[])}
    expected_keys={(r['scope']['search_query_id'],r['variant']) for r in engine.get('sessions',[])}
    mutation=isolation.get('mutation_probe',{})
    mutation_ok=isinstance(mutation,dict) and mutation.get('status')=='PASS' and all(mutation.get(k) is True for k in ('mutated_native_fixture_db_changed','other_five_native_databases_and_all_prefixes_unchanged','parent_ledgers_unchanged'))
    comparisons_ok=all(isinstance(r.get('forward_reverse_equal'),dict) and all(r['forward_reverse_equal'].get(k) is True for k in ('initial_state_sha256','initial_context_sha256','after_context_sha256','candidate_ids')) for r in isolation.get('sessions',[]))
    isolation_complete=mutation_ok and comparisons_ok and isolation.get('complete') is True and len(isolation.get('sessions',[]))==6 and isolation_keys==expected_keys and len(expected_keys)==6 and all(r.get('status')=='PASS' for r in isolation.get('sessions',[]))
    layers=dict(original_prefix=base['original_prefix'],sqlite_lineage=base['sqlite_lineage'],runtime_pins=base.get('runtime_pins',dict(status='UNKNOWN')),native_engine=evidence_status(native_ok,'Versioned full Engine exact-prefix state and locked B2 native publication; not inference'),observations=evidence_status(native_ok,'Both variants exact hit order and native candidate identity'),authority=evidence_status(authority,'Results boundary Source Gate negative checks, no candidate cite/conclude action, no preview delivery, admitted excerpt-only delivery; future Review cite semantics not claimed'),recovery=evidence_status(clean,'Native prefix has no request/action in flight or unknown token receipts; inherited recovery retained through exact RunState'),accounting=evidence_status(budget and clean,'Existing cumulative quotas known UNBOUNDED; payload8500/output1024/retries0 preserved; charged usage native; future USD unknown'),native_isolation=evidence_status(same and isolation_complete and isolation.get('all_reverse_and_physical_isolation_checks_pass') is True,'Paired initial native equality, six reverse-order fixtures and diagnostic-table write isolation; SQ8 own historical prefix'))
    return dict(scope=scope['scope'],sq_order=scope['sq_order'],runtime=scope['runtime'],layers=layers,reference_compat_boundary=base['compat_boundary'],simulated_only=base['simulated_isolation'],native_initial_pair_equal=same)

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--output',type=Path,default=Path('pipeline_v2/reviews/cm4_r36a_replay'));args=ap.parse_args();root=args.output
    source=read(root/'MATRIX.json');engine=read(root/'ENGINE_MATRIX.json');isolation=read(root/'ISOLATION_MATRIX.json') if (root/'ISOLATION_MATRIX.json').exists() else {}
    scopes=[evaluate_scope(s,engine,isolation) for s in source['scopes']]
    # SQ3 and SQ8 are nested within one immutable original ledger, not extra usage.
    unique={r['scope']['query_case_id']:r for r in sorted(engine['sessions'],key=lambda r:r['sq_order']) if r['variant']=='BASELINE'}
    accounting={k:sum(r['usage'][k] for r in unique.values()) for k in ('requests','retries','actions','charged_input_tokens','charged_output_tokens')}
    all_pass=all(v['status']=='PASS' for s in scopes for v in s['layers'].values())
    result=dict(status='CODEX_CHECKS_PASS_AWAITING_AG' if all_pass else 'BLOCKED_MANDATORY_UNKNOWN',scopes=scopes,logical_sessions=6,candidate_case_visits=source['total_candidate_visits'],deduplicated_historical_usage=accounting,accounting_scope='One latest prefix per verified nested ledger; SQ3 contained in SQ8, variants share prefix; new fixture admissions excluded',native_fixture_admissions=sum(r.get('fixture_request_admissions',0) for r in engine['sessions']),new_provider_requests=0,external_ag_same_commit='NOT_RECEIVED',r36b_allowed=False,gate_reason='Independent AG full-commit verification is required even when Codex layers pass; this evidence file never authorizes a runner')
    (root/'ACCEPTANCE.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf8',newline='\n')
    print(json.dumps(dict(status=result['status'],r36b_allowed=False)))
if __name__=='__main__':main()
