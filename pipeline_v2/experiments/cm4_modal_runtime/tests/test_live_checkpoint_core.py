"""Independent tests for the live B checkpoint continuation core.

The real checkpoint is opened read-only. Positive continuation authorization
uses the user's exact abandonment decision; no provider call ID or result is
fabricated.
"""
from copy import deepcopy
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import shutil
import sqlite3
import unittest
import json

from pipeline_v2.agent_harness.contracts import HarnessError, fingerprint
from pipeline_v2.agent_harness.ledger import Ledger
from pipeline_v2.experiments.cm4_modal_runtime import abandoned_generation, live_checkpoint as core
from pipeline_v2.experiments.cm4_modal_runtime.bundle import digest, read_json, write_once
from pipeline_v2.experiments.cm4_modal_runtime.compute import storage
from pipeline_v2.experiments.context_manager_v2.runtime_snapshot import RuntimeSnapshot


ROOT = Path(__file__).resolve().parents[4]
SOURCE_WORK = ROOT / 'cache/b412/restored/work'
SOURCE_M3 = ROOT / 'cache/b412/restored/m3'
SOURCE_MANIFEST = ROOT / 'cache/b412/source-manifest.json'
SOURCE_EXPORT = ROOT / 'cache/b412/export.json'
SOURCE_INSPECTION = ROOT / 'cache/b412/inspection.json'
TERMINAL_PROOF = ROOT / 'pipeline_v2/reviews/cm4_sbr2_incident_20261201/worker-cause-metadata.json'


def _require_sources():
    required = (SOURCE_WORK / 'cloud-spec.json', SOURCE_MANIFEST, SOURCE_EXPORT,
                SOURCE_INSPECTION, TERMINAL_PROOF)
    missing = [str(path) for path in required if not path.is_file()]
    if missing:
        raise unittest.SkipTest('Actual B checkpoint artifacts unavailable: ' + ', '.join(missing))


def _inventory_tree(root):
    """Test-side source immutability snapshot, including bytes and path names."""
    root = Path(root)
    return {p.relative_to(root).as_posix(): digest(p)
            for p in sorted(root.rglob('*')) if p.is_file()}


def _critical_source_snapshot(root):
    paths = (
        'cloud-spec.json', 'helper-allowance.json', 'native/session/events.sqlite3',
        'effects/000082-36df2f1ed7924a18/attempt.json',
    )
    return {relative: digest(Path(root) / relative) for relative in paths
            if (Path(root) / relative).is_file()}


