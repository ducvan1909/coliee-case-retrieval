"""Explicit Modal adapters. Construction is local; handle lookup only in submit/run."""
import re
from pipeline_v2.agent_harness.contracts import HarnessError


EMBEDDING_ATTESTATION_PATHS = (
    'pipeline_v2/deployments/modal_opt_v2/engine.py',
    'pipeline_v2/deployments/modal_opt_v2/qwen3_embed.py',
)


def validate_embedding_code(code):
    """Require explicit engine/wrapper SHA pins before any embedding submission."""
    if not isinstance(code, dict) or any(
            not isinstance(code.get(name), str)
            or re.fullmatch('[a-f0-9]{64}', code[name]) is None
            for name in EMBEDDING_ATTESTATION_PATHS):
        raise HarnessError('Embedding attestation requires pinned V2 engine/wrapper SHA256')


class ModalEmbedding:
    def __init__(self,profile,tokenizer,code,function_id,*,environment_name=None):
        self.profile,self.tokenizer,self.code,self.function_id=profile,tokenizer,code,function_id
        self.environment_name=environment_name
        self.method=None;self.instance=None

    def handle(self):
        if self.method is None:
            import modal
            p=self.profile['embedding'];instance=modal.Cls.from_name(p['modal_app'],p['modal_class'],
                **({'environment_name':self.environment_name} if self.environment_name is not None else {}))()
            method=instance.encode.hydrate()
            if method.object_id!=self.function_id:raise HarnessError('Embedding function pin mismatch')
            self.method=method;self.instance=instance
        return self.method

    def update_autoscaler(self,**settings):
        self.handle()  # Verify the method pin on this same instance before changing its pool.
        return self.instance.update_autoscaler(**settings)

    def submit(self,payload):
        validate_embedding_code(self.code)
        return self.handle().spawn(payload['texts'],'query')
    def resolve(self,call_id):
        import modal
        return modal.FunctionCall.from_id(call_id)
    def validate(self,raw,payload):
        validate_embedding_code(self.code)
        from pipeline_v2.full_search.query_attestation import validate_embedding_response
        validate_embedding_response(raw,payload['texts'],'query',self.profile,self.tokenizer,self.code)


class ModalRanking:
    def __init__(self,function_id,*,environment_name=None):
        self.function_id=function_id;self.method=None;self.instance=None
        self.environment_name=environment_name
    def handle(self):
        if self.method is None:
            import modal
            from pipeline_v2.experiments.context_manager_v2.reranker_protocol import APP_NAME
            instance=modal.Cls.from_name(APP_NAME,'Reranker',
                **({'environment_name':self.environment_name} if self.environment_name is not None else {}))()
            method=instance.score.hydrate()
            if method.object_id!=self.function_id:raise HarnessError('Reranker function pin mismatch')
            self.method=method;self.instance=instance
        return self.method
    def update_autoscaler(self,**settings):
        self.handle()
        return self.instance.update_autoscaler(**settings)
    def submit(self,payload):return self.handle().spawn(payload['request_id'],payload['query'],payload['documents'])
    def resolve(self,call_id):
        import modal
        return modal.FunctionCall.from_id(call_id)
    def validate(self,raw,payload):
        from pipeline_v2.experiments.context_manager_v2.reranker_modal import ModalReranker
        ModalReranker._validate(raw,payload['request_id'],len(payload['documents']))


def exclusive_phase_update(embedding,reranker):
    """SDK1.5.3 public API. Caller explicitly owns these service pools for this run."""
    def update(name,settings):
        if name not in ('embedding','reranker'):raise HarnessError('Unknown helper phase')
        provider=embedding if name=='embedding'else reranker
        provider.update_autoscaler(**settings)
    return update
