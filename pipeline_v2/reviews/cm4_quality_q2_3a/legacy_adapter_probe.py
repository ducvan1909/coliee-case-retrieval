"""Verify historical formatter preservation and strict missing-proof fallback.

Never calls Engine.prepare on a historical campaign. Uses immutable historical
wire copies with the local formatter, and reads only Q1's fixed E1 locators.
Repetition numbers are lexical diagnostics, not semantic identity or savings.
"""
from collections import Counter, defaultdict
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import argparse

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
sys.path.insert(0,str(ROOT))
from pipeline_v2.agent_harness.modal_qwen import PAYLOAD_HEADER
from pipeline_v2.agent_harness.contracts import HarnessError, encode
from pipeline_v2.experiments.context_manager_v2.case_identity_profile import build_profile
from pipeline_v2.reviews.cm4_quality_q2_3a.fixture_adapter import transport
from pipeline_v2.reviews.cm4_quality_q2_3a.offline_adapter import fit_prepared,ProfileInput
from pipeline_v2.reviews.cm4_quality_q2_3a.prototype import SourceBinding,VARIANTS,PROFILE_NONE
from pipeline_v2.reviews.cm4_quality_q2_3a.historical_benchmark import writecsv
import csv

def readcsv(path):
    with path.open(encoding='utf-8',newline='') as f:return list(csv.DictReader(f))

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--main-root',type=Path,required=True)
    args=ap.parse_args()
    accounting=readcsv(HERE/'HISTORICAL_ATTEMPTS.csv')
    if len(accounting)!=704:raise ValueError('Fixed 704 locators required')
    cache={};preservation=[];repetitions=[];counts=Counter();seen=Counter();retry_keys=set()
    start_hashes={n:sha256((HERE/n).read_bytes()).hexdigest() for n in ('prototype.py','offline_adapter.py')}
    with TemporaryDirectory(prefix='q23a-legacy-local-') as directory:
        local=transport(directory,args.main_root)
        engine=SimpleNamespace(input_policy=SimpleNamespace(transport=local),harness=SimpleNamespace(budget=SimpleNamespace(max_payload_tokens=8500)))
        for number,row in enumerate(accounting,1):
            attempt_path=Path(row['source_attempt']);manifest_path=Path(row['source_manifest'])
            attempt_bytes=attempt_path.read_bytes();manifest_bytes=manifest_path.read_bytes()
            attempt=json.loads(attempt_bytes);manifest=json.loads(manifest_bytes)
            row['attempt_sha256']=sha256(attempt_bytes).hexdigest();row['manifest_sha256']=sha256(manifest_bytes).hexdigest()
            prompt=attempt['body']['messages'][0]['content'];_,raw_payload=prompt.split(PAYLOAD_HEADER,1)
            wire=json.loads(raw_payload);prepared=dict(payload=wire,manifest=manifest,status='ready',admitted=False)
            modern=bool(manifest.get('review_evidence_visibility'))
            row['modern_visibility_present']=int(modern);counts['modern_visibility_present']+=modern
            key=(row['cohort'],row['request_id'])
            row['additional_physical_retry']=int(seen[key]>0);seen[key]+=1
            if row['additional_physical_retry']:retry_keys.add((row['cohort'],row['request_id'],row['attempt']))
            flags=wire.get('last_action_feedback',{})
            row['recovery_feedback_present']=int(any(flags.get(k) for k in ('tool_repair','generation_repair','batch_length_recovery','progress_warning')))
            inputs=[]
            for role,cid in (('query case',wire.get('query_id')),('candidate case',wire.get('m6',{}).get('cm_context',{}).get('candidate_id'))):
                if not cid:continue
                hashes={r['source_hash'] for r in manifest['excerpts'] if r.get('case_id')==cid and r.get('source_hash')}
                if len(hashes)!=1:continue
                digest=next(iter(hashes));source_key=(cid,role,digest)
                if source_key not in cache:
                    raw=(args.main_root/'data/task1_train_files_2026/cases'/cid).read_bytes()
                    if sha256(raw).hexdigest()!=digest:raise ValueError('Source binding changed since token benchmark')
                    version='historical-content-v1:'+digest
                    host=build_profile(cid,role,version,digest,raw)
                    cache[source_key]=ProfileInput(host,raw,SourceBinding(cid,role,version,digest))
                item=cache[source_key];inputs.append(item)
                # Physical literal source text only; do not expand M2b.1 into
                # repeated text and pretend it was physically sent repeatedly.
                texts=[x['text'] for x in wire.get('excerpts',[]) if x.get('case_id')==cid and isinstance(x.get('text'),str)]
                texts.extend(x['text'] for x in wire.get('candidate_text_blocks',{}).values()
                             if x.get('case_id')==cid and x.get('source_hash')==digest and isinstance(x.get('text'),str))
                repeat_tokens=0;duplicate_literals=0;facts_seen=0;seen_literals=set()
                for field in item.host.fields:
                    if field.name=='decision_year':continue
                    for value in field.values:
                        if value.status not in ('explicit','inferred') or value.raw_text in seen_literals:continue
                        seen_literals.add(value.raw_text)
                        occurrences=sum(text.count(value.raw_text) for text in texts)
                        facts_seen+=int(occurrences>0)
                        if occurrences>1:
                            duplicate_literals+=occurrences-1
                            repeat_tokens+=(occurrences-1)*len(local._tokenizer.encode(value.raw_text,add_special_tokens=False).ids)
                repetitions.append(dict(cohort=row['cohort'],request_id=row['request_id'],attempt=row['attempt'],source_role=role,
                    source_case_id=cid,visible_identity_literals=facts_seen,extra_literal_occurrences=duplicate_literals,
                    repeated_literal_token_proxy=repeat_tokens,
                    interpretation='LEXICAL_SOURCE_EXCERPT_DIAGNOSTIC_NOT_SEMANTIC_DUPLICATION_OR_SAVINGS'))
            row['profile_source_binding_available']=int(bool(inputs));counts['profile_source_binding_available']+=bool(inputs)
            for variant in VARIANTS:
                status='MEASURED';reason='';result=None;equal=False
                try:
                    if modern:raise ValueError('Modern proof requires separate runtime replay')
                    result=fit_prepared(engine,prepared,tuple(inputs),variant)
                    equal=json.loads(result['provider_body'])==attempt['body']
                    if not equal:raise ValueError('Reformatted provider envelope differs from historical body')
                    if result['payload']!=wire or result['variant']!=PROFILE_NONE:
                        raise AssertionError('Legacy evidence/profile result changed')
                    if variant!=PROFILE_NONE and not inputs:
                        status='UNKNOWN_HINT_SOURCE_BINDING';reason='No source-bound profile was available to try'
                    else:reason=result['reason']
                except HarnessError:
                    status='UNKNOWN_FROZEN_BINDING'
                    old_spec=manifest['cm_prompt_spec']
                    expected=local.freeze_request(encode(wire),manifest['schema'],instructions=old_spec['instructions'],
                        profile_id=old_spec['profile_id'],policy_fingerprint=old_spec['policy_fingerprint'])
                    changed=sorted(k for k in set(expected)|set(old_spec) if expected.get(k)!=old_spec.get(k))
                    reason='frozen_binding_mismatch:'+','.join(changed)
                except (ValueError,KeyError,TypeError) as exc:
                    status='UNKNOWN_FORMAT_OR_BINDING';reason=str(exc)
                counts[status]+=1
                preservation.append(dict(cohort=row['cohort'],request_id=row['request_id'],attempt=row['attempt'],variant=variant,
                    path='FROZEN_WIRE_REAL_FORMATTER_STRICT_ADAPTER',status=status,
                    result=result['variant'] if result else '',reason=reason,
                    fallback_none=int(result['fallback']) if result else '',baseline_provider_equal=int(equal) if result else '',
                    mandatory_evidence_changed=int(result['evidence_changed']) if result else '',new_receipts=0,new_requests=0))
            if number%100==0:print(f'legacy formatter attempts {number}/704',flush=True)
    writecsv(HERE/'HISTORICAL_ATTEMPTS.csv',accounting)
    writecsv(HERE/'EVIDENCE_PRESERVATION.csv',preservation)
    writecsv(HERE/'REPETITION.csv',repetitions)
    retry_rows=defaultdict(list)
    for line in (HERE/'HISTORICAL_DETAIL.jsonl').read_text(encoding='utf-8').splitlines():
        r=json.loads(line)
        if (r['cohort'],r['request_id'],r['attempt']) in retry_keys:
            retry_rows[r['variant'],r['format'],r['cohort']].append(r)
    retry_summary=[]
    for (variant,format,cohort),rows in retry_rows.items():
        retry_summary.append(dict(variant=variant,format=format,cohort=cohort,retry_attempts=len(rows),
            retry_local_input_tokens=sum(r['input_before'] for r in rows if r['input_before'] is not None),
            retry_counterfactual_input_tokens=sum(r['input_after'] for r in rows if r['input_after'] is not None),
            retry_counterfactual_delta=sum(r['input_delta'] for r in rows if r['input_delta'] is not None)))
    if retry_summary:writecsv(HERE/'RETRY_OVERHEAD.csv',retry_summary)
    end_hashes={n:sha256((HERE/n).read_bytes()).hexdigest() for n in start_hashes}
    if end_hashes!=start_hashes:raise AssertionError('Prototype changed during legacy probe')
    metadata=dict(counts=counts,attempts=704,logical_requests=len(seen),additional_physical_retries=len(retry_keys),
        physical_errors=sum(r['physical_status']!='200' for r in accounting),usage_unknown=sum(int(r['historical_usage_unknown']) for r in accounting),
        recovery_feedback_attempts=sum(int(r['recovery_feedback_present']) for r in accounting),
        prototype_hashes=end_hashes,network_calls=0,new_model_requests=0,
        note='UNKNOWN is not success. Incompatible frozen specs are not rewritten. No formatter/evidence-preservation success is asserted when the frozen verifier rejects transport binding; separate historical token counting checks literal messages.')
    (HERE/'LEGACY_ADAPTER_META.json').write_text(json.dumps(metadata,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(metadata))

if __name__=='__main__':main()
