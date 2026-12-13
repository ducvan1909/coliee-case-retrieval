"""Pinned sequential ten-query-case campaign. Only run/resume dispatch inference.

Supports ACCEPTED_PARTIAL outcomes for closure-attested explicit deferred searches
(review_status == 'partial_deferred_searches') and COMPLETE_WITH_PARTIAL aggregate
campaign completion.
"""
import argparse
from contextlib import redirect_stdout, redirect_stderr
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
from uuid import uuid4

from pipeline_v2.agent_harness.contracts import fingerprint
from pipeline_v2.experiments.cm4_modal_runtime.compute import storage
from pipeline_v2.experiments.cm4_modal_runtime.source_closure import source_closure
from . import plan, runner, windows_io
from .__main__ import credentials
from .provider_wait import write_status


VERSION = 'cm4-local-ten-full-case-campaign-v1'
SELECTION = 'pipeline_v2/reviews/cm4_openrouter_10cases_20261208/SELECTION.json'
LOCKED_TEN = ('024310.txt', '053591.txt', '016438.txt', '038947.txt', '028250.txt',
              '006926.txt', '069739.txt', '004800.txt', '014383.txt', '028159.txt')


def digest(path):
    return sha256(Path(path).read_bytes()).hexdigest()


def campaign_path(root, directory):
    root, directory = Path(root).resolve(), Path(directory).resolve()
    if not directory.is_relative_to(root / 'cache') or directory == root / 'cache':
        raise ValueError('Campaign directory must be a dedicated folder below repository cache')
    return root, directory


def _source_path(root, name):
    path = (root / name).resolve()
    if not path.is_relative_to(root):
        raise ValueError('Campaign input must be within the repository')
    return path


def _proposal(root, directory, selection, config, bindings):
    history_path = directory / 'HISTORY_SOURCE.json'
    history = storage.read(history_path) if history_path.exists() else None
    if history is not None and (
            history.get('version') != 'cm4-local-survey-span-recovery-v1'
            or history.get('query_id') != LOCKED_TEN[0]
            or history.get('target_directory') != str(directory)):
        raise ValueError('Invalid campaign history source')
    selection_path = _source_path(root, selection) if selection else None
    if selection_path is not None and selection_path.is_file():
        selected = json.loads(selection_path.read_bytes())
        rows = selected['selected_cases_sorted']
        ids = [r['query_id'] for r in rows]
        if ids != list(LOCKED_TEN) or selected.get('selected_query_ids_sorted') != ids:
            raise ValueError('Selection must contain the exact locked ten query cases in length order')
        sel_sha = digest(selection_path)
    else:
        rows = []
        for qid in LOCKED_TEN:
            rel = 'data/task1_train_files_2026/cases/' + qid
            path = _source_path(root, rel)
            rows.append({
                'query_id': qid,
                'source_path': rel,
                'source_sha256': digest(path),
                'bytes': path.stat().st_size,
                'token_count': None,
            })
        selection = None
        sel_sha = fingerprint(rows)

    entry = plan._entry(root, config)
    if entry.get('acceptance_scope') != 'full_case_v1' or not entry.get('survey_integrity_policy'):
        raise ValueError('Campaign requires explicit full-case strict survey entry')
    from pipeline_v2.configuration import load_configuration
    snapshot = load_configuration(root, config=entry['configuration']).snapshot()
    _, bound = plan.helper_bindings(snapshot, bindings, root)
    if not bound:
        raise ValueError('Campaign requires explicit embedding/reranker bindings')
    cases = []
    for index, row in enumerate(rows, 1):
        name = 'data/task1_train_files_2026/cases/' + row['query_id']
        path = _source_path(root, name)
        if row['source_path'] != name or digest(path) != row['source_sha256'] or path.stat().st_size != row['bytes']:
            raise ValueError('Selected query case source differs: ' + row['query_id'])
        cases.append({
            'query_id': row['query_id'], 'source_sha256': row['source_sha256'],
            'bytes': row['bytes'], 'token_count': row.get('token_count'),
            'run_relative': f"cases/{index:02d}-{Path(row['query_id']).stem}",
        })
    code = source_closure(root, entries=('pipeline_v2.experiments.cm4_local_runtime.campaign',))
    return {
        'version': VERSION, 'root': str(root), 'directory': str(directory),
        'selection_path': selection, 'selection_sha256': sel_sha,
        'config_path': config, 'config_sha256': digest(root / config),
        'entry': entry, 'helper_bindings': bindings, 'cases': cases,
        'scope': 'full_case_v1', 'schedule': 'sequential', 'max_parallel_cases': 1,
        'on_incomplete': 'stop_campaign_preserve_case', 'operational_limits': 'unlimited',
        'historical_state_imported': history is not None,
        **({'history_source_sha256': fingerprint(history)} if history is not None else {}),
        'source_pins': {n: digest(root / n) for n in sorted(code)},
    }


