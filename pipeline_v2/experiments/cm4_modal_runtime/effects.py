"""Durable checkpoint boundaries around actual provider effects.

A checkpoint failure prevents the next effect. A crash after spawning but before
saving its call ID remains unknown. No automatic resend or exactly-once claim.
"""
from hashlib import sha256
from contextlib import contextmanager
import json
from pathlib import Path
from time import time

from .bundle import write_once


def encoded(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(',', ':'), allow_nan=False).encode()


class UnknownEffectError(RuntimeError):
    pass


class EffectJournal:
    def __init__(self, directory, checkpoint, *, blocked_query_hashes=(),controller_capture_root=None):
        if not callable(checkpoint):
            raise ValueError('Durable external checkpoint callback is required')
        self.directory, self.checkpoint = Path(directory), checkpoint
        self.blocked_query_hashes = set(blocked_query_hashes)
        self._authorized_abandonments = {}
        self.controller_capture_root=Path(controller_capture_root)if controller_capture_root is not None else None
        self._controller_request=None

    @contextmanager
    def controller_request(self,request_id):
        if self._controller_request is not None:
            raise UnknownEffectError('Nested controller request binding')
        self._controller_request=request_id
        try:yield
        finally:self._controller_request=None

    def _controller_binding(self):
        from .bundle import read_json,digest
        request_id=self._controller_request
        if (not isinstance(request_id,str)or len(request_id)!=64
                or any(c not in'0123456789abcdef'for c in request_id)):
            raise UnknownEffectError('Controller effect requires its admitted request ID')
        path=self.controller_capture_root/request_id/'attempt.json'
        record=read_json(path);seal=read_json(path.with_name(path.name+'.sha256.json'))
        if record.get('request_id')!=request_id or seal.get('sha256')!=digest(path):
            raise UnknownEffectError('Controller raw capture binding differs')
        return {'version':'cm4-controller-effect-request-binding-v1','request_id':request_id,
            'raw_capture_attempt_sha256':digest(path)}

    def unresolved(self):
        return [str(p.parent) for p in self.directory.glob('*/attempt.json')
                if not (p.parent/'returned.json').exists()]

    def assert_clean(self):
        if self.blocking_unresolved():
            raise UnknownEffectError('Earlier provider effect unresolved; inspect same call, never resend')

    def validate_abandonment_attempt(self,effect):
        from .abandoned_generation import EFFECT,PAYLOAD
        from .bundle import read_json,digest
        if effect!=EFFECT:raise UnknownEffectError('Unapproved effect abandonment')
        folder=self.directory/effect;attempt=read_json(folder/'attempt.json')
        if (attempt.get('component')!='controller' or attempt.get('method')!='spawn'
                or attempt.get('payload_sha256')!=PAYLOAD
                or sha256(encoded(attempt.get('payload'))).hexdigest()!=PAYLOAD
                or (folder/'returned.json').exists() or (folder/'submission.json').exists()):
            raise UnknownEffectError('Abandoned effect differs or now has a provider identity/result')
        return digest(folder/'attempt.json')

    def authorize_abandonment(self,effect,event,state,spec):
        from .abandoned_generation import journal_marker
        from .bundle import read_json
        marker=journal_marker(state,spec,event)
        attempt_sha=self.validate_abandonment_attempt(effect)
        folder=self.directory/effect
        path=folder/'abandoned-generation.json'
        if path.exists():
            if read_json(path)!=marker:raise UnknownEffectError('Foreign abandonment marker')
        else:write_once(path,marker)
        self._authorized_abandonments[effect]=(marker,attempt_sha)

    def blocking_unresolved(self):
        from .bundle import read_json,digest
        result=[]
        for name in self.unresolved():
            folder=Path(name);authorized=self._authorized_abandonments.get(folder.name)
            if authorized is not None:
                marker,attempt_sha=authorized
                if (read_json(folder/'abandoned-generation.json')!=marker
                        or digest(folder/'attempt.json')!=attempt_sha
                        or (folder/'submission.json').exists()):
                    raise UnknownEffectError('Abandoned effect changed after authorization')
            else:result.append(name)
        return result

    def is_authorized_abandoned(self,folder):
        # Validate the marker/attempt on each use; a file alone never suffices.
        self.blocking_unresolved()
        return Path(folder).parent.resolve()==self.directory.resolve() and Path(folder).name in self._authorized_abandonments

    def begin(self, component, method, args, kwargs):
        self.assert_clean()
        if component == 'embedding':
            texts = args[0] if args else kwargs.get('texts')
            kind = args[1] if len(args) > 1 else kwargs.get('kind', 'document')
            if kind == 'query' and any(sha256(text.encode()).hexdigest() in self.blocked_query_hashes
                                       for text in texts or []):
                raise UnknownEffectError('Query belongs to an unresolved parent embedding; no resend')
        ordinal = len(list(self.directory.glob('*/attempt.json'))) + 1
        payload = {'args': args, 'kwargs': kwargs}
        payload_hash = sha256(encoded(payload)).hexdigest()
        folder = self.directory/f'{ordinal:06d}-{payload_hash[:16]}'
        binding=self._controller_binding()if component=='controller'and self.controller_capture_root is not None else None
        write_once(folder/'attempt.json', {'version': 'cm4-modal-effect-v1', 'component': component,
                   'method': method, 'payload_sha256': payload_hash, 'ordinal': ordinal,
                   'created_at': time(), 'state': 'effect_may_be_unknown_after_checkpoint',
                   'payload': payload,**({'controller_request_binding':binding}if binding is not None else{})})
        self.checkpoint('provider_attempt:'+component)
        return folder

    def submitted(self, folder, call_id):
        if not isinstance(call_id, str) or not call_id.strip():
            raise UnknownEffectError('Provider returned no usable call ID')
        write_once(folder/'submission.json', {'call_id': call_id, 'submitted_at': time()})
        self.checkpoint('provider_submitted')

    def returned(self, folder, result):
        write_once(folder/'raw.json', result)
        write_once(folder/'returned.json', {'raw_sha256': sha256((folder/'raw.json').read_bytes()).hexdigest(),
                                          'received_at': time(), 'validation': 'caller_responsibility'})
        self.checkpoint('provider_returned')


