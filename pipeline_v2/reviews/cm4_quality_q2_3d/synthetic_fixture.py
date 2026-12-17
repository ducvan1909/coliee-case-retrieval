"""Synthetic native SQLite/manifest/attempt source; never prepares a campaign."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
from types import SimpleNamespace
from pipeline_v2.agent_harness.contracts import encode, fingerprint
from pipeline_v2.agent_harness.ledger import Ledger, RunState
from pipeline_v2.agent_harness.modal_qwen import PAYLOAD_HEADER
from pipeline_v2.experiments.context_manager_v2.engine import Engine
from pipeline_v2.experiments.context_manager_v2.case_profile_projection import VERSION


class Formatter:
    api = {'version': 'q23d-no-network-formatter-v1'}

    def __init__(self, directory):
        self.directory = Path(directory)
        self.directory.mkdir(parents=True)

    def _request_body(self, prompt, schema, cap):
        return {'prompt': prompt, 'schema': schema, 'max_tokens': cap}

    def count_tokens(self, *args, **kwargs):
        raise AssertionError('Telemetry must never tokenize')


class Fixture:
    _manifest = Engine._manifest

    def __init__(self, root, mode='CORE'):
        self.root = Path(root)
        self.directory = self.root / 'native' / 'session'
        self.directory.mkdir(parents=True)
        self.ledger = Ledger(self.directory)
        self._runtime = SimpleNamespace(ledger=self.ledger)
        self.harness = SimpleNamespace(ledger=self.ledger)
        self.compact_case_profile = None if mode in ('MISSING', 'OFF') else {'version': VERSION, 'mode': mode}
        self.transport = Formatter(self.root / 'transport')
        self.canonical = RunState()
        self.serial = 0
        result = dict(observation='synthetic fixture', candidates=[], source_requests=[], source_hashes={}, excerpts=[])
        self.append([dict(kind='run_created', config={
            'identity': {'query_id': 'query-case.txt', 'query_source_hash': sha256(b'fixture source').hexdigest()},
            'baseline': []}, full_query={}, initial_result=result)])

    def state(self):
        # Historical collector gets already-applied state; real StateView deepcopy
        # overhead is intentionally not charged to the synthetic baseline.
        return self.canonical

    def append(self, events):
        completed = []
        with self.ledger.writer() as db:
            with db:
                for fields in events:
                    event = {'at_utc': '2026-12-17T00:00:00+00:00', **deepcopy(fields)}
                    number = db.execute('INSERT INTO events(record) VALUES (?)', (encode(event),)).lastrowid
                    completed.append({'seq': number, **event})
        for event in completed:
            self.canonical.apply(event)
        return completed

    def add_requests(self, count):
        events = []
        for _ in range(count):
            index = self.serial
            self.serial += 1
            request_id = sha256(('q23d-request-' + str(index)).encode()).hexdigest()
            payload = encode({'query_case': 'fixture', 'request_number': index}).decode()
            spec = {'instructions': 'Synthetic offline instructions.', 'output_token_cap': 32}
            schema = {'type': 'object', 'properties': {}}
            manifest = {'request_id': request_id, 'payload_sha256': sha256(payload.encode()).hexdigest(),
                        'schema': schema, 'schema_sha256': fingerprint(schema),
                        'excerpts_sha256': fingerprint([]), 'cm_prompt_spec': spec}
            if self.compact_case_profile:
                fields = ['neutral_citation', 'decision_date']
                if self.compact_case_profile['mode'] == 'CORE_WITH_JUDGES':
                    fields.append('judges')
                manifest['compact_case_profile_observation'] = {
                    'version': 'cm4-compact-profile-observation-v1', 'request_id': request_id,
                    'revision': index, 'mode': self.compact_case_profile['mode'], 'eligible': True,
                    'included': True, 'fields': fields, 'reason': 'included', 'failure_category': None,
                    'omissions': {'duplicate': 0, 'ineligible': 0}, 'additional_input_tokens': 7,
                    'cpu_ms': 0.25, 'wall_ms': 0.5}
            relative = 'manifests/' + request_id + '.json'
            path = self.directory / relative
            path.parent.mkdir(exist_ok=True)
            path.write_bytes(encode(manifest))
            events.append(dict(kind='request_admitted', request_id=request_id, retry_of=None,
                cm_manifest_path=relative, cm_manifest_sha256=fingerprint(manifest), payload=payload,
                cm_context={'mode': 'assessment', 'revision': index, 'need_id': 'fixture-need', 'candidate_id': 'candidate-case.txt'},
                cm_prompt_spec=spec, admitted_input_tokens=100, output_token_cap=32,
                consumed_refs=[], remaining_excerpts=[], excerpts=[], current_payload_source_refs=[]))
        return self.append(events)

    def receipt(self, request_id, status='unknown', *, kind='request_result', recovery=None):
        received = status == 'success'
        fields = dict(kind=kind, request_id=request_id, status=status, received_response=received,
            action={} if received else None, input_tokens=100 if received else None,
            output_tokens=1 if received else None, error=None if received else 'transport_unknown',
            schema_validation='passed' if received else None, telemetry_error=None,
            transport_metadata={'call_id': 'fixture-call'}, transport_elapsed_ms=1.0, provider_latency_ms=1.0)
        if recovery is not None:
            fields['recovery'] = recovery
        return self.append([fields])[0]

    def reconcile(self, request_id):
        prior = self.canonical.receipts[request_id]
        stop = self.append([dict(kind='run_stopped', final={
            'stop_reason': 'failure', 'stop_detail': 'transport_unknown'})])[0]
        proof = {key: sha256(('fixture-' + key).encode()).hexdigest() for key in (
            'source_checkpoint_sha256', 'source_prefix_sha256', 'raw_sha256', 'manifest_sha256', 'rendered_prompt_sha256')}
        proof.update(version='cm4-request-reconciliation-v1', call_id='fixture-call',
                     supersedes_receipt_seq=prior['seq'], reopens_stop_seq=stop['seq'])
        proof['recovery_id'] = fingerprint([proof['source_checkpoint_sha256'], request_id, proof['call_id'], proof['raw_sha256']])
        return self.receipt(request_id, 'success', kind='request_reconciled', recovery=proof)

    def attempt(self, request_id, retry=0, response=False, *, valid=True):
        admission = self.canonical.requests[request_id]
        manifest = self._manifest(admission)
        body = self.transport._request_body(manifest['cm_prompt_spec']['instructions'] + PAYLOAD_HEADER + admission['payload'],
                                            manifest['schema'], 32)
        folder = self.transport.directory / (request_id + ('-retry' + str(retry) if retry else ''))
        folder.mkdir(exist_ok=True)
        record = dict(version='openrouter-attempt-v1', request_id=request_id, retry_index=retry,
            body=body, body_sha256=fingerprint(body), payload_sha256=manifest['payload_sha256'],
            schema_sha256=manifest['schema_sha256'], transport_fingerprint=fingerprint(self.transport.api))
        if not valid:
            record['body_sha256'] = '0' * 64
        (folder / 'attempt.json').write_bytes(encode(record))
        if response:
            self.response(request_id, retry)
        return folder

    def response(self, request_id, retry=0, status=200):
        folder = self.transport.directory / (request_id + ('-retry' + str(retry) if retry else ''))
        (folder / 'response.json').write_bytes(encode(dict(status_code=status, http_elapsed_ms=1,
            body=json.dumps({'usage': {'prompt_tokens': 100, 'completion_tokens': 1}}))))

    def refresh(self):
        self.canonical = RunState(self.ledger.read())

    def close_cache(self):
        self.__dict__.pop('_compact_profile_telemetry_cache', None)
