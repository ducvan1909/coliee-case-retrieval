"""Strict, typed semantic comparison for independent controlled fixture branches."""
from copy import deepcopy
from .replay import fingerprint

NORMALIZATION = [
    'Native ledger event at_utc append clocks only',
    'action_result.local_elapsed_ms local mock execution clock only (provider usage/latency retained)',
    'Verified header config.cm23.code and manifest.code_binding: exact per-checkout binding retained in report',
    'Verified manifest.source_revision recomputed from corresponding canonical pre-admission prefix',
    'Verified request_admitted.cm_manifest_sha256 recomputed from the full canonical original manifest',
]


def canonical_evidence(evidence, binding):
    """No arbitrary hash/ref substitution. Every derived value is verified first."""
    value=deepcopy(evidence)
    events=value['events']; manifests=value['manifests']
    if events[0]['config']['cm23']['code'] != binding:
        raise ValueError('Header code binding differs from executing checkout')
    canonical=[]; hashes={}; prefix_map={fingerprint([]):fingerprint([])}
    normalized_manifests={}
    for index,event in enumerate(events):
        prefix_map[fingerprint(events[:index])]=fingerprint(canonical)
        row=deepcopy(event)
        row.pop('at_utc',None)
        if row['kind']=='run_created':row['config']['cm23']['code']='<verified-checkout-code-binding>'
        if row['kind']=='action_result':row.pop('local_elapsed_ms',None)
        if row['kind']=='request_admitted':
            name=row['cm_manifest_path'].split('/')[-1]
            manifest=deepcopy(manifests[name])
            if fingerprint(manifest)!=row['cm_manifest_sha256']:raise ValueError('Admission manifest hash mismatch')
            if manifest['source_revision']!=fingerprint(events[:index]):raise ValueError('Manifest prefix mismatch')
            if manifest['code_binding']!=binding:raise ValueError('Manifest code binding mismatch')
            if manifest['request_id']!=row['request_id']:raise ValueError('Manifest request mismatch')
            manifest['source_revision']=fingerprint(canonical)
            manifest['code_binding']='<verified-checkout-code-binding>'
            hashes[row['cm_manifest_sha256']]=fingerprint(manifest)
            row['cm_manifest_sha256']=fingerprint(manifest)
            normalized_manifests[name]=manifest
        canonical.append(row)
    prefix_map[fingerprint(events)]=fingerprint(canonical)
    # Only the documented state config and locally measured tool-clock aggregate vary.
    # Payload/context/errors and every nested source object remain byte-for-byte data.
    state=deepcopy(value.get('state'))
    if state is not None:
        if state['config']['cm23']['code']!=binding:raise ValueError('State code binding mismatch')
        state['config']['cm23']['code']='<verified-checkout-code-binding>'
    local_total=sum((event.get('local_elapsed_ms') or 0) for event in events if event['kind']=='action_result')
    def usage_clock(usage):
        result=deepcopy(usage)
        if 'observed_tool_elapsed_ms' in result:
            if abs(result['observed_tool_elapsed_ms']-local_total)>1e-6:raise ValueError('Tool-clock accounting mismatch')
            result['observed_tool_elapsed_ms']='<verified-local-tool-clock-sum>'
        return result
    if state is not None:state['usage']=usage_clock(state['usage'])
    result=deepcopy(value.get('result'))
    if result and result.get('manifest'):
        manifest=result['manifest']
        if manifest['code_binding']!=binding or manifest['source_revision'] not in prefix_map:
            raise ValueError('Result manifest binding/prefix mismatch')
        manifest['code_binding']='<verified-checkout-code-binding>'
        manifest['source_revision']=prefix_map[manifest['source_revision']]
    return {'events':canonical,'manifests':normalized_manifests,'result':result,'state':state,
        **{key:deepcopy(value[key]) for key in ('error','context','tokenize_calls','native_calls','token_observations','native_token_observations') if key in value},
        **({'usage':usage_clock(value['usage'])} if 'usage' in value else {})}
