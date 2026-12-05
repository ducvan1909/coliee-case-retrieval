"""AG runs the sealed Qwen3.8 diagnostic; --dry-run never contacts a provider."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path

from pipeline_v2.experiments.cm4_modal_runtime.bundle import digest, read_json, write_once
from pipeline_v2.experiments.cm4_need_diagnostic import core

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[2]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dry-run', action='store_true')
    parser.add_argument('--collect-only', action='store_true')
    args = parser.parse_args(argv)
    ready = read_json(OUT / 'READY.json')
    if ready['status'] != 'LOCAL_READY_FOR_AG_DIAGNOSTIC':
        raise RuntimeError('Diagnostic not locally accepted')
    for name, expected in ready['artifact_pins'].items():
        if digest(ROOT / name) != expected:
            raise RuntimeError('Sealed diagnostic file changed: ' + name)
    plan = core.validate_plan(read_json(OUT / 'PLAN.json'), ROOT)
    journal = ROOT / 'cache/cm4-need-diagnostic' / plan['run_id']
    if args.dry_run:
        print(json.dumps({'status': 'LOCAL_VALID_NO_RPC', 'run_id': plan['run_id'],
                          'model': plan['execution']['configuration']['models']['controller']['model'],
                          'budget': read_json(OUT / 'COST_BUDGET.json'),
                          'journal': str(journal), 'provider_calls': 0,
                          'corpus_live_preflight': 'performed before paid calls in actual run'}))
        return
    from pipeline_v2.experiments.cm4_need_diagnostic.__main__ import configure_auth
    from pipeline_v2.experiments.cm4_need_diagnostic.offline_dense import make_offline_session
    from pipeline_v2.experiments.cm4_need_diagnostic.retrieval import run_retrieval
    configure_auth(plan, ROOT)
    # Check cached corpus and vectors before spending even a controller request.
    print(json.dumps({'phase': 'offline_corpus_preflight', 'provider_calls': 0}), flush=True)
    session = make_offline_session(plan, ROOT)
    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    try:
        print(json.dumps({'phase': 'controller', 'collect_only': args.collect_only}), flush=True)
        controller = core.run_controller(plan, journal, root=ROOT, collect_only=args.collect_only)
        retrieval = None
        if controller['status'] in ('CONTROLLER_COMPLETE_REVIEW_PENDING', 'CONTROLLER_TERMINAL_REVIEW_PENDING'):
            print(json.dumps({'phase': 'retrieval', 'backend': 'offline_exact_cpu',
                              'collect_only': args.collect_only}), flush=True)
            retrieval = run_retrieval(plan, journal, root=ROOT, collect_only=args.collect_only,
                                     session_factory=lambda _plan, _root: session)
            controller = core.report(plan, journal, root=ROOT)
        final = {'run_id': plan['run_id'], 'controller': controller, 'retrieval': retrieval,
                 'status': 'COMPLETE_MANUAL_REVIEW_PENDING' if retrieval and retrieval['status'] == 'RETRIEVAL_COMPLETE_FOR_VALID_CELLS_REVIEW_PENDING'
                           and controller['status'] == 'CONTROLLER_COMPLETE_REVIEW_PENDING'
                           else 'INCOMPLETE_OR_INVALID',
                 'semantic_quality': 'NOT_ASSESSED', 'native_pipeline_quality_claim': False}
        output = journal / ('AG-report-' + stamp + '.json')
        write_once(output, final)
        print(json.dumps({'status': final['status'], 'report': str(output)}), flush=True)
    except Exception as exc:
        write_once(journal / ('AG-error-' + stamp + '.json'), {
            'type': type(exc).__name__, 'message': str(exc),
            'action': 'preserve journal and fences; collect saved calls; no retry/reset',
            'semantic_quality': 'NOT_ASSESSED'})
        raise
    finally:
        session.close()


if __name__ == '__main__':
    main()
