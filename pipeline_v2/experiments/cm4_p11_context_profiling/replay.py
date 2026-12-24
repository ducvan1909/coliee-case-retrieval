"""Data-only replay adapters; no production runner, campaign, retrieval or provider."""
from contextlib import ExitStack, closing
from dataclasses import asdict
from hashlib import sha256, sha1
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import json
import sqlite3
import subprocess
import sys

from pipeline_v2.agent_harness.contracts import encode, fingerprint

VERSION = 'cm4-p11-replay-v1'
PACKAGE = Path(__file__).resolve().parent
ROOT = PACKAGE.parents[2]

class ReplayError(ValueError):
    pass

def digest(path): return sha256(Path(path).read_bytes()).hexdigest()

def write_json(path, value):
    Path(path).write_bytes(encode(value) + b'\n')

def git(*args):
    return subprocess.check_output(['git', '-C', str(ROOT), *args], stderr=subprocess.PIPE).decode('utf8').strip()

def runtime_files():
    return [p for p in git('ls-files', 'pipeline_v2').splitlines()
            if p.endswith('.py') and '/cm4_p11_context_profiling/' not in p]

def load_events(path):
    if Path(path).suffix == '.json':
        return json.loads(Path(path).read_bytes())
    for suffix in ('-wal', '-journal'):
        sidecar = Path(str(path) + suffix)
        if sidecar.is_file() and sidecar.stat().st_size:
            raise ReplayError('SQLite source has unbound ' + suffix + '; supply standalone checkpointed DB or verified JSON')
    uri = Path(path).resolve().as_uri() + '?mode=ro'
    with closing(sqlite3.connect(uri, uri=True)) as db:
        return [{'seq': seq, **json.loads(record)} for seq, record in db.execute('SELECT seq, record FROM events ORDER BY seq')]

def _path(root, relative):
    if not isinstance(relative, str) or Path(relative).is_absolute():
        raise ReplayError('Artifact paths must be relative')
    path = (root / relative).resolve()
    if not path.is_relative_to(root.resolve()):
        raise ReplayError('Artifact escapes bundle root')
    if path.is_symlink() or any(p.is_symlink() for p in path.parents if p != root.parent):
        raise ReplayError('Symlink artifact is not supported')
    return path

