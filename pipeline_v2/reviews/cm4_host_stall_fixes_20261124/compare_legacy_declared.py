"""Offline differential with narrowly declared H3/H4 metadata changes.

Loads baseline code from local Git objects, writes only temporary fixture runs,
and never invokes a provider. Token counts here use a fixture counter.
"""
from contextlib import ExitStack
from copy import deepcopy
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import types
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
PACKAGE = 'pipeline_v2.experiments.context_manager_v2'

from pipeline_v2.agent_harness import ledger
from pipeline_v2.agent_harness.contracts import fingerprint, encode
from pipeline_v2.experiments.context_manager_v2 import engine as current
from pipeline_v2.experiments.context_manager_v2.cli import choose
from pipeline_v2.experiments.context_manager_v2.tests import test_passage_review as fixtures


def baseline(name):
    path = 'pipeline_v2/experiments/context_manager_v2/' + name + '.py'
    result = subprocess.run(['git', '-C', str(ROOT), '-c', 'safe.directory=G:/Git/coliee-case-retrieval',
        'show', '0c2da9f:' + path], check=True, capture_output=True)
    module = types.ModuleType(PACKAGE + '._oracle_' + name)
    module.__package__, module.__file__ = PACKAGE, str(ROOT / path)
    sys.modules[module.__name__] = module
    exec(compile(result.stdout, module.__file__, 'exec'), module.__dict__)
    return module


class FixedClock:
    @staticmethod
    def now(tz=None):
        return datetime(2026, 11, 24, 0, 0, 0, tzinfo=timezone.utc)


def normalized_state(engine):
    result = engine.state().snapshot()
    result['config']['cm23'].pop('code', None)
    return result


def declared_packet_changes(old_packet, new_packet, engine):
    """Compare all source/state content; canonicalize only new target metadata.

    H3 adds read intent/full purpose span to a target, changing its derived ref.
    Each normalized target must otherwise equal an actual old offered target.
    Actual new reread routes are tested by the independent acceptance script.
    """
    packet = deepcopy(new_packet)
    replacements, declared, metadata = {}, [], {}
    for ref, value in packet['manifest']['handles'].items():
        if not {'read_mode','requested_span'} <= value.keys():
            continue
        base = {key: item for key,item in value.items() if key not in ('read_mode','requested_span')}
        old_ref = 'target-' + fingerprint(base)[:16]
        assert old_packet['manifest']['handles'].get(old_ref) == base, ('Unexpected target change',ref)
        start,end = value['requested_span']
        left,right = value['span_bytes']
        assert start <= left < right <= end
        prior = current.passage_review.delivered(engine,value['case_id'],value['source_hash'])
        expected_mode = 'new_content' if current.passage_review._gaps(value['span_bytes'],prior) else 'revisit'
        assert value['read_mode'] == expected_mode
        replacements[ref] = old_ref
        metadata[ref] = {key:value[key] for key in ('read_mode','requested_span')}
        packet['manifest']['handles'][ref] = base
        declared.append('H3 validated read intent and purpose-span metadata; derived ref only')
    for view in (packet['payload'].get('m6',{}),packet['manifest']['dispatch_m6']):
        for ref,value in view.get('reading_options',{}).items():
            if ref in metadata:
                for key,expected in metadata[ref].items():
                    assert value[key] == expected
                    value.pop(key)
    old_aliases = {canonical: alias for alias,canonical in old_packet['manifest']['wire_aliases'].items()}
    for alias,canonical in packet['manifest']['wire_aliases'].items():
        if canonical in replacements:
            assert replacements[canonical] in old_aliases
            replacements[alias] = old_aliases[replacements[canonical]]
    def replace(value):
        if isinstance(value,str):
            return replacements.get(value,value)
        if isinstance(value,list):
            return [replace(item) for item in value]
        if isinstance(value,dict):
            return {replacements.get(key,key):replace(item) for key,item in value.items()}
        return value
    packet = replace(packet)
    dispatch = packet['manifest']['dispatch_m6']
    if 'failed_selector_bindings' in dispatch:
        assert dispatch['failed_selector_bindings'] == {}, 'Never hide a nonempty selector guard in comparison'
        dispatch.pop('failed_selector_bindings')
        declared.append('H4 empty host-only selector guard')
    assert fixtures.count(encode(new_packet['payload'])) == new_packet['input_tokens']
    if packet['payload'] != new_packet['payload']:
        packet['input_tokens'] = fixtures.count(encode(packet['payload']))
    return packet, sorted(set(declared))


def differences(a,b,path=''):
    if type(a) is not type(b): return [(path,a,b)]
    if isinstance(a,dict):
        return [item for child in sorted(set(a)|set(b))
                for item in differences(a.get(child),b.get(child),path+'/'+str(child))]
    if isinstance(a,list):
        return [(path+'/length',len(a),len(b))] if len(a)!=len(b) else [item
            for i,(x,y) in enumerate(zip(a,b)) for item in differences(x,y,path+'/'+str(i))]
    return [] if a==b else [(path,a,b)]


