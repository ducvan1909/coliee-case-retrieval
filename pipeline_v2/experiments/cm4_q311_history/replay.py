"""Bounded twelve-operation supplied-fixture comparison, no model continuation."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from pipeline_v2.experiments.cm4_q31_review.contracts import strict, canonical_json, VERSION as TRACE_VERSION
from pipeline_v2.experiments.cm4_q31_review.efficiency import compare_traces
from .adapter import VERSION, IDS, _hash


def replay_operations(value):
    fields=('version','selection','operations','selection_sha256','source_inventory_sha256')
    strict(value, fields, fields)
    if value['version'] != VERSION or not isinstance(value['selection'], list) or not isinstance(value['operations'], list): raise ValueError('Invalid replay export')
    if (not _hash(value['source_inventory_sha256']) or value['selection_sha256']!=sha256(canonical_json(value['selection']).encode('utf-8')).hexdigest()):
        raise ValueError('Replay selection/inventory binding mismatch')
    approved=json.loads(Path(__file__).with_name('approved_operations.json').read_text(encoding='utf-8'))
    if (value['source_inventory_sha256']!=approved['source_inventory_sha256']
            or value['selection_sha256']!=approved['selection_sha256']
            or value['selection']!=approved['selection']):
        raise ValueError('Replay outside approved twelve operations')
    selected = {}
    for row in value['selection']:
        strict(row, ('request_id','action_name'), ('request_id','action_name'))
        if row['request_id'] in selected: raise ValueError('Duplicate selected operation')
        selected[row['request_id']] = row['action_name']
    if len(selected)!=12 or Counter(selected.values())!={'read_case_passages':3,'read_query_citation_context':9}:
        raise ValueError('Replay requires exactly 3+9 selected operations')
    results, seen = [], set()
    for row in value['operations']:
        keys = (*IDS,'request_id','action_name','classification','kept_trace','omitted_trace')
        strict(row, keys, keys)
        rid = row['request_id']
        if rid in seen or selected.get(rid)!=row['action_name']: raise ValueError('Operation outside locked selection')
        seen.add(rid)
        result = compare_traces(dict(version=TRACE_VERSION, **{key:row[key] for key in IDS},
            operation_request_id=rid, classification=row['classification'], kept_trace=row['kept_trace'], omitted_trace=row['omitted_trace']))
        state_incomplete=False
        for side in ('kept_trace','omitted_trace'):
            for index,step in enumerate(row[side]):
                wrapper=step.get('state',{})
                state=wrapper.get('value') if isinstance(wrapper,dict) else None
                if not isinstance(state,dict) or 'feedback' not in state or not isinstance(state.get('request_order'),list):
                    result['missing_proof'].append(f'{side}:{index}:feedback/request_order')
                    state_incomplete=True
        if state_incomplete:
            result['outcome']='UNKNOWN'
            result['first_difference']=None
        if result['missing_proof'] and result['outcome'] in ('SIMULATED_TRACE_EQUIVALENT','SUPPLIED_TRACE_EQUIVALENT'):
            result['outcome']='UNKNOWN'
        result.update(mode='ADVISORY_ONLY', action_name=row['action_name'], stop_at_first_divergence=True,
                      downstream_after_divergence='NOT_REPLAYED', live_savings_usd=None)
        results.append(result)
    if seen != set(selected): raise ValueError('Incomplete selected operations')
    return results