def inspect(spec_path, prefixes=None):
    spec_path = Path(spec_path).resolve()
    root = spec_path.parent
    spec = json.loads(spec_path.read_bytes())
    reasons = []
    from jsonschema import Draft202012Validator
    schema = json.loads((PACKAGE / 'replay.schema.json').read_bytes())
    for error in Draft202012Validator(schema).iter_errors(spec):
        reasons.append('Schema violation at ' + '/'.join(str(x) for x in error.absolute_path) + ': ' + error.validator)
    if reasons:
        declared = spec if isinstance(spec, dict) else {}
        if declared.get('adapter') == 'recorded_engine' and not isinstance(declared.get('constructor'), dict):
            reasons.append('recorded_engine requires constructor object')
        return {'version': VERSION, 'spec_sha256': digest(spec_path), 'adapter': declared.get('adapter', 'UNKNOWN'),
                'purpose': declared.get('purpose', 'UNKNOWN'), 'source_revision': declared.get('source_revision', ''),
                'revision_status': 'UNKNOWN', 'revision_reasons': ['Input schema validation failed'],
                'input_reasons': reasons, 'boundaries': [], 'status': 'BLOCKED', 'artifact_hashes': {}}, {'counter': {}}, []
    if spec.get('version') != VERSION: reasons.append('Unsupported replay version')
    if spec.get('adapter') not in ('fixture', 'recorded_engine'): reasons.append('Unsupported adapter')
    if spec.get('adapter') == 'recorded_engine' and spec.get('counter', {}).get('mode') not in ('recorded', 'local_qwen'):
        reasons.append('Historical adapter requires pinned local_qwen tokenizer or exact recorded token inputs; fixture counter forbidden')
    if spec.get('adapter') == 'fixture' and spec.get('purpose') != 'synthetic_fixture':
        reasons.append('Fixture adapter must identify synthetic_fixture purpose')
    checked = {}
    for name, expected in spec.get('artifacts', {}).items():
        try:
            path = _path(root, name)
            actual = digest(path)
            checked[name] = actual
            if actual != expected: reasons.append('Artifact hash mismatch: ' + name)
        except (OSError, ValueError) as exc:
            reasons.append('Missing/invalid artifact: ' + name + ': ' + str(exc))
    revision = spec.get('source_revision', '')
    revision_reasons = []
    if len(revision) != 40:
        revision_reasons.append('Full source_revision SHA required')
    try:
        expected_files = runtime_files()
        hashes = spec.get('runtime_files', {})
        missing = sorted(set(expected_files) - set(hashes))
        if missing: revision_reasons.append('Missing runtime file hashes: ' + str(len(missing)))
        tree = {}
        if len(revision) == 40:
            for line in git('ls-tree', '-r', revision, '--', 'pipeline_v2').splitlines():
                metadata, name = line.split('\t', 1)
                tree[name] = metadata.split()[2]
        for name, expected in hashes.items():
            path = _path(ROOT, name)
            if not path.is_file():
                revision_reasons.append('Runtime file missing: ' + name)
                continue
            body = path.read_bytes()
            if sha256(body).hexdigest() != expected:
                revision_reasons.append('Runtime hash mismatch: ' + name)
            blob = sha1(b'blob ' + str(len(body)).encode() + b'\0' + body).hexdigest()
            if tree.get(name) != blob:
                revision_reasons.append('Runtime differs from source_revision: ' + name)
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        revision_reasons.append('Revision verification failed: ' + type(exc).__name__)
    events = []
    try:
        event_name = spec['events']
        if event_name not in checked: raise ReplayError('Events artifact has no verified checksum')
        events = load_events(_path(root, event_name))
        if not events or any(row.get('seq') != n for n, row in enumerate(events, 1)):
            raise ReplayError('Event sequence must be nonempty and contiguous from 1')
        if events[0].get('kind') != 'run_created': raise ReplayError('Missing run header')
    except (OSError, ValueError, KeyError, sqlite3.Error) as exc:
        reasons.append('Events invalid: ' + str(exc))
    if spec.get('adapter') == 'recorded_engine':
        constructor = spec.get('constructor')
        if not isinstance(constructor, dict):
            reasons.append('recorded_engine requires constructor object')
        else:
            for key in ('identity', 'tools', 'config', 'initial_observation', 'query_excerpt', 'execution_mode'):
                if key not in constructor: reasons.append('Missing constructor field: ' + key)
            if events and constructor.get('identity') != events[0]['config'].get('identity'):
                reasons.append('Constructor identity differs from run header')
            if events and constructor.get('config') != events[0]['config'].get('m6', {}).get('config'):
                reasons.append('Constructor adaptive config differs from run header')
            tools = constructor.get('tools', {})
            if not isinstance(tools, dict) or tools.get('__type__') != 'recorded_object':
                reasons.append('Constructor tools requires data-only recorded_object')
            elif events and tools.get('attributes', {}).get('fingerprint') != events[0]['config'].get('m6', {}).get('tools_binding'):
                reasons.append('Recorded tools fingerprint differs from run header')
            if constructor.get('input_policy') is not None and spec.get('counter', {}).get('mode') != 'local_qwen':
                reasons.append('Production InputPolicy requires local_qwen pinned tokenizer')
        for case, name in spec.get('raw_sources', {}).items():
            if name not in checked: reasons.append('Unverified raw source artifact for case: ' + case)
        counter = spec.get('counter', {})
        if counter.get('mode') == 'local_qwen':
            for key in ('tokenizer_dir', 'model_profile', 'instructions', 'tokenizer_fingerprint', 'prompt_fingerprint'):
                if key not in counter: reasons.append('Missing local_qwen field: ' + key)
            for name in ('tokenizer.json', 'chat_template.jinja'):
                relative = str(Path(counter.get('tokenizer_dir', '')) / name).replace('\\', '/')
                if relative not in checked: reasons.append('Unverified tokenizer artifact: ' + relative)
    boundaries = []
    selected = prefixes if prefixes is not None else [row.get('prefix') for row in spec.get('boundaries', [])]
    for count in selected:
        failures = []
        matches = [row for row in spec.get('boundaries', []) if row.get('prefix') == count]
        if len(matches) != 1:
            failures.append('One explicit pre-turn boundary required')
            boundary = {'prefix': count}
        else:
            boundary = dict(matches[0])
        if type(count) is not int or not 1 <= count <= len(events):
            failures.append('Prefix outside captured events')
        else:
            if boundary.get('prefix_sha256') != fingerprint(events[:count]): failures.append('Prefix hash mismatch')
            if boundary.get('position') != 'immediately_before_prepare': failures.append('Pre-turn position unverified')
            proof = boundary.get('proof', {})
            if count < len(events):
                next_event = events[count]
                if (next_event.get('kind') != 'request_admitted' or proof.get('kind') != 'next_admission'
                        or proof.get('event_sha256') != fingerprint(next_event)):
                    failures.append('Next-admission boundary evidence missing/mismatched')
                manifest_name = proof.get('manifest')
                if manifest_name not in checked:
                    failures.append('Missing hash-bound admission manifest artifact')
                else:
                    try:
                        manifest = json.loads(_path(root, manifest_name).read_bytes())
                        if fingerprint(manifest) != next_event.get('cm_manifest_sha256'):
                            failures.append('Historical admission manifest hash mismatch')
                        if manifest.get('source_revision') != fingerprint(events[:count]):
                            failures.append('Historical manifest does not bind pre-turn prefix')
                        if manifest.get('request_id') != next_event.get('request_id'):
                            failures.append('Historical manifest request ID mismatch')
                        if manifest.get('payload_sha256') != sha256(next_event.get('payload', '').encode('utf8')).hexdigest():
                            failures.append('Historical manifest payload mismatch')
                        boundary['expected_manifest'] = manifest_name
                    except (ValueError, OSError) as exc:
                        failures.append('Historical manifest invalid: ' + str(exc))
            elif spec.get('purpose') == 'synthetic_fixture' and proof.get('kind') == 'fixture_checkpoint':
                pass
            else:
                failures.append('Historical boundary requires captured next admission; trace alone is insufficient')
        boundary.update(status='VERIFIED' if not failures else 'UNKNOWN', reasons=failures,
                        equivalent_comparison=not (reasons or revision_reasons or failures))
        boundaries.append(boundary)
    if not boundaries: reasons.append('No selected pre-turn boundaries')
    return {'version': VERSION, 'spec_sha256': digest(spec_path), 'adapter': spec.get('adapter'),
            'purpose': spec.get('purpose', 'historical_replay'), 'source_revision': revision,
            'revision_status': 'VERIFIED' if not revision_reasons else 'UNKNOWN',
            'revision_reasons': revision_reasons, 'input_reasons': reasons,
            'boundaries': boundaries, 'status': 'READY' if boundaries and all(b['equivalent_comparison'] for b in boundaries) else 'BLOCKED',
            'artifact_hashes': checked}, spec, events

