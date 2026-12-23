"""Fast six-session synthetic dispatch fault matrix, separate from native proof."""
import argparse,json,tempfile
from pathlib import Path
from .core import Registry,approved_sessions,session_key,report_path

def run():
 rows=[]
 for descriptor in approved_sessions():
  for phase in ('intent_crash','stop_before_send','timeout','wrong_receipt'):
   with tempfile.TemporaryDirectory(prefix='r36b-fault-') as temp:
    registry=Registry.create(Path(temp)/'registry',approved_sessions());sid=session_key(descriptor);aid=registry.reserve(sid,'native-mock-request','mock-payload',search_query_id=descriptor['scope']['search_query_id'],input_tokens=100,output_tokens=10);calls=0
    if phase=='intent_crash':registry=Registry(registry.root);registry.recover()
    elif phase=='stop_before_send':
     (registry.root/'STOP').write_text('stop')
     try:registry.sending(aid)
     except ValueError:pass
     else:raise AssertionError('STOP admitted send')
    else:
     registry.sending(aid);calls+=1
     if phase=='timeout':registry.unknown(aid,'Synthetic HTTP timeout; outcome unknown')
     else:
      receipt=dict(attempt_id=aid,session_id=sid,native_request_id='wrong-native-id',payload_binding='mock-payload',input_tokens=7,output_tokens=2,status='success',received_response=True,unknown=False)
      try:registry.receive(aid,receipt)
      except ValueError:pass
      else:raise AssertionError('Wrong receipt accepted')
    try:registry.reserve(sid,'another-request','payload',search_query_id=descriptor['scope']['search_query_id'],input_tokens=100,output_tokens=10)
    except ValueError:blocked=True
    else:blocked=False
    state=registry.status()['attempts'][0]['state'];expected='INTENT' if phase=='stop_before_send' else 'UNKNOWN'
    rows.append(dict(session_id=sid,variant=descriptor['variant'],phase=phase,http_mock_calls=calls,state=state,new_dispatch_blocked=blocked,status='PASS' if state==expected and blocked else 'FAIL'))
 return dict(profile='SYNTHETIC_REGISTRY_FAULTS_NOT_NATIVE',sessions=6,scenarios=len(rows),rows=rows,status='PASS' if all(r['status']=='PASS' for r in rows) else 'FAIL')
def main():
 ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--output',type=Path,required=True);args=ap.parse_args();destination=report_path(args.output);destination.parent.mkdir(parents=True,exist_ok=True);result=run();destination.write_text(json.dumps(result,indent=2)+'\n',encoding='utf8',newline='\n');print(json.dumps(dict(status=result['status'],scenarios=result['scenarios'])))
 if result['status']!='PASS':raise SystemExit(1)
if __name__=='__main__':main()
