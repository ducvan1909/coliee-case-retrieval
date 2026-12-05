"""Native scripted path with actual frozen tokenizer counts; no remote calls."""
from contextlib import redirect_stdout
from dataclasses import replace
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from pipeline_v2.agent_harness.modal_qwen import ModalQwenTransport
from pipeline_v2.experiments.cm4_citation_p2.tests.test_native import Controller
from pipeline_v2.experiments.cm4_citation_last import live

ROOT=Path(__file__).resolve().parents[3]
OUT=Path(__file__).resolve().parent


class TokenController(Controller):
    instances=[]

    def __init__(self,tokenizer_dir,*,instructions,wait_seconds=None):
        super().__init__(tokenizer_dir,instructions=instructions,wait_seconds=wait_seconds)
        self.local_tokenizer=ModalQwenTransport(tokenizer_dir,instructions=instructions,
            remote_factory=lambda:(_ for _ in ()).throw(AssertionError('Provider forbidden')),wait_seconds=None)
        self.tokenizer_fingerprint=self.local_tokenizer.tokenizer_fingerprint
        self.prompt_fingerprint=self.local_tokenizer.prompt_fingerprint

    def freeze_request(self,payload,schema,*,instructions,profile_id,policy_fingerprint):
        spec=self.local_tokenizer.freeze_request(payload,schema,instructions=instructions,
            profile_id=profile_id,policy_fingerprint=policy_fingerprint)
        self.local_tokenizer.verify_frozen_request(payload,schema,spec)
        return spec

    def send_frozen(self,payload,request_id,schema,spec):
        return replace(super().send_frozen(payload,request_id,schema,spec),input_tokens=spec['input_tokens'])


def main():
    TokenController.instances.clear()
    status={}
    try:
        with TemporaryDirectory(dir=ROOT) as temporary:
            run=Path(temporary)/'last'
            with patch.object(live,'ModalQwenTransport',TokenController),redirect_stdout(io.StringIO()):
                live.prepare(ROOT,run)
                result=live.run(run)
            status={'scope':result['scope'],'usage':result['usage'],
                    'query_conclusions':result['context'].get('query_conclusions',{})}
    except Exception as exc:
        status={'error_type':type(exc).__name__,'error':str(exc)}
    samples=[]
    for instance in TokenController.instances:
        for call in instance.calls:
            samples.append({'action':call['action'],'input_tokens':call['prompt_spec']['input_tokens'],
                            'profile':call['prompt_spec']['profile_id'],'body':call['body'],
                            'schema':call['schema'],'spec':call['prompt_spec']})
    status.update(new_provider_calls=0,samples=samples)
    (OUT/'path_preflight.json').write_text(json.dumps(status,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'status':'PASS' if status.get('scope',{}).get('experiment_review_complete') else 'INCOMPLETE',
                     'calls':len(samples),'input_max':max((s['input_tokens'] for s in samples),default=0),
                     'error':status.get('error'),'new_provider_calls':0}))
    assert status.get('scope',{}).get('experiment_review_complete'),status.get('error',status.get('scope'))


if __name__=='__main__': main()
