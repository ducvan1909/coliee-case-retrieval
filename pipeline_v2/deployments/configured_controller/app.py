"""Controller deployment bound to an explicit frozen configuration snapshot."""

import json
from hashlib import sha256
from importlib.metadata import version
from pathlib import Path
from time import perf_counter

import modal


from pipeline_v2.configuration.deployment import (
    read_deployment_snapshot, include_deployment_snapshot, SNAPSHOT_ENV,
)
import os

CONFIGURATION = read_deployment_snapshot()
PROFILE = CONFIGURATION['models']['controller']
TARGET = CONFIGURATION['target']
if (TARGET['apps']['controller']['class'], TARGET['apps']['controller']['method']) != ('Qwen', 'generate'):
    raise ValueError('Configured controller requires the Qwen.generate deployment interface')
SERVING = PROFILE['serving']
APP_NAME = TARGET['apps']['controller']['app']
MODEL = PROFILE['model']
MODEL_REVISION = PROFILE['revision']
VLLM_VERSION = PROFILE['vllm_version']
VLLM_IMAGE = PROFILE['image']
MAX_CONTEXT_TOKENS = PROFILE['context_tokens']
MAX_OUTPUT_TOKENS = CONFIGURATION['policy']['max_output_tokens']
STRUCTURED_OUTPUTS_CONFIG = PROFILE['structured_outputs']
HF_HOME = '/models/huggingface'

app = modal.App(APP_NAME)
cache = modal.Volume.from_name(TARGET["storage"]["controller_cache"], create_if_missing=True)
image = modal.Image.from_registry(
    VLLM_IMAGE,
    setup_dockerfile_commands=[
        "ENTRYPOINT []",
        "RUN command -v python >/dev/null || ln -s /usr/bin/python3 /usr/local/bin/python",
    ],
).env({
    "HF_HOME": HF_HOME,
    "HF_HUB_ETAG_TIMEOUT": "30",
    "HF_HUB_DOWNLOAD_TIMEOUT": "120",
    "HF_HUB_DISABLE_TELEMETRY": "1",
    "VLLM_NO_USAGE_STATS": "1",
    "VLLM_ENABLE_V1_MULTIPROCESSING": "0",
}).workdir('/root')
image = include_deployment_snapshot(image, os.environ[SNAPSHOT_ENV], CONFIGURATION,
                                    root=Path(__file__).resolve().parents[3])
image = image.add_local_file(__file__, '/root/pipeline_v2/deployments/configured_controller/app.py')


