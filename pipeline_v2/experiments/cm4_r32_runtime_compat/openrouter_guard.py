"""Owned OpenRouter HTTP boundary for offline compatibility probes.

Install before publishing the Engine/transport. This is not a global sandbox.
"""
from hashlib import sha256
from pathlib import Path
import json
import os
from dataclasses import asdict
import requests
from .delivery_guard import DeliveryGuard, GuardBlocked, encode, strict_json


class OpenRouterGuard(DeliveryGuard):
    def install_http_fence(self, engine, transport, adapter):
        if getattr(self, 'transport', None) is not None or transport.receipts:
            raise GuardBlocked('UNKNOWN: guard must precede transport use')
        self.engine, self.transport = engine, transport
        self.http_proofs = []
        self.install_native_fence(engine)
        self._observed_admissions = set()
        native_write = engine.harness._write
        def write(db, state, event, **fields):
            if event in ('request_result','request_reconciled') and fields.get('received_response'):
                authorization = self._fence['authorized']
                if authorization is None:
                    raise GuardBlocked('UNKNOWN: no native receipt authorization')
                metadata = getattr(engine, '_reply_metadata', {})
                receipt = authorization['receipt']
                if metadata.get('transport_metadata') != receipt.get('native_receipt'):
                    raise GuardBlocked('UNKNOWN: native transport metadata changed')
                if metadata.get('raw_model_reply') != receipt.get('raw_model_reply'):
                    raise GuardBlocked('UNKNOWN: raw native reply changed')
            result = native_write(db,state,event,**fields)
            if event == 'request_admitted':
                self._observed_admissions.add(fields['request_id'])
            return result
        engine.harness._write = write
        expected_body = transport._request_body
        owner = self
        class Boundary(requests.adapters.BaseAdapter):
            def close(self):
                adapter.close()
            def send(self, request, **kwargs):
                try:
                    return self.checked_send(request, **kwargs)
                except Exception as exc:
                    owner.boundary_error = type(exc).__name__+': '+str(exc)
                    raise
            def checked_send(self, request, **kwargs):
                lease = getattr(owner, '_egress', None)
                if lease is None or lease.get('http_used'):
                    raise GuardBlocked('UNKNOWN: HTTP without unused proof')
                current = engine.state().in_flight
                if current is None:
                    raise GuardBlocked('UNKNOWN: missing native admission')
                binding = lease['binding']
                payload = current['payload'].encode('utf-8')
                manifest = engine._manifest(current)
                if (current['request_id'] != binding['request_id'] or
                        sha256(payload).hexdigest() != binding['payload_sha256']):
                    raise GuardBlocked('UNKNOWN: HTTP admission mismatch')
                checks = dict(admission_sha256=sha256(encode(dict(current,payload_sha256=binding['payload_sha256']))).hexdigest(), schema_sha256=sha256(encode(manifest['schema'])).hexdigest(),
                    spec_sha256=sha256(encode(manifest.get('cm_prompt_spec'))).hexdigest(),
                    canonical_sha256=sha256(encode(manifest['excerpts'])).hexdigest(),
                    aliases_sha256=sha256(encode(manifest['wire_aliases'])).hexdigest(),
                    source_revision=manifest['source_revision'])
                if any(binding[k] != v for k,v in checks.items()):
                    raise GuardBlocked('UNKNOWN: HTTP manifest mismatch')
                for record in manifest['excerpts']:
                    if sha256(engine.store.raw_reader(record['case_id'])).hexdigest() != record['source_hash']:
                        raise GuardBlocked('UNKNOWN: HTTP source mismatch')
                logical_payload = strict_json(payload)
                if logical_payload.get('query_id') != engine.harness.identity.query_id:
                    raise GuardBlocked('UNKNOWN: query case role changed')
                role_map = logical_payload.get('m6',{}).get('assessment_ref_sides')
                if role_map is not None:
                    refs = {row['ref']:row['case_id'] for row in manifest['excerpts']}
                    aliases = manifest['wire_aliases']
                    query_refs = role_map.get('query case', role_map.get('A'))
                    candidate_refs = role_map.get('candidate case', role_map.get('B_by_candidate'))
                    if not isinstance(query_refs, list) or not isinstance(candidate_refs, dict):
                        raise GuardBlocked('UNKNOWN: unsupported role map')
                    for ref in query_refs:
                        if refs.get(aliases.get(ref,ref)) != engine.harness.identity.query_id:
                            raise GuardBlocked('UNKNOWN: query case ref role mismatch')
                    for case, role_refs in candidate_refs.items():
                        if case == engine.harness.identity.query_id or any(refs.get(aliases.get(ref,ref)) != case for ref in role_refs):
                            raise GuardBlocked('UNKNOWN: candidate case ref role mismatch')
                spec = manifest.get('cm_prompt_spec')
                if spec is None:
                    prompt, cap = transport._request(payload)
                else:
                    prompt, _ = transport.verify_frozen_request(payload, manifest['schema'], spec)
                    cap = spec['output_token_cap']
                expected = expected_body(prompt, manifest['schema'], cap)
                raw = request.body
                if type(raw) is not bytes:
                    raise GuardBlocked('UNKNOWN: HTTP bytes required')
                body = strict_json(raw)
                attempt_path = transport.directory / current['request_id'] / 'attempt.json'
                attempt = strict_json(attempt_path.read_bytes())
                from pipeline_v2.agent_harness.contracts import fingerprint
                if (request.method != 'POST' or request.url != transport.api['base_url']+'/chat/completions'
                        or encode(body) != encode(expected) or encode(attempt['body']) != encode(expected)
                        or attempt['body_sha256'] != fingerprint(body)
                        or attempt['payload_sha256'] != binding['payload_sha256']
                        or attempt['request_id'] != binding['request_id']):
                    raise GuardBlocked('UNKNOWN: serialized HTTP binding mismatch')
                # Compare actual bytes with requests' own serializer independently.
                serialized = requests.Request('POST', request.url, json=body).prepare().body
                if raw != serialized:
                    raise GuardBlocked('UNKNOWN: HTTP serialization mismatch')
                proof = dict(binding=binding, raw_http_body=raw.decode('utf-8'), raw_http_sha256=sha256(raw).hexdigest(),
                    canonical_body_sha256=fingerprint(body), attempt_sha256=sha256(attempt_path.read_bytes()).hexdigest(),
                    session_sha256=sha256(encode(dict(identity=asdict(engine.harness.identity),ledger=str(engine.harness.ledger.path.resolve())))).hexdigest())
                # Persist before handing bytes to the HTTP leaf; UNKNOWN never resends.
                with Path(str(owner.journal)+'.wire').open('xb') as stream:
                    stream.write(encode(proof)); stream.flush(); os.fsync(stream.fileno())
                lease['http_used'] = True
                owner.http_proofs.append(proof)
                if sha256(request.body).hexdigest() != proof['raw_http_sha256']:
                    raise GuardBlocked('UNKNOWN: HTTP bytes changed after proof')
                response = adapter.send(request, **kwargs)
                response_proof = dict(status_code=response.status_code,body=response.text)
                with Path(str(owner.journal)+'.http_response').open('xb') as stream:
                    stream.write(encode(response_proof));stream.flush();os.fsync(stream.fileno())
                return response
        # Saved bound entry methods still use this owned session at HTTP time.
        transport.session.trust_env = False
        transport.session.adapters.clear()
        boundary = Boundary()
        transport.session.mount('https://', boundary)
        transport.session.mount('http://', boundary)
        self.install_transport_fence(transport)
        return self

    def _verify_receipt(self, receipt, *, recovered=False):
        native = receipt.get('native_receipt',{})
        if (not self.transport.receipts or native != self.transport.receipts[-1]
                or native.get('status') in ('unknown','error')
                or (native.get('status') != 'received' and not (recovered and native.get('recovered_without_post')))
                or not isinstance(receipt.get('raw_model_reply'),str) or not receipt['raw_model_reply'].strip()
                or native.get('request_id') != receipt.get('binding',{}).get('request_id')):
            raise GuardBlocked('UNKNOWN: invalid native received receipt')
        for public,native_key in (('input_tokens','input_tokens'),('output_tokens','output_tokens'),('provider_latency_ms','latency_ms')):
            if receipt.get(public) != native.get(native_key):
                raise GuardBlocked('UNKNOWN: native accounting mismatch')
        response_proof = strict_json(Path(str(self.journal)+'.http_response').read_bytes())
        saved = strict_json((self.transport.directory/native['request_id']/'response.json').read_bytes())
        if saved['body'] != response_proof['body'] or saved['status_code'] != response_proof['status_code']:
            raise GuardBlocked('UNKNOWN: native response changed')
        data = strict_json(response_proof['body'])
        if data['choices'][0]['message']['content'] != receipt['raw_model_reply']:
            raise GuardBlocked('UNKNOWN: native raw model reply mismatch')

    def send(self, **kwargs):
        if kwargs['request_id'] not in self._observed_admissions:
            raise GuardBlocked('UNKNOWN: pre-existing admission requires durable recovery proof')
        original = kwargs['transport']
        def checked(payload,binding):
            receipt = original(payload,binding)
            self._verify_receipt(receipt)
            return receipt
        kwargs['transport'] = checked
        return super().send(**kwargs)
    def authorize_native(self, receipt, engine, request_id):
        self._verify_receipt(receipt,recovered=bool(receipt.get('native_receipt',{}).get('recovered_without_post')))
        if len(self.http_proofs) != 1 or receipt.get('native_receipt') != self.transport.receipts[-1]:
            raise GuardBlocked('UNKNOWN: missing HTTP/native receipt proof')
        proof = self.http_proofs[0]
        if strict_json(Path(str(self.journal)+'.wire').read_bytes()) != proof:
            raise GuardBlocked('UNKNOWN: missing or stale durable wire proof')
        attempt = self.transport.directory / request_id / 'attempt.json'
        if sha256(attempt.read_bytes()).hexdigest() != proof['attempt_sha256']:
            raise GuardBlocked('UNKNOWN: stale native attempt')
        if receipt.get('native_receipt', {}).get('request_id') != request_id:
            raise GuardBlocked('UNKNOWN: stale native receipt')
        return super().authorize_native(receipt, engine, request_id)

    def recover_native(self, request_id):
        """Read native saved response only; never create a POST lease or resend."""
        intent = strict_json(self.journal.read_bytes())
        proof = strict_json(Path(str(self.journal)+'.wire').read_bytes())
        binding = proof['binding']
        engine, transport = self.engine, self.transport
        current = engine.state().in_flight
        if (intent != dict(status='INTENT',binding=binding) or current is None
                or current['request_id'] != request_id or binding['request_id'] != request_id
                or sha256(current['payload'].encode()).hexdigest() != binding['payload_sha256']
                or sha256(proof['raw_http_body'].encode()).hexdigest() != proof['raw_http_sha256']):
            raise GuardBlocked('UNKNOWN: recovery wire/admission mismatch')
        manifest = engine._manifest(current)
        checks = dict(admission_sha256=sha256(encode(dict(current,payload_sha256=binding['payload_sha256']))).hexdigest(), schema_sha256=sha256(encode(manifest['schema'])).hexdigest(),
            spec_sha256=sha256(encode(manifest.get('cm_prompt_spec'))).hexdigest(),
            canonical_sha256=sha256(encode(manifest['excerpts'])).hexdigest(),
            aliases_sha256=sha256(encode(manifest['wire_aliases'])).hexdigest(),source_revision=manifest['source_revision'],
)
        if any(binding[k]!=v for k,v in checks.items()):
            raise GuardBlocked('UNKNOWN: recovery manifest mismatch')
        for record in manifest['excerpts']:
            if sha256(engine.store.raw_reader(record['case_id'])).hexdigest()!=record['source_hash']:
                raise GuardBlocked('UNKNOWN: recovery source drift')
        folder = transport.directory/request_id
        if sha256((folder/'attempt.json').read_bytes()).hexdigest()!=proof['attempt_sha256']:
            raise GuardBlocked('UNKNOWN: recovery attempt drift')
        attempt = strict_json((folder/'attempt.json').read_bytes())
        from pipeline_v2.agent_harness.contracts import fingerprint
        if fingerprint(strict_json(proof['raw_http_body']))!=proof['canonical_body_sha256'] or fingerprint(attempt['body'])!=proof['canonical_body_sha256']:
            raise GuardBlocked('UNKNOWN: recovery HTTP body drift')
        response_proof = strict_json(Path(str(self.journal)+'.http_response').read_bytes())
        response = strict_json((folder/'response.json').read_bytes())
        if (response['body']!=response_proof['body'] or response['status_code']!=response_proof['status_code']
                or sha256(encode(dict(identity=asdict(engine.harness.identity),ledger=str(engine.harness.ledger.path.resolve())))).hexdigest()!=proof['session_sha256']):
            raise GuardBlocked('UNKNOWN: recovery response/session drift')
        reply = transport.recover_reply(current['payload'].encode(),request_id,manifest['schema'],manifest['cm_prompt_spec'])
        from copy import deepcopy
        receipt = dict(status='success',binding=binding,raw_model_reply=reply.action,
            input_tokens=reply.input_tokens,output_tokens=reply.output_tokens,provider_latency_ms=reply.latency_ms,
            native_receipt=deepcopy(transport.receipts[-1]))
        self._verify_receipt(receipt, recovered=True)
        recovered = dict(status='SUCCESS',binding=binding,receipt=receipt)
        recovered_path = Path(str(self.journal)+'.recovered')
        try:
            with recovered_path.open('xb') as stream:
                stream.write(encode(recovered));stream.flush();os.fsync(stream.fileno())
        except FileExistsError:
            if strict_json(recovered_path.read_bytes()) != recovered:
                raise GuardBlocked('UNKNOWN: conflicting recovered proof')
        self.http_proofs=[proof]
        self._proof=encode(recovered)
        return receipt
