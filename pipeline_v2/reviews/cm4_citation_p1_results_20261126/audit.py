"""Final P1 protocol/cost/ref audit; no inference or semantic relabeling."""
from collections import Counter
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
def hashes(path):
    return {str(p.relative_to(path)):sha256(p.read_bytes()).hexdigest()
            for p in path.rglob('*') if p.is_file()}


def main():
    from pipeline_v2.experiments.cm4_citation_p1 import core
    continuation=ROOT/'cache/cm4-citation-p1-continue-dedup-20261126'
    plan=core.load_prepared(continuation)
    new=core.summarize(continuation)
    assert new['all_success'] and new['finished_attempts']==27
    parent=Path(plan['parent_run'])
    parent_plan=core._load_prepared(parent,allow_code_drift=True)
    original=core.summarize(parent,allow_code_drift=True)
    assert original['status_counts']=={'success':9,'invalid':1,'failure':0,'unknown':0}
    recovery={r['job_id']:r for r in read(continuation/'parent_recovery.json')['records']}
    prior=core.probe.summarize(plan['reference_run'],allow_code_drift=True)
    by_case={r['case_id']:r for r in prior['results']}
    outcomes={r['job_id']:(parent,r) for r in original['results']}
    assert not(set(outcomes)&{r['job_id'] for r in new['results']})
    outcomes.update({r['job_id']:(continuation,r) for r in new['results']})
    assert len(outcomes)==37
    namespace_hashes={str(d):hashes(d) for d in (parent,continuation)}
    rows,source_packets=[],{}
    for job in parent_plan['jobs']:
        directory,result=outcomes[job['job_id']]
        core.probe._verify_completed_receipt(result,job,plan['controller_pin'])
        folder=directory/'requests'/job['job_id']
        payload,schema,spec=read(folder/'payload.json'),read(folder/'schema.json'),read(folder/'spec.json')
        normalized,normalization=core.normalize_role_refs(result['raw_reply'],schema)
        if result['status']=='success':
            assert normalized==result['action'] and normalization['removed_count']==0
        else:
            assert job['job_id'] in recovery and normalized==recovery[job['job_id']]['normalized_action']
            assert normalization['removed_count']==1
        receipt=result['receipt']
        assert receipt['rendered_prompt_sha256']==spec['rendered_prompt_sha256']
        assert receipt['instruction_sha256']==spec['instructions_sha256']
        assert receipt['output_token_cap']==spec['output_token_cap']
        decision=normalized['args']
        old=by_case[job['case_id']]['action']['args']
        row={'case_id':job['case_id'],'persisted_status':result['status'],
             'record_class':'strict_success' if result['status']=='success' else 'offline_format_recovered',
             'call_id':receipt['call_id'],'p0_v2_label':old['citation_relation'],
             'p1_label':decision['citation_relation'],'reason':decision['reason'],
             'reason_characters':len(decision['reason']),
             'refs':{k:decision[k] for k in ('a_refs','identity_refs','b_refs')},
             'input_tokens':result['input_tokens'],'output_tokens':result['output_tokens'],
             'provider_latency_ms':result['provider_latency_ms'],'normalization':normalization,
             'payload_sha256':job['payload_sha256'],
             'result_sha256':sha256((folder/'result.json').read_bytes()).hexdigest()}
        rows.append(row)
        excerpts=[]
        for excerpt in payload['excerpts']:
            raw=(ROOT/'data/task1_train_files_2026/cases'/excerpt['case_id']).read_bytes()
            piece=raw[slice(*excerpt['span_bytes'])]
            assert piece.decode('utf-8')==excerpt['text']
            excerpts.append({**excerpt,'source_hash':sha256(raw).hexdigest(),
                             'text_sha256':sha256(piece).hexdigest()})
        assert set(ref for role in row['refs'].values() for ref in role)<={e['ref'] for e in excerpts}
        source_packets[job['case_id']]={**row,'excerpts':excerpts,
            'evidence_manifest':read(folder/'evidence.json')}
    assert len({r['call_id'] for r in rows})==37
    labels=Counter(r['p1_label'] for r in rows)
    assert labels=={'cites_B':19,'cites_other':16,'unresolved':2}
    controls=[r for r in rows if r['case_id'].startswith('Q58_')]
    assert len(controls)==5 and all(r['p1_label']=='cites_other' for r in controls)
    missing=[r['case_id'] for r in rows if r['p1_label']!='unresolved' and not r['refs']['identity_refs']]
    assert set(missing)=={'Q20_061836','Q22_032817','Q46_087624','Q48_011064'}
    for directory,expected in namespace_hashes.items():assert hashes(Path(directory))==expected
    transitions=Counter((r['p0_v2_label'],r['p1_label']) for r in rows)
    save('completed_namespace_hashes.json',namespace_hashes)
    save('decisions.json',rows)
    save('source_packets.json',source_packets)
    save('validation.json',{
        'status':'P1_COMPLETE_NATIVE_HELD_FOR_SEMANTIC_AND_PROTOCOL_ALIGNMENT',
        'physical_calls':37,'unique_call_ids':37,'strict_success':36,
        'original_invalid_retained':1,'offline_format_recovered':1,
        'parent_cost':{k:original[k] for k in ('reported_input_tokens','reported_output_tokens','provider_latency_ms')},
        'continuation_cost':{k:new[k] for k in ('reported_input_tokens','reported_output_tokens','provider_latency_ms')},
        'total_input_tokens':sum(r['input_tokens'] for r in rows),
        'total_output_tokens':sum(r['output_tokens'] for r in rows),
        'total_provider_latency_ms':sum(r['provider_latency_ms'] for r in rows),
        'input_increase_vs_p0_v2':sum(r['input_tokens'] for r in rows)-prior['reported_input_tokens'],
        'output_increase_vs_p0_v2':sum(r['output_tokens'] for r in rows)-prior['reported_output_tokens'],
        'labels':dict(labels),'transitions':[{'p0_v2':a,'p1':b,'count':n} for (a,b),n in transitions.items()],
        'negative_controls_5_not_selected':True,'missing_native_required_B_refs':missing,
        'reasons_at_240_characters':sum(r['reason_characters']==240 for r in rows),
        'source_bytes_verified_all_packets':True,'native_bound_scope_readiness':'not_assessed',
        'canonical_edges_written':0,'new_calls_by_Codex':0,
        'limits':'Model labels are diagnostic, not binary adjudication. All 16 previous cites_B remain cites_B; fewer unresolved alone is not quality or F1 evidence.'})
    print(json.dumps({'status':'PASS_AUDIT','calls':37,'strict_success':36,'offline_recovery':1,
                      'labels':dict(labels),'new_calls_by_Codex':0}))


if __name__=='__main__':main()
