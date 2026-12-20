"""Exact CPU tokenizer check; local pinned snapshot only, never download."""
from pathlib import Path
from pipeline_v2.experiments.context_manager_v2.reranker_protocol import REVISION,INSTRUCTION,MAX_TOKENS
PREFIX='<|im_start|>system\nJudge whether the Document meets the requirements based on the Query and the Instruct provided. Note that the answer can only be "yes" or "no".<|im_end|>\n<|im_start|>user\n'
SUFFIX='<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n'

def load_local(directory=None):
    path=Path(directory).resolve() if directory else Path.home()/'.cache/huggingface/hub/models--Qwen--Qwen3-Reranker-0.6B/snapshots'/REVISION
    if path.name!=REVISION or path.parent.name!='snapshots' or path.parent.parent.name!='models--Qwen--Qwen3-Reranker-0.6B':raise ValueError('Tokenizer must be exact pinned HF snapshot for configured model/revision')
    if not (path/'tokenizer.json').is_file():return None
    try:
        from transformers import AutoTokenizer
        return AutoTokenizer.from_pretrained(str(path),local_files_only=True,trust_remote_code=False,padding_side='left')
    except (ImportError,OSError,ValueError):return None

def check(query,documents,tokenizer):
    if tokenizer is None:return {'token_status':'UNKNOWN','token_reason':'Exact pinned local tokenizer unavailable','pair_tokens':None,'over_limit_indices':[]}
    prefix=tokenizer.encode(PREFIX,add_special_tokens=False);suffix=tokenizer.encode(SUFFIX,add_special_tokens=False)
    counts=[len(prefix)+len(tokenizer.encode(f'<Instruct>: {INSTRUCTION}\n<Query>: {query}\n<Document>: {doc}',add_special_tokens=False))+len(suffix) for doc in documents]
    bad=[i for i,n in enumerate(counts) if n>MAX_TOKENS]
    return {'token_status':'INVALID' if bad else 'READY','token_reason':'Pair exceeds protocol cap' if bad else 'Exact pinned worker template',
            'pair_tokens':counts,'over_limit_indices':bad}
