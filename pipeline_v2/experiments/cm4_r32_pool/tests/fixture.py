"""Synthetic, fully sealed pool/capture fixture; no historical artifacts."""
import json,shutil
from pathlib import Path
from pipeline_v2.reviews.cm4_quality_r3_1_2.rehearsal import create_fixture as previous,dump
from pipeline_v2.experiments.cm4_r31_shortlist import core as r31
from pipeline_v2.experiments.cm4_controlled_rerank.contracts import logical_id
from pipeline_v2.agent_harness.contracts import fingerprint
from pipeline_v2.experiments.context_manager_v2.dual_search import DualSearch

def create(root):
    root=Path(root);old=previous(root/'parent');outer=json.loads(old.read_text(encoding='utf-8'));oldroot=Path(outer['source_root']);original=oldroot/outer['shortlist_manifest']
    manifest,source,bundle,groups,results=r31.load(original)
    capture=root/'capture';capture.mkdir();captured=json.loads((oldroot/'BASELINE.json').read_text(encoding='utf-8'))
    saved=DualSearch(None).finish(captured['prepared'],[1.0]*len(captured['prepared']['documents'])).observation
    sources={}
    for case,name in captured['sources'].items():
        shutil.copyfile(oldroot/name,capture/case);sources[case]=case
    key=next(iter(groups));packet={'scope':dict(zip(r31.SCOPE,key)),'baseline_observation':saved,'sources':sources,'query_order':1,'session_id':'fixture-session'}
    dump(capture/'packet.json',packet)
    refs={}
    for variant in ('BASELINE','CONTEXT'):
        arm=groups[key][variant];scores=results[logical_id(arm,bundle['scorer'])]['receipt']['scores']
        refs[variant]=[p['hit_ref'] for p,s in sorted(zip(arm['passages'],scores),key=lambda pair:(-pair[1],pair[0]['case_rank'],pair[0]['hit_ref']))[:10]]
    evaluation={'merged_complete':True,'continuation_result_binding':fingerprint(results),'results_binding':fingerprint({'continuation_result_binding':fingerprint(results),'bundle':fingerprint(bundle),'receipts':{k:v['receipt'] for k,v in results.items()}}),'per_search_query':[{**dict(zip(r31.SCOPE,key)),'variant':'CONTEXT','baseline_refs':refs['BASELINE'],'variant_refs':refs['CONTEXT']}]}
    dump(capture/'evaluation.json',evaluation)
    adapter={'schema':'cm4-b2-pool-scored-v1','original_manifest':{'path':str(original.resolve()),'sha256':r31.digest(original)},'original_inventory':{'root':str(source),'files':r31.inventory(source)},'capture_inventory':{'root':str(capture.resolve()),'files':r31.inventory(capture)},'captures':[{'scope':packet['scope'],'packet':'packet.json'}],'evaluation':{'path':'evaluation.json','sha256':r31.digest(capture/'evaluation.json')}}
    path=root/'adapter.json';dump(path,adapter);return path
