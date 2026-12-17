"""Transport boundary. Real dependencies are imported only at explicit invocation."""
import json, os, time
from pathlib import Path
from pipeline_v2.agent_harness.contracts import fingerprint
from .contracts import read, scorer_config

class SafeFailure(Exception):
    pass

def durable(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('x', encoding='utf-8') as stream:
        json.dump(value, stream, ensure_ascii=False, allow_nan=False)
        stream.flush()
        os.fsync(stream.fileno())

class MockTransport:

    def __init__(self, plan):
        self.plan = plan

    def submit(self, arm, logical, attempt, directory, scorer):
        plan = self.plan.get(logical, self.plan.get(arm['variant'], {}))
        fault = plan.get('fault')
        time.sleep(min(float(plan.get('delay_seconds', 0)), 2))
        if fault == 'safe_before_send':
            raise SafeFailure('Confirmed unsent mock failure')
        durable(directory / 'submission.json', {'logical_id': logical, 'attempt_id': attempt, 'call_id': 'mock-' + attempt})
        if fault == 'crash_after_send':
            os._exit(92)
        if fault == 'timeout_after_send':
            raise TimeoutError('Mock accepted outcome unknown')
        result = {'logical_id': logical, 'attempt_id': attempt, 'mode': 'mock', 'call_id': 'mock-' + attempt, 'scores': plan.get('scores', [0.5] * len(arm['documents'])), 'pair_tokens': arm['pair_tokens'], 'model': scorer['model'], 'revision': scorer['revision'], 'input_tokens': sum(arm['pair_tokens']), 'output_tokens': 0, 'cost_usd': None, 'inference_seconds': None, 'startup_seconds': None}
        durable(directory / 'raw_receipt.json', result)
        if fault == 'crash_after_receipt':
            os._exit(93)
        return result

    def collect(self, *args):
        raise ValueError('Mock collect requires locally saved receipt')

class RealTransport:

    def submit(self, arm, logical, attempt, directory, scorer):
        from pipeline_v2.experiments.context_manager_v2.reranker_modal import ModalReranker

        class CapturingClient(ModalReranker):

            def _validate(self, result, request, count):
                capture = directory / 'server_receipt.json'
                if not capture.exists():
                    durable(capture, result)
                return ModalReranker._validate(result, request, count)
        client = CapturingClient(directory / 'client', scorer['function_id'])
        try:
            client(arm['query'], arm['documents'])
        finally:
            for path in (directory / 'client').glob('*/submission.json'):
                if not (directory / 'submission.json').exists():
                    durable(directory / 'submission.json', {**read(path), 'logical_id': logical, 'attempt_id': attempt})
        paths = list((directory / 'client').glob('*/result.json'))
        if len(paths) != 1:
            raise ValueError('No unique client result')
        raw = read(paths[0])
        result = {**raw, 'logical_id': logical, 'attempt_id': attempt, 'mode': 'real'}
        durable(directory / 'raw_receipt.json', result)
        return result

    def collect(self, arm, logical, attempt, directory, scorer):
        submission_path = directory / 'submission.json'
        if not submission_path.exists():
            nested = list((directory / 'client').glob('*/submission.json'))
            if len(nested) != 1:
                raise ValueError('No unique saved backend submission')
            saved = read(nested[0])
            durable(submission_path, {**saved, 'logical_id': logical, 'attempt_id': attempt})
        submission = read(submission_path)
        if submission.get('logical_id') != logical or submission.get('attempt_id') != attempt:
            raise ValueError('Foreign submission')
        paths = list((directory / 'client').glob('*/result.json'))
        if len(paths) == 1:
            raw = read(paths[0])
        else:
            import modal
            raw = modal.FunctionCall.from_id(submission['call_id']).get(timeout=1)
            if isinstance(raw, str):
                raw = json.loads(raw)
        from pipeline_v2.experiments.context_manager_v2.reranker_modal import ModalReranker
        expected = fingerprint([scorer['app_name'], scorer['model'], scorer['revision'], scorer['instruction'], scorer['max_tokens'], scorer['batch_size'], scorer['function_id'], arm['query'], arm['documents']])
        capture = directory / 'server_receipt.json'
        if not capture.exists():
            durable(capture, raw)
        ModalReranker._validate(raw, expected, len(arm['documents']))
        value = {**raw, 'logical_id': logical, 'attempt_id': attempt, 'mode': 'real', 'call_id': submission['call_id']}
        durable(directory / 'raw_receipt.json', value)
        return value
