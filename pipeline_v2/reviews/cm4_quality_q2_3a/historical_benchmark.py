"""Read-only 704-attempt local token counterfactual; never an Engine replay.

The strict adapter is tested separately and keeps legacy missing-proof requests
at PROFILE_NONE. Here only validated frozen source-bound hints are appended to
copies of historical messages, preserving their instructions/schema/evidence.
"""
import argparse
from collections import Counter, defaultdict
from copy import deepcopy
import csv
from hashlib import sha256
import json
from pathlib import Path
import statistics
import sys
from time import perf_counter, process_time

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
sys.path.insert(0,str(ROOT))
from pipeline_v2.agent_harness.contracts import encode, fingerprint
from pipeline_v2.agent_harness.modal_qwen import ModalQwenTransport, PAYLOAD_HEADER
from pipeline_v2.experiments.context_manager_v2.case_identity_profile import build_profile
from pipeline_v2.reviews.cm4_quality_q2_3a.prototype import (
    SourceBinding, SelectionContext, project_profile, render, shared_context,
    VARIANTS, PROFILE_NONE, PROFILE_SELECTIVE)

FORMATS=('COMPACT_JSON','LABELLED_TEXT','SINGLE_LINE','SHARED_QUERY_CONTEXT')

def percentile(values,p):
    values=sorted(values)
    if not values:return None
    x=(len(values)-1)*p;lo=int(x);hi=min(lo+1,len(values)-1)
    return values[lo]+(values[hi]-values[lo])*(x-lo)

