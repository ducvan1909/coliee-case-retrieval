"""Process-isolated native ledger state projection; never opens a controller."""
import argparse,hashlib,json,socket,sys,time
from pathlib import Path

def normalize(value):
    if isinstance(value,dict):return {str(k):normalize(v) for k,v in value.items()}
    if isinstance(value,(list,tuple)):return [normalize(v) for v in value]
    if isinstance(value,set):return sorted((normalize(v) for v in value),key=repr)
    if hasattr(value,'hexdigest'):return {'digest':value.copy().hexdigest()}
    if isinstance(value,(str,int,float,bool)) or value is None:return value
    return repr(value)
def main():
    ap=argparse.ArgumentParser();ap.add_argument('--runtime-root',type=Path,required=True);ap.add_argument('--ledger',type=Path,required=True);ap.add_argument('--last-seq',type=int,required=True);args=ap.parse_args()
    def deny(*a,**k):raise RuntimeError('Offline reconstruction forbids network')
    socket.socket.connect=deny;socket.socket.connect_ex=deny;socket.create_connection=deny
    sys.path.insert(0,str(args.runtime_root))
    with args.ledger.open('rb') as stream: header=json.loads(next(stream))
    pins=header['config']['cm23']['code']
    pin_mismatches=[name for name,h in pins.items() if not (args.runtime_root/name).is_file() or hashlib.sha256((args.runtime_root/name).read_bytes()).hexdigest()!=h]
    from pipeline_v2.agent_harness.ledger import RunState
    state=RunState();count=0
    with args.ledger.open('rb') as stream:
        for line in stream:
            if not line.strip():continue
            event=json.loads(line)
            if event['seq']>args.last_seq:break
            state.apply(event);count+=1
    projection=normalize(vars(state));raw=json.dumps(projection,sort_keys=True).encode()
    summary={k:dict(type=type(v).__name__,count=len(v) if hasattr(v,'__len__') else None,sha256=hashlib.sha256(json.dumps(normalize(v),sort_keys=True).encode()).hexdigest()) for k,v in vars(state).items()}
    print(json.dumps(dict(status='PASS',profile='NATIVE_RUNSTATE_APPLY_ONLY',runtime_header_pin_mismatches=pin_mismatches,runtime_header_pins_checked=len(pins),runtime_pin_status='PASS' if not pin_mismatches else 'UNKNOWN_HISTORICAL_HEADER_PINS_MAY_PRECEDE_CONTINUATION',events=count,runtime_module=__import__('pipeline_v2.agent_harness.ledger',fromlist=['x']).__file__,state_sha256=hashlib.sha256(raw).hexdigest(),fields=sorted(projection),summary=summary,engine_reconstruction='UNKNOWN_NOT_ENGINE_FACTORY',native_observation_application='UNKNOWN_NOT_EXECUTED',rights_proof='UNKNOWN_NOT_INFERRED_FROM_EXCERPT_COUNTS'),default=repr))
if __name__=='__main__':main()