def inspect_campaign(root, directory):
    root, directory = campaign_path(root, directory)
    manifest = storage.read(directory / 'CAMPAIGN.json')
    if manifest.get('version') != VERSION or manifest.get('root') != str(root) or manifest.get('directory') != str(directory):
        raise ValueError('Campaign identity/version changed')
    expected = _proposal(root, directory, manifest['selection_path'], manifest['config_path'], manifest['helper_bindings'])
    if manifest != expected:
        raise ValueError('Campaign source/config/selection/binding drift; never edit old pins')
    for row in manifest['cases']:
        path = directory / row['run_relative'] / 'PLAN.json'
        if path.exists():
            case_plan = storage.read(path)
            _check_case(manifest, row, case_plan)
    return manifest


def _check_case(manifest, row, case_plan):
    inherited = manifest.get('historical_state_imported') is True and row['query_id'] == LOCKED_TEN[0]
    if (case_plan.get('query_id') != row['query_id']
            or case_plan.get('source_sha256') != row['source_sha256']
            or case_plan.get('acceptance_scope') != 'full_case_v1'
            or case_plan.get('entry') != manifest['entry']
            or case_plan.get('helper_bindings') != manifest['helper_bindings']
            or case_plan.get('helpers_bound') is not True
            or case_plan.get('fresh') is not (not inherited)
            or case_plan.get('inherited_state') is not inherited
            or (not inherited and case_plan.get('history_source') is not None)
            or (inherited and fingerprint(case_plan.get('history_source')) != manifest.get('history_source_sha256'))):
        raise ValueError('Campaign case plan differs: ' + row['query_id'])


def prepare_campaign(root, directory, *, selection=SELECTION, config=None, bindings=None, check_qdrant=False):
    root, directory = campaign_path(root, directory)
    config = config or plan.RECOVERY_ENTRY
    with runner.writer_lock(directory), windows_io.extended_path_io():
        manifest_path = directory / 'CAMPAIGN.json'
        if manifest_path.exists():
            manifest = inspect_campaign(root, directory)
            expected = _proposal(root, directory, selection, config, bindings)
            if manifest != expected:
                raise ValueError('Resume preparation with the exact original inputs')
        else:
            if any(p.name not in ('local-writer.sqlite3', 'HISTORY_SOURCE.json', 'HISTORY_SOURCE.json.sha256') for p in directory.iterdir()):
                raise ValueError('Fresh campaign requires an empty directory')
            manifest = _proposal(root, directory, selection, config, bindings)
            storage.write(manifest_path, manifest)
        for index, row in enumerate(manifest['cases'], 1):
            case_dir = directory / row['run_relative']
            print(f"Preparing {index}/10 {row['query_id']}", flush=True)
            if (case_dir / 'PLAN.json').exists():
                case_plan = plan.inspect(root, case_dir)
            else:
                history = (storage.read(directory / 'HISTORY_SOURCE.json')
                           if manifest.get('historical_state_imported') and row['query_id'] == LOCKED_TEN[0] else None)
                case_plan = plan.prepare(root, case_dir, row['query_id'], config=config, bindings=bindings,
                                         history_source=history)
            _check_case(manifest, row, case_plan)
            if (case_dir / 'PREFLIGHT.json').exists():
                preflight = storage.read(case_dir / 'PREFLIGHT.json')
                if check_qdrant:
                    runner.qdrant_preflight(case_plan)
            else:
                preflight = runner.execute(root, case_dir, mode='preflight', check_qdrant=check_qdrant)
            if (preflight.get('status') != 'PASS_LOCAL_OPENROUTER_PREPARE'
                    or preflight.get('acceptance_scope') != 'full_case_v1'
                    or preflight.get('helpers_bound') is not True
                    or preflight.get('plan_sha256') != fingerprint(case_plan)):
                raise ValueError('Case preflight is not bound to the full-case plan')
        ready = {
            'version': VERSION, 'campaign_sha256': fingerprint(manifest),
            'case_plans': {r['query_id']: digest(directory / r['run_relative'] / 'PLAN.json') for r in manifest['cases']},
            'provider_calls': 0, 'modal_calls': 0, 'case_count': 10, 'scope': 'full_case_v1',
        }
        storage.write(directory / 'READY.json', ready)
        write_status(directory, 'PREPARED', case_count=10, scope='full_case_v1')
        return ready


