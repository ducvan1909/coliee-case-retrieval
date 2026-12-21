"""Independent read-only validation; no runtime imports and no output-file writes."""
import collections
import hashlib
import json
import math
import sqlite3
import subprocess
from pathlib import Path
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
def sha(raw): return hashlib.sha256(raw).hexdigest()
def load(path): return json.loads(Path(path).read_text(encoding="utf-8-sig"))
def rows(name): return [json.loads(s) for s in (HERE/name).read_text(encoding="utf-8-sig").splitlines() if s]
def blob(name): return subprocess.check_output(["git","show","0d1d5b4:pipeline_v2/reviews/cm4_r32b3b_pilot_evaluation_20261221/"+name],cwd=ROOT)
def length(spans):
    edges=collections.Counter()
    for start,end in spans:
        assert 0<=start<=end
        edges[start]+=1; edges[end]-=1
    active=total=0; previous=None
    for point in sorted(edges):
        if previous is not None and active: total+=point-previous
        active+=edges[point]; assert active>=0; previous=point
    assert active==0
    return total

def main():
    timeline=rows('TIMELINE.jsonl'); intervals=rows('INTERVALS.jsonl'); hashes=load(HERE/'SOURCE_HASHES.json')
    raw=blob('LOCKED_OUTPUTS.json'); assert sha(raw)=='878bc044b7eb1e62d4bad3be04308128f40ea60e6b28c53dabc1056a7f527004'; locked=json.loads(raw)
    regpath=next(Path(p) for p in hashes if p.replace('\\','/').endswith('/registry.sqlite3')); pilot=regpath.parent
    with sqlite3.connect(regpath.resolve().as_uri()+'?mode=ro',uri=True) as db: actual=set(db.execute('SELECT id,session_id,native_id FROM attempts'))
    derived={(r['attempt_id'],r['session_id'],r['native_request_id']) for r in timeline}
    expected={(r['attempt_id'],r['session_id'],r['request_id']) for r in json.loads(blob('REGISTRY_AUDIT.json'))['requests']}
    assert actual==derived==expected and len(timeline)==270
    assert len({r['session_id'] for r in timeline})==10
    assert all(r['registry_state']=='SUCCESS' and r['chosen_action_offered'] for r in timeline)
    totals={k:sum(r[k] for r in timeline) for k in ('input_tokens','output_tokens','cached_tokens','cost_usd','http_elapsed_ms')}
    for k,v in dict(input_tokens=1086810,output_tokens=18224,cached_tokens=121600,cost_usd=.10330083,http_elapsed_ms=1081399.0277999868).items(): assert math.isclose(totals[k],v,rel_tol=1e-11,abs_tol=1e-8),(k,totals[k])
    for path,h in hashes.items(): assert sha(blob(path.split(':',2)[-1]) if path.startswith('git:') else Path(path).read_bytes())==h,path
    manifest=load(pilot/'MANIFEST.json'); assert sha((pilot/'MANIFEST.json').read_bytes())==locked['manifest_sha256']
    source_maps={}; historical={}
    for spec in manifest['sessions']:
        base=pilot/'sessions'/spec['session_id']; source_maps[spec['session_id']]={case:base/'sources'/name for case,name in load(base/'sources.json').items()}
        for name,h in spec['files'].items(): assert sha((base/name).read_bytes())==h
        raw=(base/'prefix.jsonl').read_bytes(); historical.setdefault(sha(raw),[json.loads(line) for line in raw.splitlines()])
    proven=0
    for entry in intervals:
        if entry['proof']!='EXACT_UTF8_SOURCE': continue
        raw=source_maps[entry['session_id']][entry['case_id']].read_bytes(); lo,hi=entry['span_bytes']; assert 0<=lo<=hi<=len(raw)
        assert sha(raw)==entry['source_hash'] and sha(raw[lo:hi])==entry['text_sha256']; raw[lo:hi].decode('utf8'); proven+=1
    for row in timeline:
        assert sum(length(v) for v in row['visible_proven_intervals'].values())==row['new_visible_proven_bytes']+row['repeated_visible_proven_bytes']
        assert row['content_previously_delivered_absent_bytes']>=0
    assert len(historical)==5
    pref=[e for es in historical.values() for e in es if e.get('kind')=='request_result']; assert len(pref)==224
    assert sum(e['input_tokens'] for e in pref)==1373269 and sum(e['output_tokens'] for e in pref)==51675
    assert math.isclose(sum(e['transport_elapsed_ms'] for e in pref),2588668.297599956,abs_tol=1e-7)
    tail_count=0
    for seg in load(HERE/'CAUSE_ASSESSMENT.json')['conservative_tail_segments']:
        selected=[r for r in timeline if r['session_id']==seg['session_id'] and seg['first_ordinal']<=r['ordinal']<=seg['last_ordinal']]
        assert len(selected)==seg['requests'] and [r['attempt_id'] for r in selected]==seg['attempt_ids'] and [r['native_request_id'] for r in selected]==seg['native_request_ids']
        assert all(r['candidate_case_id']==seg['candidate_case_id'] and r['content_new_bytes_ignoring_rights']==0 and not r['canonical_progress'] for r in selected)
        assert math.isclose(sum(r['cost_usd'] for r in selected),seg['observed_cost_usd'],abs_tol=1e-12); tail_count+=len(selected)
    assert tail_count==26
    print(json.dumps(dict(status='PASS',attempts=270,sessions=10,source_hashes_checked=len(hashes),exact_source_intervals_checked=proven,unproven_source_intervals=len(intervals)-proven,prefixes=5,historical_requests=224,tail_requests=tail_count,totals=totals,limitations='Validates linkage, byte arithmetic and observed tail facts; not causal attribution, semantic correctness or safe request deletion.'),indent=2))
if __name__=='__main__': main()
