"""Write-once sealed artifacts. An incomplete seal is never guessed or repaired."""
from hashlib import sha256
import json
import os
from pathlib import Path
from pipeline_v2.agent_harness.contracts import HarnessError


def encode(value):return json.dumps(value,sort_keys=True,ensure_ascii=False,separators=(',',':'),allow_nan=False).encode('utf-8')
def digest(path):return sha256(Path(path).read_bytes()).hexdigest()


def write(path,value):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True);raw=encode(value)
    if path.exists():
        if read(path)!=value:raise HarnessError('Sealed artifact differs: '+str(path))
        return
    with path.open('xb')as stream:stream.write(raw);stream.flush();os.fsync(stream.fileno())
    with path.with_name(path.name+'.sha256').open('x',encoding='ascii')as stream:
        stream.write(sha256(raw).hexdigest());stream.flush();os.fsync(stream.fileno())


def read(path):
    path=Path(path)
    if path.with_name(path.name+'.sha256').read_text(encoding='ascii')!=digest(path):
        raise HarnessError('Invalid artifact seal: '+str(path))
    return json.loads(path.read_bytes())