def writecsv(path,rows):
    with path.open('w',encoding='utf-8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
        w.writeheader();w.writerows(rows)

def local_transport(main_root):
    config_path=ROOT/'pipeline_v2/configs/models/controller-qwen38-openrouter.json'
    profile=json.loads(config_path.read_text(encoding='utf-8'))
    profile.pop('transport',None)
    assets=main_root/profile['tokenizer_dir']
    def forbidden():raise AssertionError('Network/inference forbidden')
    return ModalQwenTransport(assets,model_profile=profile,remote_factory=forbidden),profile

def section_for(dtos,format):
    shared=shared_context(dtos.get('query case'),dtos.get('candidate case'))
    if not shared:return None
    if format in ('COMPACT_JSON','SHARED_QUERY_CONTEXT'):return shared
    parts=[render(dto,'labelled' if format=='LABELLED_TEXT' else 'summary')
           for dto in (dtos.get('query case'),dtos.get('candidate case')) if dto is not None]
    notice=shared.get('notice','Identity observations only; open required evidence; no verdict or evidence authority.')
    return notice+'\n'+'\n'.join(parts)

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--main-root',type=Path,required=True)
    args=ap.parse_args()
    tracked_code=[HERE/'prototype.py',Path(__file__).resolve(),
                  ROOT/'pipeline_v2/experiments/context_manager_v2/case_identity_profile.py']
    start_hashes={str(p.relative_to(ROOT)).replace('\\','/'):sha256(p.read_bytes()).hexdigest() for p in tracked_code}
    transport,profile_config=local_transport(args.main_root)
    locator=ROOT/'pipeline_v2/reviews/cm4_quality_q1/ROUTING.csv'
    with locator.open(encoding='utf-8',newline='') as f:
        attempts=[r for r in csv.DictReader(f) if r['cohort'].startswith('E1_')]
    if len(attempts)!=704:raise ValueError('Expected fixed historical 704 attempts')
    cache={};groups=defaultdict(list);accounting=[];preservation=[];failures=Counter()
    details_path=HERE/'HISTORICAL_DETAIL.jsonl'
    with details_path.open('w',encoding='utf-8') as detail:
        for number,row in enumerate(attempts,1):
            status='BOUND_FROZEN_WIRE';reason='';wire=None;dtos_inputs=[]
            projection_cpu=projection_wall=0
            try:
                path=Path(row['source_attempt']);mpath=Path(row['source_manifest'])
                attempt=json.loads(path.read_bytes());manifest=json.loads(mpath.read_bytes())
                body=attempt['body'];prompt=body['messages'][0]['content']
                instructions,literal=prompt.split(PAYLOAD_HEADER,1);wire=json.loads(literal)
                spec=manifest['cm_prompt_spec'];schema=manifest['schema']
                if attempt['request_id']!=row['request_id'] or manifest['request_id']!=row['request_id']:
                    raise ValueError('request_id_mismatch')
                if sha256(literal.encode()).hexdigest()!=manifest['payload_sha256']:
                    raise ValueError('literal_payload_hash_mismatch')
                if (spec['instructions']!=instructions or sha256(instructions.encode()).hexdigest()!=spec['instructions_sha256']
                        or fingerprint(schema)!=manifest['schema_sha256']
                        or body['response_format']['json_schema']['schema']!=schema):
                    raise ValueError('instructions_or_schema_mismatch')
                baseline_tokens=transport._count_prompt(prompt)
                if baseline_tokens!=spec['input_tokens']:
                    raise ValueError('historical_tokenizer_count_mismatch')
                active=wire.get('m6',{}).get('cm_context',{}).get('candidate_id')
                for role,cid in (('query case',row['query_case']),('candidate case',active)):
                    if not cid:continue
                    if role=='query case' and wire.get('query_id')!=cid:continue
                    hashes={r['source_hash'] for r in manifest['excerpts'] if r.get('case_id')==cid and r.get('source_hash')}
                    if len(hashes)!=1:continue
                    digest=next(iter(hashes));key=(cid,role,digest)
                    if key not in cache:
                        raw=(args.main_root/'data/task1_train_files_2026/cases'/cid).read_bytes()
                        if sha256(raw).hexdigest()!=digest:raise ValueError('raw_source_hash_mismatch')
                        version='historical-content-v1:'+digest
                        host=build_profile(cid,role,version,digest,raw)
                        cache[key]=(host,raw,SourceBinding(cid,role,version,digest))
                    dtos_inputs.append(cache[key])
                if not dtos_inputs:reason='no_complete_raw_source_binding'
                schema_only=len(transport._tokenizer.encode(json.dumps(schema,ensure_ascii=False,separators=(',',':')),add_special_tokens=False).ids)
                instruction_only=len(transport._tokenizer.encode(instructions,add_special_tokens=False).ids)
                base_body_hash=sha256(json.dumps(body,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()).hexdigest()
            except (OSError,ValueError,KeyError,TypeError) as exc:
                status='UNKNOWN';reason=str(exc);failures[reason]+=1
            accounting.append(dict(cohort=row['cohort'],request_id=row['request_id'],attempt=row['attempt'],
                call_id=row['call_id'],physical_status=row['physical_status'],binding_status=status,reason=reason,
                reported_input_tokens=row['input_tokens'],reported_output_tokens=row['output_tokens'],
                historical_usage_unknown=int(not row['input_tokens']),
                source_attempt=row['source_attempt'],source_manifest=row['source_manifest']))
            for variant in VARIANTS:
                c,w=process_time(),perf_counter();dtos={}
                if status!='UNKNOWN':
                    for host,raw,binding in dtos_inputs:
                        # Missing selective signals fall back to explicit; no
                        # gold/verdict/value matching is consulted.
                        p=project_profile(host,raw,binding,variant,selection=SelectionContext())
                        if p.dto:dtos[binding.source_role]=p.dto
                projection_cpu=(process_time()-c)*1000;projection_wall=(perf_counter()-w)*1000
                preservation.append(dict(cohort=row['cohort'],request_id=row['request_id'],attempt=row['attempt'],variant=variant,
                    path='STRICT_ADAPTER_LEGACY',result='PROFILE_NONE',reason='modern_visibility_binding_unavailable',
                    mandatory_evidence_changed=0,new_receipts=0,new_requests=0))
                for format in FORMATS:
                    out=dict(cohort=row['cohort'],request_id=row['request_id'],attempt=row['attempt'],variant=variant,format=format,
                        status=status,reason=reason,scope='FROZEN_WIRE_COUNTERFACTUAL_NOT_ENGINE_REPLAY',
                        profile_tokens=None,input_before=None,input_after=None,input_delta=None,
                        instructions_tokens=None,schema_standalone_tokens=None,short_ref_tokens=0,
                        projection_cpu_ms=projection_cpu,projection_wall_ms=projection_wall,
                        tokenizer_cpu_ms=None,tokenizer_wall_ms=None,fallback_none=0,mandatory_evidence_changed=0)
                    if status!='UNKNOWN':
                        section=section_for(dtos,format)
                        proposed=deepcopy(wire)
                        if section is not None:proposed['compact_case_profiles']=section
                        c,w=process_time(),perf_counter()
                        count=transport._count_prompt(instructions+PAYLOAD_HEADER+encode(proposed).decode()) if section else baseline_tokens
                        pt=len(transport._tokenizer.encode(json.dumps(section,ensure_ascii=False,separators=(',',':')) if isinstance(section,dict) else section or '',add_special_tokens=False).ids)
                        out['tokenizer_cpu_ms']=(process_time()-c)*1000;out['tokenizer_wall_ms']=(perf_counter()-w)*1000
                        if count+wire['max_output_tokens']>profile_config['context_tokens']:
                            proposed=deepcopy(wire);count=baseline_tokens;pt=0;out['fallback_none']=1
                        if section is None and variant!=PROFILE_NONE:out['fallback_none']=1
                        stripped=deepcopy(proposed);stripped.pop('compact_case_profiles',None)
                        if stripped!=wire:raise AssertionError('Historical evidence changed')
                        newbody=deepcopy(body)
                        if 'compact_case_profiles' in proposed:
                            newbody['messages'][0]['content']=instructions+PAYLOAD_HEADER+encode(proposed).decode()
                        old_envelope=deepcopy(body);new_envelope=deepcopy(newbody)
                        old_envelope.pop('messages');new_envelope.pop('messages')
                        assert old_envelope==new_envelope
                        out.update(profile_tokens=pt,input_before=baseline_tokens,input_after=count,input_delta=count-baseline_tokens,
                            instructions_tokens=instruction_only,schema_standalone_tokens=schema_only,baseline_provider_body_sha256=base_body_hash)
                    groups[variant,format,row['cohort']].append(out)
                    detail.write(json.dumps(out,ensure_ascii=False)+'\n')
            if number%100==0:print(f'historical attempts {number}/704',flush=True)
    summary=[]
    for (variant,format,cohort),rows in groups.items():
        valid=[r for r in rows if r['status']!='UNKNOWN']
        result=dict(variant=variant,format=format,cohort=cohort,attempts=len(rows),measured=len(valid),unknown=len(rows)-len(valid),
                    fallback_none=sum(r['fallback_none'] for r in valid),scope='COUNTERFACTUAL_LOCAL_TOKEN_ESTIMATE')
        for metric in ('profile_tokens','input_before','input_after','input_delta','instructions_tokens','schema_standalone_tokens',
                       'short_ref_tokens','projection_cpu_ms','projection_wall_ms','tokenizer_cpu_ms','tokenizer_wall_ms'):
            values=[r[metric] for r in valid]
            result.update({metric+'_p50':percentile(values,.5),metric+'_p95':percentile(values,.95),
                           metric+'_max':max(values) if values else None,metric+'_total':sum(values)})
        summary.append(result)
    writecsv(HERE/'TOKEN_BENCHMARK.csv',summary)
    writecsv(HERE/'HISTORICAL_ATTEMPTS.csv',accounting)
    writecsv(HERE/'EVIDENCE_PRESERVATION.csv',preservation)
    end_hashes={str(p.relative_to(ROOT)).replace('\\','/'):sha256(p.read_bytes()).hexdigest() for p in tracked_code}
    if end_hashes!=start_hashes:raise AssertionError('Projection code changed during benchmark')
    metadata=dict(expected_attempts=704,attempts=len(attempts),unknown=dict(failures),unique_source_profiles=len(cache),
        code_sha256=end_hashes,source_binding_unavailable=sum(r['reason']=='no_complete_raw_source_binding' for r in accounting),
        tokenizer_fingerprint=transport.tokenizer_fingerprint,assets=profile_config['assets'],network_calls=0,
        note='Input is local pinned Qwen estimate, not provider usage. External grammar schema counted standalone only. Legacy strict adapter stays NONE; separate hints here are frozen-wire counterfactuals.',
        locator_sha256=sha256(locator.read_bytes()).hexdigest())
    (HERE/'HISTORICAL_META.json').write_text(json.dumps(metadata,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(metadata))

if __name__=='__main__':main()
