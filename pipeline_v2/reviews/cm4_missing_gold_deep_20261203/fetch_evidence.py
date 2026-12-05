"""Read existing remote blobs only; never executes a provider."""
import os, json, hashlib
from pathlib import Path

OUT = Path(__file__).resolve().parent / 'evidence'
BASE = 'runs/cpu-fresh-053591-20261201-01/'

def main():
    os.environ['MODAL_PROFILE'] = 'vanmmm400'
    os.environ['MODAL_ENVIRONMENT'] = 'main'
    import modal
    volume = modal.Volume.from_name('coliee-cm4-runtime-state-v1', environment_name='main')
    OUT.mkdir(parents=True, exist_ok=True)
    known = {
        'a20-embedding-raw': 'f7e67022485a0b364601345893f3f16296fbc8a7fd0df5bca50e0e20940f0897',
        'a20-lexical': '9c31aa174c1a66a85cdd10bc592dbbacee81c4adc75b0d0b3ec367fc4f53f53b',
        'a20-hybrid': '273e720b7b6b09939a5aebb0a223265829baa9e3888af1c5f7d7f34bd4ceb1a1',
        'a20-prepared': 'ea0feb327679336808b03c787512992eea7e3c1abb394a6c6c644d4ec829d36a',
        'a21-prepared': 'f11946e18f41d0b825dcad89ebe1fd0144cdc90a36aaafcfb63c795c82f307e4',
        'a21-result': 'b63560e32e071f5fffe77292dcfd5283b7258bc21729f868b0a8b2642345be94',
    }
    def save(name, digest):
        path = OUT / (name + '.json')
        raw = path.read_bytes() if path.exists() else b''.join(volume.read_file(BASE+'blobs/'+digest))
        assert hashlib.sha256(raw).hexdigest() == digest
        if not path.exists(): path.write_bytes(raw)
        return json.loads(raw)
    for name, digest in known.items():
        value = save(name, digest)
        if name == 'a20-hybrid': print('VECTOR', json.dumps(value['query_vector']), flush=True)
    (OUT/'remote-descriptors.json').write_text(json.dumps(known,indent=2),encoding='utf-8')
    print('SAVED', list(known), flush=True)

if __name__ == '__main__': main()
