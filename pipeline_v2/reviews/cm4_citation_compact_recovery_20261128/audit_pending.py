"""Local immutable-binding audit; no remote get/cancel/deploy/inference."""
from hashlib import sha256
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[3]
OUT=Path(__file__).resolve().parent
RUN=ROOT/'cache/cjson1'
REPORT=Path('G:/CodexData/codex-home/attachments/9d7f18a9-7087-4646-9e08-f38fa7d8df83/Pasted text.txt')

def read(p):return json.loads(p.read_bytes())
def digest(p):return sha256(p.read_bytes()).hexdigest()
def inventory(p):return {str(f.relative_to(p)):digest(f) for f in p.rglob('*') if f.is_file()}

def main():
    before=inventory(RUN)
    for name in ('plan.json','admission.json','submission.json'):
        assert read(RUN/(name+'.sha256.json'))=={'sha256':digest(RUN/name)}
    plan,admission,submission=(read(RUN/name) for name in ('plan.json','admission.json','submission.json'))
    assert plan['request_id']==admission['request_id']==submission['request_id']
    assert submission['call_id']=='fc-01M8H3KVPRSZEG12P8R2K9T0R9'
    for path,h in plan['pins'].items():assert digest(Path(path))==h,path
    for name,h in plan['files'].items():assert digest(RUN/name)==h,name
    assert admission['input_tokens']==6717 and admission['output_cap']==1024
    present={name:(RUN/name).exists() for name in ('result.json','raw_provider_result.json','raw_text.txt','exclusive.lock')}
    histories=[('cache/p3c3','cm4_citation_p3_actual_20261128'),('cache/t68p1','cm4_citation_t68_probe_actual_20261128'),('cache/c3c1','cm4_citation_continuation_actual_20261128')]
    for directory,review in histories:assert inventory(ROOT/directory)==read(ROOT/'pipeline_v2/reviews'/review/'run_hashes.json')
    assert before==inventory(RUN)
    result={'status':'LOCAL_PENDING_BINDINGS_VERIFIED','call_id':submission['call_id'],'request_id':plan['request_id'],
        'observed_files':present,'remote_status':'not_queried_by_Codex',
        'ag_report_path':str(REPORT),'ag_report_sha256':digest(REPORT),
        'reported_remote_failure':'ModuleNotFoundError app before modal.enter; CLI file-mode module mismatch',
        'cancellation_requested_by_Codex':False,'cancel_api_acknowledged':False,
        'provider_cost':{'input_tokens':None,'output_tokens':None,'latency_ms':None},
        'charged_controller_reservations':1,'reserved_input_tokens':6717,'reserved_output_tokens':1024,
        'remaining_original_controller_reservations':61,'namespace_unchanged_during_audit':True,
        'historical_namespaces_unchanged':True,'new_provider_calls':0,
        'limits':'Local files and user-supplied Modal logs only. Pending/error/cancellation/usage cannot be inferred from elapsed time or no live container.'}
    (OUT/'pending_audit.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    (OUT/'pending_inventory.json').write_text(json.dumps(before,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'status':result['status'],'observed_files':present,'remaining_reservations':61,'new_provider_calls':0}))

if __name__=='__main__':main()
