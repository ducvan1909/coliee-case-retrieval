"""Pinned local tokenizer/provider formatter; every network entry is forbidden."""
import json
from pathlib import Path
from pipeline_v2.agent_harness.openrouter_qwen import OpenRouterQwenTransport

ROOT = Path(__file__).resolve().parents[3]


class NoNetwork:
    def __getattr__(self, name):
        raise AssertionError('No network or inference in Q2.3b fixtures')


def transport(directory, main_root):
    profile = json.loads((ROOT / 'pipeline_v2/configs/models/controller-qwen38-openrouter.json').read_text(encoding='utf-8'))
    def forbidden():
        raise AssertionError('No provider calls in Q2.3b fixtures')
    return OpenRouterQwenTransport(Path(main_root) / profile['tokenizer_dir'], model_profile=profile,
        directory=directory, remote_factory=forbidden, session=NoNetwork(), allow_unlimited=True)


def provider_body(prepared, local):
    manifest = prepared['manifest']
    from pipeline_v2.agent_harness.contracts import encode
    prompt, tokens = local.verify_frozen_request(encode(prepared['payload']), manifest['schema'], manifest['cm_prompt_spec'])
    return local._request_body(prompt, manifest['schema'], prepared['payload']['max_output_tokens']), tokens
