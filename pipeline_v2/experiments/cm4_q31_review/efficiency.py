"""Exact supplied-trace comparison; no model-forward or safe-removal claims."""
from .contracts import VERSION, BINDING, TRACE_FIELDS, binding, strict, unknown, canonical_json


def compare_traces(case):
    strict(case, ('version', *BINDING, 'operation_request_id', 'kept_trace', 'omitted_trace', 'classification'),
           ('version', *BINDING, 'operation_request_id', 'kept_trace', 'omitted_trace', 'classification'))
    ids = binding(case)
    if case['classification'] not in ('SIMULATED', 'LOG_OBSERVED'):
        raise ValueError('Invalid trace classification')
    if not isinstance(case['operation_request_id'], str) or not case['operation_request_id']:
        raise ValueError('Missing operation request ID')
    traces = [case['kept_trace'], case['omitted_trace']]
    missing = []
    values = []
    for side, trace in zip(('kept', 'omitted'), traces):
        if not isinstance(trace, list): raise ValueError('Trace must be an array')
        if not trace: missing.append(side + ':trace')
        unwrapped = []
        for index, step in enumerate(trace):
            strict(step, TRACE_FIELDS, ())
            known = {}
            for field in TRACE_FIELDS:
                if field not in step:
                    missing.append(f'{side}:{index}:{field}')
                    continue
                wrapper = step[field]
                strict(wrapper, ('observed', 'value'), ('observed',))
                if type(wrapper['observed']) is not bool:
                    raise ValueError('Observed flag must be boolean')
                encoded = canonical_json(wrapper['value']) if 'value' in wrapper else None
                if not wrapper['observed'] or 'value' not in wrapper or unknown(wrapper.get('value')):
                    missing.append(f'{side}:{index}:{field}')
                else:
                    known[field] = encoded
            unwrapped.append(known)
        values.append(unwrapped)
    difference = None
    for index, (kept, omitted) in enumerate(zip(*values)):
        for field in TRACE_FIELDS:
            if field in kept and field in omitted and not unknown(kept[field]) and not unknown(omitted[field]) and kept[field] != omitted[field]:
                difference = dict(checkpoint=index, field=field)
                break
        if difference: break
    if difference is None and not missing and len(traces[0]) != len(traces[1]):
        difference = dict(checkpoint=min(map(len, traces)), field='trace_length')
    outcome = ('DIFFERENT' if difference else 'UNKNOWN' if missing else
               'SIMULATED_TRACE_EQUIVALENT' if case['classification'] == 'SIMULATED' else 'SUPPLIED_TRACE_EQUIVALENT')
    return dict(version=VERSION, analysis='efficiency_counterfactual', **ids, operation_request_id=case['operation_request_id'],
        classification=case['classification'], outcome=outcome, first_difference=difference, missing_proof=missing,
        first_difference_scope='FIRST_OBSERVED_DIFFERENCE',
        reuse_conditions=list(TRACE_FIELDS), runtime_removal_authorized=False, savings_usd=None,
        model_forward_equivalence='UNKNOWN', verdict_reuse_authorized=False)
