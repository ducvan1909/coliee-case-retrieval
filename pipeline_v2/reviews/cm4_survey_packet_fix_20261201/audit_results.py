"""Verify saved A/B evidence locally; never mutate historical artifacts or call Modal."""
from hashlib import sha256
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT))
HERE=Path(__file__).resolve().parent
from pipeline_v2.experiments.cm4_modal_runtime.bundle import digest,read_json,write_once


def main():
    original=ROOT/'pipeline_v2/reviews/cm4_survey_ab_20261201'
    source=(ROOT/'data/task1_train_files_2026/cases/053591.txt').read_bytes()
    source_sha=sha256(source).hexdigest()
    manifest=read_json(ROOT/'cache/sab01-bundle/manifest.json')
    reproduction=read_json(HERE/'repro_before_canonical.json')
    assert reproduction['engine_sha256']==manifest['code']['pipeline_v2/experiments/context_manager_v2/engine.py']
    arms={}
    for arm in ('A','B'):
        folder=original/'evaluation'/arm
        result_path=ROOT/'cache/sab01'/arm/'result.json'
        value=read_json(result_path);result=value['result']['result']
        provenance=read_json(folder/'provenance.json')
        assert digest(result_path)==provenance['result_sha256']
        review_path=folder/'terminal-review.json'
        assert digest(review_path)==result['terminal_review']['sha256']==provenance['terminal_review_sha256']
        assert review_path.stat().st_size==result['terminal_review']['bytes']
        review=read_json(review_path);audit=read_json(folder/'survey-audit.json')
        assert review['survey_audit']==audit and review['gold_included'] is False
        verified=[]
        for key,row in audit['needs'].items():
            assert row['source_hash']==source_sha
            for field in ('proposition','signal'):
                if anchor:=row.get(field):
                    a,b=anchor['span_bytes']
                    assert 0<=a<b<=len(source) and source[a:b].decode()==anchor['text']
                    verified.append({'gate':key,'role':field,'span_bytes':[a,b]})
        arms[arm]={'result_sha256':digest(result_path),'terminal_review_sha256':digest(review_path),
            'call_id':value['receipt']['call_id'],'status':result['status'],'error':result.get('error'),
            'controller':result['components']['controller'],'coverage':audit['coverage'],
            'survey':audit['by_phase']['survey'],'needs':audit['needs'],
            'verified_need_anchors':verified,'prediction':result['prediction']}
    a,b=arms['A']['needs'],arms['B']['needs']
    shared=set(a)&set(b)
    output={'source_sha256':source_sha,'source_bytes':len(source),'arms':arms,
        'shared_gate_count':len(shared),'decision_changes':[{'gate':key,
            'A':{k:a[key].get(k) for k in ('decision','reason','proposition','signal')},
            'B':{k:b[key].get(k) for k in ('decision','reason','proposition','signal')}}
            for key in sorted(shared) if a[key]['decision']!=b[key]['decision']],
        'new_model_calls':0,'new_rpc_calls':0,'historical_artifacts_changed':False,
        'semantic_correctness_adjudicated':False,'full_live_ledger_replayed':False}
    write_once(HERE/'audit_results.json',output)
    print(json.dumps({'status':'PASS_LOCAL_RESULT_PROVENANCE',
        'arms':{arm:{'status':row['status'],'verified_need_anchors':len(row['verified_need_anchors']),
                     'assessed_bytes':row['coverage']['assessed_bytes']} for arm,row in arms.items()},
        'shared_gate_count':len(shared),'decision_changes':len(output['decision_changes']),'rpc_calls':0}))


if __name__=='__main__':main()
