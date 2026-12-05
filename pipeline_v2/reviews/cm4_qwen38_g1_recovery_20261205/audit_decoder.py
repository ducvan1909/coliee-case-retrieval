"""Offline accept/reject audit using the pinned real CPU XGrammar dependency."""
from copy import deepcopy
from importlib.metadata import version
import itertools
import json
from pathlib import Path
import sys

from pipeline_v2.experiments.cm4_modal_runtime.bundle import read_json, write_once
from jsonschema import Draft202012Validator

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[2]


def main():
    sys.path.insert(0, str(ROOT / 'cache/cm4-decoder-cpu-0.1.33/site'))
    import xgrammar as xg
    from xgrammar.testing import _is_grammar_accept_string as accepts
    if version('xgrammar') != '0.1.33':
        raise RuntimeError('Expected pinned real XGrammar0.1.33')
    rows = []
    plan = read_json(OUT / 'G1_PLAN.json')
    for probe in plan['probes']:
        schema = probe['schema']
        validator = Draft202012Validator(schema)
        grammar = xg.Grammar.from_json_schema(json.dumps(schema), any_whitespace=False, separators=(',', ':'))
        props = schema['anyOf'][0]['properties']['args']['properties']
        a = props['a_refs']['items']['enum'][0]
        identity = props['identity_refs']['items']['enum'][0]
        base = {'a_refs': [a], 'b_refs': [], 'citation_relation': props['citation_relation']['enum'][0],
                'identity_refs': [identity], 'reason': 'Protocol test.'}
        cases = [dict(base, citation_relation=relation, identity_refs=refs)
                 for relation, refs in itertools.product(('cites_B', 'cites_other', 'unresolved'),
                                                         ([], [identity], ['wrong']))]
        for key, value in [('a_refs', []), ('a_refs', ['wrong']), ('b_refs', ['wrong']),
                           ('reason', 'x'), ('extra', True)]:
            cases.append(dict(base, **{key: value}))
        for key in base:
            changed = deepcopy(base)
            del changed[key]
            cases.append(changed)
        if 'ready' in props:
            for controls in ({'ready': True, 'missing_reason': 'Missing witness',
                              'release_requests': [{'request_key': 'req1', 'reason': 'Protocol test.'}]},
                             {'ready': 'bad'}):
                cases.append(dict(base, **controls))
        results = []
        for index, args in enumerate(cases):
            value = {'action': 'conclude_candidate', 'args': args}
            host = validator.is_valid(value)
            decoder = accepts(grammar, json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False))
            results.append({'case': index, 'host': host, 'decoder': decoder, 'value': value})
        rows.append({'probe': probe['id'], 'cases': results,
                     'valid': sum(row['host'] for row in results),
                     'mismatches': sum(row['host'] != row['decoder'] for row in results)})
    old_plan = read_json(ROOT / 'pipeline_v2/reviews/cm4_qwen38_g1_20261205/G1_PLAN.json')
    old_probe = next(p for p in old_plan['probes'] if p['id'] == 'identity-cites-other')
    bad_raw = read_json(ROOT / 'cache/cm4-g1-executions' / old_plan['run_id'] / 'effects/identity-cites-other/raw.json')
    bad_value = json.loads(bad_raw['text'])
    old_grammar = xg.Grammar.from_json_schema(json.dumps(old_probe['schema']), any_whitespace=False, separators=(',', ':'))
    old_result = {'probe': old_probe['id'], 'host': Draft202012Validator(old_probe['schema']).is_valid(bad_value),
                  'decoder': accepts(old_grammar, json.dumps(bad_value, sort_keys=True, separators=(',', ':'), ensure_ascii=False)),
                  'relation': bad_value['args']['citation_relation'],
                  'serialization': 'same parsed GPU value, sorted keys and compact JSON'}
    if old_result['host'] or not old_result['decoder'] or any(row['mismatches'] for row in rows):
        raise RuntimeError('Decoder differential audit did not reproduce the expected boundaries: ' +
                           json.dumps({'old': old_result, 'new_mismatches': [r for r in rows if r['mismatches']]}))
    result = {'xgrammar_version': version('xgrammar'), 'device': 'CPU', 'provider_calls': 0,
              'old_failure_reproduced': old_result, 'new_cases': sum(len(row['cases']) for row in rows),
              'new_mismatches': sum(row['mismatches'] for row in rows), 'probes': rows,
              'serialization': 'sorted keys, literal UTF-8, compact JSON',
              'not_all_json_serializations_tested': True}
    target = OUT / 'DECODER_AUDIT.json'
    if target.exists():
        if read_json(target) != result:
            raise RuntimeError('Previous decoder audit differs; preserve evidence')
    else:
        write_once(target, result)
    print(json.dumps({key: value for key, value in result.items() if key != 'probes'}))


if __name__ == '__main__':
    main()
