"""Synthetic B2 accounting rehearsal; no AG measurement is read or changed."""
from copy import deepcopy
from hashlib import sha256
import argparse,csv,json,sqlite3,sys
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[3];sys.path.insert(0,str(ROOT))
from pipeline_v2.agent_harness.contracts import fingerprint
from pipeline_v2.experiments.cm4_controlled_rerank.contracts import VERSION,UNSUPPORTED,scorer_config,text_hash,documents_digest,costs,read,logical_id,validate
from pipeline_v2.experiments.cm4_controlled_rerank.engine import physical_forecast,signature,execute,status,collect

HERE=Path(__file__).parent

def create(blueprint):
    arms=[]
    for number,row in enumerate(blueprint['rows']):
        count=row['documents'];case_count=min(50,count);source_parts={};sources={};spans={}
        for candidate in range(case_count):
            case=f'mock_candidate_{candidate+1:02d}.txt';parts=[]
            for occurrence in range((count-1-candidate)//case_count+1):
                # The first two candidate cases deliberately share document text.
                text='Synthetic duplicate evidence.' if candidate in (0,1) and occurrence==0 else f'Synthetic evidence {candidate+1}/{occurrence}.'
                parts.append(text)
            source_parts[case]=parts;sources[case]='\n'.join(parts)
            offset=0
            for occurrence,text in enumerate(parts):
                spans[(case,occurrence)]=[offset,offset+len(text.encode())];offset+=len(text.encode())+1
        passages=[];documents=[]
        for index in range(count):
            candidate=index%case_count;occurrence=index//case_count
            case=f'mock_candidate_{candidate+1:02d}.txt';digest=sha256(sources[case].encode()).hexdigest();span=spans[(case,occurrence)]
            documents.append(source_parts[case][occurrence])
            passages.append(dict(document_index=index,case_id=case,case_rank=candidate+1,
                source_hash=digest,span_bytes=span,hit_ref=fingerprint([case,digest,span])))
        proof={'documents':documents,'passages':passages}
        scope=fingerprint([row['run_id'],row['query_case_id'],row['search_query_id']])
        for variant in ('BASELINE','PROPOSITION','CONTEXT'):
            query='Synthetic pre-rerank query class '+str(row['query_classes'][variant])
            arms.append(dict(run_id=row['run_id'],query_case_id=row['query_case_id'],search_query_id=row['search_query_id'],
                need_id='mock-need-'+scope[:16],variant=variant,query=query,query_sha256=text_hash(query),
                documents=deepcopy(documents),documents_sha256=documents_digest(documents),passages=deepcopy(passages),
                sources=deepcopy(sources),pair_tokens=[256]*count,token_status='MOCK',
                historical_mapping_status='UNKNOWN',new_mapping_status='VERIFIED_PRE_SEND',
                original_preparation_binding=fingerprint(['MOCK_ORIGINAL',scope]),
                admission_sha256=fingerprint(['MOCK_ADMISSION',scope]),
                cohort='MOCK_B2',cohort_censored=False,preparation=deepcopy(proof),preparation_binding=fingerprint(proof)))
    scorer=scorer_config();scorer['function_id']='MOCK_ONLY_NO_REMOTE_FUNCTION'
    physical={}
    # Independent reference grouping: exact literal query and ordered bindings.
    for arm in arms:
        key=fingerprint([{k:arm[k] for k in ('run_id','query_case_id','search_query_id','need_id','query','documents','passages','pair_tokens','original_preparation_binding','admission_sha256')},scorer])
        physical.setdefault(key,arm)
    totals={key:sum(costs(a)[key] for a in physical.values()) for key in ('requests','pairs','batches','tokens','attempts','retries')}
    budget={**totals,'inflight':1,**{key:None for key in UNSUPPORTED},'unsupported_ack':list(UNSUPPORTED)}
    bundle=dict(version=VERSION,mode='mock',scorer=scorer,budget=budget,arms=arms,
        context_enabled=True,reuse_identical=True,operator_authorized=False,mock_plan={})
    validate(bundle)
    assert len(arms)==153 and len(physical)==124 and totals['pairs']==9437 and totals['batches']==1240
    return bundle,totals

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--output-dir',type=Path,required=True);args=parser.parse_args()
    out=args.output_dir
    if out.exists():raise FileExistsError('Fresh mock directory required')
    out.mkdir(parents=True)
    blueprint=read(HERE/'B2_BLUEPRINT.json')
    bundle,expected=create(blueprint)
    (out/'bundle.json').write_bytes(json.dumps(bundle,ensure_ascii=False).encode())
    before=physical_forecast(bundle);assert before['physical_requests']==124 and before['expected_aliases']==29 and before['reservations']==expected
    root=out/'measurement'
    with patch('socket.socket.connect',side_effect=AssertionError('Network forbidden in mock')), patch('socket.create_connection',side_effect=AssertionError('Network forbidden in mock')), patch('pipeline_v2.experiments.cm4_controlled_rerank.transport.RealTransport.submit',side_effect=AssertionError('Real transport forbidden')):
        first=execute(bundle,root);second=execute(bundle,root);collected=collect(bundle,root)
    for actual in (first,second,collected):
        assert len(actual['attempts'])==124 and actual['cache_hits']==29 and actual['submitted']==124
        assert actual['reserved']==expected and actual['inflight']==0
        assert actual['logical_comparisons']==153 and actual['unknown_usage_attempts']==0
    by_logical={logical_id(a,bundle['scorer']):a for a in bundle['arms']}
    db=sqlite3.connect(root/'journal.sqlite3');db.row_factory=sqlite3.Row
    attempts=db.execute('SELECT * FROM attempts').fetchall();aliases=db.execute('SELECT * FROM aliases').fetchall()
    successful={r['id']:r for r in attempts}
    for alias in aliases:
        target=by_logical[alias['logical']];source=successful[alias['source_attempt']]
        assert source['state']=='SUCCESS' and signature(target,bundle)==signature(by_logical[source['logical']],bundle)
    physical_by_variant={variant:sum(by_logical[r['logical']]['variant']==variant for r in attempts) for variant in ('BASELINE','PROPOSITION','CONTEXT')}
    assert physical_by_variant=={'BASELINE':51,'PROPOSITION':50,'CONTEXT':23},physical_by_variant
    grouped={}
    for arm in bundle['arms']:
        scope=tuple(arm[k] for k in ('run_id','query_case_id','search_query_id'));grouped.setdefault(scope,[]).append(arm)
    lines=[]
    for scope,arms in grouped.items():
        refs={a['variant']:signature(a,bundle) for a in arms};unique=set(refs.values());representatives={signature(a,bundle):a for a in arms}
        counters={key:sum(costs(a)[key] for a in representatives.values()) for key in ('pairs','batches','tokens')}
        lines.append(dict(run_id=scope[0],query_case_id=scope[1],search_query_id=scope[2],logical_arms=3,
            logical_pairs=sum(len(a['documents']) for a in arms),physical_requests=len(unique),aliases=3-len(unique),
            **counters,transport='MOCK',outcome='PASS'))
    with (out/'MOCK_B2.csv').open('w',newline='',encoding='utf-8') as f:
        writer=csv.DictWriter(f,fieldnames=list(lines[0]),lineterminator='\n');writer.writeheader();writer.writerows(lines)
    manifest=json.loads(db.execute('SELECT value FROM manifest').fetchone()[0]);db.close()
    result=dict(status='SIMULATED_MOCK_PASS',logical_arms=153,logical_pairs=11541,physical_requests=124,aliases=29,
        physical_by_variant=physical_by_variant,reservations=expected,raw_tokens_measured=9437*256,
        token_counts='SYNTHETIC_256_PER_PAIR_NOT_LIVE_FORECAST',new_calls_on_resume=0,new_calls_on_collect=0,
        provider_calls=0,measurement_manifest=manifest,
        blueprint_sha256=sha256((HERE/'B2_BLUEPRINT.json').read_bytes()).hexdigest())
    (out/'VALIDATION.json').write_bytes(json.dumps(result,ensure_ascii=False,indent=2).encode()+b'\n')
    print(json.dumps({k:v for k,v in result.items() if k!='measurement_manifest'},indent=2))
if __name__=='__main__':main()
