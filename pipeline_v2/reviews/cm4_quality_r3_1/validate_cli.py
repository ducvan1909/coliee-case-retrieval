"""Synthetic R3.1 CLI/oracle rehearsal. Never accepts a real measurement input."""
import argparse,csv,json,shutil,subprocess,sys
from pathlib import Path
from unittest.mock import patch
from pipeline_v2.experiments.cm4_r31_shortlist import core
from pipeline_v2.experiments.cm4_r31_shortlist.tests.fixture import make_tree,sha,ordered_refs
from pipeline_v2.experiments.cm4_controlled_rerank.contracts import read,logical_id

def files(root):return {p.relative_to(root).as_posix():sha(p) for p in root.rglob('*') if p.is_file()}
def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--fresh-root',type=Path,required=True);args=parser.parse_args();root=args.fresh_root.resolve()
    if root.exists():raise ValueError('Fresh synthetic output root required')
    root.mkdir(parents=True);source=root/'source';manifest=make_tree(source);before=files(source);manifest_before=sha(manifest)
    with patch('socket.socket.connect',side_effect=AssertionError('Network forbidden')),patch('socket.create_connection',side_effect=AssertionError('Network forbidden')),patch('sqlite3.connect',side_effect=AssertionError('Database forbidden')):
        summary=core.reconstruct(manifest,root/'direct')
    assert summary['integrity']=={'logical_arms':153,'selected_receipts':124,'aliases':29}
    assert summary['ordered_refs_status']=='MATCH' and summary['groups']==51
    bundle=read(source/'bundle.json');selections={r['logical_id']:r for r in read(manifest)['selections']}
    with (root/'direct/HITS.csv').open(encoding='utf-8',newline='') as stream:hits=list(csv.DictReader(stream))
    groups={}
    for row in hits:groups.setdefault(tuple(row[k] for k in ('run_id','query_case_id','search_query_id','need_id','variant')),[]).append(row['hit_ref'])
    for arm in bundle['arms']:
        if arm['variant'] not in ('BASELINE','CONTEXT'):continue
        receipt=read(source/selections[logical_id(arm,bundle['scorer'])]['receipt'])
        key=tuple(arm[k] for k in ('run_id','query_case_id','search_query_id','need_id','variant'))
        assert groups[key]==ordered_refs(arm,receipt),key
    smoke=[]
    def cli(operation,output,flag,path,expected):
        command=[sys.executable,'-X','utf8','-B','-m','pipeline_v2.experiments.cm4_r31_shortlist',operation,flag,str(path),'--output',str(output)]
        result=subprocess.run(command,capture_output=True,text=True,encoding='utf-8',timeout=180)
        assert result.returncode==expected,(command,result.stdout,result.stderr)
        smoke.append(dict(operation=operation,expected_exit=expected,actual_exit=result.returncode))
    cli('reconstruct',root/'cli','--manifest',manifest,0)
    assert files(root/'cli')==files(root/'direct')
    cli('refs-audit',root/'refs','--evaluation',source/'evaluation.json',0)
    assert read(root/'refs/SUMMARY.json')['score_reproduced'] is False
    cli('reconstruct',root/'cli','--manifest',manifest,2)
    assert files(root/'cli')==files(root/'direct')
    clone=root/'mismatch_source';shutil.copytree(source,clone)
    changed=read(manifest);changed['source_root']=str(clone)
    evaluation=read(clone/'evaluation.json');evaluation['per_search_query'][0]['baseline_refs'].reverse()
    (clone/'evaluation.json').write_text(json.dumps(evaluation),encoding='utf-8')
    changed['files']['evaluation.json']=sha(clone/'evaluation.json')
    mismatch_manifest=root/'mismatch_manifest.json';mismatch_manifest.write_text(json.dumps(changed),encoding='utf-8')
    cli('reconstruct',root/'mismatch','--manifest',mismatch_manifest,3)
    assert (root/'mismatch/HITS.csv').read_bytes()==(root/'direct/HITS.csv').read_bytes()
    assert read(root/'mismatch/SUMMARY.json')['mismatches']
    assert files(source)==before and sha(manifest)==manifest_before
    readiness=read(root/'direct/REPLAY_READINESS.json')
    assert readiness['review_replay_ready'] is False
    result=dict(status='SYNTHETIC_CLI_ORACLE_PASS',classification='REPLAYED',source_kind='SYNTHETIC_ONLY',integrity=summary['integrity'],baseline_context_groups=51,all102_ordered_hit_ref_lists_match_independent_oracle=True,source_unchanged=True,database_calls=0,network_calls=0,expected_ref_inversion_did_not_change_reconstructed_hits=True,summary=summary,cli=smoke)
    (root/'VALIDATION.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({k:v for k,v in result.items() if k!='summary'},indent=2))
if __name__=='__main__':main()
