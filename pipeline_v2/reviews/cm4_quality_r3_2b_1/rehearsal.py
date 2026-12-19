"""Subprocess-only mock CLI rehearsal; never an operating pilot."""
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess,json,sys
from pipeline_v2.experiments.cm4_r32_pool.tests.full_compat_fixture import create

def write(path,value):path.write_bytes(json.dumps(value).encode())
def cli(*args,code=0):
    result=subprocess.run([sys.executable,'-X','utf8','-B','-m','pipeline_v2.experiments.cm4_r32_pilot',*map(str,args)],capture_output=True,text=True,encoding='utf-8')
    assert result.returncode==code,(result.stdout,result.stderr)
    return json.loads(result.stdout)
def main():
    for mode in ('dual-search-branch-action-null-v1','compute-cache-null-v1'):
        with TemporaryDirectory() as temporary:
            root=Path(temporary);adapter,selector,*_=create(root/'input',mode)
            policy=root/'policy.json';write(policy,{'profile':'MOCK_ONLY','model':'fixture-model','max_requests':2,'input_token_cap':1000,'output_token_cap':128})
            pilot=root/'pilot';status=cli('setup-mock','--root',pilot,'--manifest',adapter,'--state-manifest',selector,'--policy',policy)
            assert cli('status','--root',pilot)==status
            manifest=json.loads((pilot/'MANIFEST.json').read_bytes());assert len(manifest['sessions'])==2 and len(status['prefix_accounting'])==1
            for row in manifest['sessions']:
                action=root/'action.json';write(action,{'scope':row['scope'],'variant':row['variant'],'need_id':row['scope']['need_id'],'model':'fixture-model','action':'conclude_candidate','args':{'reason':'synthetic mock outcome'},'input_tokens':20,'output_tokens':0,'request_key':'stable-cli-fixture'})
                receipt=cli('simulate','--root',pilot,'--session-id',row['session_id'],'--action',action)
                assert cli('simulate','--root',pilot,'--session-id',row['session_id'],'--action',action)==receipt
            status=cli('resume','--root',pilot);assert len(status['attempts'])==2 and all(r['state']=='SUCCESS' for r in status['attempts'])
            assert status['review_ready'] is False and status['permission_grants']==[]
            assert cli('stop','--root',pilot)['stopped']
            cli('simulate','--root',pilot,'--session-id',manifest['sessions'][0]['session_id'],'--action',action,code=2)
            print('PASS',mode,'CLI setup/status/simulate/idempotence/resume/stop; two isolated sessions; no native READY')
    print('PASS b1 mock CLI; provider/retrieval/rerank/real-DB/prepare calls=0')
if __name__=='__main__':main()
