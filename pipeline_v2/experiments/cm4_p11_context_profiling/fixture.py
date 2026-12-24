"""Deterministic local fixture producer using actual Engine and existing mock tools."""
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from .replay import write_json, digest, fingerprint, git, runtime_files, load_events
from .isolation import offline_guard

SCENARIOS = ('query', 'survey', 'retrieval', 'review', 'review_policy', 'local_policy', 'unfit', 'exception')

def construct(spec, directory, counter):
    scenario = spec['fixture']['scenario']
    if scenario == 'controlled':
        from .controlled_fixture import construct_controlled
        return construct_controlled(spec['fixture']['controlled'], directory, counter)
    if scenario == 'survey':
        from pipeline_v2.experiments.context_manager_v2.tests.test_model_controlled_survey import ModelControlledSurveyTests
        engine, _ = ModelControlledSurveyTests().make(directory)
    elif scenario in ('retrieval', 'review', 'review_policy'):
        from pipeline_v2.experiments.context_manager_v2.tests.test_passage_review import PassageReviewTests
        engine, _ = PassageReviewTests().make_engine(directory)
        engine.identity_check_enabled = True
        engine.survey_first = True
    else:
        from pipeline_v2.experiments.context_manager_v2.tests.test_engine import EngineTests
        engine, _ = EngineTests().make(directory)
    engine.harness.count_tokens = counter
    if scenario == 'local_policy':
        from pipeline_v2.experiments.context_manager_v2.prompt_profiles import InputPolicy
        engine.input_policy = InputPolicy(counter.transport)
    if scenario == 'unfit':
        engine.harness.budget = replace(engine.harness.budget, max_payload_tokens=1)
    elif scenario == 'exception':
        def fail(_body):
            counter.calls.append('fixture_exception')
            raise RuntimeError('synthetic tokenizer exception')
        engine.harness.count_tokens = fail
    elif scenario == 'review_policy':
        from pipeline_v2.experiments.context_manager_v2.prompt_profiles import InputPolicy
        from pipeline_v2.tests.test_m4_modal_qwen import ModalQwenTransportTests
        parent = Path(directory).parent
        transport = ModalQwenTransportTests().build_transport(parent, lambda: (_ for _ in ()).throw(AssertionError('No provider')))
        transport._count_prompt = lambda prompt: counter(prompt.encode('utf8'))
        counter.observe_transport(transport)
        engine.input_policy = InputPolicy(transport, catalog_profile='compact_catalog_v1', instruction_profile='phase_instructions_v1')
    return engine

def make_fixture(output, scenario='query', history_events=0):
    output = Path(output).resolve()
    if output.exists(): raise ValueError('Fixture output must be fresh')
    if scenario not in SCENARIOS: raise ValueError('Unknown fixture scenario')
    if history_events < 0: raise ValueError('history-events must be nonnegative')
    # Fixture setup, scripted tool actions and source creation are outside timing.
    output.mkdir(parents=True)
    with TemporaryDirectory(prefix='p11-fixture-') as temp:
        scratch = Path(temp)
        with offline_guard(scratch):
            if scenario == 'survey':
                from pipeline_v2.experiments.context_manager_v2.tests.test_model_controlled_survey import ModelControlledSurveyTests
                engine, _ = ModelControlledSurveyTests().make(scratch / 'session')
            elif scenario in ('retrieval', 'review', 'review_policy'):
                from pipeline_v2.experiments.context_manager_v2.tests.test_passage_review import PassageReviewTests
                fixture = PassageReviewTests()
                engine, _ = fixture.make_engine(scratch / 'session')
                fixture.start(engine)
                engine.identity_check_enabled = True
                engine.survey_first = True
                if scenario in ('review', 'review_policy'):
                    fixture.survey_then_open(engine, 'B_A')
            else:
                from pipeline_v2.experiments.context_manager_v2.tests.test_engine import EngineTests
                engine, _ = EngineTests().make(scratch / 'session')
            # Add real no-op action-result records, explicitly synthetic history.
            for number in range(history_events):
                with engine.harness.ledger.writer() as db:
                    engine.harness._write(db, engine._state(db), 'action_started',
                        action_id='synthetic-history-' + str(number), request_id='synthetic-no-provider',
                        action={'action': 'open_query', 'args': {}}, action_fingerprint='synthetic-noop',
                        executes_tool=False)
                    engine.harness._write(db, engine._state(db), 'action_result',
                        action_id='synthetic-history-' + str(number), status='success', result=None,
                        reason=None, local_elapsed_ms=0, reload_refs=[], invalidated_assessments=[],
                        assessments=[], final=None)
            events = engine.events()
            context_mode = engine.context()['mode']
    write_json(output / 'events.json', events)
    revision = git('rev-parse', 'HEAD')
    files = {name: digest(Path(__file__).resolve().parents[3] / name) for name in runtime_files()}
    spec = {'version': 'cm4-p11-replay-v1', 'adapter': 'fixture', 'purpose': 'synthetic_fixture',
            'source_revision': revision, 'runtime_files': files, 'events': 'events.json',
            'artifacts': {'events.json': digest(output / 'events.json')},
            'counter': {'mode': 'fixture_bytes', 'divisor': 6, 'constant': 100},
            'fixture': {'scenario': scenario, 'history_events': history_events},
            'boundaries': [{'prefix': len(events), 'prefix_sha256': fingerprint(events),
                'position': 'immediately_before_prepare', 'proof': {'kind': 'fixture_checkpoint'},
                'phase': 'survey' if scenario == 'survey' else 'review' if scenario.startswith('review') else 'retrieval' if scenario == 'retrieval' else 'query',
                'mode': context_mode}]}
    if scenario == 'local_policy':
        spec['counter'] = synthetic_tokenizer(output)
        for name in ('tokenizer/tokenizer.json', 'tokenizer/chat_template.jinja'):
            spec['artifacts'][name] = digest(output / name)
    write_json(output / 'replay.json', spec)
    return {'spec': str(output / 'replay.json'), 'events': len(events), 'scenario': scenario,
            'purpose': 'synthetic_fixture', 'provider_calls': 0}


def synthetic_tokenizer(output):
    from tokenizers import Tokenizer, models, pre_tokenizers
    from pipeline_v2.agent_harness.modal_qwen import ProfiledQwenTransport
    directory = Path(output) / 'tokenizer'
    directory.mkdir()
    tokenizer = Tokenizer(models.WordLevel({'[UNK]': 0, 'query': 1, 'case': 2}, unk_token='[UNK]'))
    tokenizer.pre_tokenizer = pre_tokenizers.Whitespace()
    tokenizer.save(str(directory / 'tokenizer.json'))
    (directory / 'chat_template.jinja').write_text('{{ messages[0].content }}{% if add_generation_prompt %}<assistant>{% endif %}', encoding='utf8')
    profile = {'model': 'synthetic-local-tokenizer', 'revision': '0' * 40, 'context_tokens': 100000,
        'output_tokens': 1024, 'vllm_version': 'synthetic', 'gpu': 'none',
        'assets': {name: digest(directory / name) for name in ('tokenizer.json', 'chat_template.jinja')}}
    def forbidden(): raise AssertionError('No provider')
    transport = ProfiledQwenTransport(directory, model_profile=profile, instructions='Synthetic fixture rules',
                                      remote_factory=forbidden, wait_seconds=None)
    return {'mode': 'local_qwen', 'tokenizer_dir': 'tokenizer', 'model_profile': profile,
            'instructions': 'Synthetic fixture rules', 'tokenizer_fingerprint': transport.tokenizer_fingerprint,
            'prompt_fingerprint': transport.prompt_fingerprint}
