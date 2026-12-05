"""Real pinned CPU XGrammar schema accept/reject checks, no model/provider calls."""
import argparse
from copy import deepcopy
from importlib.metadata import version
import json
import sys

from jsonschema import Draft202012Validator
from .core import ROOT, fingerprint, read_json, require, validate_plan, write_once


def audit(plan):
    sys.path.insert(0, str(ROOT / 'cache/cm4-decoder-cpu-0.1.33/site'))
    import xgrammar as xg
    from xgrammar.testing import _is_grammar_accept_string as accepts
    require(version('xgrammar') == '0.1.33', 'pinned CPU decoder required')
    rows = []
    for packet in plan['packets']:
        for arm in ('N', 'C', 'S', 'U'):
            from .core import schema_for
            schema = schema_for(packet, arm)
            if arm == 'U':
                good = {key: 'Source-grounded diagnostic.' for key in schema['properties']}
                cases = [good, {**good, 'extra': True}, {}]
            else:
                props = schema['properties'] if arm == 'S' else schema['anyOf'][0]['properties']
                good = {'decision': 'search_needed', 'proposition_ref': props['proposition_ref']['enum'][0],
                        'supports': [], 'retrieval_query': 'Décary: "notice"\nA fair opportunity to answer.'}
                cases = [good, {**good, 'proposition_ref': 'not-an-issued-ref'},
                         {**good, 'retrieval_query': 1}, {**good, 'extra': True},
                         {'decision': 'need_more_context', 'reason': 'Missing source context.'},
                         {'decision': 'no_search_needed', 'reason': 'No source need.'}]
                missing = deepcopy(good)
                del missing['retrieval_query']
                cases.append(missing)
            validator = Draft202012Validator(schema)
            # PLAN.json is persisted with recursive sorted keys; reproduce the
            # exact property order read by configured_controller's json.dumps.
            grammar = xg.Grammar.from_json_schema(json.dumps(schema, sort_keys=True), any_whitespace=False, separators=(',', ':'))
            for index, value in enumerate(cases):
                encoded = json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(',', ':'))
                host, decoder = validator.is_valid(value), accepts(grammar, encoded)
                rows.append({'packet': packet['id'], 'arm': arm, 'case': index,
                             'schema_sha256': fingerprint(schema), 'host': host, 'decoder': decoder})
    require(all(row['host'] == row['decoder'] for row in rows), 'decoder/host schema disagreement')
    return {'status': 'LOCAL_DECODER_BOUNDARIES_PASS', 'plan_sha256': fingerprint(plan),
            'xgrammar_version': version('xgrammar'), 'provider_calls': 0,
            'cases': len(rows), 'mismatches': 0, 'rows': rows,
            'semantic_quality': 'NOT_ASSESSED', 'serialization': 'literal UTF8, sorted keys, compact JSON; not exhaustive'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--plan', required=True)
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    result = audit(validate_plan(read_json(args.plan)))
    write_once(args.output, result)
    print(json.dumps({k: v for k, v in result.items() if k != 'rows'}))


if __name__ == '__main__':
    main()
