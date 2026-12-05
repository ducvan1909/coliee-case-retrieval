"""AG-only hash attestation of the still-old deployed CPU source mount.

Temporarily warms one CPU container with autoscaler min=1, executes only a
stdlib hash command, restores min=0, and waits for quiescence. No Function input,
model request, deployment, owner/grant/Volume write or receipt mutation occurs.
This is NOT read-only overall: autoscaler overrides and CPU billing are possible.
"""
import argparse
import asyncio
from datetime import datetime,timezone
from hashlib import sha256
from importlib.metadata import version
import json
from math import isfinite
from pathlib import Path,PurePosixPath
import re
import subprocess
import sys
from time import monotonic,sleep
from uuid import uuid4

from pipeline_v2.experiments.cm4_modal_runtime.bundle import write_once
from pipeline_v2.reviews.cm4_account_submission_unknown_20261130.export_checkpoint import require_source_profile,require_source_identity


APP='coliee-cm4-full-runtime-v1'
FUNCTION='fu-jFvyrwfnzo3v2gMypEmJzj'
MANIFEST=Path('cache/cm4-modal-overlay-20261130-account/manifest.json')
MANIFEST_SHA='f1288b9994cdaf82415c1bd7fa005ad3659e3c09ab763f6efdc96844b963c68a'
CUTOVER_START=datetime.fromisoformat('2026-11-30T06:48:33.330+00:00')
OUTPUT=Path('cache/cm4-gen88-cpu-source-probe-20261130')
MARKER='CM4_SOURCE_ATTESTATION_JSON='
EXEC_LIMITS={'stdout':200000,'stderr':64000}
MANUAL_CLEANUP=(
    '.venv/Scripts/python.exe -B -X utf8 -c "import modal; '
    'f=modal.Function.from_name(\'coliee-cm4-full-runtime-v1\',\'execute\',environment_name=\'main\'); '
    'f.hydrate(); assert f.object_id==\'fu-jFvyrwfnzo3v2gMypEmJzj\'; f.update_autoscaler(min_containers=0)"'
)


def pinned_code(path=MANIFEST):
    raw=Path(path).read_bytes()
    if sha256(raw).hexdigest()!=MANIFEST_SHA:raise ValueError('Old manifest pin differs')
    code=json.loads(raw)['code']
    if not isinstance(code,dict)or not code:raise ValueError('Old manifest code inventory missing')
    for name,digest in code.items():
        p=PurePosixPath(name)
        if (not isinstance(name,str)or not name.startswith('pipeline_v2/')or p.as_posix()!=name
                or p.is_absolute()or '..'in p.parts or '\\'in name or ':'in name or p.suffix!='.py'
                or {'reviews','tests','artifacts','.env'}&set(p.parts)
                or not isinstance(digest,str)or not re.fullmatch('[0-9a-f]{64}',digest)):
            raise ValueError('Unsafe old code descriptor')
    return code


def parse_history(rows):
    if not isinstance(rows,list)or not rows:raise ValueError('Deployment history unavailable')
    normalized=[]
    for row in rows:
        if not isinstance(row,dict)or not re.fullmatch(r'v[0-9]+',row.get('version','')):
            raise ValueError('Unexpected deployment history shape')
        stamp=datetime.fromisoformat(row['time_deployed'])
        # CLI metadata rounds to seconds. Reject the entire cutover second too.
        if stamp.tzinfo is None or stamp.astimezone(timezone.utc)>=CUTOVER_START.replace(microsecond=0):
            raise ValueError('CPU deployment changed since cutover or lacks timezone')
        normalized.append({'version':row['version'],'time_deployed':stamp.astimezone(timezone.utc).isoformat()})
    if len({r['version']for r in normalized})!=len(normalized):raise ValueError('Duplicate deployment version')
    return sorted(normalized,key=lambda r:int(r['version'][1:]),reverse=True)


