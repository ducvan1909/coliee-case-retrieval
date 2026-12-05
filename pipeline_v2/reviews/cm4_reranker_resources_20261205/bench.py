"""Isolated baseline resource measurement. AG runs this; importing performs no RPC."""

import hashlib
import json
import os
from pathlib import Path
import threading
from time import perf_counter, time

import modal


MODEL = 'Qwen/Qwen3-Reranker-0.6B'
REVISION = 'e61197ed45024b0ed8a2d74b80b4d909f1255473'
INSTRUCTION = ('Given a passage from a Canadian court decision, retrieve passages relevant to identifying '
               'the legal proposition and the judicial authority being discussed.')
BATCH_SIZE, MAX_TOKENS = 8, 8192
CACHE = '/models/huggingface'
app = modal.App('coliee-reranker-resource-bench-20261205')
volume = modal.Volume.from_name('coliee-cm4-reranker-hf-v1', create_if_missing=False)
image = (modal.Image.debian_slim(python_version='3.11')
         .pip_install('torch==2.7.1', 'transformers==4.53.2', 'huggingface-hub==0.33.4',
                      'safetensors==0.5.3', 'nvidia-ml-py==12.575.51')
         .env({'HF_HOME': CACHE, 'HF_HUB_DISABLE_TELEMETRY': '1', 'HF_HUB_OFFLINE': '1'})
         .add_local_file(__file__, '/root/bench.py'))


def validate_payload(payload):
    """Validate CPU-side bounds before any model request; retain input order."""
    requests = payload.get('requests', [payload]) if isinstance(payload, dict) else None
    if not isinstance(requests, list) or not 1 <= len(requests) <= 2:
        raise ValueError('Supply one or two saved requests')
    for request in requests:
        if not isinstance(request, dict) or not isinstance(request.get('query'), str) or not request['query'].strip():
            raise ValueError('Each request needs a nonempty search query string')
        documents = request.get('documents')
        if (not isinstance(documents, list) or not 1 <= len(documents) <= 200
                or any(not isinstance(document, str) or not document.strip() for document in documents)):
            raise ValueError('Each request needs 1..200 nonempty candidate case passage strings')
    return requests


def write_json(path, value):
    # Exclusive creation prevents replacing an earlier admission, result or failure.
    with Path(path).open('x', encoding='utf-8') as handle:
        json.dump(value, handle, ensure_ascii=False, indent=2, allow_nan=False)


def encode_receipt(value):
    """Return a built-in string so Modal never pickles GPU-library subclasses."""
    return json.dumps(value, ensure_ascii=False, allow_nan=False)


def validate_target():
    if os.environ.get('MODAL_TOKEN_ID') or os.environ.get('MODAL_TOKEN_SECRET'):
        raise ValueError('Ambient Modal token overrides detected; stop without printing credentials')
    if os.environ.get('MODAL_PROFILE') != 'vanmmm400' or os.environ.get('MODAL_ENVIRONMENT') != 'main':
        raise ValueError('Set session MODAL_PROFILE=vanmmm400 and MODAL_ENVIRONMENT=main explicitly')


@app.cls(image=image, gpu='L4', volumes={CACHE: volume.with_mount_options(read_only=True)},
         min_containers=0, max_containers=1, scaledown_window=60, startup_timeout=900,
         timeout=300, retries=0, include_source=False)
