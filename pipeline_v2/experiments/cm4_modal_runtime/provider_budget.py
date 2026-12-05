"""Durable conservative rerank reservations in the isolated frozen-code worker."""
import json
from pathlib import Path


class BudgetedReranker:
    def __init__(self,base,budget,*,allow_provider=False):
        from pipeline_v2.agent_harness.contracts import HarnessError
        self.base,self.budget,self.allow_provider=base,budget,allow_provider
        for key in ('max_requests','max_reserved_tokens'):
            if type(budget.get(key))is not int or not 0<=budget[key]<2**50:
                raise HarnessError('Finite reranker caps required')

    def __call__(self,query,documents):
        from pipeline_v2.agent_harness.contracts import HarnessError,fingerprint
        from pipeline_v2.experiments.context_manager_v2.reranker_protocol import APP_NAME,MODEL,REVISION,INSTRUCTION,MAX_TOKENS,BATCH_SIZE
        from pipeline_v2.experiments.context_manager_v1.core import write_once
        request=fingerprint([APP_NAME,MODEL,REVISION,INSTRUCTION,MAX_TOKENS,BATCH_SIZE,
                             self.base.function_id,query,documents])
        root=self.base.directory/request
        # Completed exact-cache reads incur no second reservation/provider call.
        if (root/'result.json').exists():
            result=json.loads((root/'result.json').read_bytes())
            self.base._validate(result,request,len(documents))
            return result['scores']
        if not self.allow_provider: raise HarnessError('Provider forbidden during native local preflight')
        if (root/'budget_reservation.json').exists() or (root/'admission.json').exists():
            raise HarnessError('Reranker already reserved/admitted without result; no resend')
        reservations=[json.loads(p.read_bytes()) for p in self.base.directory.glob('*/budget_reservation.json')]
        reserved=MAX_TOKENS*len(documents)
        if (len(reservations)+1>self.budget['max_requests'] or
                sum(r['reserved_input_tokens'] for r in reservations)+reserved>self.budget['max_reserved_tokens']):
            raise HarnessError('Reranker finite budget exceeded before provider call')
        write_once(root/'budget_reservation.json',{'request_id':request,'pair_count':len(documents),
            'reserved_input_tokens':reserved,'policy':'max_tokens_per_pair_reservation_v1'})
        return self.base(query,documents)

    def usage(self):
        value=self.base.usage()
        reservations=[json.loads(p.read_bytes()) for p in self.base.directory.glob('*/budget_reservation.json')]
        return {**value,'budget_reserved_requests':len(reservations),
                'budget_reserved_tokens':sum(r['reserved_input_tokens'] for r in reservations),
                'unknown_reservations':sum(not (self.base.directory/r['request_id']/'result.json').exists()
                                           for r in reservations),
                'budget':self.budget}
