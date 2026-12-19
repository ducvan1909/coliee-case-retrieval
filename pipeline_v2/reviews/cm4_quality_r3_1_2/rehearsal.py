"""Main synthetic end-to-end fixture, never a historical capture or runtime state."""
import sys,json,hashlib,tempfile,subprocess
from pathlib import Path
from copy import deepcopy
REPO=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(REPO))
from pipeline_v2.experiments.cm4_r31_observation.tests.test_replay_packet import capture
from unittest.mock import patch

def producer(root):
    packet,arm,_=capture(root)
    return packet,arm
from pipeline_v2.agent_harness.contracts import fingerprint
from pipeline_v2.experiments.cm4_controlled_rerank import contracts
from pipeline_v2.experiments.cm4_r31_shortlist import core as r31
from pipeline_v2.experiments.cm4_r31_observation import core

def dump(path,value):
    Path(path).write_text(json.dumps(value,ensure_ascii=False,sort_keys=True,indent=2)+'\n',encoding='utf-8',newline='\n')

def create_fixture(root):
    root=Path(root);root.mkdir(parents=True,exist_ok=True)
    source=root/'source';source.mkdir();packet,_=producer(source/'producer')
    packet['sources']={case:'producer/'+name for case,name in packet['sources'].items()}
    packet['history_prefix']='producer/'+packet['history_prefix']
    nested=source/'r31';nested.mkdir()
    scorer={**contracts.scorer_config(),'function_id':'synthetic-no-provider'}
    passages=[dict(document_index=i,**{k:p[k] for k in ('case_id','case_rank','hit_ref','source_hash','span_bytes')}) for i,p in enumerate(packet['prepared']['passages'])]
    documents=packet['prepared']['documents'];preparation={'documents':documents,'passages':passages}
    budget={**{key:10000 for key in contracts.COUNTERS},**{key:None for key in contracts.UNSUPPORTED},'unsupported_ack':list(contracts.UNSUPPORTED)}
    arms=[]
    for variant in ('BASELINE','PROPOSITION','CONTEXT'):
        query=packet['prepared']['query']+(' Synthetic additional context.' if variant=='CONTEXT' else '')
        arms.append({**packet['scope'],'variant':variant,'query':query,'query_sha256':contracts.text_hash(query),'documents':documents,'documents_sha256':contracts.documents_digest(documents),'passages':passages,'sources':{case:(source/name).read_text(encoding='utf-8') for case,name in packet['sources'].items() if case!='query-case.txt'},'pair_tokens':[10]*len(documents),'token_status':'MOCK','historical_mapping_status':'UNKNOWN','cohort':'synthetic','cohort_censored':False,'preparation':preparation,'preparation_binding':fingerprint(preparation)})
    bundle={'version':contracts.VERSION,'mode':'mock','scorer':scorer,'budget':budget,'arms':arms,'context_enabled':True,'reuse_identical':True}
    contracts.validate(bundle);dump(nested/'bundle.json',bundle)
    selections=[];results={};first=None
    for index,arm in enumerate(arms):
        logical=contracts.logical_id(arm,scorer)
        if index==1:
            receipt,receipt_path,attempt=first;alias=receipt['logical_id']
        else:
            attempt=f'{index+1:032x}';receipt_path=f'receipt-{index}.json';alias=None
            receipt={'logical_id':logical,'attempt_id':attempt,'mode':'mock','call_id':'synthetic-call-'+attempt,'model':scorer['model'],'revision':scorer['revision'],'scores':[float(index+1)]*len(documents),'pair_tokens':arm['pair_tokens'],'input_tokens':sum(arm['pair_tokens']),'output_tokens':0}
            dump(nested/receipt_path,receipt)
            if first is None:first=(receipt,receipt_path,attempt)
        selections.append({'logical_id':logical,'receipt':receipt_path,'origin':'parent','attempt_id':attempt,'alias_of':alias})
        results[logical]={'receipt':receipt,'origin':'parent','attempt_id':attempt}
    parent=fingerprint({'synthetic':'r312-main'});dump(nested/'results-lock.json',{'parent_digest':parent,'binding':fingerprint(results)})
    nested_manifest={'schema':'cm4-r31-v1','profile':'synthetic','source_root':str(nested.resolve()),'files':r31.inventory(nested),'bundle':'bundle.json','results_lock':'results-lock.json','selections':selections,'parent_digest':parent,'expected_counts':{'scopes':1,'receipts':2,'aliases':1}}
    dump(source/'r31-manifest.json',nested_manifest)
    captures=[]
    for variant in ('BASELINE','CONTEXT'):
        value=deepcopy(packet);value['variant']=variant;name=variant+'.json';dump(source/name,value)
        captures.append({'scope':packet['scope'],'variant':variant,'packet':name})
    manifest={'schema':'cm4-r312-v1','source_root':str(source.resolve()),'files':r31.inventory(source),'shortlist_manifest':'r31-manifest.json','captures':captures}
    path=root/'inspect.json';dump(path,manifest)
    return path


