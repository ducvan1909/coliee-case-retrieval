"""Historical feedback/retry accounting, without changing frozen instructions."""
import argparse
import csv
import json
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[2]))
from pipeline_v2.agent_harness.contracts import encode
from pipeline_v2.agent_harness.modal_qwen import PAYLOAD_HEADER
from pipeline_v2.reviews.cm4_quality_q2_3a.historical_benchmark import local_transport,writecsv

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--main-root',type=Path,required=True)
    args=ap.parse_args()
    local,_=local_transport(args.main_root)
    with (HERE/'HISTORICAL_ATTEMPTS.csv').open(encoding='utf-8',newline='') as f:attempts=list(csv.DictReader(f))
    rows=[]
    for r in attempts:
        if r.get('recovery_feedback_present')!='1':continue
        attempt=json.loads(Path(r['source_attempt']).read_bytes())
        prompt=attempt['body']['messages'][0]['content'];instructions,literal=prompt.split(PAYLOAD_HEADER,1)
        wire=json.loads(literal);feedback=wire.get('last_action_feedback',{})
        flags=[k for k in ('tool_repair','generation_repair','batch_length_recovery','progress_warning') if feedback.get(k)]
        feedback_tokens=len(local._tokenizer.encode(json.dumps(feedback,ensure_ascii=False,separators=(',',':')),add_special_tokens=False).ids)
        reduced=dict(wire);reduced['last_action_feedback']={}
        # Diagnostic only: deliberately keep the frozen instructions the same.
        contextual_delta=local._count_prompt(prompt)-local._count_prompt(instructions+PAYLOAD_HEADER+encode(reduced).decode('utf-8'))
        rows.append(dict(cohort=r['cohort'],request_id=r['request_id'],attempt=r['attempt'],feedback_flags='|'.join(flags),
            feedback_standalone_tokens=feedback_tokens,feedback_contextual_delta=contextual_delta,
            new_profile_instructions_delta=0,new_profile_schema_delta=0,
            historical_separate_instruction_supplement='UNKNOWN_NOT_RECONSTRUCTED',
            interpretation='TOKEN_DIAGNOSTIC_NOT_A_RECOVERY_REPLAY_OR_PROVIDER_USAGE'))
    if rows:writecsv(HERE/'RECOVERY_OVERHEAD.csv',rows)
    print(json.dumps(dict(feedback_attempts=len(rows),flags={k:sum(k in r['feedback_flags'].split('|') for r in rows)
        for k in ('tool_repair','generation_repair','batch_length_recovery','progress_warning')},
        feedback_contextual_delta_total=sum(r['feedback_contextual_delta'] for r in rows),network_calls=0)))

if __name__=='__main__':main()
