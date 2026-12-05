"""Local source/dependency audit. Does not pack, upload or call any provider."""
import ast
from hashlib import sha256
import json
from pathlib import Path

from pipeline_v2.experiments.cm4_modal_runtime.bundle import selected_files

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent


def main():
    names = list(selected_files(ROOT))
    selected = set(names)
    index = json.loads((ROOT/'pipeline_v2/artifacts/m3_opt_v2_index_20261108_v1/manifest.json').read_bytes())
    required = {*index['upstream_fingerprints'], index['profile']['baseline_run']+'/pilot_manifest.json',
                index['profile']['baseline_run']+'/manifest.sha256.json',
                'pipeline_v2/reviews/m3_full_ag_review_v1/step5_verify_stdout.json',
                'cache/tokenizers/qwen36_27b_fp8/tokenizer.json',
                'cache/tokenizers/qwen36_27b_fp8/chat_template.jinja'}
    assert required <= selected, sorted(required-selected)
    assert not any('evaluator_metadata.json' in n or '/labels/' in n or '/gold/' in n
                   or Path(n).name == '.env' for n in names)
    files = [* (ROOT/'pipeline_v2/experiments/cm4_modal_runtime').rglob('*.py'),
             * (ROOT/'pipeline_v2/deployments/modal_cm4_runtime').rglob('*.py')]
    for path in files:
        ast.parse(path.read_bytes())
    original = json.loads((ROOT/'pipeline_v2/reviews/cm4_local_retrieval_20261129/baseline_binding.json').read_bytes())
    for name, expected in {**original['source_before'], **original['gw3_before']}.items():
        assert sha256((ROOT/name).read_bytes()).hexdigest() == expected, name
    import pipeline_v2.deployments.modal_cm4_runtime.app as app
    value = {'status': 'PASS_LOCAL_CODE_AND_DEPENDENCY_SELECTION', 'app': app.APP_NAME,
             'selected_files': len(names), 'selected_bytes': sum((ROOT/n).stat().st_size for n in names),
             'upstream_dependency_paths_present': len(required), 'syntax_files': len(files),
             'original_gw3_files_unchanged': len(original['gw3_before']),
             'critical_original_sources_unchanged': len(original['source_before']),
             'provider_calls': 0, 'remote_uploads': 0, 'deployments': 0,
             'remote_linux_rehearsal': 'NOT_RUN', 'gpu_native_execution': 'NOT_RUN',
             'full_bundle_hash_and_archive': 'DEFERRED_TO_AG_PACK_COMMAND',
             'partial_local_inventory': 'Stopped before writing manifest to add missing compatibility pilot dependency; no sealed artifact changed.',
             'code': {p.relative_to(ROOT).as_posix(): sha256(p.read_bytes()).hexdigest() for p in files}}
    (OUT/'validation.json').write_text(json.dumps(value, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    print(json.dumps({k:v for k,v in value.items() if k != 'code'}, ensure_ascii=False))


if __name__ == '__main__':
    main()