class ResourceBenchmark:
    @modal.enter()
    def load(self):
        import torch
        import transformers
        from transformers import AutoModelForCausalLM, AutoTokenizer

        started = perf_counter()
        self.gpu = torch.cuda.get_device_name(0)
        if torch.cuda.device_count() != 1 or 'L4' not in self.gpu.split():
            raise RuntimeError('Expected one NVIDIA L4')
        self.tokenizer = AutoTokenizer.from_pretrained(
            MODEL, revision=REVISION, padding_side='left', local_files_only=True)
        self.model = AutoModelForCausalLM.from_pretrained(
            MODEL, revision=REVISION, torch_dtype=torch.bfloat16,
            local_files_only=True).to('cuda').eval()
        self.answer_tokens = self.tokenizer.convert_tokens_to_ids(['no', 'yes'])
        if len(set(self.answer_tokens)) != 2 or self.tokenizer.unk_token_id in self.answer_tokens:
            raise RuntimeError('Reranker answer tokens are unavailable')
        self.prefix = self.tokenizer.encode(
            '<|im_start|>system\nJudge whether the Document meets the requirements based on the Query '
            'and the Instruct provided. Note that the answer can only be "yes" or "no".'
            '<|im_end|>\n<|im_start|>user\n', add_special_tokens=False)
        self.suffix = self.tokenizer.encode(
            '<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n', add_special_tokens=False)
        torch.cuda.synchronize()
        self.load_seconds = perf_counter() - started
        self.memory_after_load = self.memory()
        self.container_id = os.environ.get('MODAL_TASK_ID')
        self.runtime = {'torch': str(torch.__version__), 'transformers': str(transformers.__version__),
                        'cuda': str(torch.version.cuda) if torch.version.cuda is not None else None}

    def memory(self):
        import torch

        free, total = torch.cuda.mem_get_info(0)
        return {'device_free_bytes': free, 'device_total_bytes': total,
                'allocated_bytes': torch.cuda.memory_allocated(0),
                'reserved_bytes': torch.cuda.memory_reserved(0),
                'peak_allocated_bytes': torch.cuda.max_memory_allocated(0),
                'peak_reserved_bytes': torch.cuda.max_memory_reserved(0)}

    @modal.method()
    def measure(self, query, documents, label):
        import torch

        validate_payload({'query': query, 'documents': documents})
        torch.cuda.synchronize()
        torch.cuda.reset_peak_memory_stats(0)
        result = {'label': label, 'model': MODEL, 'revision': REVISION, 'gpu': self.gpu,
                  'batch_size': BATCH_SIZE, 'max_tokens': MAX_TOKENS, 'dtype': 'bfloat16',
                  'container_id': self.container_id, 'load_seconds': self.load_seconds,
                  'runtime': self.runtime,
                  'memory_after_load': self.memory_after_load, 'memory_before': self.memory(),
                  'server_started_unix': time(), 'output_tokens': 0, 'batches': []}
        samples, sampler_errors = [], []
        stop = threading.Event()

        def sample():
            initialized = False
            try:
                import pynvml
                pynvml.nvmlInit()
                initialized = True
                handle = pynvml.nvmlDeviceGetHandleByIndex(0)
                while not stop.is_set():
                    utilization = pynvml.nvmlDeviceGetUtilizationRates(handle)
                    memory = pynvml.nvmlDeviceGetMemoryInfo(handle)
                    samples.append({'unix': time(), 'gpu_util_percent': utilization.gpu,
                                    'memory_util_percent': utilization.memory,
                                    'device_memory_used_bytes': memory.used})
                    stop.wait(0.1)
            except Exception as error:
                sampler_errors.append(f'{type(error).__name__}: {error}')
            finally:
                if initialized:
                    try:
                        pynvml.nvmlShutdown()
                    except Exception as error:
                        sampler_errors.append(f'{type(error).__name__}: {error}')

        sampler = threading.Thread(target=sample, daemon=True)
        sampler.start()
        started = perf_counter()
        events = []
        try:
            tokenize_started = perf_counter()
            rendered = [f'<Instruct>: {INSTRUCTION}\n<Query>: {query}\n<Document>: {text}' for text in documents]
            tokenized = self.tokenizer(rendered, add_special_tokens=False,
                                       return_attention_mask=False)['input_ids']
            rows = [self.prefix + tokens + self.suffix for tokens in tokenized]
            lengths = [len(row) for row in rows]
            result.update(tokenize_seconds=perf_counter() - tokenize_started,
                          pair_tokens=lengths, input_tokens=sum(lengths), pairs=len(rows))
            if any(length > MAX_TOKENS for length in lengths):
                raise ValueError('A pair exceeds the pinned context limit; no truncation is allowed')
            scores = []
            with torch.inference_mode():
                for offset in range(0, len(rows), BATCH_SIZE):
                    stage_started = perf_counter()
                    batch = self.tokenizer.pad({'input_ids': rows[offset:offset + BATCH_SIZE]},
                                               padding=True, return_attention_mask=True, return_tensors='pt')
                    batch_info = {'offset': offset, 'pairs': len(rows[offset:offset + BATCH_SIZE]),
                                  'padded_tokens': batch['input_ids'].numel(),
                                  'padding_seconds': perf_counter() - stage_started}
                    stage_started = perf_counter()
                    batch = batch.to('cuda')
                    torch.cuda.synchronize()
                    batch_info['host_to_device_seconds'] = perf_counter() - stage_started
                    before, after = torch.cuda.Event(enable_timing=True), torch.cuda.Event(enable_timing=True)
                    before.record()
                    logits = self.model(**batch, use_cache=False, logits_to_keep=1).logits
                    after.record()
                    scores.extend(logits[:, -1, self.answer_tokens].float().softmax(dim=-1)[:, 1].tolist())
                    events.append((before, after))
                    result['batches'].append(batch_info)
            torch.cuda.synchronize()
            for batch_info, (before, after) in zip(result['batches'], events):
                batch_info['forward_gpu_seconds'] = before.elapsed_time(after) / 1000
            result.update(status='success', scores=scores,
                          padded_input_tokens=sum(batch['padded_tokens'] for batch in result['batches']),
                          forward_gpu_seconds=sum(batch['forward_gpu_seconds'] for batch in result['batches']))
        except Exception as error:
            result.update(status='failed', error=f'{type(error).__name__}: {error}')
        finally:
            result['score_seconds'] = perf_counter() - started
            result['server_finished_unix'] = time()
            stop.set()
            sampler.join(timeout=2)
            result['nvml_samples'] = list(samples)
            result['nvml_errors'] = list(sampler_errors)
            result['nvml_interval_seconds'] = 0.1
            result['nvml_sampling_scope'] = 'whole score method, not forward-only'
            result['nvml_sampler_still_running'] = sampler.is_alive()
            result['nvml_summary'] = {'sample_count': len(samples)}
            for field in ('gpu_util_percent', 'memory_util_percent', 'device_memory_used_bytes'):
                values = [sample[field] for sample in samples]
                result['nvml_summary'][field] = ({'min': min(values), 'mean': sum(values) / len(values),
                                                   'max': max(values)} if values else None)
            result['memory_after'] = self.memory()
        return encode_receipt(result)


