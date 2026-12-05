"""Independent offline acceptance tests for cross-account migration gates.

These tests use synthetic Modal call-graph objects and temporary tar archives.
They never contact Modal, execute a model, or inspect/hash the multi-gigabyte
retrieval snapshot.
"""
from __future__ import annotations

from hashlib import sha256
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from contextlib import nullcontext
import json
import tarfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from pipeline_v2.deployments.modal_cm4_runtime import account_migration_service as service
from pipeline_v2.experiments.cm4_modal_runtime.bundle import digest, read_json, write_once
from pipeline_v2.reviews.cm4_modal_account_migration_20261130 import confirm_source_stopped as terminal
from pipeline_v2.reviews.cm4_modal_account_migration_20261130 import cutover
from pipeline_v2.reviews.cm4_modal_account_migration_20261130.export_checkpoint import SOURCE
from pipeline_v2.reviews.cm4_modal_account_migration_20261130.fence_source import EXPECTED_OWNER


def _node(input_id, status, function_call_id=None, children=()):
    return SimpleNamespace(input_id=input_id, status=SimpleNamespace(name=status),
                           function_call_id=function_call_id, children=list(children))


def _tar(path: Path, entries: list[tuple[str, bytes, bytes | None]]):
    """Write entries as (name, data, type); type None means regular file."""
    with tarfile.open(path, 'w:') as archive:
        for name, data, kind in entries:
            info = tarfile.TarInfo(name)
            info.size = len(data)
            if kind == 'symlink':
                info.type = tarfile.SYMTYPE
                info.linkname = 'outside'
                archive.addfile(info)
            else:
                archive.addfile(info, BytesIO(data))


