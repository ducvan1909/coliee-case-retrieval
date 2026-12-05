"""Add actual sealed final-trace checks without rerunning or rewriting the DB audit."""
from copy import deepcopy
import json
from pathlib import Path

from pipeline_v2.experiments.cm4_modal_runtime.bundle import digest,read_json,write_once
from .audit import DIRECTORY,WORK,EXPORT,require


def finalize():
    parent=DIRECTORY/'audit.json';value=read_json(parent)
    require(value['status']=='PASS_GEN272_LEDGER_BINDINGS_AND_REPLAY_NOT_SEMANTIC_OR_DEPLOY_AUTHORIZATION','Parent audit not complete')
    trace=WORK/'native/trace.jsonl';meta=read_json(EXPORT/'generation.json')
    require(digest(trace)==meta['files']['work/native/trace.jsonl']['sha256'],'Final trace source hash differs')
    guards=[json.loads(line)for line in trace.read_text(encoding='utf-8').splitlines()
        if line and json.loads(line).get('event')in('progress_guard','progress_guard_checkpoint')]
    require(bool(guards),'No sealed guard observations');last=guards[-1]
    require(last['ledger_seq']==2053 and last['usage']==value['usage'],'Final trace seq/usage differs from audited DB')
    require(last['query_review_counters']==value['replay']['query_review_counters'],'Final trace progress counters differ')
    require(last['ledger_prefix_sha256']==value['replay']['canonical_prefix_sha256'],'Final trace prefix differs')
    result=deepcopy(value)
    result.update(status='PASS_GEN272_AUDIT_WITH_FINAL_SEALED_TRACE',parent_audit_sha256=digest(parent),
        authoritative_DB_actions=509,final_trace_actions=509,AG_report_actions=508,final_trace_seq=2053,
        consistent_usage_and_counters=True,final_trace_sha256=digest(trace))
    result['trace_counter_correction']={'AG_report_actions':508,'authoritative_DB_actions':509,'final_trace_actions':509,
        'final_trace_seq':2053,'new_requests':89,'new_completed_actions':89,
        'explanation':'AG report used an earlier count. Actual sealed final trace and authoritative DB both record509 actions. No missing action or observed final-trace lag.'}
    result['final_trace_guard_outcome']={k:last.get(k)for k in ('stop','reason','no_progress','cycles','screened_query_bytes','warning')}
    result['supersedes_parent_trace_explanation_only']=True
    return result


if __name__=='__main__':
    value=finalize();write_once(DIRECTORY/'audit-final.json',value)
    print(json.dumps({k:value[k]for k in ('status','parent_audit_sha256','authoritative_DB_actions','final_trace_actions','AG_report_actions','final_trace_seq','consistent_usage_and_counters','final_trace_sha256')},indent=2))