@app.local_entrypoint()
def main(input: str, output_dir: str):
    """Measure 0.6B batch8: one warmup and three measured calls per saved request."""
    validate_target()
    source = Path(input)
    raw = source.read_bytes()
    requests = validate_payload(json.loads(raw))
    directory = Path(output_dir)
    directory.mkdir(parents=True, exist_ok=False)
    manifest = {'profile': 'vanmmm400', 'input_path': str(source.resolve()),
                'input_sha256': hashlib.sha256(raw).hexdigest(),
                'script_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                'model': MODEL, 'revision': REVISION, 'batch_size': BATCH_SIZE,
                'requests': len(requests), 'max_remote_measure_calls': len(requests) * 4,
                'warmup_calls_per_request': 1, 'measured_calls_per_request': 3,
                'automatic_retries': 0, 'cost_usd': None,
                'cost_note': 'Collect ephemeral app metered cost separately from Modal billing'}
    write_json(directory / 'manifest.json', manifest)
    worker = ResourceBenchmark()
    outcomes = []
    for index, request in enumerate(requests):
        for repeat in range(4):
            label = f'request-{index + 1:02d}-' + ('warmup' if repeat == 0 else f'measured-{repeat}')
            started = perf_counter()
            write_json(directory / f'{label}-admission.json',
                       {'label': label, 'submitted_at_unix': time(), 'status': 'admitted',
                        'request_sha256': hashlib.sha256(json.dumps(request, ensure_ascii=False,
                                                      sort_keys=True).encode()).hexdigest()})
            try:
                call = worker.measure.spawn(request['query'], request['documents'], label)
                write_json(directory / f'{label}-submission.json',
                           {'label': label, 'call_id': call.object_id, 'status': 'submitted'})
                receipt = json.loads(call.get(timeout=1200))
            except Exception as error:
                receipt = {'label': label, 'status': 'transport_or_startup_unknown',
                           'error': f'{type(error).__name__}: {error}',
                           'retry_allowed': False}
            receipt['client_elapsed_seconds'] = perf_counter() - started
            receipt['input_sha256'] = manifest['input_sha256']
            write_json(directory / f'{label}-receipt.json', receipt)
            outcomes.append({'label': label, 'status': receipt['status']})
            if receipt['status'] != 'success':
                write_json(directory / 'summary.json', {'status': 'stopped', 'outcomes': outcomes})
                raise RuntimeError(f'{label} did not succeed; saved receipt, do not auto-retry')
    write_json(directory / 'summary.json', {'status': 'complete', 'outcomes': outcomes})
    print(f'Benchmark receipts saved to {directory.resolve()}')


if __name__ == '__main__':
    import argparse

    parser = argparse.ArgumentParser(description='CPU-only input validation; zero Modal RPC')
    parser.add_argument('--validate', required=True, help='Saved benchmark input JSON')
    parser.add_argument('--output-dir', help='Check that the planned output directory does not exist')
    parser.add_argument('--require-profile', action='store_true', help='Validate explicit profile/environment and no token override')
    options = parser.parse_args()
    if options.require_profile:
        validate_target()
    if options.output_dir and Path(options.output_dir).exists():
        parser.error('Output directory already exists; choose a fresh directory')
    source_bytes = Path(options.validate).read_bytes()
    valid_requests = validate_payload(json.loads(source_bytes))
    print(json.dumps({'status': 'valid_cpu_only',
                      'input_sha256': hashlib.sha256(source_bytes).hexdigest(),
                      'requests': len(valid_requests),
                      'pairs_per_pass': sum(len(request['documents']) for request in valid_requests),
                      'max_calls': len(valid_requests) * 4,
                      'note': 'Token lengths are checked on GPU worker; no tokenizer/model RPC was made'}))