def _ready(directory, manifest):
    if manifest.get('historical_state_imported'):
        from .span_recovery import validate_import
        validate_import(Path(manifest['root']), directory, manifest)
    value = storage.read(directory / 'READY.json')
    expected = {
        'version': VERSION, 'campaign_sha256': fingerprint(manifest),
        'case_plans': {r['query_id']: digest(directory / r['run_relative'] / 'PLAN.json') for r in manifest['cases']},
        'provider_calls': 0, 'modal_calls': 0, 'case_count': 10, 'scope': 'full_case_v1',
    }
    if value != expected:
        raise ValueError('Campaign preparation incomplete or case plan drift')
    for row in manifest['cases']:
        case_dir = directory / row['run_relative']
        p = storage.read(case_dir / 'PLAN.json')
        preflight = storage.read(case_dir / 'PREFLIGHT.json')
        if (preflight.get('status') != 'PASS_LOCAL_OPENROUTER_PREPARE'
                or preflight.get('plan_sha256') != fingerprint(p)
                or preflight.get('acceptance_scope') != 'full_case_v1'
                or preflight.get('helpers_bound') is not True):
            raise ValueError('Campaign case preflight missing or unbound')


def _result(directory, row):
    from .case_artifacts import resolve_case
    resolved = resolve_case(directory, row)
    path = resolved.path('RESULT.json', required=False)
    if not path.exists() and not path.with_name('RESULT.json.sha256').exists():
        return None
    result = resolved.read_json('RESULT.json')
    case_plan = resolved.read_json('PLAN.json')
    recorded = result.get('state', {}).get('config', {}).get('cm23', {}).get('run_binding', {}).get('local_plan')
    if recorded != case_plan:
        raise ValueError('Result is not bound to its original case plan: ' + row['query_id'])
    return result