class SourceTerminalAcceptanceTests(unittest.TestCase):
    def test_terminal_graph_requires_exact_old_root_and_all_descendants_terminal(self):
        ok = [_node('root', 'TERMINATED', SOURCE.cpu_call_id,
                    [_node('child', 'SUCCESS', 'fu-child')])]
        self.assertEqual([x['status'] for x in terminal.terminal_proof(ok)],
                         ['TERMINATED', 'SUCCESS'])

        cases = {
            'empty': [],
            'foreign root': [_node('root', 'TERMINATED', 'fc-foreign')],
            'pending root': [_node('root', 'PENDING', SOURCE.cpu_call_id)],
            'pending descendant': [_node('root', 'TERMINATED', SOURCE.cpu_call_id,
                                         [_node('child', 'PENDING', 'fu-child')])],
            'unknown descendant': [_node('root', 'TERMINATED', SOURCE.cpu_call_id,
                                          [_node('child', 'UNKNOWN', 'fu-child')])],
        }
        for label, graph in cases.items():
            with self.subTest(label=label), self.assertRaises(RuntimeError):
                terminal.terminal_proof(graph)

    def test_confirm_persists_terminal_proof_once_and_keeps_fence_ack_distinct(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            (root/'cache/cm4-account-old-fence-20261130').mkdir(parents=True)
            fence_path = root/'cache/cm4-account-old-fence-20261130/result.json'
            fence = {'status': 'SOURCE_CANCEL_ACKNOWLEDGED_LATEST_STILL_PINNED',
                     'source_call_id': SOURCE.cpu_call_id, 'source_profile': SOURCE.profile,
                     'source_workspace': SOURCE.profile,
                     'generation_sha256': SOURCE.generation_sha256}
            fence_path.write_text(json.dumps(fence), encoding='utf-8')
            call = SimpleNamespace(get_call_graph=lambda: [
                _node('root', 'TERMINATED', SOURCE.cpu_call_id)])
            owners = {'global-cpu-owner': EXPECTED_OWNER}
            output = root/'terminal.json'
            with patch.object(terminal, 'ROOT', root), patch.object(terminal, '_source_metadata'):
                result = terminal.confirm(output, object(), owners, call, quiescent=True)
                self.assertEqual(result['status'], 'SOURCE_INPUT_TERMINAL_AND_CHECKPOINT_PINNED')
                self.assertTrue(result['old_owner_and_grants_retained'])
                self.assertEqual(result['fence_receipt_sha256'], digest(fence_path))
                self.assertEqual(read_json(output), result)
                with self.assertRaisesRegex(ValueError, 'inspect rather than overwrite'):
                    terminal.confirm(output, object(), owners, call, quiescent=True)

    def test_cancel_ack_or_owner_mismatch_cannot_create_terminal_record(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            (root/'cache/cm4-account-old-fence-20261130').mkdir(parents=True)
            fence = {'status': 'SOURCE_CANCEL_ACKNOWLEDGED_LATEST_STILL_PINNED',
                     'source_call_id': SOURCE.cpu_call_id, 'source_profile': SOURCE.profile,
                     'source_workspace': SOURCE.profile,
                     'generation_sha256': SOURCE.generation_sha256}
            (root/'cache/cm4-account-old-fence-20261130/result.json').write_text(
                json.dumps(fence), encoding='utf-8')
            output = root/'terminal.json'
            pending = SimpleNamespace(get_call_graph=lambda: [
                _node('root', 'PENDING', SOURCE.cpu_call_id)])
            with patch.object(terminal, 'ROOT', root), patch.object(terminal, '_source_metadata'):
                with self.assertRaisesRegex(RuntimeError, 'terminal status not established'):
                    terminal.confirm(output, object(), {'global-cpu-owner': EXPECTED_OWNER},
                                     pending, quiescent=True)
                self.assertFalse(output.exists())
                with self.assertRaisesRegex(RuntimeError, 'Source owner changed'):
                    terminal.confirm(output, object(), {'global-cpu-owner': {}}, pending,
                                     quiescent=True)
                self.assertFalse(output.exists())


class MigrationServiceAcceptanceTests(unittest.TestCase):
    @staticmethod
    def config():
        fence = {'status': 'SOURCE_CANCEL_ACKNOWLEDGED_LATEST_STILL_PINNED',
                 'generation_sha256': SOURCE.generation_sha256,
                 'source_workspace': SOURCE.profile, 'source_profile': SOURCE.profile,
                 'operator_confirmed_quiescence': True, 'owner_and_grants_retained': True,
                 'source_call_id': SOURCE.cpu_call_id}
        terminal_record = {'status': 'SOURCE_INPUT_TERMINAL_AND_CHECKPOINT_PINNED',
                           'generation_sha256': SOURCE.generation_sha256,
                           'source_call_id': SOURCE.cpu_call_id,
                           'source_workspace': SOURCE.profile,
                           'operator_confirmed_quiescence': True,
                           'input_statuses': [{'input_id': 'input-root',
                               'function_call_id': SOURCE.cpu_call_id, 'status': 'TERMINATED'}]}
        target = {'profile': 'vanmmm400', 'workspace': 'vanmmm400', 'environment': 'main',
                  'function_ids': {'controller': 'fu-1QPlhn7RNgezFIPcsmp2Mh',
                      'embedding': 'fu-5YJMAIEtHPiXsplVULkwWM',
                      'reranker': 'fu-BX3QmPnUofV0hu90kKKeNh',
                      'cpu': 'fu-jFvyrwfnzo3v2gMypEmJzj'}}
        return {'version': service.VERSION, 'target_run_id': service.TARGET_RUN,
                'manifest_sha256': 'a'*64, 'allow_provider_execution': True,
                'fresh_case_restart_authorized': False, 'source_contract': {'version': 'pinned'},
                'target_runtime': target, 'source_archive_sha256': 'b'*64,
                'source_archive_bytes': 100, 'source_archive_relative': 'migrations/'+'b'*64+'/source.tar',
                'max_new_controller_calls': 931, 'allow_materialization': True,
                'source_fence': fence, 'source_terminal': terminal_record}

    def test_config_requires_a_terminal_proof_object_separate_from_cancel_ack(self):
        config = self.config()
        self.assertIs(service.validate_config(config, 'a'*64, service.TARGET_RUN), config)
        for label, mutate in (
            ('missing terminal record', lambda c: c.pop('source_terminal')),
            ('ack masquerading as terminal', lambda c: c['source_terminal'].update(
                status='SOURCE_CANCEL_ACKNOWLEDGED_LATEST_STILL_PINNED')),
            ('wrong terminal call', lambda c: c['source_terminal'].update(source_call_id='fc-foreign')),
            ('wrong source generation', lambda c: c['source_terminal'].update(generation_sha256='c'*64)),
            ('terminal receipt lacks quiescence', lambda c: c['source_terminal'].update(
                operator_confirmed_quiescence=False)),
            ('missing graph root', lambda c: c['source_terminal'].update(input_statuses=[])),
            ('foreign graph root', lambda c: c['source_terminal'].update(input_statuses=[{
                'input_id': 'input-root', 'function_call_id': 'fc-foreign', 'status': 'TERMINATED'}])),
            ('pending descendant', lambda c: c['source_terminal'].update(input_statuses=[
                {'input_id': 'input-root', 'function_call_id': SOURCE.cpu_call_id, 'status': 'TERMINATED'},
                {'input_id': 'input-child', 'function_call_id': 'fu-child', 'status': 'PENDING'}])),
            ('unknown graph status', lambda c: c['source_terminal'].update(input_statuses=[{
                'input_id': 'input-root', 'function_call_id': SOURCE.cpu_call_id, 'status': 'UNKNOWN'}])),
        ):
            changed = json.loads(json.dumps(config))
            mutate(changed)
            with self.subTest(label=label), self.assertRaises(ValueError):
                service.validate_config(changed, 'a'*64, service.TARGET_RUN)

    def test_source_extraction_is_path_contained_regular_unique_and_bounded(self):
        required = ['generation.json', 'generation.sha256', 'source-manifest.json',
                    'oldwave-manifest.json', 'target-runtime.json']
        with TemporaryDirectory() as directory:
            root = Path(directory)
            good = root/'good.tar'
            _tar(good, [(name, b'{}' if name.endswith('.json') else b'0'*64, None)
                        for name in required] + [('restored/work/small.txt', b'ok', None)])
            destination = root/'extracted'
            service.extract_source(good, destination, digest(good), good.stat().st_size)
            self.assertEqual((destination/'restored/work/small.txt').read_bytes(), b'ok')

            attacks = {
                'path traversal': [(name, b'x', None) for name in required]
                    + [('../escaped.txt', b'bad', None)],
                'symlink': [(name, b'x', None) for name in required]
                    + [('restored/work/link', b'', 'symlink')],
                'duplicate': [(name, b'x', None) for name in required]
                    + [('restored/work/a', b'1', None), ('restored/work/a', b'2', None)],
                'unapproved top-level path': [(name, b'x', None) for name in required]
                    + [('arbitrary.txt', b'bad', None)],
                'missing metadata': [(name, b'x', None) for name in required[:-1]],
            }
            for index, (label, entries) in enumerate(attacks.items()):
                with self.subTest(label=label):
                    archive = root/f'attack-{index}.tar'
                    _tar(archive, entries)
                    out = root/f'attack-out-{index}'
                    with self.assertRaises((ValueError, OSError)):
                        service.extract_source(archive, out, digest(archive), archive.stat().st_size)
                    self.assertFalse((root/'escaped.txt').exists())

    def test_campaign_claim_is_global_one_shot_across_empty_target_run_ids(self):
        config = self.config()

        class Dict:
            def __init__(self):
                self.values = {}

            def put(self, key, value, *, skip_if_exists=False):
                if key in self.values and skip_if_exists:
                    return False
                self.values[key] = value
                return True

        target_dict = Dict()  # A newly created empty Dict is still only a store.
        proof = {'controller_baseline': {'requests': 398, 'actions': 392}}
        granted = service.claim_campaign(target_dict, config, proof)
        self.assertEqual(granted['key'], 'account-migration-source:'+SOURCE.generation_sha256)
        self.assertFalse(granted['value']['allowance_reset'])
        self.assertEqual(granted['value']['controller_baseline'], proof['controller_baseline'])
        second = dict(config, target_run_id='cpu-account-vanmmm400-20261130-02')
        with self.assertRaisesRegex(RuntimeError, 'already granted'):
            service.claim_campaign(target_dict, second, proof)
        self.assertEqual(len(target_dict.values), 1)


class CutoverTransferAcceptanceTests(unittest.TestCase):
    def test_upload_items_preserve_original_5ac_base_chain_snapshot_and_source_archive_paths(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            original = root/'original'; original.mkdir()
            (original/'bundle.tar').write_bytes(b'original-base-archive')
            snapshot_root = root/'snapshot'; snapshot_root.mkdir()
            (snapshot_root/'collection.snapshot').write_bytes(b'snapshot bytes for descriptor test')
            (snapshot_root/'verified.json').write_bytes(b'{"verified":true}')
            run = root/'migration'; run.mkdir()
            (run/'source.tar').write_bytes(b'foreign gen300 envelope')
            bundle = root/'target-bundle'; bundle.mkdir()
            for name, data in (('manifest.json', b'{}'), ('base-manifest.json', b'{}'),
                               ('overlay.tar', b'overlay'), ('archive-reference.json', b'{}')):
                (bundle/name).write_bytes(data)
            plan = {'bundle': str(bundle), 'bundle_id': 'a'*24,
                    'manifest_sha256': digest(bundle/'manifest.json')}
            template = {'source_archive_relative': 'migrations/'+'b'*64+'/source.tar',
                        'source_archive_sha256': digest(run/'source.tar')}
            with patch.object(cutover, 'check', return_value=(plan, template)), \
                 patch.object(cutover, 'ORIGINAL', original), \
                 patch.object(cutover, 'SNAPSHOT', snapshot_root), \
                 patch.object(cutover, 'archive_source', return_value=original/'bundle.tar'):
                items = cutover.upload_items(run)

            self.assertEqual(len(items), 11)
            remotes = {(x['volume'], x['remote_path']): x for x in items}
            source_id = '5ac3a7ee7e9d0cf687f34730'
            for name in ('manifest.json', 'base-manifest.json', 'overlay.tar'):
                self.assertIn(('input', f'bundles/{source_id}/{name}'), remotes)
            self.assertEqual(remotes[('input', f'bundles/{source_id}/bundle.tar')]['local_path'],
                             str(original/'bundle.tar'))
            self.assertIn(('input', f'bundles/{'a'*24}/archive-reference.json'), remotes)
            self.assertEqual(remotes[('input', template['source_archive_relative'])]['sha256'],
                             template['source_archive_sha256'])
            self.assertEqual(remotes[('state', f'verified-snapshots/{source_id}/collection.snapshot')]['sha256'],
                             'd224fa8c2e9f8e9211a5efb2cf9ae9eb22a6c475563e34f0340543937f9e2ad7')
            self.assertIn(('state', f'verified-snapshots/{source_id}/verified.json'), remotes)

    def test_upload_skips_sealed_completed_files_and_uncertain_admission_never_resends(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            files = [root/'one.bin', root/'two.bin']
            for path in files:
                path.write_bytes(path.name.encode())
            items = [{'volume': 'input', 'local_path': str(path), 'remote_path': f'files/{path.name}',
                      'bytes': path.stat().st_size, 'sha256': digest(path)} for path in files]
            plan = {'bundle': str(root), 'bundle_id': 'a'*24, 'manifest_sha256': 'c'*64}
            template = {'target_runtime': {'profile': 'vanmmm400', 'workspace': 'vanmmm400',
                                           'environment': 'main'}}
            puts = []
            batch = SimpleNamespace(put_file=lambda path, remote: puts.append((Path(path), remote)))
            volume = SimpleNamespace(batch_upload=lambda **kwargs: nullcontext(batch))
            modal = SimpleNamespace(Volume=SimpleNamespace(from_name=lambda *a, **k: volume))
            with patch.object(cutover, 'check', return_value=(plan, template)), \
                 patch.object(cutover, 'target_client', return_value=modal), \
                 patch.object(cutover, 'upload_items', return_value=items):
                first = cutover.upload(root)
                second = cutover.upload(root)
            self.assertEqual(first['new_upload_bytes_this_invocation'], sum(x['bytes'] for x in items))
            self.assertEqual(second['new_upload_bytes_this_invocation'], 0)
            self.assertEqual(len(puts), 2)
            self.assertTrue((root/'upload-complete.json').exists())

            uncertain = root/'uncertain'; uncertain.mkdir()
            attempts = []
            def fail_put(path, remote):
                attempts.append(remote)
                raise OSError('synthetic uncertain transfer')
            failing_volume = SimpleNamespace(batch_upload=lambda **kwargs:
                                             nullcontext(SimpleNamespace(put_file=fail_put)))
            failing_modal = SimpleNamespace(Volume=SimpleNamespace(from_name=lambda *a, **k: failing_volume))
            one_item = [items[0]]
            with patch.object(cutover, 'check', return_value=(plan, template)), \
                 patch.object(cutover, 'target_client', return_value=failing_modal), \
                 patch.object(cutover, 'upload_items', return_value=one_item):
                with self.assertRaisesRegex(OSError, 'synthetic uncertain transfer'):
                    cutover.upload(uncertain)
                with self.assertRaisesRegex(RuntimeError, 'outcome uncertain'):
                    cutover.upload(uncertain)
            self.assertEqual(attempts, ['/'+items[0]['remote_path']])
            self.assertTrue((uncertain/'upload-admission-01.json').exists())
            self.assertTrue((uncertain/'upload-failure-01.json').exists())
            self.assertFalse((uncertain/'upload-result-01.json').exists())

    def test_target_client_binds_authenticated_profile_workspace_and_environment(self):
        from modal.config import _profile
        import modal
        template = {'target_runtime': {'profile': 'vanmmm400', 'workspace': 'vanmmm400',
                                       'environment': 'main'}}
        calls = []
        workspace = SimpleNamespace(hydrate=lambda: SimpleNamespace(name='vanmmm400'))
        environment = SimpleNamespace(hydrate=lambda: SimpleNamespace(name='main'))
        with patch('modal.config._profile', 'vanmmm400'), \
             patch.object(modal.Workspace, 'from_context', return_value=workspace), \
             patch.object(modal.environments.Environment, 'from_name', return_value=environment), \
             patch.object(cutover, 'require_target', side_effect=lambda *args, **kwargs: calls.append((args, kwargs))):
            self.assertIs(cutover.target_client(template), modal)
        self.assertEqual(calls[0][0], ('vanmmm400', 'vanmmm400', 'main'))

    def test_submit_does_not_spawn_before_transfer_and_clean_global_grant(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            plan = {'bundle': str(root), 'bundle_id': 'a'*24, 'manifest_sha256': 'a'*64,
                    'target_run_id': service.TARGET_RUN, 'config_relative': 'launch.json'}
            config = MigrationServiceAcceptanceTests.config()
            template = {'target_runtime': config['target_runtime']}
            write_once(root/'launch.json', config)
            spawns = []
            class Owners:
                def __init__(self, values=None): self.values = values or {}
                def get(self, key): return self.values.get(key)
            owners = Owners()
            items = [{'volume': 'input', 'local_path': f'/staged/item-{i}',
                      'remote_path': f'items/{i}', 'bytes': i, 'sha256': str(i)*64}
                     for i in range(1, 12)]
            function_lookups = []
            method = SimpleNamespace(object_id=config['target_runtime']['function_ids']['cpu'],
                                     spawn=lambda *args: (spawns.append(args) or SimpleNamespace(object_id='fc-new')))
            class FakeBatch:
                def put_file(self, source, destination): self.last = (Path(source), destination)
            batch = FakeBatch()
            volume = SimpleNamespace(batch_upload=lambda **kwargs: nullcontext(batch))
            modal = SimpleNamespace(
                Dict=SimpleNamespace(from_name=lambda *args, **kwargs: owners),
                Function=SimpleNamespace(from_name=lambda *args, **kwargs:
                    (function_lookups.append((args, kwargs)) or SimpleNamespace(hydrate=lambda: method))),
                Volume=SimpleNamespace(from_name=lambda *args, **kwargs: volume))
            with patch.object(cutover, 'check', return_value=(plan, template)), \
                 patch.object(cutover, 'upload_items', return_value=items), \
                 patch.object(cutover, 'target_client', return_value=modal) as get_target:
                with self.assertRaises(FileNotFoundError):
                    cutover.submit(root)
                get_target.assert_not_called()
                self.assertEqual(spawns, [])
                self.assertFalse((root/'admission.json').exists())

                write_once(root/'upload-complete.json', {'status': 'UPLOADED_ACCOUNT_DATA_CHAIN_NO_INFERENCE',
                                                          'items': len(items)})
                with self.assertRaisesRegex(RuntimeError, 'receipt missing or changed'):
                    cutover.submit(root)
                get_target.assert_not_called()
                self.assertEqual(spawns, [])

                for index, item in enumerate(items, 1):
                    write_once(root/f'upload-result-{index:02d}.json', {'item': item})
                owners.values['global-cpu-owner'] = {'run_id': 'another'}
                with self.assertRaisesRegex(RuntimeError, 'owner/grant already exists'):
                    cutover.submit(root)
                self.assertEqual(spawns, [])
                owners.values.clear()

                first = cutover.submit(root)
                self.assertEqual(first['call_id'], 'fc-new')
                with self.assertRaisesRegex(RuntimeError, 'already admitted'):
                    cutover.submit(root)
            self.assertEqual(len(spawns), 1)
            self.assertTrue((root/'admission.json').exists())


if __name__ == '__main__':
    unittest.main()
