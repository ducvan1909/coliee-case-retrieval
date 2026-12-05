"""Closed two-arm authorization for the approved 053591 survey experiment."""
from copy import deepcopy
import json
import uuid

from . import fresh_case as fresh

VERSION = 'cm4-survey-ab-launch-v1'
CAMPAIGN = 'survey-053591-20261201-01'
STAGE = 'fresh-case'
RUNS = {'A': 'cpu-survey-053591-A-20261201-01',
        'B': 'cpu-survey-053591-B-20261201-01'}
OPTIONS = {
    'A': {'survey_read_order': 'source_order', 'survey_pack_mode': 'single_v1',
          'survey_boundary_policy': 'legacy_v1'},
    'B': {'survey_read_order': 'mechanical_need_observe_v1', 'survey_pack_mode': 'multi_span_v1',
          'survey_boundary_policy': 'sentence_v1'},
}


def contract(arm):
    if not isinstance(arm, str) or arm not in RUNS:
        raise ValueError('Only survey A and B are authorized')
    return {'campaign_id': CAMPAIGN, 'arm': arm, 'run_id': RUNS[arm],
            'query_contract': fresh.contract(), 'survey_options': {
                **OPTIONS[arm], 'survey_priority_group_size': 3, 'survey_max_primary_windows': 2},
            'survey_completion_policy': 'model_controlled_v1',
            'independent_arm': True, 'import_historical_work': False,
            'comparison_scope': 'whole approved package; not a component attribution study'}


def launch(manifest_sha, arm):
    return {'version': VERSION, 'manifest_sha256': manifest_sha,
            'target_run_id': RUNS[contract(arm)['arm']], 'query_contract': fresh.contract(),
            'allow_provider_execution': True, 'max_new_controller_calls': 1109,
            'allow_materialization': True, 'independent_case_authorized': True,
            'import_historical_work': False, 'survey_ab': contract(arm)}


def validate_launch(config, manifest_sha, run_id):
    arm = (config.get('survey_ab') or {}).get('arm')
    if (json.dumps(config, sort_keys=True) != json.dumps(launch(manifest_sha, arm), sort_keys=True)
            or run_id != RUNS[arm]):
        raise ValueError('Exact survey A/B launch required')
    if (type(config['max_new_controller_calls']) is not int
            or any(type(config[k]) is not bool for k in (
                'allow_provider_execution', 'allow_materialization',
                'independent_case_authorized', 'import_historical_work'))):
        raise ValueError('Survey launch requires exact booleans and finite integer scope')
    return config


def grant_key(arm):
    contract(arm)
    return 'survey-ab-grant:' + CAMPAIGN + ':' + arm


def terminal_key(arm):
    contract(arm)
    return 'survey-ab-terminal:' + CAMPAIGN + ':' + arm


def claim(owners, config, bundle_id, *, invocation=None,inspect_task=None):
    arm = config['survey_ab']['arm']
    validate_launch(config, config['manifest_sha256'], config['target_run_id'])
    if bundle_id != config['manifest_sha256'][:24]:
        raise ValueError('Survey bundle identity differs')
    if invocation is None and owners.get('global-cpu-owner') is not None:
        raise RuntimeError('Another CPU run owns global slot')
    if invocation is not None and owners.get(grant_key(arm))is None and owners.get('global-cpu-owner')is not None:
        raise RuntimeError('Another CPU run owns global slot')
    if arm == 'B':
        previous = owners.get(terminal_key('A'))
        if (not previous or previous.get('manifest_sha256') != config['manifest_sha256']
                or previous.get('survey_ab') != contract('A')
                or previous.get('status') not in ('complete', 'partial')):
            raise RuntimeError('B requires clean terminal A from the same bundle')
    owner = {'run_id': RUNS[arm], 'bundle_id': bundle_id, 'stage': STAGE, 'nonce': uuid.uuid4().hex}
    grant = {'version': VERSION, 'run_id': RUNS[arm], 'manifest_sha256': config['manifest_sha256'],
             'survey_ab': contract(arm), 'independent_case': True, 'imported_events': 0,
             'owner': owner, 'controller_requests': 1109, 'embedding_requests': 23, 'reranker_requests': 24}
    restarting=False
    if invocation is not None:
        from .worker_restart import admit,task_info
        grant,restarting=admit(owners,grant_key(arm),grant,invocation,config,inspect_task=inspect_task or task_info)
        owner=grant['owner']
    elif not owners.put(grant_key(arm), grant, skip_if_exists=True):
        raise RuntimeError('Survey arm already admitted; collect same call, never resend')
    terminal=owners.get(terminal_key(arm))
    if terminal is None and not owners.put('global-cpu-owner', owner, skip_if_exists=True)and not(
            invocation is not None and owners.get('global-cpu-owner')==owner):
        raise RuntimeError('Global owner raced; keep survey grant for inspection')
    value={'key': grant_key(arm), 'value': grant}
    return (value,restarting)if invocation is not None else value


def finish(owners, config, result):
    """A terminal marker authorizes B; never release unknown/failure as clean."""
    if (result.get('status') not in ('complete', 'partial') or result.get('error')
            or result.get('unknown_cost', {}).get('input_tokens')
            or result.get('unknown_cost', {}).get('output_tokens')):
        return False
    arm = config['survey_ab']['arm']
    marker = {'manifest_sha256': config['manifest_sha256'], 'survey_ab': contract(arm),
              'status': result['status'], 'terminal_review': deepcopy(result.get('terminal_review'))}
    if not owners.put(terminal_key(arm), marker, skip_if_exists=True)and owners.get(terminal_key(arm))!=marker:
        raise RuntimeError('Survey terminal marker differs')
    return True
