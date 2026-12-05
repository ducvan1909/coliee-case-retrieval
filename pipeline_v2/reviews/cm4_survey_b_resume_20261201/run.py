"""Prepare locally; AG exports B read-only, then runs one fenced successor."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from pathlib import Path, PurePosixPath
import re
import sys
from time import perf_counter

from pipeline_v2.experiments.cm4_modal_runtime import survey_b_resume as core,survey_ab,fresh_case
from pipeline_v2.experiments.cm4_modal_runtime.bundle import digest,read_json,write_once,prepare_update
from pipeline_v2.experiments.cm4_modal_runtime.archive_reference import reference
from pipeline_v2.deployments.modal_cm4_runtime import survey_b_resume_service as service
from pipeline_v2.deployments.modal_cm4_runtime.delta_checkpoints import DeltaCheckpoints
from pipeline_v2.reviews.cm4_pre_effect_continuation_20261130.run import client

ROOT=Path(__file__).resolve().parents[3]
DIRECTORY=Path(__file__).resolve().parent
HOME=ROOT/'cache/sbr2'
EVIDENCE=ROOT/'cache/sbr1e'
BUNDLE=ROOT/'cache/sbr2b'
BASE=ROOT/'cache/cm4-modal-bundle-20261129-131326/manifest.json'
BASE_SHA='7d14796aeb10e19f80c695306320a98da3693059d8fdd4aebdf77797a5590bea'
REUSE='5ac3a7ee7e9d0cf687f34730'
CONFIG='cm4-survey-b-resume-20261201-02.json'
SOURCE_PREFIX='runs/'+core.SOURCE_RUN
MAX_EXPORT_BYTES=256*1024*1024


def pack():
    if BUNDLE.exists():raise ValueError('Preserve packed bundle; inspect, never overwrite')
    fresh_case.execution_target(ROOT)
    result=prepare_update(ROOT,BASE,BUNDLE,expected_base_sha256=BASE_SHA)
    write_once(BUNDLE/'archive-reference.json',reference(read_json(BUNDLE/'manifest.json'),REUSE))
    result.update(bundle_id=digest(BUNDLE/'manifest.json')[:24],manifest_sha256=digest(BUNDLE/'manifest.json'))
    write_once(HOME/'packed.json',{'manifest_sha256':result['manifest_sha256'],
        'operator_sha256':digest(Path(__file__)),'code':read_json(BUNDLE/'manifest.json')['code']})
    return result


def check_pack():
    value=read_json(HOME/'packed.json')
    if digest(BUNDLE/'manifest.json')!=value['manifest_sha256']:
        raise ValueError('Packed operator/bundle changed')
    if digest(Path(__file__))!=value['operator_sha256']:
        binding=read_json(HOME/'operator-binding.json')
        if binding!={'manifest_sha256':value['manifest_sha256'],
                'original_packed_operator_sha256':value['operator_sha256'],
                'operator_sha256':digest(Path(__file__)),'before_launch_only':True}:
            raise ValueError('Operator binding differs')
    for name,pin in value['code'].items():
        if digest(ROOT/name)!=pin:raise ValueError('Code changed after pack: '+name)
    fresh_case.execution_target(ROOT)
    return value


def bind_operator():
    """Seal a local-only operator revision before launch; preserve the old pin."""
    if (HOME/'plan.json').exists()or(HOME/'admission.json').exists():
        raise RuntimeError('Operator cannot be rebound after launch preparation')
    value=read_json(HOME/'packed.json')
    if digest(BUNDLE/'manifest.json')!=value['manifest_sha256']:raise ValueError('Bundle changed')
    for name,pin in value['code'].items():
        if digest(ROOT/name)!=pin:raise ValueError('Code changed after pack: '+name)
    binding={'manifest_sha256':value['manifest_sha256'],
        'original_packed_operator_sha256':value['operator_sha256'],
        'operator_sha256':digest(Path(__file__)),'before_launch_only':True}
    write_once(HOME/'operator-binding.json',binding)
    return binding


def generation_names(volume):
    names={PurePosixPath(e.path).name for e in volume.iterdir(SOURCE_PREFIX+'/generations')}
    if any(not re.fullmatch(r'\d{20}\.(?:json|sha256)',n) for n in names):
        raise ValueError('Unknown B generation publication entry')
    jsons=sorted(n for n in names if n.endswith('.json'))
    if (not jsons or len(jsons)>200 or set(n[:-5] for n in jsons)!={n[:-7] for n in names if n.endswith('.sha256')}
            or [int(n[:-5]) for n in jsons]!=list(range(1,len(jsons)+1))):
        raise ValueError('B checkpoint publication is incomplete or outside finite export scope')
    return jsons


def read_bounded(volume,path,cap=MAX_EXPORT_BYTES):
    chunks=[];total=0
    for chunk in volume.read_file(path):
        total+=len(chunk)
        if total>cap:raise ValueError('B export exceeds bounded inventory; inspect before continuing')
        chunks.append(chunk)
    return b''.join(chunks)


def blob_descriptors(value):
    if isinstance(value,dict):
        if set(value)=={'sha256','bytes'} and isinstance(value['sha256'],str):
            yield value
        else:
            for child in value.values():yield from blob_descriptors(child)
    elif isinstance(value,list):
        for child in value:yield from blob_descriptors(child)


def export_source():
    """Only reads Modal. Source/grants/owner are never mutated by this command."""
    if EVIDENCE.is_symlink():raise ValueError('Evidence symlink forbidden')
    if (EVIDENCE/'export.json').exists():raise ValueError('Completed export exists; preserve it and use prepare')
    # A read-only download can resume: reuse only byte-identical sealed objects,
    # never rewrite an existing object or continue a partial restore.
    def save(path,raw):
        if path.is_symlink():raise ValueError('Evidence object symlink forbidden')
        if path.exists():
            if path.read_bytes()!=raw:raise ValueError('Existing evidence differs; preserve for inspection')
        else:
            path.parent.mkdir(parents=True,exist_ok=True)
            with path.open('xb')as stream:stream.write(raw)
    saved=ROOT/'cache/sab01/B/result.json'
    if digest(saved)!=core.SOURCE_RESULT_SHA:raise ValueError('Original B saved result differs')
    value=read_json(saved)
    if value['receipt']['call_id']!=core.SOURCE_CALL or value['result']['result']['status']!='failure':
        raise ValueError('B source call/result differs')
    source_manifest=ROOT/'cache/sab01-bundle/manifest.json'
    if digest(source_manifest)!=core.SOURCE_BUNDLE_SHA:raise ValueError('Original B manifest differs')
    modal=client()
    print('Read-only B export: verified Modal identity; reading source call/owner.',file=sys.stderr,flush=True)
    owners=modal.Dict.from_name('coliee-cm4-runtime-owners-v1',environment_name='main')
    owner=owners.get('global-cpu-owner');grant=owners.get(survey_ab.grant_key('B'))
    if owner is None or grant is None or grant.get('owner')!=owner or owner.get('run_id')!=core.SOURCE_RUN:
        raise RuntimeError('Expected retained original B owner/grant is absent; do not recreate it')
    # The saved terminal call is retrieved, never spawned again.
    terminal=modal.FunctionCall.from_id(core.SOURCE_CALL).get(timeout=0)
    if terminal!=value['result']:raise ValueError('Saved source terminal response differs')
    volume=modal.Volume.from_name('coliee-cm4-runtime-state-v1',environment_name='main')
    names=generation_names(volume);metadata=[];blobs={};previous=None
    for name in names:
        local_json=EVIDENCE/'checkpoint/generations'/name
        local_seal=local_json.with_suffix('.sha256')
        if local_json.exists() and local_seal.exists():
            if local_json.is_symlink()or local_seal.is_symlink():raise ValueError('Metadata symlink forbidden')
            raw=local_json.read_bytes();seal=local_seal.read_text(encoding='ascii').strip()
        else:
            raw=read_bounded(volume,SOURCE_PREFIX+'/generations/'+name,4*1024*1024)
            seal=read_bounded(volume,SOURCE_PREFIX+'/generations/'+name[:-5]+'.sha256',128).decode().strip()
        if sha256(raw).hexdigest()!=seal:raise ValueError('B generation seal differs')
        data=json.loads(raw)
        if (data['binding']!={'bundle_sha256':core.SOURCE_BUNDLE_SHA,'run_id':core.SOURCE_RUN}
                or data['ordinal']!=len(metadata)+1 or data['parent_sha256']!=previous
                or data.get('immutable_references')):raise ValueError('B generation chain/binding differs')
        metadata.append((name,raw,seal));previous=seal
        if len(metadata)==1 or len(metadata)%10==0 or len(metadata)==len(names):
            print(f'Read-only B export: metadata {len(metadata)}/{len(names)}.',file=sys.stderr,flush=True)
        for desc in blob_descriptors(data):
            h=desc['sha256']
            if (not re.fullmatch('[0-9a-f]{64}',h) or type(desc['bytes'])is not int or desc['bytes']<0
                    or h in blobs and blobs[h]!=desc['bytes']):raise ValueError('Invalid B blob inventory')
            blobs[h]=desc['bytes']
    if sum(blobs.values())>MAX_EXPORT_BYTES:raise ValueError('B evidence inventory too large; inspect, no download')
    checkpoint=EVIDENCE/'checkpoint';(checkpoint/'generations').mkdir(parents=True,exist_ok=True)
    (checkpoint/'blobs').mkdir(exist_ok=True)
    for name,raw,seal in metadata:
        save(checkpoint/'generations'/name,raw)
        seal_path=checkpoint/'generations'/(name[:-5]+'.sha256')
        if seal_path.exists():
            if seal_path.read_text(encoding='ascii').strip()!=seal:raise ValueError('Existing seal differs')
        else:save(seal_path,(seal+'\n').encode('ascii'))
    missing=[]
    for h,size in sorted(blobs.items()):
        existing=checkpoint/'blobs'/h
        if existing.exists():
            if existing.is_symlink() or existing.stat().st_size!=size or digest(existing)!=h:
                raise ValueError('Existing B blob differs')
            continue
        missing.append((h,size))
    def download(item):
        h,size=item
        raw=read_bounded(volume,SOURCE_PREFIX+'/blobs/'+h,size)
        if len(raw)!=size or sha256(raw).hexdigest()!=h:raise ValueError('B checkpoint blob differs')
        save(checkpoint/'blobs'/h,raw)
    with ThreadPoolExecutor(max_workers=4)as pool:
        for index,_ in enumerate(pool.map(download,missing),1):
            if index%25==0 or index==len(missing):
                print(f'Read-only B export: downloaded {index}/{len(missing)} missing blobs.',file=sys.stderr,flush=True)
    if generation_names(volume)!=names or read_bounded(volume,SOURCE_PREFIX+'/generations/'+names[-1][:-5]+'.sha256',128).decode().strip()!=previous:
        raise RuntimeError('B checkpoint changed during export')
    if owners.get('global-cpu-owner')!=owner or owners.get(survey_ab.grant_key('B'))!=grant:
        raise RuntimeError('B owner changed during export')
    cp=DeltaCheckpoints(checkpoint,{'work':EVIDENCE/'restored/work','m3_runtime':EVIDENCE/'restored/m3_runtime'},
        lambda:(_ for _ in ()).throw(AssertionError('Source commits forbidden')),
        {'bundle_sha256':core.SOURCE_BUNDLE_SHA,'run_id':core.SOURCE_RUN})
    cp.restore()
    target_manifest=EVIDENCE/'source-manifest.json';save(target_manifest,source_manifest.read_bytes())
    contract=core.build_contract(ROOT,EVIDENCE/'restored/work',target_manifest,
        source_tip={'ordinal':len(names),'sha256':previous},source_owner=owner,source_grant=grant)
    write_once(EVIDENCE/'source-contract.json',contract)
    write_once(EVIDENCE/'export.json',{'source_call_id':core.SOURCE_CALL,'source_result_sha256':core.SOURCE_RESULT_SHA,
        'source_tip':contract['source_tip'],'blob_count':len(blobs),'blob_bytes':sum(blobs.values()),
        'remote_mutations':0,'model_calls':0})
    return read_json(EVIDENCE/'export.json')


def prepare():
    packed=check_pack()
    if (HOME/'plan.json').exists():raise ValueError('Preserve prepared launch; use inspect')
    contract=read_json(HOME/'source-contract.json')
    core.inspect_source(ROOT,EVIDENCE/'restored/work',EVIDENCE/'source-manifest.json',contract)
    mh=packed['manifest_sha256'];config=service.launch(mh,contract)
    service.validate_config(config,mh,core.TARGET);write_once(HOME/'launch.json',config)
    # Check the actual exported source against the packed code/spec before upload.
    spec=core.make_spec(ROOT,BUNDLE/'manifest.json',HOME/'local-spec-check',EVIDENCE/'restored/work',contract,
        authorized=False,source_manifest_path=EVIDENCE/'source-manifest.json')
    core.validate_spec(spec,read_json(BUNDLE/'manifest.json'),ROOT,HOME/'local-spec-check')
    items=[{'local_path':str((BUNDLE/n).resolve()),'remote_path':'bundles/'+mh[:24]+'/'+n,
        'sha256':digest(BUNDLE/n),'bytes':(BUNDLE/n).stat().st_size} for n in (
            'manifest.json','base-manifest.json','overlay.tar','archive-reference.json')]
    items.append({'local_path':str((HOME/'launch.json').resolve()),'remote_path':'specs/'+CONFIG,
        'sha256':digest(HOME/'launch.json'),'bytes':(HOME/'launch.json').stat().st_size})
    plan={'version':service.VERSION,'bundle_id':mh[:24],'manifest_sha256':mh,'source_contract':contract,
        'target_run_id':core.TARGET,'stage':service.STAGE,'config_relative':CONFIG,
        'config_sha256':digest(HOME/'launch.json'),'upload_items':items,
        'upload_bytes':sum(i['bytes']for i in items),'max_new_controller_calls':1096,'allowance_reset':False}
    write_once(HOME/'plan.json',plan)
    return plan


def check():
    packed=check_pack();p=read_json(HOME/'plan.json')
    if (p['version']!=service.VERSION or p['manifest_sha256']!=packed['manifest_sha256']
            or p['bundle_id']!=p['manifest_sha256'][:24] or p['target_run_id']!=core.TARGET
            or p['stage']!=service.STAGE or p['config_relative']!=CONFIG
            or p['max_new_controller_calls']!=1096 or p['allowance_reset']is not False
            or digest(HOME/'launch.json')!=p['config_sha256']):raise ValueError('Resume plan differs')
    service.validate_config(read_json(HOME/'launch.json'),p['manifest_sha256'],core.TARGET)
    if read_json(HOME/'launch.json')['source_contract']!=p['source_contract']:raise ValueError('Source contract differs')
    core.inspect_source(ROOT,EVIDENCE/'restored/work',EVIDENCE/'source-manifest.json',p['source_contract'])
    expected={str((BUNDLE/n).resolve()):'bundles/'+p['bundle_id']+'/'+n for n in (
        'manifest.json','base-manifest.json','overlay.tar','archive-reference.json')}
    expected[str((HOME/'launch.json').resolve())]='specs/'+CONFIG
    if len(p['upload_items'])!=5 or {i['local_path']:i['remote_path']for i in p['upload_items']}!=expected:
        raise ValueError('Only the five closed upload items are allowed')
    for item in p['upload_items']:
        path=Path(item['local_path'])
        if path.stat().st_size!=item['bytes'] or digest(path)!=item['sha256']:raise ValueError('Upload item differs')
    if sum(i['bytes']for i in p['upload_items'])!=p['upload_bytes']:raise ValueError('Upload byte count differs')
    return p


def prepare_source():
    """Rebind verified logical SQLite content locally, preserving exported v1 proof."""
    if (HOME/'plan.json').exists():raise RuntimeError('Prepared source is immutable')
    old=read_json(EVIDENCE/'source-contract.json');export=read_json(EVIDENCE/'export.json')
    if (export['source_result_sha256']!=core.SOURCE_RESULT_SHA or export['source_call_id']!=core.SOURCE_CALL
            or export['source_tip']!=old['source_tip']):raise ValueError('Export lineage differs')
    contract=core.build_contract(ROOT,EVIDENCE/'restored/work',EVIDENCE/'source-manifest.json',
        source_tip=old['source_tip'],source_owner=old['source_owner'],source_grant=old['source_grant'])
    write_once(HOME/'source-contract.json',contract)
    write_once(HOME/'source-export-provenance.json',{'original_export_contract_sha256':digest(EVIDENCE/'source-contract.json'),
        'source_tip':contract['source_tip'],'raw_restored_events_db_sha256':digest(EVIDENCE/'restored/work/native/session/events.sqlite3'),
        'logical_contract_sha256':digest(HOME/'source-contract.json'),'new_rpc_calls':0,'new_model_calls':0})
    return {'status':'PASS_LOGICAL_SQLITE_SOURCE_CONTRACT','source_tip':contract['source_tip'],'new_model_calls':0}


def upload():
    p=check();volume=client().Volume.from_name('coliee-cm4-runtime-input-v1',environment_name='main')
    for index,item in enumerate(p['upload_items'],1):
        receipt=HOME/f'upload-result-{index:03}.json';admission=HOME/f'upload-admission-{index:03}.json'
        if receipt.exists():
            if read_json(receipt)['item']!=item:raise ValueError('Foreign upload receipt')
            continue
        if admission.exists():raise RuntimeError('Prior upload uncertain; inspect without overwrite')
        write_once(admission,{'item':item,'model_calls':0});start=perf_counter()
        try:
            with volume.batch_upload(force=False)as batch:batch.put_file(item['local_path'],'/'+item['remote_path'])
        except BaseException as exc:
            write_once(HOME/f'upload-failure-{index:03}.json',{'item':item,'error_type':type(exc).__name__});raise
        write_once(receipt,{'item':item,'elapsed_seconds':perf_counter()-start})
    return {'status':'UPLOADED_RESUME_CODE_AND_CLOSED_CONFIG','files':5,'bytes':p['upload_bytes'],'model_calls':0}


def submit():
    if (HOME/'admission.json').exists():raise RuntimeError('Already admitted; collect saved successor, never resend')
    p=check()
    for index,item in enumerate(p['upload_items'],1):
        if read_json(HOME/f'upload-result-{index:03}.json')['item']!=item:raise ValueError('Upload incomplete')
    modal=client();owners=modal.Dict.from_name('coliee-cm4-runtime-owners-v1',environment_name='main')
    service.verify_owner(owners,p['source_contract'])
    if owners.get(service.FENCE)is not None or owners.get(service.grant_key(p['source_contract']))is not None:
        raise RuntimeError('Successor already fenced; never spawn again')
    function=modal.Function.from_name('coliee-cm4-full-runtime-v1','execute',environment_name='main').hydrate()
    if function.object_id!=fresh_case.FUNCTION_IDS['cpu']:raise RuntimeError('CPU endpoint differs')
    stats=function.get_current_stats()
    if stats.backlog or stats.num_running_inputs or stats.num_total_runners:raise RuntimeError('CPU must be idle')
    write_once(HOME/'admission.json',{'bundle_id':p['bundle_id'],'run_id':core.TARGET,'stage':service.STAGE,
        'source_contract':p['source_contract'],'spawn_outcome':'unknown_until_call_id_saved','max_new_controller_calls':1096})
    call=function.spawn(p['bundle_id'],core.TARGET,service.STAGE,CONFIG)
    sub={'call_id':call.object_id,'bundle_id':p['bundle_id'],'run_id':core.TARGET,'stage':service.STAGE}
    write_once(HOME/'submission.json',sub);return sub


def validate_result(value,p):
    if (not isinstance(value,dict) or value.get('bundle_id')!=p['bundle_id'] or value.get('run_id')!=core.TARGET
            or value.get('stage')!=service.STAGE or value.get('source_contract')!=p['source_contract']
            or value.get('allowance_reset')is not False):raise ValueError('Foreign successor result')
    r=value['result'];usage=r['components']['controller']
    if r.get('status')not in ('complete','partial','unknown','failure') or r.get('query_id')!=fresh_case.QUERY:
        raise ValueError('Invalid successor terminal status/query')
    if not 13<=usage['requests']<=1109 or not 12<=usage['actions']<=1109:raise ValueError('Cumulative counters differ')
    if r.get('survey_b_resume',{}).get('contract')!=p['source_contract']:raise ValueError('Successor lineage differs')
    if r['status']=='complete' and (r.get('whole_case_complete')is not True or not(r.get('final')or{}).get('workflow_complete')):
        raise ValueError('Incomplete successor claimed complete')
    return r


def saved_result(p):
    v=read_json(HOME/'result.json');sub=read_json(HOME/'submission.json')
    if sub!={'call_id':v['receipt']['call_id'],'bundle_id':p['bundle_id'],'run_id':core.TARGET,'stage':service.STAGE}:
        raise ValueError('Foreign saved call')
    if v['receipt']['request_id']!=core.TARGET:raise ValueError('Foreign saved receipt')
    return v,validate_result(v['result'],p)


def collect():
    p=check()
    if (HOME/'result.json').exists():return saved_result(p)[0]
    sub=read_json(HOME/'submission.json')
    if (sub['bundle_id'],sub['run_id'],sub['stage'])!=(p['bundle_id'],core.TARGET,service.STAGE):raise ValueError('Foreign call')
    from pipeline_v2.agent_harness.modal_qwen import ModalQwenTransport
    modal=client();receipt={'request_id':core.TARGET,'call_id':sub['call_id']}
    try:result=ModalQwenTransport._wait_for_result(modal.FunctionCall.from_id(sub['call_id']),receipt,component='survey_b_resume_cpu')
    except BaseException as exc:
        n=len(list(HOME.glob('collect-failure-*.json')))+1
        write_once(HOME/f'collect-failure-{n:03}.json',{'error_type':type(exc).__name__,'receipt':receipt,'resend_authorized':False});raise
    value={'receipt':receipt,'result':result};write_once(HOME/'result.json',value);validate_result(result,p);return value


def evaluate():
    p=check();_,r=saved_result(p);out=DIRECTORY/'evaluation'
    if out.exists():raise ValueError('Preserve existing recovered evaluation')
    d=r.get('terminal_review')
    if (not isinstance(d,dict) or d.get('path')!='work/terminal-review.json' or type(d.get('bytes'))is not int
            or not 0<d['bytes']<=64*1024*1024 or not re.fullmatch('[0-9a-f]{64}',d.get('sha256',''))):
        raise ValueError('Missing bounded terminal review; preserve failure evidence')
    volume=client().Volume.from_name('coliee-cm4-runtime-state-v1',environment_name='main')
    raw=read_bounded(volume,'runs/'+core.TARGET+'/blobs/'+d['sha256'],d['bytes'])
    if len(raw)!=d['bytes']or sha256(raw).hexdigest()!=d['sha256']:raise ValueError('Recovered review differs')
    review=json.loads(raw)
    if (review.get('survey_b_resume')!=p['source_contract'] or review.get('query_id')!=fresh_case.QUERY
            or review.get('prediction')!=r['prediction'] or review.get('gold_included')is not False
            or review.get('missing_record_refs')):raise ValueError('Foreign recovered review')
    for row in review['source_records'].values():
        case=row['case_id']
        if Path(case).name!=case or not case.endswith('.txt'):raise ValueError('Unsafe source filename')
        data=(ROOT/'data/task1_train_files_2026/cases'/case).read_bytes();a,b=row['span_bytes']
        if (type(a)is not int or type(b)is not int or not 0<=a<b<=len(data) or sha256(data).hexdigest()!=row['source_hash']
                or data[a:b].decode()!=row['text'] or sha256(data[a:b]).hexdigest()!=row['text_sha256']):
            raise ValueError('Recovered source provenance differs')
    from pipeline_v2.experiments.cm4_citation_p3.evaluator import evaluate as score
    gold=ROOT/'data/task1_train_files_2026/clean_task1_train_labels_2026.json'
    metrics=score({'query_ids':[fresh_case.QUERY],'arms':['citation_native_v2']},[{
        'query_id':fresh_case.QUERY,'arm':'citation_native_v2','status':r['status'],'prediction':r['prediction'],
        'cost':r['cost'],'execution_kind':'model','coverage':{'whole_case_complete':r['whole_case_complete']}}],read_json(gold),mode='absolute')
    out.mkdir();(out/'terminal-review.json').write_bytes(raw)
    write_once(out/'metrics.json',metrics);write_once(out/'survey-audit.json',review['survey_audit'])
    write_once(out/'provenance.json',{'source_contract':p['source_contract'],'result_sha256':digest(HOME/'result.json'),
        'terminal_review_sha256':d['sha256'],'gold_sha256':digest(gold),'source_refs_verified':len(review['source_records']),
        'prefix_counted_once':True,'model_calls':0})
    return {'status':'EVALUATED_RECOVERED_B_OFFLINE','output':str(out),'metrics':metrics['arms']['citation_native_v2']}


def compare():
    p=check();_,r=saved_result(p);proof=read_json(DIRECTORY/'evaluation/provenance.json')
    if proof['result_sha256']!=digest(HOME/'result.json'):raise ValueError('Evaluation lineage differs')
    original=ROOT/'pipeline_v2/reviews/cm4_survey_ab_20261201'
    report={'source_original_B_result_sha256':core.SOURCE_RESULT_SHA,'source_contract':p['source_contract'],
        'A_original':read_json(original/'comparison.json')['arms']['A'],
        'B_original_failed':read_json(original/'comparison.json')['arms']['B'],
        'B_recovered':{'status':r['status'],'cost_cumulative':r['cost'],'new_delta':r['new_delta'],
            'whole_case_complete':r['whole_case_complete'],
            'metrics':read_json(DIRECTORY/'evaluation/metrics.json')['arms']['citation_native_v2'],
            'survey':read_json(DIRECTORY/'evaluation/survey-audit.json')},
        'prefix_counted_once':True,'limitations':['One known case; recovered prefix, not a fresh independent replicate',
            'Partial/failure costs included; no automatic semantic-miss or savings verdict'],'model_calls':0}
    write_once(DIRECTORY/'comparison_recovered.json',report);return report


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command',choices=('pack','bind-operator','export-source','prepare-source','prepare','inspect','upload','submit','collect','evaluate','compare'))
    args=parser.parse_args()
    funcs={'pack':pack,'bind-operator':bind_operator,'export-source':export_source,'prepare-source':prepare_source,'prepare':prepare,'inspect':check,'upload':upload,
        'submit':submit,'collect':collect,'evaluate':evaluate,'compare':compare}
    print(json.dumps(funcs[args.command](),ensure_ascii=False,indent=2))