def load(path):return json.loads(Path(path).read_text(encoding='utf-8'))
def reseal(manifest):
    value=load(manifest);value['files']=r31.inventory(Path(value['source_root']));dump(manifest,value)

def invalid(manifest,output,reason):
    source=Path(load(manifest)['source_root']);before=r31.inventory(source)
    try:core.inspect(manifest,output)
    except ValueError as error:
        assert reason in str(error),(reason,str(error));print('PASS rejected',str(error))
    else:raise AssertionError('Invalid integration accepted: '+reason)
    assert not output.exists() and r31.inventory(source)==before

def negative_smoke():
    with tempfile.TemporaryDirectory(prefix='r312-main-negative-') as directory:
        root=Path(directory)
        manifest=create_fixture(root/'divergent');source=Path(load(manifest)['source_root'])
        packet=load(source/'CONTEXT.json')
        raw=(source/packet['history_prefix']).read_bytes()+b'\n'
        (source/'context-prefix.jsonl').write_bytes(raw)
        packet['history_prefix']='context-prefix.jsonl';packet['session']['history_prefix_sha256']=r31.sha256(raw).hexdigest()
        packet['branch_producers']['session_binding']=fingerprint(packet['session'])
        dump(source/'CONTEXT.json',packet);reseal(manifest)
        invalid(manifest,root/'divergent-out','Divergent BASELINE/CONTEXT history')

        manifest=create_fixture(root/'alias');outer=load(manifest);source=Path(outer['source_root']);nested_path=source/outer['shortlist_manifest'];nested=load(nested_path)
        target=nested['selections'][1];foreign=nested['selections'][2]
        target.update({key:foreign[key] for key in ('receipt','origin','attempt_id')});target['alias_of']=foreign['logical_id']
        dump(nested_path,nested);reseal(manifest)
        invalid(manifest,root/'alias-out','Alias signature/lineage differs')

        manifest=create_fixture(root/'baseline');outer=load(manifest);outer['captures']=[row for row in outer['captures'] if row['variant']=='CONTEXT'];dump(manifest,outer)
        with patch.object(core,'replay_packet',side_effect=AssertionError('CONTEXT must not be replayed first')):
            summary=core.inspect(manifest,root/'baseline-out')
        assert summary['status']=='INCOMPLETE' and summary['observations_built']==0
        layers=load(root/'baseline-out/LAYER_MATRIX.json')
        assert [row['stopped_layer'] for row in layers['validations']]==['capture','comparison_lineage']
        print('PASS BASELINE gate blocks CONTEXT replay entirely')
    print('PASS 3 Main integration negatives; no output on invalid; immutable sources; zero network/DB/provider')

if __name__=='__main__':
    with tempfile.TemporaryDirectory(prefix='r312-main-') as directory:
        root=Path(directory);manifest=create_fixture(root/'input');source=root/'input/source';before=r31.inventory(source)
        command=[sys.executable,'-X','utf8','-B','-m','pipeline_v2.experiments.cm4_r31_observation','inspect','--manifest',str(manifest),'--output',str(root/'output')]
        result=subprocess.run(command,cwd=REPO,capture_output=True,text=True,encoding='utf-8',check=False)
        print('CLI_EXIT',result.returncode);print(result.stdout);assert result.returncode==0,result.stderr
        summary=json.loads(result.stdout);assert summary['observations_built']==summary['expected_observations']==2
        assert summary['permission_grants']==[] and summary['review_ready'] is False
        rows=json.loads((root/'output/OBSERVATIONS.json').read_text(encoding='utf-8'))
        assert [row['variant'] for row in rows]==['BASELINE','CONTEXT']
        assert all(len(row['observation']['hits'][0]['origins'])==2 for row in rows)
        assert [h['hit_ref'] for h in rows[0]['observation']['hits']]==[h['hit_ref'] for h in rows[1]['observation']['hits']]
        for row in rows:
            prepared=load(source/(row['variant']+'.json'))['prepared']
            scores=[1.0 if row['variant']=='BASELINE' else 3.0]*len(prepared['documents'])
            assert row['observation']==core.DualSearch(None).finish(prepared,scores).observation
        assert r31.inventory(source)==before
        print('PASS full inspect subprocess; 1 scope,3 arms,2 physical mock receipts,1 alias; 2 observations; immutable inputs')
    negative_smoke()
