"""A ledger-only reviewed code transition preserves derived header bindings."""
from copy import deepcopy
from hashlib import sha256
from importlib.metadata import version
from pathlib import Path
from tempfile import TemporaryDirectory
import json
from unittest.mock import patch
import unittest

from pipeline_v2.agent_harness.contracts import fingerprint
from pipeline_v2.experiments.cm4_local_runtime import migration


class AssessmentHeaderTransitionTests(unittest.TestCase):
    def setUp(self):
        root = Path(migration.__file__).resolve().parents[3]
        previous_ledger = '98a7dcfd43ae19b0b041eaa77250c11d312faebf37c0e5c3f2589695cd431a81'
        self.old_code, self.new_code, records = {}, {}, {}
        old_normalized, new_normalized = {}, {}
        for name in migration.ASSESSMENT_HEADER_FILES:
            path = 'pipeline_v2/agent_harness/' + name
            raw = (root / path).read_bytes()
            current = sha256(raw).hexdigest()
            normalized = sha256(raw.replace(b'\r\n', b'\n')).hexdigest()
            # These source bytes were independently checked against the sealed
            # active PLAN and Git HEAD. Every old implementation used LF.
            previous = previous_ledger if name == 'ledger.py' else current
            prior_normalized = previous_ledger if name == 'ledger.py' else normalized
            self.old_code[path], self.new_code[path] = previous, current
            old_normalized[name], new_normalized[name] = prior_normalized, normalized
            records[name] = {'from': previous, 'to': current, 'from_normalized': prior_normalized,
                             'to_normalized': normalized}
        self.rule = {'version': migration.ASSESSMENT_HEADER_VERSION,
                     'validator_version': 'm4-assessment-validator-v2', 'jsonschema_version': version('jsonschema'),
                     'files': records}
        self.policy = {'version': migration.POLICY_VERSION, 'changes': {
            'pipeline_v2/agent_harness/ledger.py': [{'from': previous_ledger, 'to': self.new_code['pipeline_v2/agent_harness/ledger.py']}]},
            'header_contract_transitions': [self.rule]}
        def header(code, normalized):
            plan = {'fresh': True, 'inherited_state': False, 'options': {'model': 'pinned'},
                    'manifest': {'code': code, 'files': {}}}
            return {'seq': 1, 'kind': 'run_created', 'config': {'identity': {'profile_fingerprint': fingerprint(plan)},
                'assessment_validator_version': self.rule['validator_version'],
                'assessment_validator_fingerprint': fingerprint([self.rule['validator_version'], self.rule['jsonschema_version'], normalized]),
                'cm23': {'code': code, 'run_binding': {'local_plan': plan}}}}
        self.old, self.new = header(self.old_code, old_normalized), header(self.new_code, new_normalized)

    def test_actual_source_and_unready_target_fingerprints_are_reproduced(self):
        self.assertEqual(self.old['config']['assessment_validator_fingerprint'],
                         '9cc0d1f4d148d9c21fdee898f06a77a2c0ee8c889e0cda5809b68977e68c524a')
        self.assertEqual(self.new['config']['assessment_validator_fingerprint'],
                         '053acdd44a8c8f34dc52968d08eed594873e44e142eec88b3272f4974a6eaf01')
        migration.compatible_header(self.old, self.new, self.policy)

    def test_recipe_is_required_and_must_be_unique(self):
        for rules in ([], [self.rule, deepcopy(self.rule)]):
            with self.subTest(rules=len(rules)), self.assertRaisesRegex(ValueError, 'one exact reviewed'):
                migration.compatible_header(self.old, self.new, {**self.policy, 'header_contract_transitions': rules})

    def test_changed_component_version_or_fake_fingerprint_is_rejected(self):
        for mutation in ('nonledger', 'jsonschema', 'validator', 'fakefp', 'normalized', 'ledgerpair', 'rawpin', 'codepin'):
            old, new, policy = deepcopy(self.old), deepcopy(self.new), deepcopy(self.policy)
            rule = policy['header_contract_transitions'][0]
            if mutation == 'nonledger':
                name = 'assessment.py'
                path = 'pipeline_v2/agent_harness/' + name
                rule['files'][name]['to'] = 'f' * 64
                rule['files'][name]['to_normalized'] = 'f' * 64
                new['config']['cm23']['code'][path] = 'f' * 64
                new['config']['cm23']['run_binding']['local_plan']['manifest']['code'][path] = 'f' * 64
                policy['changes'][path] = [{'from': self.old_code[path], 'to': 'f' * 64}]
            elif mutation == 'jsonschema':
                rule['jsonschema_version'] = 'unreviewed-version'
            elif mutation == 'validator':
                rule['validator_version'] = 'unreviewed-validator'
                old['config']['assessment_validator_version'] = new['config']['assessment_validator_version'] = 'unreviewed-validator'
            elif mutation == 'fakefp':
                old['config']['assessment_validator_fingerprint'] = '0' * 64
            elif mutation == 'normalized':
                rule['files']['ledger.py']['from_normalized'] = '0' * 64
            elif mutation == 'ledgerpair':
                policy['changes']['pipeline_v2/agent_harness/ledger.py'] = []
            elif mutation == 'rawpin':
                rule['files']['ledger.py']['from'] = '0' * 64
            else:
                old['config']['cm23']['code']['pipeline_v2/agent_harness/assessment.py'] = '0' * 64
            with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                migration.compatible_header(old, new, policy)

    def test_other_semantic_header_fields_still_match_exactly(self):
        old, new = deepcopy(self.old), deepcopy(self.new)
        old['config']['budget'], new['config']['budget'] = {'output': 1024}, {'output': 1023}
        with self.assertRaisesRegex(ValueError, 'identity or semantics'):
            migration.compatible_header(old, new, self.policy)

    def test_policy_reader_accepts_review_recipe_and_rejects_unknown_schema_fields(self):
        with TemporaryDirectory(dir='cache') as directory:
            root = Path(directory)
            path = root / 'policy.json'
            path.write_text(json.dumps(self.policy))
            self.assertEqual(migration.read_policy(root, path.resolve()), self.policy)
            wrong = deepcopy(self.policy)
            wrong['header_contract_transitions'][0]['files']['extra.py'] = deepcopy(self.rule['files']['ledger.py'])
            path.write_text(json.dumps(wrong))
            with self.assertRaisesRegex(ValueError, 'header transition contract'):
                migration.read_policy(root, path.resolve())

    def test_historical_recipe_validates_after_a_later_reviewed_runtime_delta(self):
        original = Path.read_bytes
        def future_bytes(path):
            raw = original(path)
            return raw + b'\n# a later runtime ledger revision\n' if path.name == 'ledger.py' else raw
        with patch.object(Path, 'read_bytes', future_bytes):
            migration.compatible_header(self.old, self.new, self.policy, check_current_code=False)
            with self.assertRaisesRegex(ValueError, 'one exact reviewed'):
                migration.compatible_header(self.old, self.new, self.policy, check_current_code=True)


if __name__ == '__main__':
    unittest.main()
