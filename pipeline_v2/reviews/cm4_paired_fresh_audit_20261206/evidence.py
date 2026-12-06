"""Read-only loaders for sealed fresh-run evidence; never provider calls."""
import base64
from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path
import sqlite3

ROOT = Path(__file__).resolve().parents[3]
RUN = ROOT / 'pipeline_v2/reviews/cm4_paired_fresh_053591_20261205'
EXEC = RUN / 'execution'
CACHE = EXEC / 'monitor/checkpoint-cache'
TRACE = EXEC / 'monitor/20261205T172153-45cccdfd/checkpoint-trace.json'


def read(path):
    return json.loads(Path(path).read_bytes())


class Evidence:
    def __init__(self):
        self.files, self.tails, self.generations = {}, [], []
        previous = None
        for ordinal, path in enumerate(sorted((CACHE / 'generations').glob('*.json')), 1):
            raw = path.read_bytes()
            pin = sha256(raw).hexdigest()
            assert path.with_suffix('.sha256').read_text().strip() == pin
            value = json.loads(raw)
            assert value['ordinal'] == ordinal and value['parent_sha256'] == previous
            assert value['binding'] == {'run_id': 'cpu-qwen38-053591-paired-20261205-01',
                'bundle_sha256': '7f705375360e7e5683b6ff7cba1748832bb260c4f0df9826281cef2349dcc8ae'}
            self.generations.append(value)
            self.files.update(value['files'])
            tail = value['tails'].get('work/native/session/events.sqlite3')
            if tail:
                self.tails.append(tail)
            previous = pin
        self.head_sha256 = previous
        self._events = None

    def blob(self, descriptor):
        raw = (CACHE / 'blobs' / descriptor['sha256']).read_bytes()
        assert len(raw) == descriptor['bytes'] and sha256(raw).hexdigest() == descriptor['sha256']
        return raw

    def raw(self, relative):
        return self.blob(self.files[relative])

    def json(self, relative):
        return json.loads(self.raw(relative))

    def manifest(self, request):
        return self.json('work/native/session/manifests/' + request + '.json')

    def events(self):
        if self._events is not None:
            return self._events
        desc = self.files['work/native/session/events.sqlite3']
        self.blob(desc)
        path = CACHE / 'blobs' / desc['sha256']
        with closing(sqlite3.connect(path.resolve().as_uri() + '?mode=ro', uri=True)) as db:
            values = {seq: json.loads(raw) for seq, raw in db.execute('SELECT seq,record FROM events ORDER BY seq')}
        for tail in self.tails:
            rows = json.loads(self.blob(tail['blob']))
            assert [row[0] for row in rows] == list(range(tail['from'] + 1, tail['cursor']['last'] + 1))
            for seq, packed in rows:
                raw = base64.b64decode(packed['bytes'], validate=True) if 'bytes' in packed else packed['text']
                event = json.loads(raw)
                assert seq not in values or values[seq] == event
                values[seq] = event
        assert sorted(values) == list(range(1, len(values) + 1))
        self._events = [values[seq] for seq in sorted(values)]
        return self._events
