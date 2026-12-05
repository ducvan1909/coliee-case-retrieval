"""Real gen145/Engine recovery using old bundled proxy and actual lazy SDK handle.

Reuses the recorded Engine gate setup, replacing its same-call resolver with the
real installed Modal handle (get mocked, network forbidden). No inference.
"""
from hashlib import sha256
from pathlib import Path
from types import ModuleType
from unittest.mock import patch
import importlib.util
import json
import sys
import tarfile

ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT))
from pipeline_v2.deployments.modal_cm4_runtime.delta_checkpoints import DeltaCheckpoints
from pipeline_v2.deployments.modal_cm4_runtime.modal_call_bootstrap import KnownCall
from pipeline_v2.experiments.cm4_modal_runtime.bundle import read_json,write_once
from pipeline_v2.experiments.cm4_modal_runtime import paid_adoption as core


def main():
    home=ROOT/'cache/r145';work=home/'restored/work';m3=home/'restored/m3'
    cp=DeltaCheckpoints(home/'checkpoint',{'work':work,'m3_runtime':m3},lambda:None,
        {'bundle_sha256':core.EXECUTION_MANIFEST,'run_id':core.RUN})
    if not work.exists():cp.restore()
    assert {k:cp.latest()[k]for k in('ordinal','sha256')}==read_json(home/'repair.json')['source_tip']
    reference=read_json(ROOT/'cache/r142/adoption-snapshot.json')
    core.audit_restored(work,m3,core.build_contract(reference,read_json(ROOT/'cache/r142/source-config.json')),initial=False)
    from pipeline_v2.agent_harness.ledger import Ledger,RunState
    usage=RunState(Ledger(work/'native/session').read()).usage()
    assert usage==reference['source_usage']
    source=ROOT/'cache/cm4-prepared/d70f011579431138b3a0f56b-887cc9818145/bundle'
    manifest=read_json(source/'manifest.json')
    names=['pipeline_v2/experiments/cm4_modal_runtime/'+name+'.py'for name in('effects','worker_restart')]
    code={}
    with tarfile.open(source/'overlay.tar','r')as archive:
        for name in names:
            code[name]=archive.extractfile(name).read()
            assert sha256(code[name]).hexdigest()==manifest['code'][name]
    effects=ModuleType('pipeline_v2.experiments.cm4_modal_runtime._old_effects')
    effects.__package__='pipeline_v2.experiments.cm4_modal_runtime'
    exec(compile(code[names[0]],names[0],'exec'),effects.__dict__)
    restart=ModuleType('pipeline_v2.experiments.cm4_modal_runtime._old_restart')
    restart.__package__=effects.__package__
    exec(compile(code[names[1]],names[1],'exec'),restart.__dict__)
    restart.CallProxy=effects.CallProxy
    spec=importlib.util.spec_from_file_location('_previous_gate',Path(__file__).with_name('verify_paid_recovery.py'))
    gate=importlib.util.module_from_spec(spec);spec.loader.exec_module(gate)
    gate.HOME=home
    import modal
    call_id=reference['paid_request']['call_id']
    lazy=modal.FunctionCall.from_id(call_id)
    try:lazy.object_id
    except AttributeError:pass
    else:raise AssertionError('Expected actual SDK lazy handle')
    raw=read_json(ROOT/'cache/r142/paid-provider-result.json')
    recovered=restart.recover_controller
    calls=[]
    def recover(*args,**kwargs):
        kwargs['resolve_call']=lambda saved:KnownCall(modal.FunctionCall.from_id(saved),saved)
        return recovered(*args,**kwargs)
    def save(path,value):
        assert Path(path).name=='actual_paid_recovery.json'
        value.update(status='PASS_ACTUAL145_OLD_PROXY_LAZY_SDK_REAL_ENGINE',
            sdk_version=modal.__version__,old_execution_modules_verified=True,
            lazy_sdk_gets=len(calls),bridge='KnownCall SDK wrapper; unchanged old proxy/recover code')
        path=Path(__file__).with_name('actual_repair_recovery.json')
        if path.exists():assert read_json(path)==value
        else:write_once(path,value)
    def get(*args,**kwargs):calls.append(call_id);return raw
    # The previous gate reads two HOME artifacts and copies work into a temporary
    # directory. These references describe the read-only gen145 export.
    for name,value in(('export.json',{'tip':read_json(home/'repair.json')['source_tip']}),
                       ('paid-provider-result.json',raw)):
        if not(home/name).exists():write_once(home/name,value)
    with patch.object(gate.worker_restart,'recover_controller',side_effect=recover),\
            patch.object(gate,'write_once',side_effect=save),\
            patch.object(modal.FunctionCall,'get',side_effect=get):
        gate.main()
    assert len(calls)==1
    print(json.dumps({'status':'PASS_ACTUAL145_OLD_PROXY_LAZY_SDK_REAL_ENGINE',
        'old_code_hashes_match':True,'new_provider_calls':0,'remote_mutations':0},indent=2))


if __name__=='__main__':main()