def run():
    old = baseline('engine')
    old.query_review, old.passage_review = baseline('query_review'), baseline('passage_review')
    stages = []
    validated_bodies = {}
    with TemporaryDirectory() as directory, ExitStack() as stack:
        stack.enter_context(patch.object(ledger, 'datetime', FixedClock))
        stack.enter_context(patch('pipeline_v2.agent_harness.harness.perf_counter', return_value=0.0))
        stack.enter_context(patch.object(old, 'perf_counter', return_value=0.0))
        stack.enter_context(patch.object(current, 'perf_counter', return_value=0.0))
        fixture = fixtures.PassageReviewTests()
        with patch.object(fixtures, 'Engine', old.Engine):
            left, _ = fixture.make_engine(Path(directory) / 'old', page_size=1)
        right, _ = fixture.make_engine(Path(directory) / 'new', page_size=1)
        for engine in (left, right):
            engine.survey_first = engine.identity_check_enabled = True

        def compare(name):
            packets = left.prepare(admit=False), right.prepare(admit=False)
            actual = packets[1]
            compared, declared = declared_packet_changes(packets[0],actual,right)
            validated_bodies[encode(actual['payload']).decode()] = encode(compared['payload']).decode()
            packets = packets[0],compared
            for key in ('payload', 'input_tokens', 'status'):
                if packets[0][key] != packets[1][key]:
                    print(json.dumps({'stage':name,'field':key,'differences':differences(packets[0][key],packets[1][key])[:12]},ensure_ascii=False))
                assert packets[0][key] == packets[1][key], (name, key)
            for key in ('schema', 'handles', 'dispatch_m6', 'wire_aliases', 'coverage', 'excerpts', 'context'):
                assert packets[0]['manifest'][key] == packets[1]['manifest'][key], (name, key)
            assert left.context() == right.context(), name
            old_state,new_state = normalized_state(left),normalized_state(right)
            old_requests,new_requests = list(left.state().requests.values()),list(right.state().requests.values())
            assert len(old_requests) == len(new_requests)
            accounting_delta = 0
            for old_request,new_request in zip(old_requests,new_requests):
                assert new_request['payload'] in validated_bodies, 'Uncompared admitted packet'
                assert validated_bodies[new_request['payload']] == old_request['payload'], 'Admission differs beyond declared metadata'
                assert fixtures.count(new_request['payload'].encode()) == new_request['admitted_input_tokens']
                assert fixtures.count(old_request['payload'].encode()) == old_request['admitted_input_tokens']
                accounting_delta += new_request['admitted_input_tokens']-old_request['admitted_input_tokens']
            for field in ('admitted_input_tokens','charged_input_tokens'):
                assert new_state['usage'][field]-old_state['usage'][field] == accounting_delta
                new_state['usage'][field] -= accounting_delta
            if old_state != new_state:
                print(json.dumps({'stage':name,'state_differences':differences(old_state,new_state)[:12]},ensure_ascii=False))
            assert old_state == new_state, (name, 'state')
            assert right._runtime.prefix_sha256 == fingerprint(right.events()), name
            stages.append({'stage': name, 'exact_wire_schema_refs_context_state': True,
                           'declared_normalizations': declared,
                           'actual_fixture_input_tokens': actual['input_tokens'],
                           'declared_input_token_delta': actual['input_tokens']-packets[0]['input_tokens'],
                           'admitted_input_token_delta': accounting_delta,
                           'accounting_verified_from_admissions': True,
                           'fixture_counter_input_tokens': packets[1]['input_tokens']})
            return packets[0],actual

        compare('source_before_approval')
        from pipeline_v2.experiments.context_manager_v2.tests.test_source_gate import screen
        for engine in (left, right):
            engine.step(lambda p: screen(p, 'The Court applied the notice fairness rule in this dispute.'))
        compare('permit')
        for engine in (left, right):
            engine.step(lambda p: choose(p, 'search_cases_by_issue'))
        compare('first_B_cards')
        for engine in (left, right):
            fixture.survey_then_open(engine, 'B_A')
        packets = compare('B_open')
        roles = []
        for engine, prepared in zip((left, right), packets):
            fields = fixture.identity_check_fields(prepared)
            role = {key: [field['items']['enum'][0]] for key, field in fields.items()}
            roles.append(role)
            engine.step({'action': 'request_identity_check', 'args': role})
        compare('identity_only')
        for engine, role in zip((left, right), roles):
            engine.step({'action': 'conclude_candidate', 'args': {
                'identity_relation': 'insufficient_evidence', 'reason': 'Scripted identity packet comparison.',
                'bridge': 'No legal judgment is inferred by this fixture.',
                'a_refs': role['a_refs'], 'b_refs': role['b_rule_refs'], 'identity_refs': role['b_identity_refs']}})
        compare('after_conclusion_auto_return')
        for engine in (left, right):
            engine.step(lambda p: choose(p, 'show_context_page'))
        compare('second_B_cards')
        for engine in (left, right):
            fixture.survey_then_open(engine, 'B_B')
        compare('second_B_open')
        for engine in (left, right):
            engine.step(lambda p: choose(p, 'return_to_candidates', reason='Keep this candidate pending.'))
        compare('returned_pending')
        for engine in (left, right):
            engine.step(lambda p: choose(p, 'conclude_search_query', reason='Remaining candidate stays pending.'))
        compare('partial_query_conclusion')
        stats = deepcopy(right._runtime.stats)
    return {'baseline_commit': '0c2da9f', 'provider_requests': 0,
        'limitations': 'Scripted fixture source/retrieval, fixture counter; not legal quality or live performance.',
        'production_binding': current.code_binding(), 'stages': stages, 'runtime_stats': stats}


if __name__ == '__main__':
    report = run()
    target = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path(__file__).with_name('legacy_parity.json')
    if target.exists():
        raise SystemExit('Choose a new output path; existing report is preserved')
    target.write_text(json.dumps(report, indent=2), encoding='utf-8')
    print(json.dumps({'stages': len(report['stages']), 'provider_requests': 0, 'runtime_stats': report['runtime_stats']}))