class CallProxy:
    def __init__(self, original, journal, folder, *, call_id=None):
        if call_id is not None and (not isinstance(call_id, str) or not call_id.strip()):
            raise UnknownEffectError('Provider returned no usable call ID')
        self.original, self.journal, self.folder = original, journal, folder
        # from_id() may be lazy; recovery already has the durable call ID and
        # must not read object_id (or hydrate over the network) to wrap it.
        self.object_id = original.object_id if call_id is None else call_id

    def get(self, *args, **kwargs):
        # Pending/transient errors keep this same call ID; the base poller decides
        # which errors are retryable. They never create a second provider effect.
        result = self.original.get(*args, **kwargs)
        if not (self.folder/'returned.json').exists():
            self.journal.returned(self.folder, result)
        return result

    def __getattr__(self, name):
        return getattr(self.original, name)


class FunctionProxy:
    def __init__(self, original, journal, component):
        self.original, self.journal, self.component = original, journal, component

    def spawn(self, *args, **kwargs):
        folder = self.journal.begin(self.component, 'spawn', args, kwargs)
        call = self.original.spawn(*args, **kwargs)
        self.journal.submitted(folder, getattr(call, 'object_id', None))
        return CallProxy(call, self.journal, folder)

    def remote(self, *args, **kwargs):
        folder = self.journal.begin(self.component, 'remote', args, kwargs)
        # Legacy embedding .remote has no exposed call ID. A lost return is
        # explicitly unknown and prevents resubmission after process loss.
        result = self.original.remote(*args, **kwargs)
        self.journal.returned(folder, result)
        return result

    def __getattr__(self, name):
        return getattr(self.original, name)


def bind_controller_transport(base,journal):
    """Carry the admitted request identity through the normal transport call.

    Raw capture writes its sealed attempt inside this scope, before the provider
    proxy persists the effect attempt and before any RPC is dispatched.
    """
    class BoundControllerTransport(base):
        def _send(self,payload,request_id,schema,receipt,*,frozen_spec=None):
            with journal.controller_request(request_id):
                return super()._send(payload,request_id,schema,receipt,frozen_spec=frozen_spec)
    return BoundControllerTransport
