"""Q4 handoff reproducer: offered release alias versus canonical pending key.

Only isolated mock fixture state is changed. No historical campaign is opened.
"""
import argparse
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from dataclasses import replace

parser = argparse.ArgumentParser()
parser.add_argument('--checkout', type=Path, default=Path(__file__).resolve().parents[3])
parser.add_argument('--output', type=Path)
parser.add_argument('--compact-v2', action='store_true')
args = parser.parse_args()
sys.path.insert(0, str(args.checkout))
from pipeline_v2.experiments.context_manager_v2.tests.test_review_evidence_lifecycle import opened_pending
from pipeline_v2.experiments.context_manager_v2.cli import choose
from pipeline_v2.experiments.context_manager_v2 import action_contract
from pipeline_v2.experiments.context_manager_v2.prompt_profiles import InputPolicy
from pipeline_v2.experiments.context_manager_v2.tests.test_prompt_profiles import transport_fixtures

with TemporaryDirectory() as directory:
    _, engine, _ = opened_pending(directory)
    if args.compact_v2:
        transport = transport_fixtures.ModalQwenTransportTests().build_transport(Path(directory),
            lambda: (_ for _ in ()).throw(AssertionError('No remote')))
        transport.max_context_tokens = 200000
        engine.input_policy = InputPolicy(transport, catalog_profile='compact_catalog_v2',
            instruction_profile='phase_instructions_v1', decision_contract='citation_v1', citation_prompt_version='citation_v2')
        engine.harness.budget = replace(engine.harness.budget, max_payload_tokens=100000)
    result = dict(checkout=str(args.checkout), action_contract_module=action_contract.__file__, remote_calls=0, steps=[])
    for attempt in range(2):
        prepared = engine.prepare(admit=False)
        menus = [t for t in prepared['payload']['available_tools'] if t['name']=='release_requested_evidence']
        if not menus:
            result['restored_tools'] = [t['name'] for t in prepared['payload']['available_tools']]
            break
        menu = menus[0]
        canonical = engine.context()['passage_session']['review_evidence']['read_requests']
        offered = menu['parameters']['properties']['request_key']['enum']
        action = choose(prepared, 'release_requested_evidence', reason='Inspect other candidate case evidence after explicit release.')
        engine.step(action)
        context = engine.context()
        result['steps'].append(dict(request_id=prepared.get('request_id', '<non-admitting preview>'), offered_keys=offered,
            canonical_pending=[r['request_key'] for r in canonical if r['status']=='pending'],
            submitted_action=action, feedback=context['passage_session'].get('last_read_feedback'),
            after_requests=context['passage_session']['review_evidence']['read_requests']))
    print(json.dumps(result, indent=2))
    if args.output:
        args.output.write_text(json.dumps(result, indent=2), encoding='utf-8')
