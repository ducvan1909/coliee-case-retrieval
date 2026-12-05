from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase, main
from unittest.mock import patch

from pipeline_v2.agent_harness.contracts import TransportError
from pipeline_v2.agent_harness.modal_qwen import ModalQwenTransport
from pipeline_v2.deployments.modal_cm4_runtime import checkpoints as cp_module
from pipeline_v2.experiments.cm4_modal_runtime import checkpoint_diagnostics as diagnostic
from pipeline_v2.experiments.cm4_modal_runtime.effects import EffectJournal, FunctionProxy


class CheckpointDiagnosticsTests(TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory(dir=Path.cwd()/'cache')
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.work = self.root/'work'
        self.work.mkdir()

    def checkpoints(self, commit=lambda: None, roots=None):
        return cp_module.Checkpoints(self.root/'cloud', roots or {'work': self.work}, commit, {'run': 'fixture'})

    def test_ack_preserves_safe_failure_details_not_exception_text(self):
        def fail(reason):
            exc = OSError(28, 'SECRET_TOKEN=never-persist-this')
            exc.checkpoint_context = {'phase': 'volume_commit', 'source_relative': 'work/native/trace.jsonl'}
            raise exc
        value = diagnostic.checkpoint_ack(fail, 'provider_attempt:controller', self.work, 1)
        self.assertFalse(value['ok'])
        saved = json.loads((self.work/value['diagnostic_ref']['path']).read_bytes())
        self.assertEqual((saved['error_type'], saved['phase'], saved['errno']), ('OSError', 'volume_commit', 28))
        self.assertTrue(saved['frames'])
        self.assertNotIn('SECRET_TOKEN', json.dumps(value))
        self.assertNotIn('never-persist-this', json.dumps(saved))
        self.assertEqual(sha256((self.work/value['diagnostic_ref']['path']).read_bytes()).hexdigest(),
                         value['diagnostic_ref']['sha256'])

    def test_diagnostic_io_failure_remains_failed_checkpoint(self):
        def fail(reason): raise RuntimeError('secret original cause')
        with patch.object(diagnostic, 'write_once', side_effect=OSError('secret filesystem detail')):
            value = diagnostic.checkpoint_ack(fail, 'provider_attempt:controller', self.work, 1)
        self.assertFalse(value['ok'])
        self.assertEqual(value['diagnostic_write_error_type'], 'OSError')
        self.assertNotIn('secret', json.dumps(value))
        with self.assertRaises(diagnostic.DurableCheckpointError): diagnostic.require_checkpoint_ack(value)

    def test_failure_record_is_immutable_and_in_next_checkpoint(self):
        def fail(reason): raise ValueError('first failure')
        response = diagnostic.checkpoint_ack(fail, 'provider_attempt:controller', self.work, 1)
        path = self.work/response['diagnostic_ref']['path'];original = path.read_bytes()
        repeated = diagnostic.checkpoint_ack(fail, 'provider_submitted', self.work, 1)
        self.assertFalse(repeated['ok'])
        self.assertEqual(path.read_bytes(), original)
        cp = self.checkpoints();cp.write('native_terminal_state')
        latest = cp.latest()
        self.assertIn('work/checkpoint-failures/00000001.json', latest['files'])

    def exercise_boundary(self, stage):
        calls = []
        def checkpoint(reason):
            if reason == stage:
                def fail(_): raise OSError(28, 'secret reason')
                return diagnostic.require_checkpoint_ack(diagnostic.checkpoint_ack(fail, reason, self.work, 1))
        remote = SimpleNamespace(object_id='fc-fixture')
        def spawn(*args): calls.append(args);return remote
        proxy = FunctionProxy(SimpleNamespace(spawn=spawn), EffectJournal(self.work/'effects', checkpoint), 'controller')
        transport = ModalQwenTransport.__new__(ModalQwenTransport)
        transport.receipts = [];transport._remote = SimpleNamespace(generate=proxy)
        transport._request = lambda payload: ('fixture prompt', 1024)
        transport._count_prompt = lambda prompt: 2325
        with self.assertRaises(TransportError) as caught:
            transport.send_structured(b'{}', 'request', {'type': 'object'})
        self.assertEqual(str(caught.exception), 'modal_submission_uncertain')
        self.assertTrue(caught.exception.unknown)
        self.assertEqual(transport.receipts[-1]['status'], 'unknown')
        self.assertIsNone(transport.receipts[-1]['call_id'])
        return calls, list((self.work/'effects').glob('*/submission.json'))

    def test_before_effect_failure_still_prevents_sdk(self):
        calls, markers = self.exercise_boundary('provider_attempt:controller')
        self.assertEqual(calls, []);self.assertEqual(markers, [])

    def test_after_spawn_failure_preserves_journal_id_and_unknown(self):
        calls, markers = self.exercise_boundary('provider_submitted')
        self.assertEqual(len(calls), 1);self.assertEqual(len(markers), 1)
        self.assertEqual(json.loads(markers[0].read_bytes())['call_id'], 'fc-fixture')

    def test_commit_failure_is_annotated_without_changing_type(self):
        def fail(): raise OSError(28, 'sensitive volume text')
        cp = self.checkpoints(commit=fail)
        response = diagnostic.checkpoint_ack(cp.write, 'provider_attempt:controller', self.work, 1)
        self.assertEqual(response['diagnostic']['phase'], 'volume_commit')
        self.assertEqual(response['error_type'], 'OSError')
        self.assertNotIn('sensitive', json.dumps(response))

    def test_telemetry_append_uses_fixed_prefix_for_three_exact_paths(self):
        for relative in ('native/trace.jsonl', 'native.stdout.log', 'native.stderr.log'):
            path = self.work/relative;path.parent.mkdir(parents=True, exist_ok=True);path.write_bytes(b'prefix\n')
        original = cp_module.os.fstat
        count = []
        def append_after_size(fd):
            before = original(fd)
            # All telemetry files append while each fixed size is being captured.
            for relative in ('native/trace.jsonl', 'native.stdout.log', 'native.stderr.log'):
                with (self.work/relative).open('ab') as stream: stream.write(b'heartbeat\n')
            count.append(before.st_size)
            return before
        cp = self.checkpoints()
        with patch.object(cp_module.os, 'fstat', side_effect=append_after_size):
            cp.write('provider_attempt:controller')
        latest = cp.latest()
        self.assertEqual(len(latest['telemetry_snapshots']), 3)
        for name, record in latest['telemetry_snapshots'].items():
            info = latest['files'][name]
            self.assertEqual(info['bytes'], record['source_bytes_at_capture'])
            self.assertEqual(record['mode'], 'bounded_prefix')
            blob = self.root/'cloud/blobs'/info['sha256']
            self.assertEqual(blob.read_bytes(), (self.work/name.split('/', 1)[1]).read_bytes()[:info['bytes']])
        self.assertEqual(len(count), 3)

    def test_evidence_append_still_fails_strictly(self):
        path = self.work/'native/evidence.json';path.parent.mkdir();path.write_bytes(b'original')
        original = cp_module.digest
        def mutate_after_digest(source):
            value = original(source)
            if Path(source) == path:
                with path.open('ab') as stream: stream.write(b'changed')
            return value
        with patch.object(cp_module, 'digest', side_effect=mutate_after_digest):
            with self.assertRaises(ValueError) as caught: self.checkpoints().write('provider_attempt:controller')
        self.assertEqual(caught.exception.checkpoint_context['source_relative'], 'work/native/evidence.json')

    def test_matching_telemetry_name_under_other_root_is_still_strict(self):
        path = self.work/'native.stdout.log';path.write_bytes(b'old')
        original = cp_module.digest
        def mutate_after_digest(source):
            value = original(source)
            if Path(source) == path: path.write_bytes(b'changed')
            return value
        with patch.object(cp_module, 'digest', side_effect=mutate_after_digest):
            with self.assertRaises(ValueError): self.checkpoints(roots={'evidence': self.work}).write('before')

    def test_telemetry_truncation_still_fails(self):
        path = self.work/'native.stdout.log';path.write_bytes(b'prefix')
        original = cp_module.os.fstat
        def shorten(fd):
            before = original(fd);path.write_bytes(b'');return before
        with patch.object(cp_module.os, 'fstat', side_effect=shorten):
            with self.assertRaises(ValueError) as caught: self.checkpoints().write('before')
        self.assertEqual(caught.exception.checkpoint_context['code'], 'telemetry_shortened')

    def test_telemetry_rewrite_during_copy_still_fails(self):
        path = self.work/'native.stdout.log';path.write_bytes(b'prefix')
        original = Path.open
        opened = []
        class MutatingReader:
            def __init__(self, stream): self.stream = stream
            def __enter__(self): return self
            def __exit__(self, *args): return self.stream.__exit__(*args)
            def __getattr__(self, name): return getattr(self.stream, name)
            def read(self, count):
                block = self.stream.read(count)
                with original(path, 'r+b') as out: out.write(b'X')
                return block
        def open_file(target, mode='r', *args, **kwargs):
            stream = original(target, mode, *args, **kwargs)
            if target == path and mode == 'rb' and not opened:
                opened.append(True);return MutatingReader(stream)
            return stream
        with patch.object(Path, 'open', new=open_file):
            with self.assertRaises(ValueError) as caught: self.checkpoints().write('before')
        self.assertEqual(caught.exception.checkpoint_context['code'], 'telemetry_prefix_changed')

    def test_sqlite_backup_failure_is_distinguishable(self):
        path = self.work/'events.sqlite3';path.write_bytes(b'not a sqlite db')
        response = diagnostic.checkpoint_ack(self.checkpoints().write, 'before', self.work, 1)
        self.assertFalse(response['ok'])
        self.assertEqual(response['diagnostic']['phase'], 'sqlite_backup')
        self.assertEqual(response['diagnostic']['source_relative'], 'work/events.sqlite3')
        self.assertIn('sqlite_errorcode', response['diagnostic'])


if __name__ == '__main__': main()
