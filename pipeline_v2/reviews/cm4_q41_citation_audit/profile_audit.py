"""Run the unchanged host CPU Case Profile on pilot shortlist sources, offline."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from time import perf_counter,process_time
import csv

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
sys.path.insert(0,str(ROOT))
from pipeline_v2.experiments.context_manager_v2.case_identity_profile import build_profile,validate_profile,EXTRACTOR_VERSION

LOCKED='0d1d5b4:pipeline_v2/reviews/cm4_r32b3b_pilot_evaluation_20261221/LOCKED_OUTPUTS.json'
EXPECTED='878bc044b7eb1e62d4bad3be04308128f40ea60e6b28c53dabc1056a7f527004'


def dump(path,value):
    path.write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--pilot-root',type=Path,required=True)
    parser.add_argument('--output',type=Path,default=HERE/'local/profile')
    args=parser.parse_args()
    if not args.output.resolve().is_relative_to(HERE.resolve()):raise ValueError('Output outside audit scope')
    if args.output.exists():raise ValueError('Fresh output directory required')
    args.output.mkdir(parents=True)
    raw_locked=subprocess.check_output(['git','show',LOCKED],cwd=ROOT)
    assert sha256(raw_locked).hexdigest()==EXPECTED
    locked=json.loads(raw_locked)
    manifest_path=args.pilot_root/'MANIFEST.json'
    manifest_raw=manifest_path.read_bytes()
    if sha256(manifest_raw).hexdigest()!=locked['manifest_sha256']:raise ValueError('Pilot manifest differs from locked evaluation input')
    manifest=json.loads(manifest_raw)
    sealed={row['session_id']:row for row in manifest['sessions']}
    cache={};fields=[];inventory=[];profiles=[]
    cpu,wall=process_time(),perf_counter()
    extractor=ROOT/'pipeline_v2/experiments/context_manager_v2/case_identity_profile.py'
    extractor_hash=sha256(extractor.read_bytes()).hexdigest()
    for session in locked['sessions']:
        directory=(args.pilot_root/'sessions'/session['session_id']).resolve()
        if not directory.is_relative_to(args.pilot_root.resolve()):raise ValueError('Foreign session path')
        mapping_path=directory/'sources.json';before=mapping_path.read_bytes();mapping=json.loads(before)
        pins=sealed[session['session_id']]['files']
        if sha256(before).hexdigest()!=pins['sources.json']:raise ValueError('Source mapping differs from sealed manifest')
        for case,role in [(session['scope']['query_case_id'],'query case')]+[(case,'candidate case') for case in session['shortlist']]:
            path=(directory/'sources'/mapping[case]).resolve()
            if not path.is_relative_to(directory/'sources'):raise ValueError('Foreign source path')
            raw=path.read_bytes();actual=sha256(raw).hexdigest();key=(case,role,actual)
            if actual!=pins['sources/'+mapping[case]]:raise ValueError('Source bytes differ from sealed manifest')
            # Blob filenames identify storage objects, not SHA256 of raw source.
            if key not in cache:
                profile=build_profile(case,role,'q41-frozen-pilot-source-v1',actual,raw)
                validate_profile(profile,raw,expected_role=role,expected_case_id=case,expected_hash=actual)
                cache[key]=profile.to_dict()
            value=cache[key];profiles.append(dict(session_id=session['session_id'],variant=session['variant'],
                query_case_id=session['scope']['query_case_id'],need_id=session['scope']['need_id'],
                search_query_id=session['scope']['search_query_id'],case_id=case,role=role,profile=value))
            inventory.append(dict(session_id=session['session_id'],case_id=case,role=role,path=str(path),
                storage_object_id=path.stem,raw_source_sha256=actual,bytes=len(raw),unchanged=path.read_bytes()==raw))
            for field in value['fields']:
                observations=field['values'] or [None]
                for observation in observations:
                    fields.append(dict(session_id=session['session_id'],variant=session['variant'],
                        query_case_id=session['scope']['query_case_id'],need_id=session['scope']['need_id'],
                        search_query_id=session['scope']['search_query_id'],case_id=case,role=role,source_hash=actual,
                        field=field['name'],field_status=field['status'],check_level=field['check_level'],
                        value=observation['value'] if observation else '',value_status=observation['status'] if observation else 'unknown',
                        span_bytes=json.dumps(observation['span_bytes']) if observation else '',
                        method=observation['method'] if observation else '',profile_ref=observation['ref'] if observation else '',
                        semantic_correctness='NOT_ESTABLISHED_BY_EXTRACTOR',evidence_delivery='OFFLINE_ONLY_UNTIL_COMPARED_TO_WIRE'))
        assert mapping_path.read_bytes()==before
    assert all(r['unchanged'] for r in inventory)
    assert sha256(extractor.read_bytes()).hexdigest()==extractor_hash
    assert manifest_path.read_bytes()==manifest_raw
    dump(args.output/'PROFILES.json',profiles)
    dump(args.output/'SOURCE_INVENTORY.json',inventory)
    with (args.output/'PROFILE_FIELDS.csv').open('w',encoding='utf-8',newline='') as file:
        writer=csv.DictWriter(file,fieldnames=list(fields[0]));writer.writeheader();writer.writerows(fields)
    dump(args.output/'SUMMARY.json',dict(profile_invocations=len(profiles),unique_profiles=len(cache),
        extractor_version=EXTRACTOR_VERSION,extractor_sha256=extractor_hash,
        source_binding='LOCKED_OUTPUTS_MANIFEST_SHA_TO_SESSION_FILE_PINS_TO_RAW_BYTES',
        field_status_counts=dict(Counter(r['field']+':'+r['field_status'] for r in fields)),
        wall_seconds=perf_counter()-wall,cpu_seconds=process_time()-cpu,provider_calls=0,
        profiles_in_pilot_model_payload=False,verdict_effect='UNKNOWN_COUNTERFACTUAL_NOT_RUN'))
    print(json.dumps(dict(profiles=len(profiles),unique=len(cache),fields=len(fields))))


if __name__=='__main__':main()
