"""Replay the unchanged paid prefix after adding a new ledger event type."""
from pathlib import Path
import json
import sys

ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT))
from pipeline_v2.agent_harness.contracts import fingerprint
from pipeline_v2.agent_harness.ledger import Ledger,RunState
from pipeline_v2.experiments.context_manager_v2.runtime_snapshot import RuntimeSnapshot
from pipeline_v2.experiments.cm4_modal_runtime.bundle import digest,read_json,write_once


def main():
    home=ROOT/'cache/b412';ledger=Ledger(home/'restored/work/native/session')
    baseline=read_json(home/'context-audit.json');events=ledger.read();state=RunState(events)
    runtime=RuntimeSnapshot(ledger).sync()
    for actual,expected in ((fingerprint(events),baseline['event_prefix_sha256']),
            (fingerprint(state.snapshot()),baseline['state_snapshot_sha256']),
            (fingerprint(runtime.context),baseline['context_sha256']),
            (state.usage(),baseline['controller_usage'])):
        if actual!=expected:raise AssertionError('Original paid replay changed')
    name='pipeline_v2/agent_harness/ledger.py'
    value={'status':'PASS_UNCHANGED_SOURCE_REPLAY','source_events':len(events),
        'source_prefix_sha256':fingerprint(events),'source_context_sha256':fingerprint(runtime.context),
        'state_snapshot_sha256':fingerprint(state.snapshot()),'source_usage':state.usage(),
        'mechanical_bridge':{'path':name,'source_sha256':read_json(home/'source-manifest.json')['code'][name],
            'current_sha256':digest(ROOT/name)},'new_provider_calls':0,'source_event_edits':0}
    output=Path(__file__).resolve().parent/('ledger_bridge_'+digest(ROOT/name)[:12]+'.json')
    if output.exists():
        if read_json(output)!=value:raise AssertionError('Previous replay proof changed')
    else:write_once(output,value)
    print(json.dumps({'status':value['status'],'source_events':len(events),'proof':str(output)},indent=2))


if __name__=='__main__':main()
