"""One fresh all-Modal case; local prepare, AG deploy/upload/submit/collect/evaluate."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
from time import perf_counter

from pipeline_v2.experiments.cm4_modal_runtime import fresh_case as fresh
from pipeline_v2.deployments.modal_cm4_runtime import fresh_case_service as service
from pipeline_v2.experiments.cm4_modal_runtime.bundle import prepare_update,digest,read_json,write_once
from pipeline_v2.experiments.cm4_modal_runtime.archive_reference import reference
from pipeline_v2.reviews.cm4_pre_effect_continuation_20261130.run import client

ROOT=Path(__file__).resolve().parents[3]
DIRECTORY=Path(__file__).resolve().parent
RUN=ROOT/'cache/f053591'
BUNDLE=ROOT/'cache/f053591b'
BASE=ROOT/'cache/cm4-modal-bundle-20261129-131326/manifest.json'
BASE_SHA='7d14796aeb10e19f80c695306320a98da3693059d8fdd4aebdf77797a5590bea'
REUSE='5ac3a7ee7e9d0cf687f34730'
CONFIG='cm4-fresh-053591-20261201-01.json'


def prepare():
    if RUN.exists()or BUNDLE.exists():raise ValueError('Fresh namespace required; keep existing artifacts')
    if digest(ROOT/'data/task1_train_files_2026/cases'/fresh.QUERY)!=fresh.QUERY_SHA:raise ValueError('Selected source changed')
    prepare_update(ROOT,BASE,BUNDLE,expected_base_sha256=BASE_SHA)
    mh=digest(BUNDLE/'manifest.json');write_once(BUNDLE/'archive-reference.json',reference(read_json(BUNDLE/'manifest.json'),REUSE))
    config={'version':service.VERSION,'manifest_sha256':mh,'target_run_id':service.RUN,'query_contract':fresh.contract(),
        'allow_provider_execution':True,'max_new_controller_calls':1109,'allow_materialization':True,
        'independent_case_authorized':True,'import_historical_work':False}
    service.validate_config(config,mh,service.RUN);write_once(RUN/'launch.json',config)
    items=[{'local_path':str((BUNDLE/name).resolve()),'remote_path':'bundles/'+mh[:24]+'/'+name,
        'sha256':digest(BUNDLE/name),'bytes':(BUNDLE/name).stat().st_size}
        for name in ('manifest.json','base-manifest.json','overlay.tar','archive-reference.json')]
    items.append({'local_path':str((RUN/'launch.json').resolve()),'remote_path':'specs/'+CONFIG,
        'sha256':digest(RUN/'launch.json'),'bytes':(RUN/'launch.json').stat().st_size})
    plan={'version':service.VERSION,'bundle_id':mh[:24],'manifest_sha256':mh,'bundle':str(BUNDLE.resolve()),
        'target_run_id':service.RUN,'stage':service.STAGE,'config_relative':CONFIG,'config_sha256':digest(RUN/'launch.json'),
        'query_contract':fresh.contract(),'max_new_controller_calls':1109,'embedding_request_cap':23,'reranker_request_cap':24,
        'independent_case':True,'import_historical_work':False,'upload_items':items,
        'upload_bytes':sum(x['bytes']for x in items),'archive_reused_from':REUSE,'prepare_model_calls':0}
    write_once(RUN/'plan.json',plan);return plan


def check():
    plan=read_json(RUN/'plan.json');cfg=read_json(RUN/'launch.json')
    if (plan.get('version')!=service.VERSION or plan['stage']!=service.STAGE or plan['target_run_id']!=service.RUN
            or plan['query_contract']!=fresh.contract()or plan['config_relative']!=CONFIG
            or plan['max_new_controller_calls']!=1109 or plan['embedding_request_cap']!=23 or plan['reranker_request_cap']!=24
            or plan['independent_case']is not True or plan['import_historical_work']is not False
            or digest(RUN/'launch.json')!=plan['config_sha256']):raise ValueError('Fresh plan source/scope changed')
    service.validate_config(cfg,plan['manifest_sha256'],service.RUN)
    manifest_path=Path(plan['bundle'])/'manifest.json';manifest=read_json(manifest_path)
    if digest(manifest_path)!=plan['manifest_sha256']or plan['bundle_id']!=plan['manifest_sha256'][:24]:raise ValueError('Fresh bundle changed')
    fresh.execution_target(ROOT)
    for name,pin in manifest['code'].items():
        if digest(ROOT/name)!=pin:raise ValueError('Code changed after prepare: '+name)
    for item in plan['upload_items']:
        path=Path(item['local_path'])
        if path.stat().st_size!=item['bytes']or digest(path)!=item['sha256']:raise ValueError('Upload item changed')
    return plan


def upload():
    plan=check();modal=client();volume=modal.Volume.from_name('coliee-cm4-runtime-input-v1',environment_name='main')
    for index,item in enumerate(plan['upload_items'],1):
        receipt=RUN/f'upload-result-{index:03d}.json';admission=RUN/f'upload-admission-{index:03d}.json'
        if receipt.exists():
            if read_json(receipt)['item']!=item:raise ValueError('Foreign upload receipt')
            continue
        if admission.exists():raise RuntimeError('Prior upload uncertain; inspect without overwrite')
        write_once(admission,{'item':item,'model_calls':0});start=perf_counter()
        try:
            with volume.batch_upload(force=False)as batch:batch.put_file(item['local_path'],'/'+item['remote_path'])
        except BaseException as exc:
            write_once(RUN/f'upload-failure-{index:03d}.json',{'error_type':type(exc).__name__,'item':item});raise
        write_once(receipt,{'item':item,'elapsed_seconds':perf_counter()-start,'model_calls':0})
    return {'status':'UPLOADED_NEW_CASE_CODE_ONLY','files':len(plan['upload_items']),'upload_bytes':plan['upload_bytes'],
        'base_tar_upload_bytes':0,'source_checkpoint_upload_bytes':0,'model_calls':0}


def submit():
    plan=check()
    if (RUN/'admission.json').exists():raise RuntimeError('Already admitted; collect same call, never resend')
    for index,item in enumerate(plan['upload_items'],1):
        if read_json(RUN/f'upload-result-{index:03d}.json')['item']!=item:raise ValueError('Upload incomplete')
    modal=client();owners=modal.Dict.from_name('coliee-cm4-runtime-owners-v1',environment_name='main')
    if owners.get('global-cpu-owner')is not None or owners.get(service.GRANT_KEY)is not None:
        raise RuntimeError('CPU/case already claimed; inspect before any new input')
    function=modal.Function.from_name('coliee-cm4-full-runtime-v1','execute',environment_name='main').hydrate()
    if function.object_id!=fresh.FUNCTION_IDS['cpu']:raise RuntimeError('CPU endpoint changed')
    stats=function.get_current_stats()
    if stats.backlog or stats.num_running_inputs or stats.num_total_runners:raise RuntimeError('CPU must be idle')
    write_once(RUN/'admission.json',{'bundle_id':plan['bundle_id'],'run_id':service.RUN,'stage':service.STAGE,
        'config_sha256':plan['config_sha256'],'query_contract':fresh.contract(),'max_new_controller_calls':1109,
        'spawn_outcome':'unknown_until_call_id_saved','old_campaign_allowance_reset':False})
    call=function.spawn(plan['bundle_id'],service.RUN,service.STAGE,CONFIG)
    sub={'call_id':call.object_id,'bundle_id':plan['bundle_id'],'run_id':service.RUN,'stage':service.STAGE}
    write_once(RUN/'submission.json',sub);return sub


def validate_result(value,plan):
    if (not isinstance(value,dict)or value.get('bundle_id')!=plan['bundle_id']or value.get('run_id')!=service.RUN
            or value.get('stage')!=service.STAGE or value.get('independent_case')is not True or value.get('imported_events')!=0):
        raise ValueError('Foreign fresh result envelope')
    result=value.get('result',{})
    if result.get('status')not in ('complete','partial','unknown','failure'):raise ValueError('Invalid fresh result status')
    if result.get('query_id')is not None and result['query_id']!=fresh.QUERY:raise ValueError('Foreign query result')
    if result.get('status')=='complete':
        if (result.get('whole_case_complete')is not True or not(result.get('final')or{}).get('workflow_complete')
                or result.get('fresh_case',{}).get('imported_event_count')!=0
                or result.get('query_review_counters',{}).get('passage_review_pending_pairs')!=0):
            raise ValueError('Claimed completion has unfinished work/imported history')
    return result


def saved_result():
    plan=check();value=read_json(RUN/'result.json');sub=read_json(RUN/'submission.json')
    if (sub['bundle_id']!=plan['bundle_id']or sub['run_id']!=service.RUN or sub['stage']!=service.STAGE
            or value['receipt']['call_id']!=sub['call_id']or value['receipt']['request_id']!=service.RUN):raise ValueError('Foreign cached call receipt')
    return plan,value,validate_result(value['result'],plan)


def collect():
    plan=check()
    if (RUN/'result.json').exists():return saved_result()[1]
    sub=read_json(RUN/'submission.json')
    if sub['bundle_id']!=plan['bundle_id']or sub['run_id']!=service.RUN or sub['stage']!=service.STAGE:raise ValueError('Foreign call')
    modal=client()
    from pipeline_v2.agent_harness.modal_qwen import ModalQwenTransport
    receipt={'request_id':service.RUN,'call_id':sub['call_id']}
    try:result=ModalQwenTransport._wait_for_result(modal.FunctionCall.from_id(sub['call_id']),receipt,component='fresh_case_cpu')
    except BaseException as exc:
        index=len(list(RUN.glob('collect-failure-*.json')))+1
        write_once(RUN/f'collect-failure-{index:03d}.json',{'error_type':type(exc).__name__,'receipt':receipt,'resend_authorized':False});raise
    value={'receipt':receipt,'result':result};write_once(RUN/'result.json',value)
    try:validate_result(result,plan)
    except (ValueError,KeyError,TypeError)as exc:
        write_once(RUN/'result-validation-failure.json',{'error_type':type(exc).__name__,'result_sha256':digest(RUN/'result.json'),'resend_authorized':False});raise
    return value


def evaluate_saved():
    """Only after a saved terminal response; gold never reaches any solver input."""
    plan,value,result=saved_result();out=DIRECTORY/'evaluation'
    if out.exists():raise ValueError('Evaluation exists; preserve it, do not overwrite')
    before=digest(RUN/'result.json');desc=result.get('terminal_review')
    if not isinstance(desc,dict):raise ValueError('Terminal review missing; preserve failure/unknown and inspect')
    if (desc.get('path')!='work/terminal-review.json'or type(desc.get('bytes'))is not int
            or not 0<desc['bytes']<=64*1024*1024 or len(desc.get('sha256',''))!=64
            or any(c not in '0123456789abcdef'for c in desc['sha256'])):raise ValueError('Invalid terminal descriptor')
    modal=client();volume=modal.Volume.from_name('coliee-cm4-runtime-state-v1',environment_name='main')
    raw=b''.join(volume.read_file('runs/'+service.RUN+'/blobs/'+desc['sha256']))
    if len(raw)!=desc['bytes']or sha256(raw).hexdigest()!=desc['sha256']:raise ValueError('Terminal review blob differs')
    review=json.loads(raw)
    if (review['query_id']!=fresh.QUERY or review['query_contract']!=fresh.contract()
            or review['prediction']!=result['prediction']or review['gold_included']is not False):raise ValueError('Foreign review artifact')
    if result['status']=='complete'and review.get('final')!=result.get('final'):raise ValueError('Final review/result differs')
    if review['missing_record_refs']:raise ValueError('Terminal review is missing decision source refs')
    # Verify exported source refs directly against original corpus before scoring.
    for record in review['source_records'].values():
        case=record['case_id']
        if not isinstance(case,str)or Path(case).name!=case or not case.endswith('.txt'):raise ValueError('Unsafe source case filename')
        data=(ROOT/'data/task1_train_files_2026/cases'/case).read_bytes();a,b=record['span_bytes']
        if type(a)is not int or type(b)is not int or not 0<=a<b<=len(data):raise ValueError('Invalid source span')
        span=data[a:b]
        if (sha256(data).hexdigest()!=record['source_hash']or span.decode('utf-8')!=record['text']
                or sha256(span).hexdigest()!=record['text_sha256']):raise ValueError('Terminal source ref differs')
    from pipeline_v2.experiments.cm4_citation_p3.evaluator import evaluate
    gold_path=ROOT/'data/task1_train_files_2026/clean_task1_train_labels_2026.json'
    metrics=evaluate({'query_ids':[fresh.QUERY],'arms':['citation_native_v2']},[{'query_id':fresh.QUERY,'arm':'citation_native_v2',
        'status':result['status'],'prediction':result['prediction'],'cost':result['cost'],'execution_kind':'model',
        'coverage':{'whole_case_complete':result['whole_case_complete']}}],read_json(gold_path),mode='absolute')
    expected=set(read_json(gold_path)[fresh.QUERY]);rows=review['query_review']['queries']
    stages={'shortlist':{c for r in rows.values()for c in r['candidate_ids']},
        'raw_exposed':{c for r in rows.values()for c in r['raw_exposed']},
        'decided':{c for r in rows.values()for c in r.get('candidate_conclusions',{})},'selected':set(result['prediction'])}
    out.mkdir();(out/'terminal-review.json').write_bytes(raw)
    write_once(out/'metrics.json',metrics)
    write_once(out/'funnel.json',{stage:{'unique_cases':len(cases),'gold_present':sorted(cases&expected),
        'gold_missing':sorted(expected-cases)}for stage,cases in stages.items()})
    write_once(out/'provenance.json',{'result_sha256':before,'terminal_review_sha256':desc['sha256'],
        'gold_source_sha256':digest(gold_path),'source_refs_verified':len(review['source_records']),
        'missing_source_refs':review['missing_record_refs'],'gold_opened_offline_only':True,'new_model_calls':0,
        'whole_case_complete':result['whole_case_complete'],'final_micro':metrics['arms']['citation_native_v2']['final_micro']})
    if digest(RUN/'result.json')!=before:raise ValueError('Evaluation mutated runtime result')
    return {'status':'EVALUATED_TERMINAL_RESULT_OFFLINE','whole_case_complete':result['whole_case_complete'],
        'observed_metrics':metrics['arms']['citation_native_v2']['observed_metrics_full_denominator'],
        'final_micro':metrics['arms']['citation_native_v2']['final_micro'],'new_model_calls':0,'output':str(out)}


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('command',choices=['prepare','inspect','upload','submit','collect','evaluate'])
    args=parser.parse_args();print(json.dumps(check()if args.command=='inspect'else evaluate_saved()if args.command=='evaluate'else globals()[args.command](),ensure_ascii=False,indent=2))
