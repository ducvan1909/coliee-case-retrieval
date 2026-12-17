"""Final offline evidence validation; no scorer/selector/model invocation."""
import csv
from datetime import datetime,timezone
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[3];sys.path.insert(0,str(ROOT))
HERE=Path(__file__).parent
BUILDER=ROOT/'pipeline_v2/experiments/context_manager_v2/reranker_input_builder.py'

def read(path):return json.loads(Path(path).read_text(encoding='utf-8'))
def digest(path):return sha256(Path(path).read_bytes()).hexdigest()
def rows(name):
    with (HERE/(name+'.csv')).open(encoding='utf-8',newline='') as stream:return list(csv.DictReader(stream))

def run():
    binding=read(HERE/'BINDING_CHECK.json');report=read(HERE/'RESULTS/build_v3_validation.json')
    regression=read(HERE/'RESULTS/REGRESSION_RESULT.json')
    assert binding['history_records']==86 and binding['output_rows']==344
    assert binding['baseline_query_exact']==86 and binding['ordered_documents_exact']==86
    assert binding['baseline_document_instances']==6354 and binding['duplicate_text_document_instances_preserved']==24
    assert binding['historical_mapping_status']=={'EXACT':73,'UNKNOWN':13}
    assert binding['token_pairs_verified']==0 and binding['token_pairs_unknown']==25416
    assert binding['variants']['ATTRIBUTION']['distinct_new_experiments']==0
    assert report['statuses']=={'READY':216,'IDENTICAL':128,'UNKNOWN':0,'INVALID':0}
    for path,expected in binding['input_hashes'].items():assert digest(path)==expected,path
    assert report['output_sha256']=='d8be649be41b931243725597cebdb3e410e023fdb7730dcef393eb9a01ecd790'
    assert len(rows('VARIANT_DIFF'))==len(rows('TOKEN_LIMITS'))==344
    assert all(r['documents_and_order_exact']=='True' for r in rows('VARIANT_DIFF'))
    assert all(r['token_status']=='UNKNOWN' and r['verified_pairs']=='0' for r in rows('TOKEN_LIMITS'))
    assert regression['tests_run']==85 and regression['passed']==84 and not regression['failures']
    assert len(regression['errors'])==1 and 'Pinned Qwen tokenizer assets are unavailable' in regression['errors'][0]['traceback']
    changed=subprocess.check_output(['git','diff','169ecc595f6477f6cd31195a1e4bb096776864d2','--name-only'],cwd=ROOT,text=True).splitlines()
    permitted=lambda p:p=='pipeline_v2/docs/CM4_CURRENT.md' or p=='pipeline_v2/experiments/context_manager_v2/reranker_input_builder.py' or p.startswith('pipeline_v2/reviews/cm4_quality_r2_7b/')
    assert all(permitted(path) for path in changed),changed
    result={'status':'OFFLINE_BUILDER_ACCEPTED_WITH_ASSET_LIMITS','checked_at_utc':datetime.now(timezone.utc).isoformat(),
        'base_commit':'169ecc595f6477f6cd31195a1e4bb096776864d2','documentation_commit':'8c1658e05afc89133a86c2ba2718faaa90ab6fcb',
        'builder_version':'cm4-reranker-input-builder-v1','history_records':86,'output_rows':344,
        'baseline_query_exact':86,'ordered_document_lists_exact':86,'document_instances':6354,
        'same_text_document_instances_preserved':24,'source_bound_historical_records':86,'legacy_historical_records':0,
        'legacy_tests':'FIXTURE_ONLY','historical_helper_mapping_unknown':13,
        'content_statuses':report['statuses'],'variant_summary':binding['variants'],
        'token_verification':{'model':report['model'],'revision':report['revision'],'max_pair_tokens':8192,
            'planned_pair_slots':25416,'verified_pairs':0,'unknown_pairs':25416,'status':'UNKNOWN_MISSING_LOCAL_RERANKER_TOKENIZER'},
        'tests':{'new_builder_adapter_cli_token_tests':{'run':32,'passed':32},
            'regression':{'run':85,'passed':84,'errors':1,'failures':0,'skipped':0,
                'asset_error_test':regression['errors'][0]['test'],
                'asset':'cache/tokenizers/qwen36_27b_fp8/tokenizer.json',
                'note':'Different chat tokenizer fixture; existing runtime/tests unchanged; no download or test weakening'}},
        'independent_replay':{'all_variant_rows':344,'output_sha256':report['output_sha256'],'matches_main':True},
        'recommended_variant':'PROPOSITION','recommendation_basis':'coverage and verified source bindings; smaller measured text growth, not measured token/cost or ranking gain',
        'runtime_integration':False,'new_calls':{'retrieval':0,'rerank':0,'inference':0,'deploy':0},'new_runtime_tokens':0,'new_runtime_cost_usd':0,
        'historical_retry_usage_unknown':4,
        'timing':{'final_export':read(HERE/'RESULTS/export_v2_receipt.json'),
            'final_build_wall_seconds':report['wall_seconds'],'final_build_cpu_seconds':report['cpu_seconds'],
            'regression_including_error_wall_seconds':regression['wall_seconds'],
            'regression_including_error_cpu_seconds':regression['cpu_seconds'],'total_interactive_work':'UNKNOWN'},
        'limits':['READY is content only, not token fit or operational authorization','No new rank, Recall@10, verdict or F1 measured',
            'ATTRIBUTION identical to CONTEXT on all86','13 original helper mappings remain UNKNOWN',
            'Historical corpus already inspected; no held-out quality claim','Legacy verified only by fixtures'],
        'artifact_sha256':{str(path.relative_to(ROOT)):digest(path) for path in sorted(HERE.rglob('*'))
            if path.is_file() and 'RESULTS' not in path.relative_to(HERE).parts and '__pycache__' not in path.parts and path.name!='VALIDATION.json'}}
    result['artifact_sha256'][str(BUILDER.relative_to(ROOT))]=digest(BUILDER)
    (HERE/'VALIDATION.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    return {'status':result['status'],'records':86,'rows':344,'token_pairs_unknown':25416,'tests_passed':32,'regression_errors':1}

if __name__=='__main__':print(json.dumps(run(),indent=2))
