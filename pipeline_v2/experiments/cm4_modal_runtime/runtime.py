"""Stage-gated CPU runtime. Old Windows plans are evidence, never executable plans."""
from copy import deepcopy
from hashlib import sha256
import json
import math
from pathlib import Path
import re
import subprocess
import sys
from time import perf_counter, sleep

from .bundle import (contained, digest, project_origin_path, read_json,
                     verify_bundle, write_once)
from .checkpoint_diagnostics import checkpoint_ack


def _checkpoint(callback, reason):
    if callback is not None:
        return callback(reason)


def run_preflight(root, manifest_path, workdir, checkpoint=None):
    started = perf_counter()
    root, workdir = Path(root).resolve(), Path(workdir).resolve()
    report = verify_bundle(root, manifest_path)
    from pipeline_v2.full_search.local_fast import FastAttestedSparseHybridSession
    with FastAttestedSparseHybridSession(root) as session:
        session._check_db()
        expected = read_json(manifest_path)['retrieval']
        snapshot = {'full_manifest_sha256': session.lexical.binding['manifest.json'],
                    'sparse_manifest_sha256': session.lexical.index_binding['manifest.json'],
                    'embedding_fingerprint': session.fingerprint, 'collection': session.manifest['collection']}
        if snapshot != expected['expected_snapshot']:
            raise ValueError('Restored runtime differs from pinned snapshot')
        if session.db.server_info()['version'] != session.profile['qdrant']['version']:
            raise ValueError('Qdrant version differs from pinned profile')
    report.update(status='PASS_CLOUD_PREFLIGHT', snapshot=snapshot,
                  elapsed_seconds=perf_counter()-started, provider_calls=0)
    write_once(workdir/'preflight.json', report)
    _checkpoint(checkpoint, 'preflight_complete')
    return report


def _gate(workdir, name, manifest_path):
    value = read_json(Path(workdir)/(name+'.json'))
    expected = {'preflight': 'PASS_CLOUD_PREFLIGHT', 'recorded': 'PASS_CLOUD_RECORDED',
                'continuation-preflight': 'PASS_CLOUD_CONTINUATION_PREFLIGHT'}[name]
    if value.get('status') != expected or value.get('manifest_sha256') != digest(manifest_path):
        raise ValueError('Missing or mismatched prerequisite: '+name)
    return value


def _equal(actual, expected, *, path='$', diffs=None):
    """Strict identity/order/text; only existing dense numerical tolerance applies."""
    diffs = [] if diffs is None else diffs
    if isinstance(actual, dict) and isinstance(expected, dict):
        if actual.keys() != expected.keys():
            raise ValueError('Recorded keys differ at '+path)
        for key in actual:
            _equal(actual[key], expected[key], path=path+'.'+key, diffs=diffs)
    elif isinstance(actual, list) and isinstance(expected, list):
        if len(actual) != len(expected):
            raise ValueError('Recorded list length differs at '+path)
        for index, (a, e) in enumerate(zip(actual, expected)):
            _equal(a, e, path=path+f'[{index}]', diffs=diffs)
    elif actual != expected:
        from pipeline_v2.full_search.hybrid import SCORE_ATOL
        if (path.endswith('.score') and 'dense_passage' in path
                and type(actual) in (int, float) and type(expected) in (int, float)
                and math.isclose(actual, expected, abs_tol=SCORE_ATOL, rel_tol=0)):
            diffs.append({'path': path, 'actual': actual, 'expected': expected, 'atol': SCORE_ATOL})
        else:
            raise ValueError('Recorded value differs at '+path)
    return diffs


