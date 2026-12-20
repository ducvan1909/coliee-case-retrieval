"""Offline delivery boundary prototype. No production transport is certified."""
from hashlib import sha256
import json
import os
from pathlib import Path


def encode(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False, allow_nan=False).encode('utf-8')


def strict_json(data):
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError('duplicate JSON key')
            result[key] = value
        return result
    def invalid(value):
        raise ValueError('nonfinite JSON value')
    value = json.loads(data, object_pairs_hook=pairs, parse_constant=invalid)
    encode(value)
    return value


class GuardBlocked(RuntimeError):
    pass


class DeliveryGuard:
    """Single-writer journal; INTENT/UNKNOWN always fences another submission."""
    def __init__(self, journal):
        self.journal = Path(journal)
        self._proof = None
        self._fence = None

    def send(self, *, payload_bytes, request_id, schema, spec, admission,
             source_revision, canonical, aliases, sources, transport, recheck=None):
        if type(payload_bytes) is not bytes:
            raise GuardBlocked('UNKNOWN: immutable bytes required')
        try:
            rows = strict_json(payload_bytes)['excerpts']
            if not isinstance(rows, list) or len(rows) != len(canonical):
                raise ValueError('literal record count')
            expected = {r['ref']: r for r in canonical}
            if len(expected) != len(canonical):
                raise ValueError('duplicate canonical ref')
            seen = set()
            for row in rows:
                ref = aliases.get(row['ref'], row['ref'])
                original = expected[ref]
                if ref in seen:
                    raise ValueError('duplicate wire ref')
                seen.add(ref)
                for key in ('case_id', 'span_bytes', 'text'):
                    if encode(row[key]) != encode(original[key]):
                        raise ValueError('structured literal ' + key)
                raw = sources(original['case_id']) if callable(sources) else sources[original['case_id']]
                if type(raw) is not bytes or sha256(raw).hexdigest() != original['source_hash']:
                    raise ValueError('source hash')
                start, end = original['span_bytes']
                if type(start) is not int or type(end) is not int or not 0 <= start < end <= len(raw):
                    raise ValueError('span')
                if raw[start:end].decode('utf-8') != original['text']:
                    raise ValueError('UTF8 literal span')
                text_hash = sha256(original['text'].encode('utf-8')).hexdigest()
                for key, value in (('source_hash', original['source_hash']), ('text_sha256', text_hash),
                                   ('source_revision', source_revision)):
                    if key in original and original[key] != value:
                        raise ValueError('canonical ' + key)
                    if key in row and row[key] != value:
                        raise ValueError('wire ' + key)
            if seen != set(expected) or not request_id or not source_revision:
                raise ValueError('missing binding')
            binding = dict(request_id=request_id, payload_sha256=sha256(payload_bytes).hexdigest(),
                           schema_sha256=sha256(encode(schema)).hexdigest(),
                           spec_sha256=sha256(encode(spec)).hexdigest(),
                           admission_sha256=sha256(encode(admission)).hexdigest(),
                           canonical_sha256=sha256(encode(canonical)).hexdigest(),
                           aliases_sha256=sha256(encode(aliases)).hexdigest(), source_revision=source_revision)
            if admission['request_id'] != request_id or admission['payload_sha256'] != binding['payload_sha256']:
                raise ValueError('admission binding')
            frozen = encode(dict(schema=schema, spec=spec, admission=admission, canonical=canonical, aliases=aliases))
            def check():
                if frozen != encode(dict(schema=schema, spec=spec, admission=admission, canonical=canonical, aliases=aliases)):
                    raise GuardBlocked('UNKNOWN: binding mutation')
                for record in canonical:
                    raw = sources(record['case_id']) if callable(sources) else sources[record['case_id']]
                    if sha256(raw).hexdigest() != record['source_hash']:
                        raise GuardBlocked('UNKNOWN: source mutation')
                if recheck is not None:
                    recheck(binding)
            check()
        except (ValueError, KeyError, TypeError, UnicodeError) as exc:
            raise GuardBlocked('UNKNOWN: ' + str(exc)) from exc
        try:
            with self.journal.open('xb') as stream:
                stream.write(encode(dict(status='INTENT', binding=binding)))
                stream.flush()
                os.fsync(stream.fileno())
        except FileExistsError as exc:
            raise GuardBlocked('UNKNOWN: no resend; journal already exists') from exc
        check()
        self._egress = dict(binding=binding, entered=False, active=False)
        try:
            receipt = transport(payload_bytes, json.loads(encode(binding)))
        finally:
            self._egress = None
        check()
        if not isinstance(receipt, dict) or receipt.get('binding') != binding or receipt.get('status') != 'success':
            raise GuardBlocked('UNKNOWN: unmatched receipt')
        # Separate append-only terminal proof; the original INTENT is never overwritten.
        proof = dict(status='SUCCESS', binding=binding, receipt=receipt)
        with Path(str(self.journal) + '.success').open('xb') as stream:
            stream.write(encode(proof)); stream.flush(); os.fsync(stream.fileno())
        self._proof = encode(proof)
        self._check = check
        return receipt

    def install_transport_fence(self, transport):
        """Fence owned transport entrypoints and fallback _send before remote spawn."""
        def wrap(name, original):
            def send(payload, request_id, schema, *args, **kwargs):
                lease = getattr(self, '_egress', None)
                nested = name == '_send' and lease is not None and lease['active']
                if lease is None or (lease['entered'] and not nested):
                    raise GuardBlocked('UNKNOWN: transport outside guarded gateway')
                binding = lease['binding']
                if (type(payload) is not bytes or sha256(payload).hexdigest() != binding['payload_sha256']
                        or request_id != binding['request_id']
                        or sha256(encode(schema)).hexdigest() != binding['schema_sha256']):
                    raise GuardBlocked('UNKNOWN: transport binding changed')
                spec = (args[0] if args else kwargs.get('spec')) if name == 'send_frozen' else kwargs.get('frozen_spec')
                if sha256(encode(spec)).hexdigest() != binding['spec_sha256']:
                    raise GuardBlocked('UNKNOWN: transport spec changed')
                if not nested:
                    lease.update(entered=True, active=True)
                try:
                    return original(payload, request_id, schema, *args, **kwargs)
                finally:
                    if not nested:
                        lease['active'] = False
            return send
        for name in ('send_structured', 'send_frozen', '_send'):
            original = getattr(transport, name, None)
            if callable(original):
                setattr(transport, name, wrap(name, original))
        return transport

    def restore_success(self, binding):
        """Restore only a fully bound terminal proof, never authorize another send."""
        try:
            intent = strict_json(self.journal.read_bytes())
            proof = strict_json(Path(str(self.journal) + '.success').read_bytes())
            if (intent != dict(status='INTENT', binding=binding) or proof['status'] != 'SUCCESS'
                    or proof['binding'] != binding or proof['receipt']['binding'] != binding
                    or proof['receipt']['status'] != 'success'):
                raise ValueError('restore binding')
            self._proof = encode(proof)
            return proof['receipt']
        except (OSError, ValueError, KeyError, TypeError) as exc:
            raise GuardBlocked('UNKNOWN: invalid success proof') from exc

    def install_native_fence(self, engine):
        """Instance-only fence at native receipt ledger write, including reconciliation."""
        original = engine.harness._write
        self._fence = dict(engine=engine, authorized=None)
        def write(db, state, event, **fields):
            if event in ('request_result', 'request_reconciled') and fields.get('received_response'):
                authorization = self._fence['authorized']
                if authorization is None or fields.get('request_id') != authorization['binding']['request_id']:
                    raise GuardBlocked('UNKNOWN: unattested native received response')
                if hasattr(self, '_check'):
                    self._check()
                current = state.in_flight
                if current is None or current['request_id'] != fields['request_id'] or sha256(current['payload'].encode()).hexdigest() != authorization['binding']['payload_sha256']:
                    raise GuardBlocked('UNKNOWN: native admission changed')
                bound_admission = dict(current, payload_sha256=authorization['binding']['payload_sha256'])
                if sha256(encode(bound_admission)).hexdigest() != authorization['binding']['admission_sha256']:
                    raise GuardBlocked('UNKNOWN: native full admission changed')
                manifest = engine._manifest(current)
                native_checks = dict(schema_sha256=sha256(encode(manifest['schema'])).hexdigest(),
                    canonical_sha256=sha256(encode(manifest['excerpts'])).hexdigest(),
                    aliases_sha256=sha256(encode(manifest['wire_aliases'])).hexdigest(),
                    spec_sha256=sha256(encode(manifest.get('cm_prompt_spec'))).hexdigest(),
                    source_revision=manifest['source_revision'])
                if any(authorization['binding'][key] != value for key, value in native_checks.items()):
                    raise GuardBlocked('UNKNOWN: native manifest changed')
                for record in manifest['excerpts']:
                    if sha256(engine.store.raw_reader(record['case_id'])).hexdigest() != record['source_hash']:
                        raise GuardBlocked('UNKNOWN: native source changed')
                for key in ('input_tokens', 'output_tokens', 'provider_latency_ms'):
                    if key in authorization['receipt'] and fields.get(key) != authorization['receipt'][key]:
                        raise GuardBlocked('UNKNOWN: native response usage changed')
                if 'action' in authorization['receipt'] and fields.get('action') != authorization['receipt']['action']:
                    raise GuardBlocked('UNKNOWN: response action changed')
                self._fence['authorized'] = None
            return original(db, state, event, **fields)
        engine.harness._write = write
        return self

    def authorize_native(self, receipt, engine, request_id):
        if self._proof is None or self._fence is None or self._fence['engine'] is not engine:
            raise GuardBlocked('UNKNOWN: no native proof')
        proof = json.loads(self._proof)
        if proof['receipt'] != receipt or proof['binding']['request_id'] != request_id:
            raise GuardBlocked('UNKNOWN: stale native receipt')
        if self._fence.get('used'):
            raise GuardBlocked('UNKNOWN: native proof already consumed')
        self._fence['used'] = True
        self._fence['authorized'] = proof


def install_native_fence(engine, guard):
    return guard.install_native_fence(engine)