@app.cls(
    image=image,
    gpu=PROFILE["gpu"],
    volumes={HF_HOME: cache},
    min_containers=SERVING["min_containers"],
    max_containers=SERVING["max_containers"],
    scaledown_window=SERVING["scaledown_window"],
    startup_timeout=SERVING["startup_timeout"],
    timeout=SERVING["timeout"],
    retries=0,
    include_source=False,
)
class Qwen:
    @modal.enter()
    def load(self):
        started = perf_counter()
        print(f"Loading {MODEL}@{MODEL_REVISION} with vLLM {VLLM_VERSION}", flush=True)

        from huggingface_hub import snapshot_download
        import torch
        from vllm import LLM, __version__

        if __version__ != VLLM_VERSION:
            raise RuntimeError("Unexpected vLLM version")
        self.vllm_version = __version__
        self.xgrammar_version = version("xgrammar")
        self.deployment_source_sha256 = sha256(Path(__file__).read_bytes()).hexdigest()
        self.structured_outputs_config = dict(STRUCTURED_OUTPUTS_CONFIG)
        self.gpu = torch.cuda.get_device_name(0)
        if torch.cuda.device_count() != 1 or PROFILE["gpu"].upper() not in self.gpu.upper():
            raise RuntimeError("Expected the configured single GPU")

        print("Resolving pinned Hugging Face weights in the Modal Volume", flush=True)
        snapshot = snapshot_download(
            MODEL,
            revision=MODEL_REVISION,
            allow_patterns=["*.safetensors", "*.json", "*.jinja", "*.model", "merges.txt", "vocab.*"],
        )
        if Path(snapshot).name != MODEL_REVISION:
            raise RuntimeError("Unexpected Hugging Face snapshot revision")
        self.tokenizer_assets={}
        for name,pin in PROFILE['assets'].items():
            actual=sha256((Path(snapshot)/name).read_bytes()).hexdigest()
            if actual!=pin:raise RuntimeError('Configured remote tokenizer asset differs: '+name)
            self.tokenizer_assets[name]=actual
        cache.commit()

        print("Initializing the text-only vLLM engine", flush=True)
        self.engine = LLM(
            model=snapshot,
            trust_remote_code=False,
            tensor_parallel_size=1,
            language_model_only=True,
            max_model_len=MAX_CONTEXT_TOKENS,
            max_num_seqs=1,
            gpu_memory_utilization=SERVING["gpu_memory_utilization"],
            enforce_eager=True,
            structured_outputs_config=self.structured_outputs_config,
        )
        effective = self.engine.llm_engine.vllm_config.structured_outputs_config
        if effective.backend != STRUCTURED_OUTPUTS_CONFIG["backend"] or effective.disable_any_whitespace != STRUCTURED_OUTPUTS_CONFIG["disable_any_whitespace"]:
            raise RuntimeError("Effective structured-output policy differs from compact JSON policy")
        self.structured_outputs_config = {
            "backend": effective.backend,
            "disable_any_whitespace": effective.disable_any_whitespace,
        }
        self.startup_seconds = perf_counter() - started
        print(f"Engine ready on {self.gpu} in {self.startup_seconds:.2f} seconds", flush=True)

    def _runtime_evidence(self):
        import torch
        free,total=torch.cuda.mem_get_info(0)
        return {
            'model':MODEL,'revision':MODEL_REVISION,'image':VLLM_IMAGE,
            'vllm_version':self.vllm_version,'xgrammar_version':self.xgrammar_version,
            'gpu':self.gpu,'tokenizer_assets':dict(self.tokenizer_assets),
            'context_tokens':MAX_CONTEXT_TOKENS,'output_tokens':MAX_OUTPUT_TOKENS,
            'temperature':0.0,'enable_thinking':False,'max_num_seqs':1,
            'deployment_source_sha256':self.deployment_source_sha256,
            'structured_outputs':dict(self.structured_outputs_config),
            'startup_seconds':self.startup_seconds,
            'vram':{'free_bytes':free,'total_bytes':total,
                'allocated_bytes':torch.cuda.memory_allocated(0),
                'reserved_bytes':torch.cuda.memory_reserved(0),
                'peak_allocated_bytes':torch.cuda.max_memory_allocated(0),
                'peak_reserved_bytes':torch.cuda.max_memory_reserved(0)},
        }

    @modal.method()
    def inspect_runtime(self):
        """Explicit AG load/VRAM attestation; never called during local prepare."""
        return self._runtime_evidence()

    @modal.method()
    def generate(self, prompt: str, schema: dict, max_tokens: int) -> dict:
        if not isinstance(prompt, str) or not prompt.strip():
            raise ValueError("Expected a nonempty text prompt")
        if not isinstance(schema, dict) or not schema:
            raise ValueError("Expected a nonempty JSON schema object")
        if type(max_tokens) is not int or not 1 <= max_tokens <= MAX_OUTPUT_TOKENS:
            raise ValueError(f"max_tokens must be between 1 and {MAX_OUTPUT_TOKENS}")

        started = perf_counter()
        from vllm import SamplingParams
        from vllm.sampling_params import StructuredOutputsParams

        params = SamplingParams(
            temperature=0.0,
            max_tokens=max_tokens,
            structured_outputs=StructuredOutputsParams(json=json.dumps(schema, allow_nan=False)),
        )
        request, = self.engine.chat(
            [{"role": "user", "content": prompt}],
            sampling_params=params,
            chat_template_kwargs={"enable_thinking": False},
            use_tqdm=False,
        )
        output, = request.outputs
        if request.prompt_token_ids is None or not request.finished or output.finish_reason is None:
            raise RuntimeError("vLLM did not return final output and token usage")
        return {
            "text": output.text,
            "input_tokens": len(request.prompt_token_ids),
            "output_tokens": len(output.token_ids),
            "finish_reason": output.finish_reason,
            "model": MODEL,
            "revision": MODEL_REVISION,
            "vllm_version": self.vllm_version,
            "gpu": self.gpu,
            "latency_seconds": perf_counter() - started,
            "startup_seconds": self.startup_seconds,
            "structured_outputs_policy": {
                "config": dict(self.structured_outputs_config),
                "xgrammar_version": self.xgrammar_version,
                "deployment_source_sha256": self.deployment_source_sha256,
            },
            "runtime_evidence":self._runtime_evidence(),
        }