def summarize_case(row, result):
    if result is None:
        return {'query_id': row['query_id'], 'status': 'NOT_TERMINAL'}
    state = result.get('state', {})
    usage = state.get('usage', {})
    costs = result.get('controller_api_cost', {})
    final = state.get('final')
    if final is None:
        final = state
    elif not isinstance(final, dict):
        raise ValueError('Invalid terminal state for query case: ' + row['query_id'])
    elif any(key in state and state[key] != value for key, value in final.items()):
        raise ValueError('Conflicting terminal state for query case: ' + row['query_id'])
    if final.get('workflow_complete', state.get('workflow_complete')) is True:
        status = 'COMPLETE'
        accepted_outcome = 'workflow_complete'
    elif (final.get('review_status') == 'partial_source_context'
          and final.get('stop_reason') == 'partial' and not final.get('fallback')
          and final.get('source_context_unavailable')):
        status = 'ACCEPTED_PARTIAL'
        accepted_outcome = 'explicit_source_context_unavailable'
    elif (final.get('review_status') == 'partial_deferred_searches'
          and final.get('stop_reason') == 'partial'
          and not final.get('fallback')
          and final.get('survey_scope', state.get('survey_scope')) == 'full'):
        status = 'ACCEPTED_PARTIAL'
        accepted_outcome = 'explicit_deferred_searches'
    else:
        status = 'INCOMPLETE'
        accepted_outcome = None
    return {
        'query_id': row['query_id'], 'status': status,
        **({'accepted_outcome': accepted_outcome} if accepted_outcome else {}),
        'stop_reason': final.get('stop_reason', state.get('stop_reason')),
        'stop_detail': final.get('stop_detail', state.get('stop_detail')),
        'review_status': final.get('review_status'),
        # Workflow completion preserves model uncertainty. Missing legacy
        # counters stay unknown instead of becoming zero unresolved findings.
        'semantic_review_status': final.get('semantic_review_status'),
        'citation_decisions': final.get('citation_decisions'),
        'unresolved_citation_decisions': final.get('unresolved_citation_decisions'),
        'deferred_pair_count': final.get('deferred_pair_count'),
        'semantic_unresolved_search_query_count': final.get('semantic_unresolved_search_query_count'),
        'unfinished_search_query_count': final.get('unfinished_search_query_count'),
        'pending_candidate_pair_count': final.get('pending_candidate_pair_count'),
        'unresolved_source_need_count': (
            len(final['unresolved_source_need_ids'])
            if isinstance(final.get('unresolved_source_need_ids'), list) else None
        ),
        'survey_scope': final.get('survey_scope', state.get('survey_scope')),
        'prediction': final.get('prediction', state.get('prediction')),
        'logical_requests': usage.get('requests'), 'input_tokens': usage.get('reported_input_tokens'),
        'output_tokens': usage.get('reported_output_tokens'),
        'physical_attempts': costs.get('requests'), 'known_cost_usd': costs.get('known_cost_usd'),
        'unknown_cost_requests': costs.get('unknown_cost_requests'),
        'reserved_unknown_cost_usd': costs.get('reserved_unknown_cost_usd'),
        'helpers': result.get('helpers', {}).get('components', {}),
    }