def run_recorded(root, manifest_path, workdir, checkpoint=None):
    root, workdir = Path(root).resolve(), Path(workdir).resolve()
    _gate(workdir, 'preflight', manifest_path)
    manifest = read_json(manifest_path)
    from pipeline_v2.experiments.cm4_modal_runtime.compute import storage
    from pipeline_v2.experiments.cm4_modal_runtime.compute.runner import sample_items
    from pipeline_v2.experiments.context_manager_v2.dual_search import DualSearch
    from pipeline_v2.full_search.local_fast import FastAttestedSparseHybridSession
    from pipeline_v2.full_search.source_tools import SourceToolsSession
    from pipeline_v2.m6_hybrid import M6Qdrant, fuse_m6_channels, observation
    run = contained(root, manifest['recorded_run'])
    plan = storage.read(run/'plan.json')
    report = {'status': 'RUNNING_RECORDED', 'manifest_sha256': digest(manifest_path),
              'provider_calls': 0, 'items': [], 'source_mutations': 0,
              'old_cache_live_consumer_enabled': False}
    started = perf_counter()
    forbidden = lambda *a, **k: (_ for _ in ()).throw(RuntimeError('Provider forbidden during recorded replay'))
    with FastAttestedSparseHybridSession(root) as session:
        session._query_embedding = forbidden
        old = session.db
        session.db = M6Qdrant(session.profile['qdrant']['url'], session.manifest['collection'],
                             session.fingerprint, session.dimensions, timeout=old.timeout)
        old.session.close()
        sources = SourceToolsSession(root, snapshot=session.lexical)
        try:
            dual = DualSearch(forbidden, pool_limit=50,
                              fallback=lambda case, text: sources.search_case(case, text, limit=2)['hits'])
            def raw_reader(case):
                if Path(case).name != case:
                    raise ValueError('Invalid source filename')
                return (root/'data/task1_train_files_2026/cases'/case).read_bytes()
            for item in sample_items(plan['items'], 4):
                base = run/'items'/item['item_id'][:16]
                attestation = deepcopy(storage.read(base/'vector.json'))
                old_path = attestation['raw_result_path']
                new_path = project_origin_path(old_path, manifest, root)
                if digest(new_path) != attestation['raw_result_sha256']:
                    raise ValueError('Projected embedding raw response changed')
                attestation['raw_result_path'] = str(new_path)
                actual = session.search_with_attested_query_vector(item['query'], plan['query_case'],
                    attestation, limit=20, prepared=storage.read(base/'lexical.json'))
                actual['hits'] = fuse_m6_channels(actual['channels'], 50)
                oracle = deepcopy(storage.read(base/'hybrid.json'))
                # One explicit provenance path projection, never edit sealed bytes.
                oracle['query_vector']['artifact_path'] = str(project_origin_path(
                    oracle['query_vector']['artifact_path'], manifest, root))
                numerical = []
                for key in ('channels', 'coverage', 'hits', 'query_case', 'query_sha256', 'policy',
                            'query_vector', 'full_manifest_sha256', 'embedding_fingerprint', 'collection'):
                    _equal(actual[key], oracle[key], path='$.'+key, diffs=numerical)
                def branch(action):
                    if action['args']['text'] != item['query']:
                        raise ValueError('Unexpected recorded query branch')
                    return observation(deepcopy(actual), action['args']['_m6_need'])
                prepared = dual.prepare(item['action'], branch, raw_reader)
                expected = storage.read(base/'prepared.json')
                for key in ('query', 'documents', 'case_order', 'case_scores', 'missing'):
                    _equal(prepared[key], expected[key], path='$.'+key)
                # Check every passage identity and attribution. Only pre-existing
                # case-local BM25 floating sum jitter is tolerated at its score.
                historical = deepcopy(expected['passages'])
                for a, e in zip(prepared['passages'], historical):
                    if len(a['origins']) != len(e['origins']):
                        raise ValueError('Recorded passage origins differ')
                    for ao, eo in zip(a['origins'], e['origins']):
                        if (ao['branch'] == eo['branch'] == 'case_local'
                                and ao['channel'] == eo['channel'] == 'passage_bm25'
                                and type(ao['score']) in (int, float) and type(eo['score']) in (int, float)
                                and math.isclose(ao['score'], eo['score'], abs_tol=1e-12, rel_tol=0)):
                            eo['score'] = ao['score']
                _equal(prepared['passages'], historical, path='$.passages', diffs=numerical)
                for passage in prepared['passages']:
                    raw = raw_reader(passage['case_id'])
                    if sha256(raw).hexdigest() != passage['source_hash']:
                        raise ValueError('Recorded candidate source drift')
                report['items'].append({'item_id': item['item_id'], 'status': 'PASS',
                    'documents_sha256': sha256(storage.encode(prepared['documents'])).hexdigest(),
                    'projected_raw_path': {'old': old_path, 'new': str(new_path)},
                    'numerical_differences': numerical, 'timings': actual['timings']})
        finally:
            sources.close()
    report.update(status='PASS_CLOUD_RECORDED', elapsed_seconds=perf_counter()-started)
    write_once(workdir/'recorded.json', report)
    _checkpoint(checkpoint, 'recorded_complete')
    return report


