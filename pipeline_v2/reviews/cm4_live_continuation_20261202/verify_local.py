"""Verify the real paid checkpoint without starting a provider or creating a launch.

The output deliberately records the unresolved request rather than authorizing
an operator to submit a new call. Test-only call IDs cannot enter this artifact.
"""
from pathlib import Path
import json
import socket
import sys
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT))
from pipeline_v2.agent_harness.contracts import HarnessError,fingerprint
from pipeline_v2.experiments.cm4_modal_runtime import live_checkpoint as core
from pipeline_v2.experiments.cm4_modal_runtime.bundle import digest,read_json,write_once
from pipeline_v2.deployments.modal_cm4_runtime.delta_checkpoints import DeltaCheckpoints

HOME=ROOT/'cache/b412'
HERE=Path(__file__).resolve().parent
TIP={'ordinal':412,'sha256':'5582bbdfb85905e751feb5e3ca9d812a5f2ad40603035196ee542e9ce78c44a7'}


def main():
    export=read_json(HOME/'export.json');inventory=read_json(HOME/'inventory.json')
    if export['tip']!=TIP or inventory['tip']!=TIP:raise AssertionError('Sealed source tip changed')
    for sha,size in inventory['blobs'].items():
        path=HOME/'checkpoint/blobs'/sha
        if path.stat().st_size!=size or digest(path)!=sha:raise AssertionError('Exported blob differs')
    if len(inventory['blobs'])!=1716 or sum(inventory['blobs'].values())!=90147503:
        raise AssertionError('Source closure differs')
    previous=None
    for number in range(1,413):
        path=HOME/'checkpoint/generations'/f'{number:020d}.json'
        sha=digest(path);row=read_json(path)
        if (path.with_suffix('.sha256').read_text().strip()!=sha
                or row['ordinal']!=number or row['parent_sha256']!=previous
                or row['binding']!={'bundle_sha256':core.SOURCE_BUNDLE,'run_id':core.SOURCE_RUN}):
            raise AssertionError('Generation chain differs')
        previous=sha
    if previous!=TIP['sha256']:raise AssertionError('Final generation seal differs')
    cp=DeltaCheckpoints(HOME/'checkpoint',{'work':HOME/'restored/work','m3_runtime':HOME/'restored/m3'},
        lambda:(_ for _ in ()).throw(AssertionError('Source writes forbidden')),
        {'bundle_sha256':core.SOURCE_BUNDLE,'run_id':core.SOURCE_RUN})
    latest=cp.latest()
    if {k:latest[k]for k in('ordinal','sha256')}!=TIP:raise AssertionError('Materialized tip differs')
    for name,row in latest['materialized']['files'].items():
        if name in latest['materialized']['stores']:continue
        path=HOME/'restored'/('work'if name.startswith('work/')else'm3')/name.split('/',1)[1]
        if path.stat().st_size!=row['bytes']or digest(path)!=row['sha256']:
            raise AssertionError('Restored source file differs from sealed head: '+name)
    def prohibit(*args,**kwargs):raise AssertionError('Network/provider forbidden during local verification')
    with patch.object(socket.socket,'connect',prohibit),patch.object(socket.socket,'connect_ex',prohibit):
        proof=core.audit_source(ROOT,HOME/'restored/work',HOME/'restored/m3',HOME/'source-manifest.json')
        baseline=read_json(HOME/'context-audit.json')
        if (fingerprint(proof['events'])!=baseline['event_prefix_sha256']
                or fingerprint(proof['context'])!=baseline['context_sha256']
                or proof['usage']!=baseline['controller_usage']
                or proof['helper_usage']!=baseline['source_helper_usage']):
            raise AssertionError('Replay differs from original source audit')
        try:core._resolution(proof,None)
        except HarnessError as exc:
            if 'missing provider call ID'not in str(exc):raise
            gate=str(exc)
        else:raise AssertionError('Actual missing-ID source unexpectedly passed launch gate')
    usage=proof['usage'];helpers=proof['helper_usage'];admission=proof['state'].in_flight
    result={'status':'VERIFIED_SOURCE_LAUNCH_BLOCKED','source_tip':TIP,
        'source_run_id':core.SOURCE_RUN,'source_manifest_sha256':core.SOURCE_BUNDLE,
        'event_prefix_sha256':fingerprint(proof['events']),'event_count':len(proof['events']),
        'source_context_sha256':fingerprint(proof['context']),'controller_usage':usage,
        'helper_usage':helpers,'unresolved_effects':proof['unresolved'],
        'unknown_request':{'request_id':admission['request_id'],
            'reserved_input_tokens':admission['admitted_input_tokens'],
            'reserved_output_tokens':admission['output_token_cap']},
        'remaining_controller_requests':1109-usage['requests'],
        'remaining_helper_requests':{'embedding':23-helpers['embedding']['physical_requests'],
            'reranker':24-helpers['reranker']['physical_requests']},
        'known_cost_floor':{'input_tokens':usage['reported_input_tokens']+sum(
            row['known_input_tokens']for row in helpers.values()),
            'output_tokens':usage['reported_output_tokens']+sum(row['known_output_tokens']for row in helpers.values())},
        'gate':gate,'launch_config_created':False,'bundle_created':False,
        'allowance_reset':False,'new_provider_calls':0,'remote_mutations':0,
        'network_connections_prohibited':True}
    output=HERE/'actual_source_gate.json'
    if output.exists():
        if read_json(output)!=result:raise AssertionError('Previous verification differs; preserve evidence')
    else:write_once(output,result)
    print(json.dumps({k:result[k]for k in('status','event_count','remaining_controller_requests',
        'remaining_helper_requests','known_cost_floor','unknown_request','new_provider_calls')},indent=2))


if __name__=='__main__':main()