def select_app(rows):
    if not isinstance(rows,list)or any(not isinstance(r,dict)or str(r.get('tasks'))!='0'for r in rows):
        raise ValueError('All apps must be idle with known task counts')
    matches=[r for r in rows if r.get('description')==APP]
    if (len(matches)!=1 or matches[0].get('state')!='deployed'
            or not re.fullmatch(r'ap-[A-Za-z0-9]+',matches[0].get('app_id',''))):
        raise ValueError('Exact deployed CPU app not found')
    return matches[0]['app_id']


def hash_command(paths,nonce):
    # Paths only, not expected hashes: keep Windows argv below its size limit.
    # No runtime imports, file contents, environment values or model payloads.
    return (
        'import hashlib,json,pathlib; '
        f'paths=json.loads({json.dumps(sorted(paths))!r}); nonce={nonce!r}; '
        'base=pathlib.Path("/opt/cm4").resolve(); rows=[]\n'
        'for name in paths:\n'
        ' p=base/name\n'
        ' if not p.is_file() or p.is_symlink() or not p.resolve().is_relative_to(base): raise RuntimeError("Unsafe source path")\n'
        ' if any(parent.is_symlink() for parent in p.parents if parent!=base and parent.is_relative_to(base)): raise RuntimeError("Symlink source ancestor")\n'
        ' h=hashlib.sha256(); size=0\n'
        ' with p.open("rb") as stream:\n'
        '  for block in iter(lambda:stream.read(1048576),b""): h.update(block); size+=len(block)\n'
        ' rows.append({"path":name,"sha256":h.hexdigest(),"bytes":size})\n'
        f'print({MARKER!r}+json.dumps({{"nonce":nonce,"root":str(base),"files":rows}},sort_keys=True))'
    )


def validate_hash_output(stdout,expected,nonce):
    if not isinstance(stdout,str)or len(stdout)>200000:raise ValueError('Unexpected hash output size')
    lines=[line[len(MARKER):]for line in stdout.splitlines()if line.startswith(MARKER)]
    if len(lines)!=1:raise ValueError('Missing or duplicate source attestation record')
    record=json.loads(lines[0])
    if record.get('nonce')!=nonce or record.get('root')!='/opt/cm4' or not isinstance(record.get('files'),list):
        raise ValueError('Hash command identity differs')
    found={}
    for row in record['files']:
        name=row.get('path')
        if (name not in expected or name in found or row.get('sha256')!=expected[name]
                or type(row.get('bytes'))is not int or row['bytes']<0):
            raise ValueError('Old mounted source hash inventory differs')
        found[name]=row
    if set(found)!=set(expected):raise ValueError('Old mounted source inventory incomplete')
    return record


class TrackedExecRouter:
    """Retain bounded raw bytes and detect errors before SDK EOF conversion.

    SDK1.5.3 StreamReader treats ExecTimeoutError as EOF. A process exit code
    alone therefore cannot establish complete stdout/stderr delivery.
    """
    def __init__(self,router):
        self.router=router
        self.buffers={name:bytearray()for name in EXEC_LIMITS}
        self.complete={name:False for name in EXEC_LIMITS}
        self.errors={}

    async def exec_stdio_read(self,task_id,exec_id,file_descriptor,deadline=None):
        from modal_proto import api_pb2
        from contextlib import aclosing
        name='stdout'if file_descriptor==api_pb2.FILE_DESCRIPTOR_STDOUT else'stderr'
        try:
            async with aclosing(self.router.exec_stdio_read(task_id,exec_id,file_descriptor,deadline))as stream:
                async for item in stream:
                    if not isinstance(item.data,bytes)or not item.data:
                        raise ValueError('Invalid exec stream chunk')
                    remaining=EXEC_LIMITS[name]-len(self.buffers[name])
                    self.buffers[name].extend(item.data[:remaining])
                    if len(item.data)>remaining:
                        raise ValueError('Exec stream exceeds capture limit')
                    yield item
            self.complete[name]=True
        except BaseException as exc:
            self.errors[name]=type(exc).__name__
            raise

    async def exec_wait(self,*args):
        try:return await self.router.exec_wait(*args)
        except BaseException as exc:
            self.errors['wait']=type(exc).__name__
            raise