def materialize(spec_path, spec, events, prefix, target):
    """Copy only declared assets; create new database from prefix, never copy suffix."""
    target = Path(target)
    target.mkdir(parents=True, exist_ok=False)
    source = Path(spec_path).resolve().parent
    for name in spec['artifacts']:
        if name == spec['events']: continue
        path = _path(target, name)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(_path(source, name).read_bytes())
    session = target / 'session'
    session.mkdir()
    with closing(sqlite3.connect(session / 'events.sqlite3')) as db:
        db.execute('CREATE TABLE events(seq INTEGER PRIMARY KEY, record BLOB NOT NULL)')
        db.executemany('INSERT INTO events(seq,record) VALUES (?,?)',
                       [(row['seq'], encode({k: v for k, v in row.items() if k != 'seq'})) for row in events[:prefix]])
        db.commit()
    return session

class TokenCounter:
    def __init__(self, spec):
        self.spec = spec
        self.calls = []
        self.transport = None
        self.native_calls = []
        self.observations = []
        self.native_observations = []
        self._native_original = None
    def observe_transport(self, transport):
        self.transport = transport
        self._native_original = transport._count_prompt
        def count_prompt(prompt):
            self.native_calls.append(sha256(prompt.encode('utf8')).hexdigest())
            result=self._native_original(prompt)
            self.native_observations.append({'input_sha256':sha256(prompt.encode('utf8')).hexdigest(),'input_bytes':len(prompt.encode('utf8')),'tokens':result,'scope':'native_rendered_prompt'})
            return result
        transport._count_prompt = count_prompt
    def restore(self):
        if self.transport is not None and self._native_original is not None:
            self.transport._count_prompt = self._native_original
    def __call__(self, body):
        value=body.encode('utf8') if isinstance(body,str) else body
        result=self._count(body)
        self.observations.append({'input_sha256':sha256(value).hexdigest(),'input_bytes':len(value),'tokens':result,'scope':'harness_counter_input'})
        return result
    def _count(self, body):
        if isinstance(body, str): body = body.encode('utf8')
        key = sha256(body).hexdigest()
        self.calls.append(key)
        if self.spec['mode'] == 'local_qwen':
            return self.transport.count_tokens(body)
        if self.spec['mode'] == 'fixture_bytes':
            return len(body) // self.spec.get('divisor', 6) + self.spec.get('constant', 100)
        if key not in self.spec.get('values', {}):
            raise ReplayError('Missing exact recorded token input: ' + key)
        return self.spec['values'][key]

