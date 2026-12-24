"""Enforce finite native budgets at durable writes, without editing frozen solver code."""
from functools import wraps

from pipeline_v2.experiments.context_manager_v2.runtime_snapshot import StateView

VERSION='p3-controller-boundary-budget-v1'


class ControllerBudgetStop(RuntimeError):
    pass


def _usage_reason(state,budget,*,next_input=None,next_output=None,action=False,provider_usage=False):
    if provider_usage:
        from pipeline_v2.agent_harness.contracts import WorkflowPaused
        from pipeline_v2.experiments.context_manager_v2 import grammar_compat
        if grammar_compat.invalid_request_receipt(getattr(state, 'last_receipt', None)):
            raise WorkflowPaused('PAUSED', 'grammar_compat:upstream_invalid_request')
    usage=state.usage()
    unknown_fields = ('unknown_receipts', 'unknown_input_token_requests', 'unknown_output_token_requests',
                      'unknown_provider_latency_requests')
    if provider_usage:
        unknown_fields=unknown_fields[:-1]  # generation latency is optional for HTTP APIs
    if (state.in_flight or state.active_action
            or any(usage.get('unresolved_'+key, usage.get(key, 0)) for key in unknown_fields)):
        return 'controller_usage_unknown'
    charged_input,charged_output=usage['charged_input_tokens'],usage['charged_output_tokens']
    receipts=state.receipts
    # Ordinary replay states retain the original collection path. Runtime views
    # project only the counters needed for each visited receipt, never payloads.
    requests=None if isinstance(state,StateView) else state.requests
    for request_id,receipt in receipts.items():
        request=state.request_budget_limits(request_id) if isinstance(state,StateView) else requests[request_id]
        if ((receipt.get('input_tokens') or 0)>(budget.max_payload_tokens if provider_usage else request['admitted_input_tokens']) or
                (receipt.get('output_tokens') or 0)>request['output_token_cap']):
            return 'controller_admission_overage'
    if budget.max_input_tokens is not None and charged_input>budget.max_input_tokens: return 'controller_input_overage'
    if budget.max_total_tokens is not None and charged_input+charged_output>budget.max_total_tokens:
        return 'controller_total_overage'
    if action and budget.max_actions is not None and usage['actions']>=budget.max_actions: return 'controller_action_cap'
    if next_input is not None:
        if type(next_input)is not int or next_input<0 or type(next_output)is not int or next_output<0:
            return 'controller_invalid_admission_usage'
        if budget.max_requests is not None and usage['requests']>=budget.max_requests: return 'controller_request_cap'
        if budget.max_actions is not None and usage['actions']>=budget.max_actions: return 'controller_action_cap'
        if next_input>budget.max_payload_tokens: return 'controller_payload_cap'
        if next_output>budget.max_output_tokens: return 'controller_output_cap'
        if budget.max_input_tokens is not None and charged_input+next_input>budget.max_input_tokens: return 'controller_input_cap'
        if budget.max_total_tokens is not None and charged_input+charged_output+next_input+next_output>budget.max_total_tokens:
            return 'controller_total_cap'
    return None


def install_controller_budget(engine,trace=None,*,provider_usage=False):
    """All counters derive from native append-only events, so resume cannot reset them."""
    if getattr(engine,'_p3_controller_budget_installed',False):
        raise RuntimeError('Controller budget enforcement already installed')
    engine._p3_controller_budget_installed=True
    budget=engine.harness.budget;original_write=engine.harness._write
    def stop(reason):
        state=engine.state()
        if state.final is None: engine.stop(reason,status='budget')
        if trace is not None:
            trace.emit('controller_budget_stop',policy=VERSION,reason=reason,usage=engine.state().usage())
    def write(db,state,kind,**fields):
        reason=None
        if kind in ('request_admitted','action_started') and state.final is not None:
            raise ControllerBudgetStop('controller_already_terminal')
        if kind=='request_admitted':
            reason=_usage_reason(state,budget,provider_usage=provider_usage,next_input=fields['admitted_input_tokens'],next_output=fields['output_token_cap'])
        elif kind=='action_started':
            reason=_usage_reason(state,budget,provider_usage=provider_usage,action=True)
        if reason: raise ControllerBudgetStop(reason)
        return original_write(db,state,kind,**fields)
    engine.harness._write=write
    original_prepare,original_execute,original_reply=engine.prepare,engine.execute_pending,engine.reply
    @wraps(original_prepare)
    def prepare(*args,**kwargs):
        # Dry prepare must remain a pure preview; guards still protect every actual admission.
        if kwargs.get('admit',True):
            state=engine.state()
            if state.final is None:
                reason=_usage_reason(state,budget,provider_usage=provider_usage,next_input=0,next_output=0)
                if reason: stop(reason);return {'status':'budget','model_requests':0,'admitted':False}
        try: return original_prepare(*args,**kwargs)
        except ControllerBudgetStop as exc:
            stop(str(exc));return {'status':'budget','reason':str(exc),'model_requests':0,'admitted':False}
    @wraps(original_execute)
    def execute(*args,**kwargs):
        state=engine.state()
        if state.final is not None: return state.snapshot()
        try: return original_execute(*args,**kwargs)
        except ControllerBudgetStop as exc:
            stop(str(exc));return engine.state().snapshot()
    @wraps(original_reply)
    def reply(*args,**kwargs):
        result=original_reply(*args,**kwargs)
        state=engine.state()
        reason=_usage_reason(state,budget,provider_usage=provider_usage)
        # Exact-cap receipts may execute their pending action; only actual overages/unknown stop now.
        if reason: stop(reason)
        return result
    engine.prepare,engine.execute_pending,engine.reply=prepare,execute,reply
    return {'policy':VERSION if not provider_usage else 'openrouter-controller-boundary-budget-v1','caps':dict(vars(budget))}