async def sdk_exec_capture(container,command,*,client_factory=None,router_factory=None,timeout_seconds=90):
    """One SDK exec request, concurrently drain real PIPE readers and wait.

    Injectable factories are for offline tests using Modal's real process and
    stream readers with a fake command router. No function/model input exists.
    """
    from modal.client import _Client
    from modal._utils.task_command_router_client import TaskCommandRouterClient
    from modal.container_process import _ContainerProcess
    from modal.stream_type import StreamType
    from modal_proto import task_command_router_pb2 as sr_pb2
    client_factory=client_factory or _Client.from_env
    router_factory=router_factory or TaskCommandRouterClient.init
    started=monotonic();phase='client';error_type=None;tracked=None;exit_code=None;tasks=[]
    exec_id=str(uuid4());submitted=False
    try:
        async def run():
            nonlocal phase,tracked,submitted,exit_code,tasks
            client=await client_factory();phase='router'
            router=await router_factory(client,container)
            tracked=TrackedExecRouter(router);phase='exec_start'
            request=sr_pb2.TaskExecStartRequest(task_id=container,exec_id=exec_id,
                command_args=['python','-I','-S','-B','-c',command],
                stdout_config=sr_pb2.TaskExecStdoutConfig.TASK_EXEC_STDOUT_CONFIG_PIPE,
                stderr_config=sr_pb2.TaskExecStderrConfig.TASK_EXEC_STDERR_CONFIG_PIPE)
            submitted=True  # Start may apply even if its return is lost.
            await router.exec_start(request);phase='drain_and_wait'
            process=_ContainerProcess(exec_id,container,client,command_router_client=tracked,
                stdout=StreamType.PIPE,stderr=StreamType.PIPE,text=False,
                exec_deadline=monotonic()+timeout_seconds)
            async def wait_exit():
                nonlocal exit_code
                exit_code=await process.wait()
            tasks=[asyncio.create_task(process.stdout.read()),asyncio.create_task(process.stderr.read()),
                asyncio.create_task(wait_exit())]
            # Do not return when wait() wins the race against output delivery.
            await asyncio.gather(*tasks)
            phase='captured'
        await asyncio.wait_for(run(),timeout=timeout_seconds)
    except BaseException as exc:
        error_type=type(exc).__name__
    finally:
        for task in tasks:
            if not task.done():task.cancel()
        if tasks:await asyncio.gather(*tasks,return_exceptions=True)
    return {'stdout':bytes(tracked.buffers['stdout'])if tracked else b'',
        'stderr':bytes(tracked.buffers['stderr'])if tracked else b'',
        'exit_code':exit_code,'stream_complete':dict(tracked.complete)if tracked else {'stdout':False,'stderr':False},
        'stream_errors':dict(tracked.errors)if tracked else {},'phase':phase,'error_type':error_type,
        'exec_id':exec_id,'exec_start_attempted':submitted,'elapsed_seconds':monotonic()-started,
        'command_sha256':sha256(command.encode('utf-8')).hexdigest(),'container_id':container,
        'function_inputs_submitted':0,'model_calls_submitted':0}


def persist_exec_capture(output,capture):
    """Persist diagnostics BEFORE accepting exit/stream/attestation contents."""
    if not isinstance(capture,dict):raise ValueError('Structured SDK exec capture required')
    buffers={}
    for name,limit in EXEC_LIMITS.items():
        raw=capture.get(name)
        if not isinstance(raw,bytes)or len(raw)>limit:raise ValueError('Invalid bounded exec capture')
        path=Path(output)/('hash-exec.'+name+'.bin')
        with path.open('xb')as stream:stream.write(raw)
        buffers[name]={'path':path.name,'bytes':len(raw),'sha256':sha256(raw).hexdigest()}
    receipt={k:v for k,v in capture.items()if k not in EXEC_LIMITS}
    receipt.update(streams=buffers,version='cm4-sdk-hash-exec-v1',resend_authorized=False)
    write_once(Path(output)/'hash-exec-receipt.json',receipt)
    if (capture.get('error_type')is not None or capture.get('phase')!='captured'
            or capture.get('stream_complete')!={'stdout':True,'stderr':True}or capture.get('stream_errors')
            or type(capture.get('exit_code'))is not int or capture['exit_code']!=0):
        raise RuntimeError('Hash exec failed or streams incomplete; inspect retained exec receipt')
    return capture['stdout'].decode('utf-8',errors='strict')