class RecordedObject:
    """Read-only recorded calls. Missing calls fail; never fetch or synthesize."""
    def __init__(self, spec): self.spec = spec
    def __getattr__(self, key):
        if key in self.spec.get('attributes', {}): return decode(self.spec['attributes'][key])
        if key not in self.spec.get('methods', {}): raise AttributeError(key)
        def call(*args, **kwargs):
            signature = fingerprint({'args': args, 'kwargs': kwargs})
            values = self.spec['methods'][key]
            if signature not in values: raise ReplayError('Missing recorded call: ' + key + ':' + signature)
            return decode(values[signature])
        return call

def decode(value):
    from pipeline_v2.agent_harness import SourceExcerpt, ToolResult
    if isinstance(value, list): return [decode(v) for v in value]
    if not isinstance(value, dict): return value
    tag = value.get('__type__')
    if tag == 'recorded_object': return RecordedObject(value)
    if tag == 'excerpt': return SourceExcerpt(**value['value'])
    if tag == 'tool_result':
        fields = value['value']
        return ToolResult(decode(fields['observation']), tuple(decode(fields.get('excerpts', []))),
                          tuple(fields.get('candidates', [])), tuple(decode(fields.get('source_requests', []))))
    return {k: decode(v) for k, v in value.items()}

def build_engine(spec, scratch, counter):
    from pipeline_v2.agent_harness import RunIdentity, Budget
    from pipeline_v2.experiments.context_manager_v2.engine import Engine
    from pipeline_v2.m6 import AdaptiveConfig, UnlimitedAdaptiveConfig
    if spec['adapter'] == 'fixture':
        from .fixture import construct
        engine = construct(spec, Path(scratch) / 'session', counter)
    else:
        kwargs = decode(spec['constructor'])
        kwargs['identity'] = RunIdentity(**kwargs['identity'])
        cfg = kwargs.get('config', {})
        kwargs['config'] = (UnlimitedAdaptiveConfig if cfg.get('no_progress_actions', False) is None else AdaptiveConfig)(**cfg)
        if 'controller_budget' in kwargs:
            from pipeline_v2.agent_harness import UnlimitedBudget
            limits = kwargs['controller_budget']
            cls = UnlimitedBudget if any(limits.get(k) is None for k in ('max_requests', 'max_actions', 'max_input_tokens')) else Budget
            kwargs['controller_budget'] = cls(**limits)
        policy = kwargs.pop('input_policy', None)
        if policy is not None:
            if counter.transport is None:
                raise ReplayError('InputPolicy requires actual pinned local_qwen tokenizer transport')
            from pipeline_v2.experiments.context_manager_v2.prompt_profiles import InputPolicy
            kwargs['input_policy'] = InputPolicy(counter.transport, **policy)
        sources = spec.get('raw_sources', {})
        def raw_reader(case):
            if case not in sources: raise ReplayError('Missing raw source artifact for candidate case/query case: ' + case)
            return _path(Path(scratch), sources[case]).read_bytes()
        kwargs.update(count_tokens=counter, raw_reader=raw_reader)
        engine = Engine(Path(scratch) / 'session', **kwargs)
        for key, value in spec.get('engine_attributes', {}).items():
            if key not in ('identity_check_enabled', 'survey_first'):
                raise ReplayError('Unsupported runtime attribute: ' + key)
            setattr(engine, key, value)
    return engine


def setup_counter(spec, scratch):
    counter = TokenCounter(spec['counter'])
    if spec['counter']['mode'] == 'local_qwen':
        from pipeline_v2.agent_harness.modal_qwen import ProfiledQwenTransport
        cfg = spec['counter']
        def forbidden(): raise ReplayError('Provider factory forbidden during offline profiling')
        counter.transport = ProfiledQwenTransport(
            _path(Path(scratch), cfg['tokenizer_dir']), model_profile=cfg['model_profile'],
            instructions=cfg['instructions'], remote_factory=forbidden, wait_seconds=None)
        if counter.transport.tokenizer_fingerprint != cfg['tokenizer_fingerprint']:
            raise ReplayError('Tokenizer fingerprint mismatch')
        if counter.transport.prompt_fingerprint != cfg['prompt_fingerprint']:
            raise ReplayError('Prompt fingerprint mismatch')
        counter.observe_transport(counter.transport)
    return counter
