"""Synthetic R2.7b export -> build -> R2.7c import locators, CPU only."""
import argparse,json,sys
from hashlib import sha256
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3];sys.path.insert(0,str(ROOT))
from pipeline_v2.agent_harness.contracts import fingerprint
from pipeline_v2.reviews.cm4_quality_r2_7b.adapter import export
from pipeline_v2.reviews.cm4_quality_r2_7b.build_inputs import run
from make_fixture import create

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--output-dir',type=Path,required=True);args=parser.parse_args()
    root=args.output_dir
    if root.exists():raise FileExistsError('Use a fresh synthetic directory')
    create(root/'seed');bundle=json.loads((root/'seed/bundle.json').read_text())
    cases=root/'data/task1_train_files_2026/cases';cases.mkdir(parents=True)
    locators=[]
    for arm in bundle['arms'][::2]:
        for case,text in arm['sources'].items():(cases/case).write_bytes(text.encode())
        query=arm['query'];query_case=arm['query_case_id'];raw=query.encode();(cases/query_case).write_bytes(raw)
        digest=sha256(raw).hexdigest()
        need={'source_need_id':arm['need_id'],'source_bound':False,'retrieval_query':'approved synthetic retrieval search',
          'a_sources':[{'case_id':query_case,'source_hash':digest}],
          'a_anchor':{'source_ref':'mock-anchor-'+arm['search_query_id'],'span_bytes':[0,len(raw)]},'a_supports':[]}
        prepared={'query':query,'documents':arm['documents'],'passages':arm['passages'],'need':need}
        prepared['binding']=fingerprint(prepared)
        prep=root/(arm['search_query_id']+'-prepared.json');prep.write_text(json.dumps(prepared),encoding='utf-8')
        admission={'request_id':'mock-admission-'+arm['search_query_id'],'payload':{'query':query,'documents':arm['documents']}}
        adm=root/(arm['search_query_id']+'-admission.json');adm.write_text(json.dumps(admission),encoding='utf-8')
        locators.append({**{k:arm[k] for k in ('run_id','query_case_id','search_query_id','need_id')},
          'prepared_path':str(prep.resolve()),'prepared_binding':prepared['binding'],
          'admission_path':str(adm.resolve()),'admission_sha256':sha256(adm.read_bytes()).hexdigest(),
          'request_id':admission['request_id'],'mapping_status':'UNKNOWN'})
    bindings=root/'bindings.jsonl';bindings.write_text(''.join(json.dumps(l)+'\n' for l in locators),encoding='utf-8')
    history=root/'history.jsonl';exported=export(bindings,root,history);assert exported['ready']==2
    built=run(history,root/'inputs.jsonl',root/'builder-report.json')
    config={k:v for k,v in bundle.items() if k!='arms'};config.update(cohort_by_run={'MOCK_R27C':'MOCK_COMPLETE'},censored_by_run={'MOCK_R27C':False},mock_pair_tokens=256)
    (root/'config.json').write_text(json.dumps(config),encoding='utf-8')
    print(json.dumps({'fixture_only':True,'export':exported,'builder_rows':built['rows'],'builder_token_status':built['token_status'],'new_calls':0},indent=2))
if __name__=='__main__':main()
