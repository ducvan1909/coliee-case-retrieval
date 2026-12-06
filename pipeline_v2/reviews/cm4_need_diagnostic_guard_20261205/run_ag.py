"""Wrapper-only owner preflight successor; original diagnostic plan stays sealed."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path

from pipeline_v2.experiments.cm4_modal_runtime.bundle import digest, read_json, write_once
from pipeline_v2.experiments.cm4_need_diagnostic import core

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[2]
ORIGINAL = ROOT / 'pipeline_v2/reviews/cm4_need_diagnostic_20261205'
READY_STATUS = 'LOCAL_READY_FOR_AG_DIAGNOSTIC_OWNER_GUARD'


def verify_package(root=ROOT, out=OUT):
    ready = read_json(out / 'READY.json')
    if ready.get('status') != READY_STATUS:
        raise RuntimeError('Owner guard successor not locally sealed')
    for name, pin in ready['artifact_pins'].items():
        if digest(root / name) != pin:
            raise RuntimeError('Guard successor artifact changed: ' + name)
    original = root / ORIGINAL.relative_to(ROOT)
    predecessor = read_json(original / 'READY.json')
    if predecessor.get('status') != 'LOCAL_READY_FOR_AG_DIAGNOSTIC':
        raise RuntimeError('Original sealed diagnostic is not locally ready')
    for name, pin in predecessor['artifact_pins'].items():
        if digest(root / name) != pin:
            raise RuntimeError('Original sealed diagnostic changed: ' + name)
    return core.validate_plan(read_json(original / 'PLAN.json'), root)


def readonly_owners(plan):
    """Lookup only: a missing owner store is never initialized by preflight."""
    import modal
    from modal.config import _profile
    target = plan['execution']['configuration']['target']
    if _profile != plan['execution']['profile']:
        raise RuntimeError('Wrong SDK profile for read-only owner preflight')
    if modal.Workspace.from_context().hydrate().name != target['workspace']:
        raise RuntimeError('Actual workspace differs during owner preflight')
    try:
        return modal.Dict.from_name(target['storage']['owners'],
            environment_name=target['environment'], create_if_missing=False).hydrate()
    except Exception as exc:
        raise RuntimeError('Owner store unavailable; read-only preflight cannot establish ownership. '
                           'Do not create, clear or reset it.') from exc


def assert_idle(owners):
    if owners.get('global-cpu-owner') is not None:
        raise RuntimeError('Active global-cpu-owner blocks diagnostic start and resume; '
                           'preserve owner and wait for the active task to release it.')


def execute(plan, journal, *, root=ROOT, collect_only=False, owner_factory=None,
            session_factory=None, controller_runner=None, retrieval_runner=None, reporter=None):
    """Owner guard precedes expensive corpus scan and every execution admission."""
    if owner_factory is None:
        owner_factory = readonly_owners
    owners = owner_factory(plan)
    # Do not even create a preflight error file for the known blocked-owner case.
    assert_idle(owners)
    if collect_only and not (journal / 'admission.json').exists():
        raise RuntimeError('No admitted diagnostic to collect; collect-only starts no admissions')
    if session_factory is None:
        from pipeline_v2.experiments.cm4_need_diagnostic.offline_dense import make_offline_session
        session_factory = make_offline_session
    if controller_runner is None:
        controller_runner = core.run_controller
    if retrieval_runner is None:
        from pipeline_v2.experiments.cm4_need_diagnostic.retrieval import run_retrieval
        retrieval_runner = run_retrieval
    reporter = reporter or core.report
    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    session = None
    try:
        print(json.dumps({'phase': 'offline_corpus_preflight', 'provider_calls': 0}), flush=True)
        session = session_factory(plan, root)
        # The owner may change during the local corpus scan. Recheck before claim.
        assert_idle(owners)
        controller = controller_runner(plan, journal, root=root, collect_only=collect_only, owners=owners)
        retrieval = None
        if controller['status'] in ('CONTROLLER_COMPLETE_REVIEW_PENDING', 'CONTROLLER_TERMINAL_REVIEW_PENDING'):
            assert_idle(owners)
            retrieval = retrieval_runner(plan, journal, root=root, collect_only=collect_only, owners=owners,
                                         session_factory=lambda _plan, _root: session)
            controller = reporter(plan, journal, root=root)
        final = {'run_id': plan['run_id'], 'controller': controller, 'retrieval': retrieval,
            'status': 'COMPLETE_MANUAL_REVIEW_PENDING' if retrieval and retrieval['status'] == 'RETRIEVAL_COMPLETE_FOR_VALID_CELLS_REVIEW_PENDING'
                      and controller['status'] == 'CONTROLLER_COMPLETE_REVIEW_PENDING' else 'INCOMPLETE_OR_INVALID',
            'semantic_quality': 'NOT_ASSESSED', 'native_pipeline_quality_claim': False,
            'owner_guard': 'read-only before corpus and rechecked before controller/retrieval',
            'original_plan_unchanged': True}
        output = journal / ('AG-report-guard-' + stamp + '.json')
        write_once(output, final)
        print(json.dumps({'status': final['status'], 'report': str(output)}), flush=True)
        return final
    except Exception as exc:
        # A host/controller error before admission must not poison the execution
        # directory: core.claim legitimately requires a pristine journal.
        destination = journal if (journal / 'admission.json').exists() else root / 'cache/cm4-need-diagnostic-preflight' / plan['run_id']
        write_once(destination / ('AG-error-guard-' + stamp + '.json'), {
            'type': type(exc).__name__, 'message': str(exc),
            'execution_admitted': (journal / 'admission.json').exists(),
            'resend_authorized': False, 'semantic_quality': 'NOT_ASSESSED',
            'action': 'preserve original plan, journal and remote fences; no owner reset'})
        raise
    finally:
        if session is not None:
            session.close()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dry-run', action='store_true')
    parser.add_argument('--collect-only', action='store_true')
    args = parser.parse_args(argv)
    plan = verify_package()
    journal = ROOT / 'cache/cm4-need-diagnostic' / plan['run_id']
    if args.dry_run:
        print(json.dumps({'status': 'LOCAL_VALID_NO_RPC', 'run_id': plan['run_id'],
                          'model': plan['execution']['configuration']['models']['controller']['model'],
                          'journal': str(journal), 'provider_calls': 0, 'owner_lookup_calls': 0,
                          'original_plan_unchanged': True}))
        return
    from pipeline_v2.experiments.cm4_need_diagnostic.__main__ import configure_auth
    configure_auth(plan, ROOT)
    execute(plan, journal, collect_only=args.collect_only)


if __name__ == '__main__':
    main()