class CLIBackend:
    def __init__(self,function):self.function=function

    def cli(self,*args):
        command=[sys.executable,'-B','-X','utf8','-m','modal',*args]
        if sum(len(arg)+3 for arg in command)>30000:raise ValueError('CLI command exceeds conservative argv limit')
        result=subprocess.run(command,capture_output=True,text=True,encoding='utf-8',timeout=90)
        if result.returncode:raise RuntimeError('Modal metadata CLI command failed; output intentionally not dumped')
        return result.stdout

    def apps(self):return json.loads(self.cli('app','list','--env','main','--json'))
    def history(self,app_id):return json.loads(self.cli('app','history',app_id,'--env','main','--json'))
    def containers(self,app_id=None):
        return json.loads(self.cli('container','list','--env','main','--json',*(['--app-id',app_id]if app_id else [])))
    def function_id(self):
        import modal
        current=modal.Function.from_name(APP,'execute',environment_name='main').hydrate()
        self.function.hydrate()
        if self.function.object_id!=current.object_id:raise ValueError('Actuation handle differs from current named CPU function')
        return current.object_id
    def warm(self):self.function.update_autoscaler(min_containers=1)
    def restore(self):self.function.update_autoscaler(min_containers=0)
    def stats(self):
        value=self.function.get_current_stats()
        return {name:getattr(value,name)for name in ('backlog','num_total_runners','num_running_inputs')}
    def exec_hash(self,container,command):
        from modal._utils.async_utils import synchronizer
        return synchronizer.create_blocking(sdk_exec_capture)(container,command)
    def task_info(self,container):
        # Same metadata RPC used by the installed 1.5.3 container CLI.
        from modal.client import _Client
        from modal._utils.async_utils import synchronizer
        from modal_proto import api_pb2
        async def read():
            client=await _Client.from_env()
            value=await client.stub.TaskGetInfo(api_pb2.TaskGetInfoRequest(task_id=container))
            return {'app_id':value.app_id,'container_id':value.info.id,'started_at':value.info.started_at,
                'finished_at':value.info.finished_at}
        # Reuse Modal's managed loop, where its singleton Client/channel lives.
        # A new asyncio.run loop would reuse a channel owned by another loop.
        return synchronizer.create_blocking(read)()


def check_stats(value,*,runners):
    if (not isinstance(value,dict)or any(type(value.get(k))is not int for k in ('backlog','num_total_runners','num_running_inputs'))
            or value['backlog']!=0 or value['num_running_inputs']!=0 or value['num_total_runners']not in runners):
        raise ValueError('CPU function is not exclusively idle with known runner/input counts')
    return value


