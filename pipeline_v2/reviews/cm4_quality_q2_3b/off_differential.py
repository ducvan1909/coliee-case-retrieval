"""Actual base/default/OFF prepare→freeze→provider comparisons on local fixtures.

BASE implementation modules are read directly from Git into an isolated process.
__file__ remains the checkout location so unrelated code/config asset resolution
works; code-binding host metadata is deliberately not a historical compatibility
claim. No historical spec, manifest, pins or ledger is edited.
"""
import argparse
from contextlib import nullcontext
from copy import deepcopy
from hashlib import sha256
import importlib
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import types
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
BASE = 'c8ee13725e8323381e3830f68d7b6c4e5db3caa1'
sys.path.insert(0, str(ROOT))


def load_base():
    package = 'pipeline_v2.experiments.context_manager_v2'
    parent = importlib.import_module(package)
    hashes = {}
    for name in ('prompt_profiles', 'model_view', 'engine'):
        path = 'pipeline_v2/experiments/context_manager_v2/' + name + '.py'
        raw = subprocess.check_output(['git', 'show', BASE + ':' + path], cwd=ROOT)
        hashes[path] = sha256(raw).hexdigest()
        module = types.ModuleType(package + '.' + name)
        module.__file__ = str(ROOT / path)
        module.__package__ = package
        sys.modules[module.__name__] = module
        setattr(parent, name, module)
        exec(compile(raw, str(ROOT / path), 'exec'), module.__dict__)
    return hashes


def capture(mode, main_root):
    modules = load_base() if mode == 'BASE' else {}
    from pipeline_v2.experiments.context_manager_v2 import prompt_profiles, passage_review
    from pipeline_v2.experiments.context_manager_v2 import case_identity_profile
    from pipeline_v2.experiments.context_manager_v2.tests.test_review_evidence_lifecycle import opened_pending, complete_compiler
    from pipeline_v2.agent_harness.contracts import encode, fingerprint
    from pipeline_v2.reviews.cm4_quality_q2_3b.fixture_transport import transport, provider_body
    records = []
    for catalog in ('full', 'compact_catalog_v2'):
        for scenario in ('pending', 'covered', 'progress_warning'):
            with TemporaryDirectory(prefix='q23b-off-differential-') as directory:
                _, engine, _ = opened_pending(directory)
                if mode == 'OFF':
                    from pipeline_v2.experiments.context_manager_v2.case_profile_projection import validate_option, VERSION
                    engine.compact_case_profile = validate_option({'version': VERSION, 'mode': 'OFF'})
                local = transport(directory, main_root)
                engine.input_policy = prompt_profiles.InputPolicy(local, catalog_profile=catalog,
                    instruction_profile='phase_instructions_v1', decision_contract='citation_v1', citation_prompt_version='citation_v2')
                before = deepcopy(engine.context()), deepcopy(engine.state().usage()), engine._runtime.last_seq
                cm = patch.object(passage_review, 'compile_view', side_effect=complete_compiler()) if scenario == 'covered' else nullcontext()
                with cm, patch.object(case_identity_profile, 'build_profile', side_effect=AssertionError('OFF must not construct a Case Profile')) as build:
                    prepared = engine.prepare(admit=False, progress_warning={'reason': 'synthetic repeated read'} if scenario == 'progress_warning' else None)
                assert build.call_count == 0
                body, tokens = provider_body(prepared, local)
                after = engine.context(), engine.state().usage(), engine._runtime.last_seq
                assert before == after
                manifest = prepared['manifest']
                records.append(dict(catalog=catalog, scenario=scenario, input_tokens=tokens,
                    payload_sha256=sha256(encode(prepared['payload'])).hexdigest(), schema_sha256=fingerprint(manifest['schema']),
                    provider_body_sha256=sha256(encode(body)).hexdigest(), spec_sha256=fingerprint(manifest['cm_prompt_spec']),
                    request_id=manifest['request_id'], aliases_sha256=fingerprint(manifest['wire_aliases']),
                    evidence_sha256=fingerprint(manifest['excerpts']), coverage_sha256=fingerprint(manifest['coverage']),
                    phase=manifest['cm_prompt_spec']['profile_id'], prepare_writes=0,
                    profile_constructed=bool(build.call_count)))
    return dict(mode=mode, base=BASE, baseline_modules=modules, records=records, provider_calls=0)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--main-root', type=Path, required=True)
    ap.add_argument('--worker', choices=('BASE', 'DEFAULT', 'OFF'))
    args = ap.parse_args()
    if args.worker:
        print(json.dumps(capture(args.worker, args.main_root)))
        return
    output = []
    for mode in ('BASE', 'DEFAULT', 'OFF'):
        raw = subprocess.check_output([sys.executable, '-B', str(Path(__file__).resolve()), '--main-root', str(args.main_root), '--worker', mode], cwd=ROOT)
        output.append(json.loads(raw))
    baseline = output[0]['records']
    result = dict(base=BASE, captures=output,
        default_equals_base=output[1]['records'] == baseline, explicit_off_equals_base=output[2]['records'] == baseline,
        note='Host code-binding changes with implementation; compare actual provider bytes, schema, frozen spec, request ID, routing, aliases, evidence, coverage and no-write preparation. Not historical pin compatibility.')
    (HERE / 'OFF_DIFFERENTIAL.json').write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({k: v for k, v in result.items() if k != 'captures'}))
    if not result['default_equals_base'] or not result['explicit_off_equals_base']:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
