"""Decoder probe restrictions preserve the original citation protocol guards."""
from copy import deepcopy
import unittest

from jsonschema import Draft202012Validator

from pipeline_v2.experiments.cm4_modal_runtime.schema_probe import only_action
from pipeline_v2.experiments.context_manager_v2.citation_contract import native_parameters


def fixture(**kwargs):
    args = native_parameters(['a1'], ['i1'], ['b1'], **kwargs)
    return {'type': 'object', 'anyOf': [
        {'type': 'object', 'properties': {'action': {'const': 'conclude_candidate'}, 'args': args},
         'required': ['action', 'args'], 'additionalProperties': False}]}


def answer(relation='cites_other', identity=None, **changes):
    args = {'citation_relation': relation, 'a_refs': ['a1'],
            'identity_refs': ['i1'] if identity is None else identity,
            'b_refs': [], 'reason': 'Protocol fixture.'}
    args.update(changes)
    return {'action': 'conclude_candidate', 'args': args}


class SchemaProbeTests(unittest.TestCase):
    def test_each_relation_is_narrowed_in_union_and_source_is_unchanged(self):
        source = fixture(); original = deepcopy(source)
        for relation in ('cites_B', 'cites_other', 'unresolved'):
            narrowed = only_action(source, 'conclude_candidate', relation)
            args = narrowed['anyOf'][0]['properties']['args']
            self.assertEqual(args['properties']['citation_relation']['enum'], [relation])
            self.assertEqual(len(args['anyOf']), 1)
            self.assertEqual(args['anyOf'][0]['properties']['citation_relation']['enum'], [relation])
            validator = Draft202012Validator(narrowed)
            for candidate in ('cites_B', 'cites_other', 'unresolved'):
                self.assertEqual(validator.is_valid(answer(candidate)), candidate == relation)
        self.assertEqual(source, original)

    def test_all_role_and_required_constraints_survive(self):
        validator = Draft202012Validator(only_action(fixture(), 'conclude_candidate', 'cites_other'))
        self.assertTrue(validator.is_valid(answer()))
        for invalid in (answer(identity=[]), answer(a_refs=[]), answer(a_refs=['wrong']),
                        answer(identity=['wrong']), answer(b_refs=['wrong']),
                        answer(reason='x'), answer(reason='x'*241), answer(extra=True)):
            self.assertFalse(validator.is_valid(invalid), invalid)
        missing = answer(); del missing['args']['reason']
        self.assertFalse(validator.is_valid(missing))

    def test_unresolved_keeps_empty_identity_and_optional_controls(self):
        schema = only_action(fixture(optional={'readiness': {'type': 'string', 'enum': ['ready']}}),
                             'conclude_candidate', 'unresolved')
        validator = Draft202012Validator(schema)
        self.assertTrue(validator.is_valid(answer('unresolved', [], readiness='ready')))
        self.assertFalse(validator.is_valid(answer('unresolved', [], readiness='wrong')))
        self.assertFalse(validator.is_valid(answer('cites_other', [], readiness='ready')))

    def test_unavailable_relation_or_action_fails(self):
        for schema in (fixture(target_status='unbound'), fixture(relations=('unresolved',))):
            with self.assertRaises(ValueError):
                only_action(schema, 'conclude_candidate', 'cites_other')
        with self.assertRaises(ValueError):
            only_action(fixture(), 'other_action')


if __name__ == '__main__':
    unittest.main()
