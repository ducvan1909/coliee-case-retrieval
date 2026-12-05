"""Local prepare; AG runs the closed A/B experiment sequentially on Modal."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
from time import perf_counter

from pipeline_v2.experiments.cm4_modal_runtime import fresh_case as fresh, survey_ab as ab
from pipeline_v2.experiments.cm4_modal_runtime.archive_reference import reference
from pipeline_v2.experiments.cm4_modal_runtime.bundle import digest, prepare_update, read_json, write_once
from pipeline_v2.reviews.cm4_pre_effect_continuation_20261130.run import client

ROOT = Path(__file__).resolve().parents[3]
DIRECTORY = Path(__file__).resolve().parent
HOME = ROOT/'cache/sab01'
BUNDLE = ROOT/'cache/sab01-bundle'
BASE = ROOT/'cache/cm4-modal-bundle-20261129-131326/manifest.json'
BASE_SHA = '7d14796aeb10e19f80c695306320a98da3693059d8fdd4aebdf77797a5590bea'
REUSE = '5ac3a7ee7e9d0cf687f34730'


def arm_dir(arm):
    ab.contract(arm)
    return HOME/arm


def config_name(arm):
    return 'cm4-'+ab.CAMPAIGN+'-'+arm+'.json'


def prepare():
    if HOME.exists() or BUNDLE.exists():
        raise ValueError('Fresh A/B namespace required; preserve existing artifacts')
    if digest(ROOT/'data/task1_train_files_2026/cases'/fresh.QUERY) != fresh.QUERY_SHA:
        raise ValueError('Source differs')
    fresh.execution_target(ROOT)
    prepare_update(ROOT, BASE, BUNDLE, expected_base_sha256=BASE_SHA)
    manifest_sha = digest(BUNDLE/'manifest.json')
    write_once(BUNDLE/'archive-reference.json', reference(read_json(BUNDLE/'manifest.json'), REUSE))
    items = [{'local_path': str((BUNDLE/name).resolve()),
              'remote_path': 'bundles/'+manifest_sha[:24]+'/'+name,
              'sha256': digest(BUNDLE/name), 'bytes': (BUNDLE/name).stat().st_size}
             for name in ('manifest.json', 'base-manifest.json', 'overlay.tar', 'archive-reference.json')]
    configs = {}
    for arm in ab.RUNS:
        path = arm_dir(arm)/'launch.json'
        write_once(path, ab.launch(manifest_sha, arm))
        configs[arm] = {'config_relative': config_name(arm), 'config_sha256': digest(path),
                        'run_id': ab.RUNS[arm], 'survey_ab': ab.contract(arm)}
        items.append({'local_path': str(path.resolve()), 'remote_path': 'specs/'+config_name(arm),
                      'sha256': digest(path), 'bytes': path.stat().st_size})
    plan = {'version': ab.VERSION, 'campaign_id': ab.CAMPAIGN, 'manifest_sha256': manifest_sha,
            'bundle_id': manifest_sha[:24], 'bundle': str(BUNDLE.resolve()), 'stage': ab.STAGE,
            'arms': configs, 'upload_items': items, 'upload_bytes': sum(i['bytes'] for i in items),
            'per_arm_caps': {'controller': 1109, 'embedding': 23, 'reranker': 24,
                             'payload_tokens': 8500, 'output_tokens': 1024},
            'aggregate_request_ceiling': {'controller': 2218, 'embedding': 46, 'reranker': 48},
            'historical_allowance_reset': False, 'archive_reused_from': REUSE, 'prepare_model_calls': 0}
    plan['operator_sha256'] = digest(Path(__file__))
    write_once(HOME/'plan.json', plan)
    return plan


def check():
    plan = read_json(HOME/'plan.json')
    if (plan['version'] != ab.VERSION or plan['campaign_id'] != ab.CAMPAIGN
            or plan.get('operator_sha256') != digest(Path(__file__))
            or plan['stage'] != ab.STAGE or set(plan['arms']) != set(ab.RUNS)
            or plan['bundle_id'] != plan['manifest_sha256'][:24]
            or Path(plan['bundle']).resolve() != BUNDLE.resolve()
            or plan['historical_allowance_reset'] is not False
            or plan['per_arm_caps'] != {'controller': 1109, 'embedding': 23, 'reranker': 24,
                                      'payload_tokens': 8500, 'output_tokens': 1024}
            or plan['aggregate_request_ceiling'] != {'controller': 2218, 'embedding': 46, 'reranker': 48}):
        raise ValueError('A/B plan scope differs')
    manifest = read_json(BUNDLE/'manifest.json')
    if digest(BUNDLE/'manifest.json') != plan['manifest_sha256']:
        raise ValueError('Bundle differs')
    for arm in ab.RUNS:
        path = arm_dir(arm)/'launch.json'
        expected = {'config_relative': config_name(arm), 'config_sha256': digest(path),
                    'run_id': ab.RUNS[arm], 'survey_ab': ab.contract(arm)}
        if plan['arms'][arm] != expected:
            raise ValueError('Arm descriptor differs')
        ab.validate_launch(read_json(path), plan['manifest_sha256'], ab.RUNS[arm])
    for name, pin in manifest['code'].items():
        if digest(ROOT/name) != pin:
            raise ValueError('Code changed after prepare: '+name)
    fresh.execution_target(ROOT)
    expected_paths = {str((BUNDLE/n).resolve()): 'bundles/'+plan['bundle_id']+'/'+n for n in (
        'manifest.json', 'base-manifest.json', 'overlay.tar', 'archive-reference.json')}
    expected_paths.update({str((arm_dir(a)/'launch.json').resolve()): 'specs/'+config_name(a) for a in ab.RUNS})
    actual = {i['local_path']: i['remote_path'] for i in plan['upload_items']}
    if actual != expected_paths or len(plan['upload_items']) != 6:
        raise ValueError('Only the six closed upload items are allowed')
    for item in plan['upload_items']:
        path = Path(item['local_path'])
        if path.stat().st_size != item['bytes'] or digest(path) != item['sha256']:
            raise ValueError('Upload item differs')
    if plan['upload_bytes'] != sum(i['bytes'] for i in plan['upload_items']):
        raise ValueError('Upload byte count differs')
    return plan


def upload():
    plan = check()
    volume = client().Volume.from_name('coliee-cm4-runtime-input-v1', environment_name='main')
    for index, item in enumerate(plan['upload_items'], 1):
        receipt, admission = HOME/f'upload-result-{index:03}.json', HOME/f'upload-admission-{index:03}.json'
        if receipt.exists():
            if read_json(receipt)['item'] != item:
                raise ValueError('Foreign upload receipt')
            continue
        if admission.exists():
            raise RuntimeError('Prior upload uncertain; inspect without overwrite')
        write_once(admission, {'item': item, 'model_calls': 0})
        start = perf_counter()
        try:
            with volume.batch_upload(force=False) as batch:
                batch.put_file(item['local_path'], '/'+item['remote_path'])
        except BaseException as exc:
            write_once(HOME/f'upload-failure-{index:03}.json', {'error_type': type(exc).__name__, 'item': item})
            raise
        write_once(receipt, {'item': item, 'elapsed_seconds': perf_counter()-start, 'model_calls': 0})
    return {'status': 'UPLOADED_A_B_CODE_AND_CONFIGS', 'files': 6, 'bytes': plan['upload_bytes'], 'model_calls': 0}


def validate_result(value, plan, arm):
    if (not isinstance(value, dict) or value.get('bundle_id') != plan['bundle_id']
            or value.get('run_id') != ab.RUNS[arm] or value.get('stage') != ab.STAGE
            or value.get('survey_ab') != ab.contract(arm)
            or value.get('independent_case') is not True or value.get('imported_events') != 0):
        raise ValueError('Foreign A/B result envelope')
    result = value.get('result', {})
    if result.get('status') not in ('complete', 'partial', 'unknown', 'failure'):
        raise ValueError('Invalid terminal status')
    if result.get('query_id') != fresh.QUERY:
        raise ValueError('Foreign query')
    if result['status'] == 'complete' and (
            result.get('whole_case_complete') is not True
            or not (result.get('final') or {}).get('workflow_complete')
            or result.get('query_review_counters', {}).get('passage_review_pending_pairs') != 0):
        raise ValueError('Incomplete work claimed complete')
    return result


def saved_result(plan, arm):
    value, sub = read_json(arm_dir(arm)/'result.json'), read_json(arm_dir(arm)/'submission.json')
    if (sub != {'call_id': value['receipt']['call_id'], 'bundle_id': plan['bundle_id'],
                'run_id': ab.RUNS[arm], 'stage': ab.STAGE}
            or value['receipt']['request_id'] != ab.RUNS[arm]):
        raise ValueError('Foreign cached call receipt')
    return value, validate_result(value['result'], plan, arm)


def submit(arm):
    directory = arm_dir(arm)
    if (directory/'admission.json').exists():
        raise RuntimeError('Arm already admitted; collect saved call, never resend')
    plan = check()
    if arm == 'B':
        _, previous = saved_result(plan, 'A')
        if previous['status'] not in ('complete', 'partial') or previous.get('error'):
            raise RuntimeError('B requires clean terminal A')
        if not (DIRECTORY/'evaluation/A/provenance.json').exists():
            raise RuntimeError('Evaluate and inspect A before submitting B')
    for index, item in enumerate(plan['upload_items'], 1):
        if read_json(HOME/f'upload-result-{index:03}.json')['item'] != item:
            raise ValueError('Upload incomplete')
    modal = client()
    owners = modal.Dict.from_name('coliee-cm4-runtime-owners-v1', environment_name='main')
    if owners.get('global-cpu-owner') is not None or owners.get(ab.grant_key(arm)) is not None:
        raise RuntimeError('CPU/arm already claimed; inspect without resetting grants')
    function = modal.Function.from_name('coliee-cm4-full-runtime-v1', 'execute', environment_name='main').hydrate()
    if function.object_id != fresh.FUNCTION_IDS['cpu']:
        raise RuntimeError('CPU endpoint changed')
    stats = function.get_current_stats()
    if stats.backlog or stats.num_running_inputs or stats.num_total_runners:
        raise RuntimeError('CPU must be idle')
    write_once(directory/'admission.json', {'bundle_id': plan['bundle_id'], 'run_id': ab.RUNS[arm],
        'stage': ab.STAGE, 'survey_ab': ab.contract(arm), 'config_sha256': plan['arms'][arm]['config_sha256'],
        'spawn_outcome': 'unknown_until_call_id_saved', 'historical_allowance_reset': False})
    call = function.spawn(plan['bundle_id'], ab.RUNS[arm], ab.STAGE, config_name(arm))
    sub = {'call_id': call.object_id, 'bundle_id': plan['bundle_id'], 'run_id': ab.RUNS[arm], 'stage': ab.STAGE}
    write_once(directory/'submission.json', sub)
    return sub


def collect(arm):
    plan = check()
    if (arm_dir(arm)/'result.json').exists():
        return saved_result(plan, arm)[0]
    sub = read_json(arm_dir(arm)/'submission.json')
    if (sub['bundle_id'], sub['run_id'], sub['stage']) != (plan['bundle_id'], ab.RUNS[arm], ab.STAGE):
        raise ValueError('Foreign submission')
    from pipeline_v2.agent_harness.modal_qwen import ModalQwenTransport
    modal = client()
    receipt = {'request_id': ab.RUNS[arm], 'call_id': sub['call_id']}
    try:
        result = ModalQwenTransport._wait_for_result(modal.FunctionCall.from_id(sub['call_id']), receipt,
                                                    component='survey_ab_cpu')
    except BaseException as exc:
        index = len(list(arm_dir(arm).glob('collect-failure-*.json')))+1
        write_once(arm_dir(arm)/f'collect-failure-{index:03}.json',
                   {'error_type': type(exc).__name__, 'receipt': receipt, 'resend_authorized': False})
        raise
    value = {'receipt': receipt, 'result': result}
    write_once(arm_dir(arm)/'result.json', value)
    validate_result(result, plan, arm)
    return value


def evaluate_saved(arm):
    plan = check()
    _, result = saved_result(plan, arm)
    out = DIRECTORY/'evaluation'/arm
    if out.exists():
        raise ValueError('Preserve existing evaluation; do not overwrite')
    desc = result.get('terminal_review')
    if (not isinstance(desc, dict) or desc.get('path') != 'work/terminal-review.json'
            or type(desc.get('bytes')) is not int or not 0 < desc['bytes'] <= 64*1024*1024
            or not isinstance(desc.get('sha256'), str) or len(desc['sha256']) != 64
            or any(c not in '0123456789abcdef' for c in desc['sha256'])):
        raise ValueError('Missing/invalid terminal review; keep failure/unknown result')
    volume = client().Volume.from_name('coliee-cm4-runtime-state-v1', environment_name='main')
    raw = b''.join(volume.read_file('runs/'+ab.RUNS[arm]+'/blobs/'+desc['sha256']))
    if len(raw) != desc['bytes'] or sha256(raw).hexdigest() != desc['sha256']:
        raise ValueError('Terminal review differs')
    review = json.loads(raw)
    if (review.get('query_id') != fresh.QUERY or review.get('query_contract') != fresh.contract()
            or review.get('survey_ab') != ab.contract(arm) or review.get('gold_included') is not False
            or review['prediction'] != result['prediction'] or review.get('missing_record_refs')
            or not isinstance(review.get('survey_audit'), dict)):
        raise ValueError('Foreign or incomplete review')
    for row in review['source_records'].values():
        case = row['case_id']
        if not isinstance(case, str) or Path(case).name != case or not case.endswith('.txt'):
            raise ValueError('Unsafe source filename')
        data = (ROOT/'data/task1_train_files_2026/cases'/case).read_bytes()
        a, b = row['span_bytes']
        if type(a) is not int or type(b) is not int or not 0 <= a < b <= len(data):
            raise ValueError('Invalid source span')
        if (sha256(data).hexdigest() != row['source_hash'] or data[a:b].decode() != row['text']
                or sha256(data[a:b]).hexdigest() != row['text_sha256']):
            raise ValueError('Source provenance differs')
    # Gold is opened only here, after verifying the saved terminal artifact.
    from pipeline_v2.experiments.cm4_citation_p3.evaluator import evaluate
    gold = ROOT/'data/task1_train_files_2026/clean_task1_train_labels_2026.json'
    metrics = evaluate({'query_ids': [fresh.QUERY], 'arms': ['citation_native_v2']}, [{
        'query_id': fresh.QUERY, 'arm': 'citation_native_v2', 'status': result['status'],
        'prediction': result['prediction'], 'cost': result['cost'], 'execution_kind': 'model',
        'coverage': {'whole_case_complete': result['whole_case_complete']}}], read_json(gold), mode='absolute')
    expected = set(read_json(gold)[fresh.QUERY])
    rows = review['query_review']['queries']
    stages = {'shortlist': {c for r in rows.values() for c in r['candidate_ids']},
              'raw_exposed': {c for r in rows.values() for c in r['raw_exposed']},
              'selected': set(result['prediction'])}
    out.mkdir(parents=True)
    (out/'terminal-review.json').write_bytes(raw)
    write_once(out/'metrics.json', metrics)
    write_once(out/'survey-audit.json', review['survey_audit'])
    write_once(out/'funnel.json', {key: {'unique_cases': len(cases), 'gold_present': sorted(cases & expected),
               'gold_missing': sorted(expected-cases)} for key, cases in stages.items()})
    provenance = {'result_sha256': digest(arm_dir(arm)/'result.json'), 'terminal_review_sha256': desc['sha256'],
        'gold_source_sha256': digest(gold), 'source_refs_verified': len(review['source_records']),
        'survey_ab': ab.contract(arm), 'gold_opened_offline_only': True, 'new_model_calls': 0}
    write_once(out/'provenance.json', provenance)
    return {'status': 'EVALUATED_OFFLINE', 'arm': arm, 'whole_case_complete': result['whole_case_complete'],
            'metrics': metrics['arms']['citation_native_v2'], 'output': str(out), 'model_calls': 0}


def compare():
    plan, values = check(), {}
    for arm in ab.RUNS:
        _, result = saved_result(plan, arm)
        directory = DIRECTORY/'evaluation'/arm
        provenance = read_json(directory/'provenance.json')
        if (provenance['result_sha256'] != digest(arm_dir(arm)/'result.json')
                or provenance['survey_ab'] != ab.contract(arm)):
            raise ValueError('Evaluation provenance differs')
        audit = read_json(directory/'survey-audit.json')
        metrics = read_json(directory/'metrics.json')['arms']['citation_native_v2']
        values[arm] = {'status': result['status'], 'error': result.get('error'),
            'whole_case_complete': result['whole_case_complete'], 'cost': result['cost'],
            'components': result['components'], 'cache': result.get('cache'),
            'survey': audit['by_phase'].get('survey'), 'coverage': audit['coverage'],
            'source_need_count': len(audit['needs']), 'action_counts': audit['action_counts'],
            'observed_metrics': metrics['observed_metrics_full_denominator'], 'final_micro': metrics['final_micro']}
    report = {'campaign_id': ab.CAMPAIGN, 'bundle_id': plan['bundle_id'], 'arms': values,
        'semantic_miss_rate': None, 'semantic_miss_rate_reason': 'Needs require manual comparison with original A; gold B does not label every need',
        'limitations': ['Single known regression case, one execution per arm',
            'A/B changes the approved package together; cannot attribute improvement to one component',
            'Partial, error, retry and unknown costs remain included; no automatic savings verdict'], 'model_calls': 0}
    write_once(DIRECTORY/'comparison.json', report)
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('prepare', 'inspect', 'upload', 'submit', 'collect', 'evaluate', 'compare'))
    parser.add_argument('--arm', choices=tuple(ab.RUNS))
    args = parser.parse_args()
    if args.command in ('submit', 'collect', 'evaluate'):
        if args.arm is None:
            parser.error('--arm A or B is required')
        value = {'submit': submit, 'collect': collect, 'evaluate': evaluate_saved}[args.command](args.arm)
    else:
        if args.arm is not None:
            parser.error('--arm is only used with submit/collect/evaluate')
        value = {'prepare': prepare, 'inspect': check, 'upload': upload, 'compare': compare}[args.command]()
    print(json.dumps(value, ensure_ascii=False, indent=2))
