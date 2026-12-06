"""AG-only isolated deployment. Importing defines targets; no deploy/inference."""
import os
import time
from pathlib import Path
import modal
from pipeline_v2.experiments.cm4_reranker_compare.core import (
    MODEL,REVISION,BASE_MODEL,BASE_REVISION,APP_NAME,INSTRUCTION,PREFIX,SUFFIX,
    MAX_TOKENS,digest,request_hash,worker_pins)

CACHE='/models/huggingface'
app=modal.App(APP_NAME)
volume=modal.Volume.from_name('coliee-cm4-reranker-compare-20261206',create_if_missing=True)
image=(modal.Image.debian_slim(python_version='3.11')
       .pip_install('torch==2.7.1','transformers==4.53.2','huggingface-hub==0.33.4','safetensors==0.5.3')
       .env({'HF_HOME':CACHE,'HF_HUB_DISABLE_TELEMETRY':'1'})
       .workdir('/root')
       .add_local_file(Path(__file__).with_name('core.py'),'/root/pipeline_v2/experiments/cm4_reranker_compare/core.py')
       .add_local_file(__file__,'/root/pipeline_v2/experiments/cm4_reranker_compare/modal_app.py'))

def rows(tokenizer,request):
    if request_hash(request)!=request['request_sha256']:raise ValueError('Request binding mismatch')
    prefix=tokenizer.encode(PREFIX,add_special_tokens=False)
    suffix=tokenizer.encode(SUFFIX,add_special_tokens=False)
    texts=[f'<Instruct>: {INSTRUCTION}\n<Query>: {request["query"]}\n<Document>: {d}' for d in request['documents']]
    result=[prefix+t+suffix for t in tokenizer(texts,add_special_tokens=False,
                return_attention_mask=False)['input_ids']]
    if any(not 0<len(r)<=MAX_TOKENS for r in result):raise ValueError('Pair exceeds8192; no truncation')
    return result

@app.cls(image=image,volumes={CACHE:volume},min_containers=0,max_containers=1,
         scaledown_window=60,startup_timeout=900,timeout=300,retries=0,include_source=False)
class TokenInspector:
    @modal.method()
    def inspect(self,requests,input_binding):
        from transformers import AutoTokenizer
        started=time.perf_counter()
        tokenizer=AutoTokenizer.from_pretrained(MODEL,revision=REVISION,padding_side='left')
        lengths={r['id']:[len(x) for x in rows(tokenizer,r)] for r in requests}
        order=sorted(requests,key=lambda r:(max(lengths[r['id']]),r['id']))
        chosen=[order[(len(order)-1)//2]['id'],order[-1]['id']]
        if chosen[0]==chosen[1]:raise ValueError('Two distinct smoke requests required')
        volume.commit()
        import json
        return json.dumps({'status':'success','model':MODEL,'revision':REVISION,
            'input_binding':input_binding,'operation':'inspect','pair_tokens':lengths,'smoke_ids':chosen,
            'worker_pins':worker_pins(),
            'seconds':time.perf_counter()-started,'container_id':os.environ.get('MODAL_TASK_ID')})

class Worker:
    model_name=MODEL;revision=REVISION;batch_size=1
    def load_model(self):
        import torch
        import transformers
        started=time.perf_counter()
        self.gpu=torch.cuda.get_device_name(0)
        if torch.cuda.device_count()!=1 or 'L4' not in self.gpu.split():raise ValueError('Expected one L4')
        self.tokenizer=transformers.AutoTokenizer.from_pretrained(self.model_name,revision=self.revision,padding_side='left')
        self.model=transformers.AutoModelForCausalLM.from_pretrained(self.model_name,revision=self.revision,
                    torch_dtype=torch.bfloat16).to('cuda').eval()
        self.answers=self.tokenizer.convert_tokens_to_ids(['no','yes'])
        if len(set(self.answers))!=2 or self.tokenizer.unk_token_id in self.answers:raise ValueError('Answer token error')
        volume.commit();torch.cuda.synchronize()
        self.load_seconds=time.perf_counter()-started
        self.runtime={'torch':str(torch.__version__),'transformers':str(transformers.__version__),
                      'cuda':str(torch.version.cuda)}

    def score_request(self,request,input_binding):
        import torch
        import json
        result={'status':'failed','operation':'score','model':self.model_name,'revision':self.revision,
                'batch_size':self.batch_size,'max_tokens':MAX_TOKENS,'dtype':'bfloat16',
                'request_sha256':request['request_sha256'],'input_binding':input_binding,
                'container_id':os.environ.get('MODAL_TASK_ID'),'runtime':self.runtime,'gpu':self.gpu,
                'load_seconds':self.load_seconds,'output_tokens':0}
        result['worker_pins']=worker_pins()
        started=time.perf_counter();torch.cuda.reset_peak_memory_stats()
        print(f'RERANK_START request={request["id"]} model={self.model_name} pairs={len(request["documents"])}',flush=True)
        try:
            token_rows=rows(self.tokenizer,request)
            result['pair_tokens']=[len(r) for r in token_rows];result['input_tokens']=sum(result['pair_tokens'])
            scores=[];padded=0
            with torch.inference_mode():
                for offset in range(0,len(token_rows),self.batch_size):
                    if offset%(self.batch_size*8)==0:
                        print(f'RERANK_PROGRESS request={request["id"]} pairs_done={offset}/{len(token_rows)}',flush=True)
                    batch=self.tokenizer.pad({'input_ids':token_rows[offset:offset+self.batch_size]},padding=True,
                              return_attention_mask=True,return_tensors='pt')
                    padded+=batch['input_ids'].numel()
                    logits=self.model(**batch.to('cuda'),use_cache=False,logits_to_keep=1).logits
                    scores.extend(logits[:,-1,self.answers].float().softmax(dim=-1)[:,1].tolist())
            torch.cuda.synchronize()
            result.update(status='success',scores=scores,padded_input_tokens=padded)
        except Exception as error:
            result['error']=f'{type(error).__name__}: {error}'
        finally:
            free,total=torch.cuda.mem_get_info()
            result.update(score_seconds=time.perf_counter()-started,
                peak_allocated_bytes=torch.cuda.max_memory_allocated(),peak_reserved_bytes=torch.cuda.max_memory_reserved(),
                device_free_bytes=free,device_total_bytes=total)
            print(f'RERANK_END request={request["id"]} status={result["status"]} seconds={result["score_seconds"]:.3f}',flush=True)
        return json.dumps(result,allow_nan=False)

@app.cls(image=image,gpu='L4',volumes={CACHE:volume},min_containers=0,max_containers=1,
         scaledown_window=60,startup_timeout=900,timeout=600,retries=0,include_source=False)
class Replay4B(Worker):
    @modal.enter()
    def load(self):self.load_model()
    @modal.method()
    def score(self,request,input_binding):return self.score_request(request,input_binding)

@app.cls(image=image,gpu='L4',volumes={CACHE:volume},min_containers=0,max_containers=1,
         scaledown_window=60,startup_timeout=900,timeout=600,retries=0,include_source=False)
class Parity06B(Worker):
    model_name=BASE_MODEL;revision=BASE_REVISION;batch_size=8
    @modal.enter()
    def load(self):self.load_model()
    @modal.method()
    def score(self,request,input_binding):return self.score_request(request,input_binding)
