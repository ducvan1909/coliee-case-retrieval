"""Verify real local preparations and preserved historical bytes, without providers/gold."""
from hashlib import sha256
import importlib.metadata
import json
from pathlib import Path

from jsonschema import Draft202012Validator
from pipeline_v2.agent_harness.contracts import fingerprint
from pipeline_v2.agent_harness.ledger import Ledger,RunState
from pipeline_v2.experiments.cm4_citation_p3 import core,runner

ROOT=Path(__file__).resolve().parents[3]
OUT=Path(__file__).resolve().parent
RUN=ROOT/'cache/cm4-citation-p3-runtime-preflight-20261127'
ORIGIN=ROOT/'cache/cm4-citation-p3-infrastructure-draft-v2-20261127'


def read(path): return json.loads(path.read_bytes())
def digest(raw): return sha256(raw).hexdigest()


def main():
    m=core.load_manifest(RUN);state=core.inspect(RUN)
    assert m['execution_ready'] is False
    assert m['gates']['p2_acceptance']=='NOT_PASSED_CLOSED'
    assert m['gates']['native_v2_adapter']=='passed'
    assert state['accounting']['submitted_jobs']==0
    assert len(m['jobs'])==20 and all(r['status']=='prepared' for r in state['records'])
    assert not list((RUN/'jobs').rglob('admission.json'))
    origin=core.load_manifest(ORIGIN,allow_infrastructure_drift=True)
    assert m['query_ids']==origin['query_ids'] and m['candidate_universe']==origin['candidate_universe']
    assert m['source_hashes']==origin['source_hashes']
    baseline=m['baseline_snapshot_ref'];old=origin['baseline_snapshot_ref']
    for name,h in old['files'].items(): assert baseline['files'][name]==h
    baseline_python={k:v for k,v in baseline['files'].items() if k.endswith('.py')}
    treatment_python={k:v for k,v in m['solver_snapshot'].items() if k.endswith('.py')}
    solver_diff={'baseline_python_files':len(baseline_python),'treatment_python_files':len(treatment_python),
        'changed_common_python':[k for k,h in baseline_python.items() if k in treatment_python and treatment_python[k]!=h],
        'added_python':sorted(set(treatment_python)-set(baseline_python)),
        'removed_python':sorted(set(baseline_python)-set(treatment_python))}
    historical=read(ROOT/'pipeline_v2/reviews/cm4_citation_last_results_20261127/namespace_hashes.json')
    for name,h in historical.items(): assert digest((ROOT/name).read_bytes())==h, name
    older=read(ROOT/'pipeline_v2/reviews/cm4_citation_last_20261127/historical_namespace_hashes.json')
    for name,expected in older.items():
        directory=Path(name)
        actual={str(p.relative_to(directory)):digest(p.read_bytes()) for p in directory.rglob('*') if p.is_file()}
        assert actual==expected, name
    # Validate immutable P3 drafts and their snapshots independently of infrastructure drift.
    for directory in (ORIGIN,ROOT/'cache/cm4-citation-p3-infrastructure-draft-20261127'):
        core.load_manifest(directory,allow_infrastructure_drift=True)
    rows=[];source_rows=0;tokenizers=set()
    for job in m['jobs']:
        folder=RUN/'jobs'/job['job_id'];spec=read(folder/'spec.json');value=runner._read_sealed(folder/'preflight.json')
        assert not spec['allow_provider_execution']
        assert value['status']=='prepared' and not value['error']
        preview=value['preflight'];assert preview['status']=='ready' and not preview['admitted']
        assert 0<preview['input_tokens']<=8500
        manifest=preview['manifest'];Draft202012Validator.check_schema(manifest['schema'])
        tokenizers.add(manifest['cm_prompt_spec']['tokenizer_fingerprint'])
        assert manifest['cm_prompt_spec']['input_tokens']==preview['input_tokens']
        assert manifest['cm_prompt_spec']['output_token_cap']==1024
        for module,path in value['import_origins'].items():
            assert Path(path).resolve().is_relative_to(Path(spec['snapshot_root']).resolve()), module
        for excerpt in manifest['excerpts']:
            raw=(ROOT/'data/task1_train_files_2026/cases'/excerpt['case_id']).read_bytes()
            assert digest(raw)==excerpt['source_hash']==m['source_hashes'][excerpt['case_id']]
            start,end=excerpt['span_bytes'];piece=raw[start:end]
            assert piece==excerpt['text'].encode('utf-8') and digest(piece)==excerpt['text_sha256']
            source_rows+=1
        events=Ledger(Path(spec['job_dir'])/'session').read();native=RunState(events)
        assert native.usage()['requests']==0 and not native.in_flight and not native.active_action
        assert native.config['budget']==m['runtime_config']['controller_budget']
        assert value['components']['embedding']['embedding_reservations']==0
        assert value['components']['reranker']['admitted']==0
        assert not list(Path(spec['snapshot_root']).rglob('*.pyc'))
        rows.append({'query_id':job['query_id'],'arm':job['arm'],'input_tokens':preview['input_tokens'],
            'schema_sha256':manifest['schema_sha256'],'rendered_prompt_sha256':manifest['cm_prompt_spec']['rendered_prompt_sha256'],
            'snapshot_sha256':fingerprint(spec['snapshot_files']),'prompt_version':value['citation_prompt_version'],
            'registry_version':value['registry_version'],'imported_modules':len(value['import_origins']),
            'native_events':len(events),'controller_requests':0,'embedding_reservations':0,'reranker_requests':0})
    assert len(tokenizers)==1
    # Normal run gate must fail before any new job/provider admission.
    try: runner.run(RUN,limit=1)
    except Exception as exc:
        assert 'P3 BLOCKED' in str(exc);blocked=str(exc)
    else: raise AssertionError('Preflight-only namespace admitted real work')
    assert not list((RUN/'jobs').rglob('admission.json'))
    versions={}
    for name in ('modal','tokenizers','jsonschema','qdrant-client'):
        try: versions[name]=importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError: versions[name]=None
    result={'status':'PASS_LOCAL_PREPARATION_ONLY','run_dir':str(RUN.relative_to(ROOT)),
        'jobs':20,'query_count':len(m['query_ids']),'candidates':len(m['candidate_universe']),
        'first_payload_tokens':{'min':min(r['input_tokens'] for r in rows),'max':max(r['input_tokens'] for r in rows)},
        'source_rows_verified':source_rows,'native_worker_import_isolation':True,'baseline_python_bytes_preserved':True,
        'solver_diff':solver_diff,
        'historical_files_verified':len(historical),'additional_historical_namespaces_verified':len(older),
        'old_p3_drafts_verified':2,'new_provider_calls':0,
        'gold_answers_opened':False,'execution_ready':False,'run_gate_error':blocked,'rows':rows,
        'code_binding':m['code_binding'],'dependency_versions':versions,
        'independent_review':'Reviewer ran 43 earlier tests and found repaired defects; final review interrupted by quota. Main verified final code.',
        'limits':'First native payload/fit/schema only. No actual provider, later tool/schema branch, semantic or COLIEE quality acceptance.'}
    (OUT/'preflight_validation.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({key:result[key] for key in ('status','jobs','first_payload_tokens','source_rows_verified','new_provider_calls')}))


if __name__=='__main__': main()