def run_campaign(root, directory, *, resume=False):
    root, directory = campaign_path(root, directory)
    with runner.writer_lock(directory), windows_io.extended_path_io():
        if (directory / 'CONTINUATION_TARGET.json').exists():
            raise ValueError('Campaign has a continuation target; never restart the parent')
        manifest = inspect_campaign(root, directory)
        _ready(directory, manifest)
        summaries = []
        for row in manifest['cases']:
            case_dir = directory / row['run_relative']
            result = _result(directory, row)
            if result is not None:
                summary = summarize_case(row, result)
                summaries.append(summary)
                if summary['status'] not in ('COMPLETE', 'ACCEPTED_PARTIAL'):
                    return write_status(directory, 'BLOCKED', query_id=row['query_id'], detail='terminal_case_incomplete', cases=summaries)
                continue
            if (directory / 'PAUSE').is_file():
                return write_status(directory, 'PAUSED', query_id=row['query_id'], detail='campaign_pause_before_case', cases=summaries)
            case_plan = plan.inspect(root, case_dir)
            _check_case(manifest, row, case_plan)
            mode = 'resume' if resume else 'run'
            write_status(directory, 'RUNNING', query_id=row['query_id'], run_relative=row['run_relative'], cases=summaries)
            invocation = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ') + '-' + uuid4().hex[:8]
            log_dir = directory / 'logs' / Path(row['query_id']).stem
            log_dir.mkdir(parents=True, exist_ok=True)
            log = log_dir / (invocation + '.log')
            exit_record = {'version': VERSION, 'query_id': row['query_id'], 'mode': mode, 'log': str(log.relative_to(directory))}
            print(f"{mode} {row['query_id']} â€” log {log}", flush=True)
            try:
                with log.open('x', encoding='utf-8') as stream, redirect_stdout(stream), redirect_stderr(stream):
                    with credentials(root, case_plan['entry']['configuration']):
                        value = runner.execute(root, case_dir, mode=mode)
            except BaseException as exc:
                exit_record.update(status='INTERRUPTED', exception_type=type(exc).__name__)
                storage.write(log.with_suffix('.exit.json'), exit_record)
                write_status(directory, 'BLOCKED', query_id=row['query_id'], detail='case_interrupted',
                             exception_type=type(exc).__name__, log=exit_record['log'], cases=summaries)
                raise
            result = _result(directory, row)
            if result is None:
                status = value.get('status', 'PAUSED')
                exit_record.update(status=status, detail=value.get('detail'))
                storage.write(log.with_suffix('.exit.json'), exit_record)
                return write_status(
                    directory, 'PAUSED', query_id=row['query_id'], run_relative=row['run_relative'],
                    case_status=status, detail=value.get('detail', 'case_not_terminal'), cases=summaries,
                    active_case_cost=value.get('controller_api_cost'), active_case_helpers=value.get('helpers'),
                )
            summary = summarize_case(row, result)
            summaries.append(summary)
            exit_record.update(status=summary['status'])
            storage.write(log.with_suffix('.exit.json'), exit_record)
            if summary['status'] not in ('COMPLETE', 'ACCEPTED_PARTIAL'):
                return write_status(directory, 'BLOCKED', query_id=row['query_id'], detail='terminal_case_incomplete', cases=summaries)
        aggregate_status = ('COMPLETE_WITH_PARTIAL'
                            if any(s['status'] == 'ACCEPTED_PARTIAL' for s in summaries)
                            else 'COMPLETE')
        final = {
            'version': VERSION, 'campaign_sha256': fingerprint(manifest), 'status': aggregate_status,
            'case_count': 10, 'cases': summaries,
            'cost_scope': 'All physical attempts per case; Modal billing USD not inferred from provider seconds',
        }
        storage.write(directory / 'CAMPAIGN_RESULT.json', final)
        write_status(directory, aggregate_status, case_count=10, cases=summaries)
        return final


def status_campaign(root, directory):
    manifest = inspect_campaign(root, directory)
    directory = Path(directory).resolve()
    value = {
        'status': 'CAMPAIGN_VALID',
        'cases': [summarize_case(r, _result(directory, r)) for r in manifest['cases']],
        'prepared': (directory / 'READY.json').is_file(),
    }
    if (directory / 'STATUS.json').exists():
        value['runtime_status'] = json.loads((directory / 'STATUS.json').read_bytes())
    return value


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('prepare', 'run', 'resume', 'status'))
    parser.add_argument('--root', type=Path, default=Path.cwd())
    parser.add_argument('--campaign-dir', type=Path, required=True)
    parser.add_argument('--selection', default=SELECTION)
    parser.add_argument('--config', default=None)
    parser.add_argument('--helper-bindings', type=Path)
    parser.add_argument('--check-qdrant', action='store_true')
    args = parser.parse_args(argv)
    if args.command == 'prepare':
        if args.helper_bindings is None:
            parser.error('prepare requires --helper-bindings')
        bindings = json.loads(args.helper_bindings.read_bytes())
        value = prepare_campaign(args.root, args.campaign_dir, selection=args.selection,
                                 config=args.config, bindings=bindings, check_qdrant=args.check_qdrant)
    elif args.command == 'status':
        value = status_campaign(args.root, args.campaign_dir)
    else:
        value = run_campaign(args.root, args.campaign_dir, resume=args.command == 'resume')
    print(json.dumps(value, ensure_ascii=False))
    return 0 if value.get('status') not in ('BLOCKED', 'PAUSED') else 2


if __name__ == '__main__':
    raise SystemExit(main())
