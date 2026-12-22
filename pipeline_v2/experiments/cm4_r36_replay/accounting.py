"""Original-byte nested prefix and receipt accounting, read-only."""
import hashlib,json
from pathlib import Path
from .__main__ import TARGETS

def main():
 root=Path('E:/Git/coliee-case-retrieval');out=Path('pipeline_v2/reviews/cm4_r36a_replay');rows=[];percase={};proofs={}
 for case in sorted({t[0] for t in TARGETS}):
  target={t[2]:t for t in TARGETS if t[0]==case};usage=dict(requests=0,results=0,retries=0,input_tokens=0,output_tokens=0,cached_tokens=0,cost_usd=0.,http_ms=0.);unknown={k:0 for k in ('input_tokens','output_tokens','cached_tokens','cost_usd','http_ms')};h=hashlib.sha256();length=0;history=[]
  with (root/'cache/ag_r32a1_20261219/capture_root/ledgers'/f'{case}.jsonl').open('rb') as f:
   for line in f:
    if not line.strip():h.update(line);length+=len(line);continue
    e=json.loads(line)
    if e['seq']>max(target):break
    h.update(line);length+=len(line)
    if e.get('kind')=='request_admitted':usage['requests']+=1;usage['retries']+=bool(e.get('retry_of'))
    if e.get('kind')=='request_result':
     usage['results']+=1;meta=e.get('transport_metadata') or {};api=meta.get('api_usage') or {}
     values=dict(input_tokens=e.get('input_tokens'),output_tokens=e.get('output_tokens'),cached_tokens=(api.get('prompt_tokens_details') or {}).get('cached_tokens'),cost_usd=api.get('cost'),http_ms=meta.get('http_elapsed_ms'))
     for key,value in values.items():
      if value is None:unknown[key]+=1
      else:usage[key]+=value
    if e['seq'] in target:
     approved=target[e['seq']][3];assert h.hexdigest()==approved
     current=dict(query_case_id=case,sq_order=target[e['seq']][1],last_seq=e['seq'],prefix_sha256=h.hexdigest(),prefix_bytes=length,usage=dict(usage),unknown_receipts_by_metric=dict(unknown));history.append(current);rows.append(current)
  percase[case]=history[-1]
  if len(history)>1:proofs[case]=dict(status='PASS',method='Same ordered original byte stream, SHA-256 and length checkpoint at each approved boundary',smaller_sha256=history[0]['prefix_sha256'],larger_sha256=history[-1]['prefix_sha256'],smaller_bytes=history[0]['prefix_bytes'],larger_bytes=history[-1]['prefix_bytes'])
 total={k:sum(row['usage'][k] for row in percase.values()) for k in usage};result=dict(prefixes=rows,nested_proofs=proofs,deduplicated_historical_usage=total,deduplication='Keep longest verified nested prefix per original case ledger, count shared BASELINE/CONTEXT once; no new SQ3 events added to historical SQ8.',new_provider_requests=0,unknown=sum(sum(r['unknown_receipts_by_metric'].values()) for r in percase.values()))
 (out/'ACCOUNTING.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf8',newline='\n');print(json.dumps(total))
if __name__=='__main__':main()