def probe(output,backend,identity,expected,*,confirmed=False,timeout_seconds=300,clock=monotonic,wait=sleep):
    require_source_identity(identity.get('profile'),identity.get('workspace'),identity.get('environment'),environ={})
    if confirmed is not True:raise ValueError('Explicit exclusive-idle/default-scaler operator confirmation required')
    if type(timeout_seconds)is not int or not 1<=timeout_seconds<=1800:raise ValueError('Invalid CPU probe deadline')
    output=Path(output)
    if output.exists()or output.is_symlink():raise ValueError('Fresh probe output required; never rerun uncertain mutations automatically')
    apps_before=backend.apps();app_id=select_app(apps_before);history=parse_history(backend.history(app_id))
    if backend.containers():raise ValueError('Existing containers prevent exclusive probe')
    if backend.function_id()!=FUNCTION:raise ValueError('CPU Function ID differs')
    stats_before=check_stats(backend.stats(),runners={0})
    output.mkdir(parents=True)
    write_once(output/'metadata-before.json',{'apps':apps_before,'history':history,'function_stats':stats_before,
        'app_id':app_id,'function_id':FUNCTION,'container_count':0})
    write_once(output/'admission.json',{'operation':'warm_old_cpu_and_hash_sources_no_function_inputs',
        'profile':'vanmmm400','workspace':'vanmmm400','environment':'main','app_id':app_id,'function_id':FUNCTION,
        'history_before':history,'function_stats_before':stats_before,'expected_manifest_sha256':MANIFEST_SHA,'expected_code_files':len(expected),
        'operator_confirmed_exclusive_idle_default_scaler':True,'original_min_containers_confirmed':0,
        'temporary_min_containers':1,'model_calls_submitted':0,'function_inputs_submitted':0,
        'manual_cleanup_command_if_process_is_killed':MANUAL_CLEANUP,
        'read_only_overall':False,'cpu_container_can_start_and_bill':True,'billing_known':False,
        'owner_grant_volume_writes':0,'resend_authorized':False})
    attempted=False;failure=None;cleanup_error=None;quiescent=False;record=None;container=None
    restore_completed=False;cleanup_phase=None
    stats_during=stats_after=None
    try:
        attempted=True  # RPC may apply even if its return is lost.
        backend.warm()
        deadline=clock()+timeout_seconds
        while True:
            tasks=backend.containers(app_id)
            if not isinstance(tasks,list)or len(tasks)>1:raise ValueError('Unexpected CPU container inventory')
            if tasks:
                task=tasks[0];container=task.get('container_id')
                if (task.get('app_id')!=app_id or task.get('app_name')!=APP
                        or not isinstance(container,str)or not re.fullmatch(r'ta-[A-Za-z0-9]+',container)):
                    raise ValueError('CPU container identity differs')
                info=backend.task_info(container)
                if (not isinstance(info,dict)or info.get('app_id')!=app_id or info.get('container_id')!=container
                        or type(info.get('finished_at'))not in (int,float)or not isfinite(info['finished_at'])or info['finished_at']!=0
                        or type(info.get('started_at'))not in (int,float)or not isfinite(info['started_at'])or info['started_at']<0):
                    raise ValueError('CPU container task metadata differs or is terminal')
                if info['started_at']>0:
                    write_once(output/'cpu-task-info.json',info)
                    break
            if clock()>=deadline:raise TimeoutError('CPU hash probe container did not become ready')
            wait(2)
        if parse_history(backend.history(app_id))!=history:raise ValueError('Deployment changed before source hash command')
        if backend.function_id()!=FUNCTION:raise ValueError('CPU Function ID changed')
        stats_during=check_stats(backend.stats(),runners={1})
        nonce=uuid4().hex
        capture=backend.exec_hash(container,hash_command(expected,nonce))
        stdout=persist_exec_capture(output,capture)
        record=validate_hash_output(stdout,expected,nonce)
        write_once(output/'mounted-source-hashes.json',record)
        if parse_history(backend.history(app_id))!=history:raise ValueError('Deployment changed during source hash command')
        if backend.function_id()!=FUNCTION:raise ValueError('CPU Function ID changed')
        check_stats(backend.stats(),runners={1})
    except BaseException as exc:
        failure=exc
    finally:
        if attempted:
            try:
                cleanup_phase='restore_autoscaler'
                backend.restore()
                restore_completed=True;cleanup_phase='wait_for_quiescence'
                deadline=clock()+60
                while True:
                    tasks=backend.containers(app_id)
                    if not isinstance(tasks,list):raise ValueError('Unexpected cleanup container inventory')
                    stats_after=backend.stats()
                    check_stats(stats_after,runners={0,1})
                    if not tasks and stats_after['num_total_runners']==0:quiescent=True;break
                    if clock()>=deadline:break
                    wait(2)
                cleanup_phase='verify_final_metadata'
                history_after=parse_history(backend.history(app_id))
                if history_after!=history:raise ValueError('Deployment changed during cleanup')
                apps_after=backend.apps()
                if select_app(apps_after)!=app_id:raise ValueError('CPU app identity changed during cleanup')
                if backend.function_id()!=FUNCTION:raise ValueError('CPU function changed during cleanup')
                write_once(output/'metadata-after.json',{'apps':apps_after,'history':history_after,
                    'function_stats':stats_after,'app_id':app_id,'function_id':FUNCTION,'quiescent':quiescent})
            except BaseException as exc:cleanup_error=type(exc).__name__
            write_once(output/'cleanup.json',{'autoscaler_min_zero_restored':restore_completed,
                'cleanup_error_type':cleanup_error,'cleanup_phase':cleanup_phase,'cpu_container_quiescence_confirmed':quiescent,
                'function_stats_after':stats_after,
                'manual_cleanup_command':MANUAL_CLEANUP if cleanup_error or not quiescent else None,
                'do_not_cancel_or_submit_function_inputs':True,'model_calls_submitted':0})
    if failure is not None or cleanup_error or not quiescent:
        write_once(output/'failure.json',{'status':'CPU_SOURCE_PROBE_FAILED_NO_RESEND_AUTHORITY',
            'error_type':type(failure).__name__ if failure else 'CleanupNotConfirmed',
            'cleanup_error_type':cleanup_error,'autoscaler_min_zero_restored':restore_completed,
            'autoscaler_cleanup_and_quiescence_confirmed':restore_completed and cleanup_error is None and quiescent,
            'hash_exec_receipt_present':(output/'hash-exec-receipt.json').is_file(),
            'model_calls_submitted':0,'function_inputs_submitted':0,'billing_known':False,'resend_authorized':False})
        if failure is not None:raise failure
        raise RuntimeError('CPU probe cleanup/quiescence unconfirmed; inspect cleanup receipt')
    result={'status':'ATTESTED_OLD_DEPLOYMENT_MOUNTED_SOURCE_ONLY_NOT_RECONCILED',
        'app_id':app_id,'function_id':FUNCTION,'container_id':container,'deployment_history':history,
        'history_verified_before_and_after':True,
        'expected_manifest_sha256':MANIFEST_SHA,'verified_code_files':len(record['files']),
        'function_stats_before':stats_before,'function_stats_during':stats_during,'function_stats_after':stats_after,
        'source_hash_record_sha256':sha256((output/'mounted-source-hashes.json').read_bytes()).hexdigest(),
        'hash_exec_receipt_sha256':sha256((output/'hash-exec-receipt.json').read_bytes()).hexdigest(),
        'autoscaler_min_zero_restored':True,'cpu_container_quiescence_confirmed':True,
        'temporary_autoscaler_mutation':True,'read_only_overall':False,'cpu_container_can_start_and_bill':True,
        'model_calls_submitted':0,'function_inputs_submitted':0,'billing_known':False,
        'owner_grant_volume_writes':0,'old_unknown_receipt_mutated':False,'resend_authorized':False}
    write_once(output/'result.json',result)
    return result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,default=OUTPUT)
    parser.add_argument('--timeout-seconds',type=int,default=300)
    parser.add_argument('--confirm-idle-exclusive-default-scaler',action='store_true')
    args=parser.parse_args()
    if not args.confirm_idle_exclusive_default_scaler:parser.error('Require explicit operator confirmation flag; read AG_RUN first')
    if version('modal')!='1.5.3':raise ValueError('This metadata probe is pinned to Modal SDK1.5.3')
    expected=pinned_code();profile=require_source_profile()
    import modal
    identity=require_source_identity(profile,modal.Workspace.from_context().hydrate().name,
        modal.environments.Environment.from_name('main').hydrate().name)
    backend=CLIBackend(modal.Function.from_name(APP,'execute',environment_name='main'))
    print(json.dumps(probe(args.output,backend,identity,expected,confirmed=True,timeout_seconds=args.timeout_seconds),indent=2))


if __name__=='__main__':main()