class LiveCheckpointPureTests(unittest.TestCase):
    def test_logical_database_ignores_sqlite_page_rewrite_but_binds_rows_and_schema(self):
        with TemporaryDirectory(dir=ROOT / 'cache') as td:
            path = Path(td) / 'events.sqlite3'
            with closing(sqlite3.connect(path)) as db, db:
                db.execute('CREATE TABLE events (seq INTEGER PRIMARY KEY, record BLOB NOT NULL)')
                db.executemany('INSERT INTO events(record) VALUES (?)', [(b'alpha',), (b'beta',)])
                db.execute('CREATE INDEX events_record_idx ON events(record)')
            logical_before = core.logical_database(path)
            raw_before = digest(path)
            with closing(sqlite3.connect(path)) as db, db:
                db.execute('PRAGMA user_version=19')
                db.execute('VACUUM')
            self.assertNotEqual(raw_before, digest(path))
            self.assertEqual(logical_before, core.logical_database(path))
            with closing(sqlite3.connect(path)) as db, db:
                db.execute('UPDATE events SET record=? WHERE seq=1', (b'changed',))
            self.assertNotEqual(logical_before, core.logical_database(path))

    def test_inventory_excludes_writer_lock_but_rejects_symlink(self):
        with TemporaryDirectory(dir=ROOT / 'cache') as td:
            root = Path(td)
            (root / 'writer.sqlite3').write_bytes(b'volatile lock')
            (root / 'stable.json').write_text('{"x":1}', encoding='utf-8')
            self.assertEqual(set(core.inventory(root)), {'stable.json'})
            outside = root.parent / (root.name + '-outside.txt')
            outside.write_text('outside', encoding='utf-8')
            link = root / 'escape.txt'
            try:
                link.symlink_to(outside)
            except (OSError, NotImplementedError):
                self.skipTest('Symlink creation unavailable in this Windows environment')
            with self.assertRaisesRegex(HarnessError, 'symlink'):
                core.inventory(root)

    def test_unresolved_source_call_id_fails_closed_without_resolution(self):
        proof = {
            'unresolved': [{'folder': '000082-test', 'payload_sha256': 'a' * 64,
                            'returned': False, 'call_id': None}],
            'state': SimpleNamespace(in_flight={'request_id': 'request-95'}),
            'spec': {'options': {'controller_function_id': 'fu-test'}},
        }
        with self.assertRaisesRegex(HarnessError, 'missing provider call ID requires the exact explicit'):
            core._resolution(proof, None)

    def test_unresolved_source_rejects_mismatched_or_malformed_same_call_attestations(self):
        payload_hash = abandoned_generation.PAYLOAD
        proof = {
            'unresolved': [{'folder': abandoned_generation.EFFECT, 'payload_sha256': payload_hash,
                            'returned': False, 'call_id': None}],
            'state': SimpleNamespace(in_flight={'request_id': abandoned_generation.REQUEST,
                'admitted_input_tokens': 1904, 'output_token_cap': 1024}),
        }
        baseline = {'kind': 'attested_same_call', 'request_id': abandoned_generation.REQUEST,
            'effect': abandoned_generation.EFFECT, 'payload_sha256': abandoned_generation.PAYLOAD,
            'call_id': 'fc-hash-only', 'evidence_sha256': 'b' * 64}
        # No caller-supplied hash attestation can substitute for the exact
        # authorization contract and exact request/effect binding.
        attestations = [baseline]
        mutations = (
            {'request_id': 'other-request'},
            {'payload_sha256': 'c' * 64},
            {'effect': 'other-effect'},
            {'authorization': {**abandoned_generation.AUTHORIZATION, 'scope': 'reset-budget'}},
            {'extra': 'not in the closed schema'},
        )
        attestations.extend({**baseline, **mutation} for mutation in mutations)
        for attestation in attestations:
            with self.subTest(attestation=attestation), self.assertRaisesRegex(
                    HarnessError, 'exact explicit generation95 abandonment approval'):
                core._resolution(proof, attestation)

    def test_exact_approved_request95_resolution_is_accepted_only_for_pinned_reservation(self):
        proof = {
            'unresolved': [{'folder': abandoned_generation.EFFECT,
                'payload_sha256': abandoned_generation.PAYLOAD, 'returned': False, 'call_id': None}],
            'state': SimpleNamespace(in_flight={'request_id': abandoned_generation.REQUEST,
                'admitted_input_tokens': 1904, 'output_token_cap': 1024}),
        }
        authorization = abandoned_generation.expected_resolution()
        self.assertEqual(core._resolution(proof, authorization), authorization)
        proof['state'].in_flight['output_token_cap'] = 0
        with self.assertRaisesRegex(HarnessError, 'exact explicit generation95 abandonment approval'):
            core._resolution(proof, authorization)

    def test_terminal_proof_accepts_actual_closed_source_workers_and_rejects_live_writer(self):
        _require_sources()
        value = read_json(TERMINAL_PROOF)
        self.assertIsNone(core.terminal_proof(value))
        altered = deepcopy(value)
        altered['tasks'][0]['finished_at'] = 0
        with self.assertRaisesRegex(HarnessError, 'all source writers terminal'):
            core.terminal_proof(altered)
        altered = deepcopy(value)
        altered['call_graph'][0]['status'] = '1'
        with self.assertRaisesRegex(HarnessError, 'source CPU input is terminal'):
            core.terminal_proof(altered)


class LiveCheckpointActualSourceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        _require_sources()
        cls.temp = TemporaryDirectory(dir=ROOT / 'cache')
        cls.temp_root = Path(cls.temp.name)
        # The sealed export lists no registered M3 runtime files. Use an empty
        # local tree so the audit can bind the observed empty M3 inventory.
        cls.empty_m3 = cls.temp_root / 'source-m3-empty'
        cls.empty_m3.mkdir()
        cls.source_before = _critical_source_snapshot(SOURCE_WORK)
        cls.source_manifest_hash = digest(SOURCE_MANIFEST)
        cls.export = read_json(SOURCE_EXPORT)
        cls.audit = core.audit_source(ROOT, SOURCE_WORK, cls.empty_m3, SOURCE_MANIFEST)
        cls.source_after_audit = _critical_source_snapshot(SOURCE_WORK)
        unresolved = cls.audit['unresolved']
        if len(unresolved) != 1 or unresolved[0]['call_id'] is not None:
            raise AssertionError('Expected exactly the actual unresolved request95 effect')
        cls.inspection = read_json(SOURCE_INSPECTION)
        cls.owner = cls.inspection['owners']['global-cpu-owner']
        cls.grants = cls.inspection['owners']
        cls.terminal = read_json(TERMINAL_PROOF)
        cls.contract = core.build_contract(
            ROOT, SOURCE_WORK, cls.empty_m3, SOURCE_MANIFEST,
            source_tip=cls.export['tip'], source_owner=cls.owner,
            source_grants=cls.grants, source_terminal_proof=cls.terminal,
            resolution=abandoned_generation.expected_resolution())

    @classmethod
    def tearDownClass(cls):
        if hasattr(cls, 'temp'):
            cls.temp.cleanup()

    def test_actual_checkpoint_audit_accounts_for_charged_usage_and_paid_helpers(self):
        usage = self.audit['usage']
        self.assertEqual((usage['requests'], usage['actions']), (95, 94))
        self.assertEqual(usage['admitted_input_tokens'], 465531)
        self.assertEqual(usage['charged_input_tokens'], 465531)
        self.assertEqual(usage['charged_output_tokens'], 10872)
        self.assertEqual(usage['unknown_input_token_requests'], 1)
        self.assertEqual(usage['unknown_output_token_requests'], 1)
        self.assertEqual(self.audit['helper_usage']['embedding']['physical_requests'], 18)
        self.assertEqual(self.audit['helper_usage']['reranker']['physical_requests'], 18)
        self.assertEqual(self.audit['helper_limits']['embedding']['max_requests'], 23)
        self.assertEqual(self.audit['helper_limits']['reranker']['max_requests'], 24)
        self.assertEqual(self.audit['helper_usage']['embedding']['reserved_input_tokens'], 1759)
        self.assertEqual(self.audit['helper_usage']['reranker']['reserved_pair_tokens'], 9306112)
        self.assertEqual(self.audit['unresolved'][0]['folder'], '000082-36df2f1ed7924a18')
        self.assertIsNone(self.audit['unresolved'][0]['call_id'])
        self.assertEqual(self.export['tip']['ordinal'], 412)
        self.assertEqual(self.contract['remaining_controller_requests'], 1014)
        self.assertEqual(self.contract['remaining_controller_actions'], 1015)
        self.assertEqual(self.contract['remaining_helper_requests'], {'embedding': 5, 'reranker': 6})
        self.assertEqual(self.contract['resolution'], abandoned_generation.expected_resolution())
        self.assertEqual(self.source_before, self.source_after_audit)
        self.assertEqual(self.source_manifest_hash, digest(SOURCE_MANIFEST))

    def test_contract_builder_rejects_actual_missing_call_id_by_default(self):
        # The production source remains unchanged; it cannot create a positive
        # continuation contract until the original effect is resolved.
        with self.assertRaisesRegex(HarnessError, 'missing provider call ID requires the exact explicit'):
            core.build_contract(
                ROOT, SOURCE_WORK, self.empty_m3, SOURCE_MANIFEST,
                source_tip=self.export['tip'], source_owner=self.owner,
                source_grants=self.grants, source_terminal_proof=self.terminal)
        self.assertEqual(self.source_before, _critical_source_snapshot(SOURCE_WORK))

    def test_make_spec_and_seed_import_exact_paid_prefix_and_original_binding(self):
        manifest_path = SOURCE_MANIFEST
        workdir = self.temp_root / 'child-work'
        spec = core.make_spec(ROOT, manifest_path, workdir, SOURCE_WORK,
                              self.empty_m3, SOURCE_MANIFEST, self.contract)
        self.assertEqual(spec['version'], core.VERSION)
        self.assertEqual(spec['allow_provider_execution'], False)
        source_rows = Ledger(SOURCE_WORK / 'native/session').read()
        child_ledger = Ledger(workdir / 'native/session')
        with child_ledger.writer() as db:
            Ledger.append(db, 'run_created', config=deepcopy(source_rows[0]['config']),
                          initial_result=deepcopy(source_rows[0]['initial_result']),
                          full_query=deepcopy(source_rows[0]['full_query']))
        engine = _SeedEngine(child_ledger)
        seeded = core.seed_engine(engine, ROOT, read_json(manifest_path), spec['live_checkpoint'])
        child_rows = child_ledger.read()
        self.assertEqual(child_rows[1:], source_rows[1:])
        self.assertEqual(len(child_rows), 379)
        self.assertEqual(seeded['imported_event_count'], 379)
        self.assertEqual(seeded['controller_baseline']['requests'], 95)
        self.assertEqual(seeded['controller_baseline']['actions'], 94)
        self.assertEqual(seeded['source_helper_usage']['embedding']['physical_requests'], 18)
        self.assertEqual(seeded['source_helper_usage']['reranker']['physical_requests'], 18)
        self.assertEqual(engine.harness.config['cm23']['run_binding'],
                         source_rows[0]['config']['cm23']['run_binding'])
        self.assertEqual(fingerprint(engine.context()), self.contract['source_context_sha256'])
        self.assertEqual(self.source_before, _critical_source_snapshot(SOURCE_WORK))

    def test_paid_state_carry_is_idempotent_and_never_rewrites_source(self):
        source_work = self.temp_root / 'carry-source'
        source_m3 = self.temp_root / 'carry-m3-source'
        target_work = self.temp_root / 'carried-work'
        target_m3 = self.temp_root / 'carried-m3'
        for relative, contents in (
            ('helper-rpc/embedding/000018.json', b'paid embedding receipt'),
            ('helper-rpc/reranker/000018.json', b'paid reranker receipt'),
            ('waves/wave-18.json', b'paid wave'),
            ('effects/000082/attempt.json', b'unknown controller effect'),
            ('native/raw_requests/request-95/attempt.json', b'unknown request capture'),
            ('native/session/events.sqlite3', b'child ledger must not be cloned'),
        ):
            path = source_work / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(contents)
        source_spec = {'embedding_budget': {'max_requests': 23, 'max_input_tokens': 261360},
            'reranker_budget': {'max_requests': 24, 'max_reserved_tokens': 74842112}}
        limits = {'embedding': {'max_requests': 23, 'max_input_tokens': 261360, 'max_logical_items': 23},
            'reranker': {'max_requests': 24, 'max_reserved_tokens': 74842112, 'max_logical_items': 24}}
        write_once(source_work / 'cloud-spec.json', source_spec)
        storage.write(source_work / 'helper-allowance.json', limits)
        source_m3.mkdir()
        (source_m3 / 'm3-file.bin').write_bytes(b'preserve source M3 bytes')
        source_hashes = _inventory_tree(source_work)
        source_m3_hashes = _inventory_tree(source_m3)
        core.carry_paid_state(source_work, source_m3, target_work, target_m3)
        first = _inventory_tree(target_work)
        core.carry_paid_state(source_work, source_m3, target_work, target_m3)
        self.assertEqual(first, _inventory_tree(target_work))
        self.assertEqual(source_hashes, _inventory_tree(source_work))
        self.assertEqual(source_m3_hashes, _inventory_tree(source_m3))
        self.assertEqual(storage.read(target_work / 'helper-allowance.json'), limits)
        self.assertEqual(digest(target_work / 'helper-allowance.json.sha256'),
                         digest(source_work / 'helper-allowance.json.sha256'))
        self.assertTrue((target_work / 'helper-rpc').is_dir())
        self.assertTrue((target_work / 'waves').is_dir())
        self.assertTrue((target_work / 'effects').is_dir())
        self.assertFalse((target_work / 'native/session/events.sqlite3').exists())
        self.assertEqual(digest(target_m3 / 'm3-file.bin'), digest(source_m3 / 'm3-file.bin'))
        conflict = target_work / 'waves/wave-18.json'
        conflict.write_bytes(b'different')
        with self.assertRaisesRegex(HarnessError, 'paid state already differs'):
            core.carry_paid_state(source_work, source_m3, target_work, target_m3)

    def test_z_mutated_unresolved_effect_payload_cannot_be_resealed_as_same_request(self):
        tamper_copy = self.temp_root / 'tampered-source-work'
        shutil.copytree(SOURCE_WORK, tamper_copy)
        attempt_path = tamper_copy / 'effects/000082-36df2f1ed7924a18/attempt.json'
        original = attempt_path.read_bytes()
        try:
            attempt = read_json(attempt_path)
            attempt['payload']['args'][0] += ' injected mismatch'
            attempt['payload_sha256'] = fingerprint(attempt['payload'])
            attempt_path.write_text(json.dumps(attempt, ensure_ascii=False), encoding='utf-8')
            with self.assertRaisesRegex(HarnessError,
                                       'unresolved effect differs from frozen admitted request'):
                core.audit_source(ROOT, tamper_copy, self.empty_m3, SOURCE_MANIFEST)
        finally:
            attempt_path.write_bytes(original)


class _SeedEngine:
    """Small real-ledger adapter sufficient to exercise seed_engine imports."""
    def __init__(self, ledger):
        self.harness = SimpleNamespace(ledger=ledger,
            config=ledger.read()[0]['config'])
        self._runtime = RuntimeSnapshot(ledger).sync()

    def state(self):
        return self._runtime.sync().state

    def context(self):
        return deepcopy(self._runtime.sync().context)


if __name__ == '__main__':
    unittest.main()
