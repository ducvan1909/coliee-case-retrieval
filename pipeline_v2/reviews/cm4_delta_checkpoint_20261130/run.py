"""Fresh delta namespace; preserve the earlier prepared full-checkpoint plan."""
import argparse
import json
from pathlib import Path
from pipeline_v2.reviews.cm4_pre_effect_continuation_20261130 import run as previous
from pipeline_v2.experiments.cm4_modal_runtime.bundle import read_json,write_once
from pipeline_v2.deployments.modal_cm4_runtime.delta_rehearsal_service import RUN as REHEARSAL_RUN

ROOT=Path(__file__).resolve().parents[3]
RUN=ROOT/'cache/cm4-delta-run-20261130-final'
BUNDLE=ROOT/'cache/cm4-modal-overlay-20261130-delta-final'


def rehearse():
    plan,_=previous.check(RUN)
    for index,item in enumerate(plan['upload_items'],1):
        if read_json(RUN/f'upload-result-{index:03d}.json')['item']!=item:raise RuntimeError('Upload incomplete')
    directory=RUN/'cpu-rehearsal'
    if directory.exists():raise RuntimeError('CPU rehearsal already admitted; collect same call')
    modal=previous.client();owners=modal.Dict.from_name('coliee-cm4-runtime-owners-v1',environment_name='main')
    if owners.get('global-cpu-owner')is not None:raise RuntimeError('CPU owner held')
    function=modal.Function.from_name('coliee-cm4-full-runtime-v1','execute',environment_name='main').hydrate()
    if function.object_id!='fu-jFvyrwfnzo3v2gMypEmJzj':raise RuntimeError('CPU endpoint changed')
    stats=function.get_current_stats()
    if stats.backlog or stats.num_running_inputs or stats.num_total_runners:raise RuntimeError('CPU must be idle')
    write_once(directory/'admission.json',{'bundle_id':plan['bundle_id'],'run_id':REHEARSAL_RUN,
        'stage':'delta-rehearsal','new_model_calls_authorized':0,'spawn_outcome':'unknown_until_call_id_saved'})
    call=function.spawn(plan['bundle_id'],REHEARSAL_RUN,'delta-rehearsal')
    value={'call_id':call.object_id,'run_id':REHEARSAL_RUN,'bundle_id':plan['bundle_id'],'stage':'delta-rehearsal'}
    write_once(directory/'submission.json',value);return value


def collect_rehearsal():
    directory=RUN/'cpu-rehearsal'
    if (directory/'result.json').exists():return read_json(directory/'result.json')
    plan,_=previous.check(RUN);submission=read_json(directory/'submission.json')
    if submission['run_id']!=REHEARSAL_RUN or submission['bundle_id']!=plan['bundle_id']:raise ValueError('Foreign rehearsal call')
    modal=previous.client()
    from pipeline_v2.agent_harness.modal_qwen import ModalQwenTransport
    receipt={'request_id':REHEARSAL_RUN,'call_id':submission['call_id']}
    try:value=ModalQwenTransport._wait_for_result(modal.FunctionCall.from_id(submission['call_id']),receipt,component='delta_cpu_only')
    except BaseException as exc:
        ordinal=len(list(directory.glob('collect-failure-*.json')))+1
        write_once(directory/f'collect-failure-{ordinal:03d}.json',{'error_type':type(exc).__name__,'receipt':receipt,'resend_authorized':False})
        raise
    result={'receipt':receipt,'result':value};write_once(directory/'result.json',result);return result


def submit():
    gate=read_json(RUN/'cpu-rehearsal/result.json')['result']
    plan,_=previous.check(RUN)
    if (gate.get('status')!='PASS_CPU_DELTA_PERSIST_RESTORE_ACTUAL1696_EVENTS'or gate.get('events')!=1696
            or gate.get('new_model_calls')!=0 or gate.get('raw_rows_exact')is not True
            or gate.get('bundle_id')!=plan['bundle_id']or gate.get('run_id')!=REHEARSAL_RUN
            or gate.get('source_generation_sha256')!=previous.pre_effect.GEN
            or len(gate.get('checkpoints',[]))!=4
            or any(row.get('metrics',{}).get('sqlite_backup_bytes')!=0 for row in gate['checkpoints'][1:])):
        raise RuntimeError('CPU delta restore gate not passed')
    return previous.submit(RUN)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command',choices=['prepare','inspect','upload','rehearse','collect-rehearsal','submit','collect'])
    args=parser.parse_args()
    if args.command=='prepare':result=previous.prepare(RUN,BUNDLE,config_relative='cm4-delta-20261130-01.json')
    elif args.command=='inspect':result=previous.check(RUN)[0]
    elif args.command=='rehearse':result=rehearse()
    elif args.command=='collect-rehearsal':result=collect_rehearsal()
    elif args.command=='submit':result=submit()
    else:result=getattr(previous,args.command)(RUN)
    print(json.dumps(result,ensure_ascii=False,indent=2))