def validate_configured_native_launch(root, manifest_path, spec_path, workdir, *, mode='run',
                                     max_new_controller_calls=None):
    """Validate the configured source/authorization boundary without legacy gates.

    Configured specs reconstruct their complete source, configuration and receipt
    binding. They do not inherit the recorded/preflight files of legacy runs.
    The coordinator calls this before restoring Qdrant, and run_native repeats
    it at the actual worker boundary so a changed spec cannot bypass validation.
    """
    from .native import validate_native_spec
    from .configured import SUPPORTED_VERSIONS
    root, workdir = Path(root).resolve(), Path(workdir).resolve()
    spec = read_json(spec_path)
    successor_calls = {
        'cm4-configured-budget-successor-v1': 381,
        'cm4-configured-transition-successor-v1': 323,
    }
    if spec.get('version') not in (*SUPPORTED_VERSIONS, *successor_calls) or mode not in ('prepare', 'run'):
        raise ValueError('Expected a configured native launch and valid mode')
    if spec.get('manifest_sha256') != digest(manifest_path):
        raise ValueError('Configured native launch manifest identity differs')
    validate_native_spec(spec, read_json(manifest_path), root, workdir, allow_execution=mode == 'run')
    expected_calls = successor_calls.get(spec.get('version'))
    if expected_calls is not None and max_new_controller_calls != expected_calls:
        raise ValueError(f'Successor requires exactly {expected_calls} remaining controller calls')
    if max_new_controller_calls is not None and (
            type(max_new_controller_calls) is not int or max_new_controller_calls <= 0
            or max_new_controller_calls > spec['controller_budget']['max_requests']):
        raise ValueError('Configured native launch exceeds the sealed controller allowance')
    return spec


def run_native(root, manifest_path, spec_path, workdir, checkpoint=None, *, mode='run',
               max_new_controller_calls=4, allow_materialization=False,restart_worker=False,
               worker_entrypoint=None):
    """Isolated worker with synchronous checkpoint IPC before every provider effect."""
    if not callable(checkpoint):
        raise ValueError('Native execution requires an external durable checkpoint callback')
    root, workdir = Path(root).resolve(), Path(workdir).resolve()
    from .native import validate_native_spec
    spec = read_json(spec_path)
    if mode not in ('prepare', 'run'):
        raise ValueError('Unknown native mode')
    if spec.get('version') in ('cm4-configured-fresh-v1', 'cm4-configured-fresh-v2', 'cm4-configured-fresh-v3', 'cm4-configured-fresh-v4', 'cm4-configured-budget-successor-v1', 'cm4-configured-transition-successor-v1'):
        validate_configured_native_launch(root, manifest_path, spec_path, workdir, mode=mode,
                                         max_new_controller_calls=max_new_controller_calls)
    elif spec.get('version')=='cm4-frozen-query-replay-v1':
        from pipeline_v2.agent_harness.contracts import fingerprint
        gate=read_json(workdir/'query-replay-ready.json')
        if(gate.get('status')!='PASS_QUERY_REPLAY_SOURCE'or gate.get('manifest_sha256')!=digest(manifest_path)
                or gate.get('source_contract_sha256')!=fingerprint(spec['query_replay']['contract'])):
            raise ValueError('Missing or mismatched frozen query replay source gate')
    elif spec.get('version')=='cm4-v5-catalog-recovery-v1':
        from pipeline_v2.agent_harness.contracts import fingerprint
        gate=read_json(workdir/'catalog-recovery-ready.json')
        if(gate.get('status')!='PASS_CATALOG_RECOVERY_SOURCE'or gate.get('manifest_sha256')!=digest(manifest_path)
                or gate.get('source_contract_sha256')!=fingerprint(spec['catalog_recovery']['contract'])):
            raise ValueError('Missing or mismatched catalog recovery source gate')
    elif spec.get('version') == 'cm4-live-checkpoint-continuation-v1':
        gate=read_json(workdir/'live-checkpoint-ready.json')
        if (gate.get('status')!='PASS_LIVE_CHECKPOINT_SOURCE'
                or gate.get('manifest_sha256')!=digest(manifest_path)
                or gate.get('source_contract')!=spec.get('live_checkpoint',{}).get('contract')):
            raise ValueError('Missing or mismatched live checkpoint source gate')
    elif spec.get('version') == 'cm4-survey-b-resume-v1':
        gate=read_json(workdir/'survey-b-resume-ready.json')
        if (gate.get('status')!='PASS_SURVEY_B_RESUME_SOURCE'
                or gate.get('manifest_sha256')!=digest(manifest_path)
                or gate.get('source_contract')!=spec.get('survey_b_resume',{}).get('contract')):
            raise ValueError('Missing or mismatched survey B resume source gate')
    elif spec.get('version') in ('cm4-independent-fresh-case-v1','cm4-independent-fresh-case-v2','cm4-independent-fresh-case-v3','cm4-independent-fresh-case-v4','cm4-independent-fresh-case-v5','cm4-independent-fresh-case-v6'):
        gate=read_json(workdir/'fresh-case-ready.json')
        if (gate.get('status')!='PASS_FRESH_CASE_SOURCE' or gate.get('manifest_sha256')!=digest(manifest_path)
                or gate.get('query_contract')!=spec.get('fresh_case')):
            raise ValueError('Missing or mismatched fresh case source gate')
    elif spec.get('version') == 'cm4-clean-boundary-continuation-v1':
        gate=read_json(workdir/'clean-boundary-ready.json')
        if (gate.get('status')!='PASS_CLEAN_BOUNDARY_SOURCE'
                or gate.get('manifest_sha256')!=digest(manifest_path)
                or gate.get('source_checkpoint_sha256')!=spec['clean_boundary']['contract']['source_checkpoint_sha256']):
            raise ValueError('Missing or mismatched clean-boundary source gate')
    elif spec.get('version') == 'cm4-pre-effect-continuation-v1':
        gate=read_json(workdir/'pre-effect-ready.json')
        if (gate.get('status')!='PASS_PRE_EFFECT_CONTINUATION_SOURCE'
                or gate.get('manifest_sha256')!=digest(manifest_path)
                or gate.get('source_checkpoint_sha256')!=spec['pre_effect']['contract']['source_checkpoint_sha256']):
            raise ValueError('Missing or mismatched pre-effect source gate')
    elif spec.get('version') == 'cm4-account-migration-v1':
        gate = read_json(workdir/'account-migration-ready.json')
        if (gate.get('status') != 'PASS_ACCOUNT_MIGRATION_SOURCE'
                or gate.get('manifest_sha256') != digest(manifest_path)
                or gate.get('source_checkpoint_sha256') != spec['account_migration']['contract']['source_checkpoint_sha256']):
            raise ValueError('Missing or mismatched account migration gate')
    elif spec.get('version') == 'cm4-cloud-recovery-v1':
        gate = read_json(workdir/'recovery-ready.json')
        if (gate.get('status') != 'PASS_CLOUD_RECOVERY_SOURCE'
                or gate.get('manifest_sha256') != digest(manifest_path)
                or gate.get('source_checkpoint_sha256') != spec['recovery']['contract']['source_checkpoint_sha256']):
            raise ValueError('Missing or mismatched recovery gate')
    elif spec.get('version') == 'cm4-cloud-resume-v1':
        gate = read_json(workdir/'migration-ready.json')
        if (gate.get('status') != 'PASS_CLOUD_RESUME_SOURCE'
                or gate.get('manifest_sha256') != digest(manifest_path)
                or gate.get('source_checkpoint_sha256') != spec['migration']['contract']['source_checkpoint_sha256']):
            raise ValueError('Missing or mismatched migration gate')
    elif spec.get('continuation'):
        _gate(workdir, 'preflight', manifest_path)
        if mode == 'run':
            _gate(workdir, 'continuation-preflight', manifest_path)
    else:
        _gate(workdir, 'preflight', manifest_path)
        _gate(workdir, 'recorded', manifest_path)
    validate_native_spec(spec, read_json(manifest_path), root, workdir, allow_execution=mode == 'run')
    if restart_worker:
        if mode!='run' or spec.get('version')not in ('cm4-survey-b-resume-v1','cm4-independent-fresh-case-v1','cm4-independent-fresh-case-v2','cm4-independent-fresh-case-v3','cm4-independent-fresh-case-v4','cm4-independent-fresh-case-v5','cm4-independent-fresh-case-v6','cm4-live-checkpoint-continuation-v1','cm4-v5-catalog-recovery-v1','cm4-frozen-query-replay-v1','cm4-configured-fresh-v1','cm4-configured-fresh-v2','cm4-configured-fresh-v3','cm4-configured-fresh-v4','cm4-configured-budget-successor-v1','cm4-configured-transition-successor-v1'):
            raise ValueError('Unsupported worker restart mode')
        for name in ('native-result.json','worker-terminal-result.json'):
            saved=workdir/name
            if saved.is_file():return read_json(saved)
    # IPC is outside checkpoint roots. A persisted effect attempt, not an ACK,
    # decides whether a provider may be invoked after process/container loss.
    import tempfile
    ipc = Path(tempfile.mkdtemp(prefix='cm4-checkpoint-ipc-'))
    command = [sys.executable, '-I', '-B', '-X', 'utf8',
               str(Path(worker_entrypoint).resolve() if worker_entrypoint is not None else
                   root/'pipeline_v2/experiments/cm4_modal_runtime/worker.py'),
               '--spec', str(Path(spec_path).resolve()), '--spec-sha256', digest(spec_path),
               '--manifest', str(Path(manifest_path).resolve()), '--ipc', str(ipc), '--mode', mode,
               '--max-new-controller-calls', str(max_new_controller_calls)]
    if allow_materialization:
        command.append('--allow-materialization')
    if restart_worker:command.append('--restart-worker')
    workdir.mkdir(parents=True, exist_ok=True)
    prefix = 'continuation-preflight' if mode == 'prepare' else 'native'
    stdout, stderr = workdir/(prefix+'.stdout.log'), workdir/(prefix+'.stderr.log')
    if not restart_worker and (stdout.exists() or stderr.exists()):
        raise ValueError('Native launch requires a fresh reviewed namespace; no automatic resend')
    if restart_worker:
        # Logs are telemetry only, excluded from correctness checkpoints.
        ordinal=1
        while (workdir/f'{prefix}.restart-{ordinal:04d}.stdout.log').exists():ordinal+=1
        stdout=workdir/f'{prefix}.restart-{ordinal:04d}.stdout.log'
        stderr=workdir/f'{prefix}.restart-{ordinal:04d}.stderr.log'
    if spec.get('checkpoint_format')=='delta-v1':
        checkpoint('native_before_launch',changes={'files':[],'databases':[],'stores':[],'writer_quiescent':True})
    else:checkpoint('native_before_launch')
    with stdout.open('xb') as out, stderr.open('xb') as err:
        process = subprocess.Popen(command, stdout=out, stderr=err)
        try:
            while process.poll() is None:
                for request in sorted(ipc.glob('*.request.json')):
                    ack = request.with_name(request.name.replace('.request.json', '.ack.json'))
                    if ack.exists():
                        continue
                    data = read_json(request)
                    callback=(lambda reason:checkpoint(reason,changes=data['changes'])) if spec.get('checkpoint_format')=='delta-v1' else checkpoint
                    response = checkpoint_ack(callback, data['reason'], workdir,
                                              int(request.name.split('.')[0]))
                    staged = ack.with_suffix('.tmp')
                    write_once(staged, response)
                    staged.replace(ack)
                sleep(.1)
        finally:
            # Never mark a failure checkpoint quiescent while this writer lives.
            # Terminating local CPU work does not cancel a remote provider call.
            if process.poll() is None:
                process.terminate()
                try:process.wait(timeout=15)
                except subprocess.TimeoutExpired:
                    process.kill();process.wait(timeout=15)
            else:process.wait()
    receipt = workdir/('continuation-preflight.json' if mode == 'prepare' else 'native-result.json')
    if not receipt.exists():
        raise RuntimeError('Native worker ended without a receipt; preserve state and inspect unknown effects')
    result = read_json(receipt)
    prepare_status=('PASS_LIVE_CHECKPOINT_ACTUAL_PREFIX' if spec.get('version')=='cm4-live-checkpoint-continuation-v1'
        else 'PASS_CLOUD_FRESH_CASE_PREFLIGHT' if spec.get('fresh_case')
        else 'PASS_CLOUD_CONTINUATION_PREFLIGHT')
    if mode == 'prepare' and result.get('status') != prepare_status:
        raise RuntimeError('Continuation preparation failed; inspect its receipt without resubmission')
    if process.returncode or result.get('status') not in ('complete', 'partial', 'failure', 'unknown',
                                                        'PASS_CLOUD_CONTINUATION_PREFLIGHT',prepare_status):
        raise RuntimeError('Native worker exit/receipt mismatch')
    if spec.get('checkpoint_format')=='delta-v1':
        checkpoint('native_finished',changes=read_json(ipc/'terminal-changes.json'))
    else:checkpoint('native_finished')
    return result
