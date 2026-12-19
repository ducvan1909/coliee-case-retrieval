"""Exactly twelve approved operations: observed gaps and isolated effect fixtures."""
import argparse
from copy import deepcopy
import json
from pathlib import Path
import subprocess
import sys
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
sys.path.insert(0,str(ROOT))
from pipeline_v2.experiments.cm4_q31_review.contracts import TRACE_FIELDS
from pipeline_v2.reviews.cm4_quality_q3_1.historical_audit import readcsv,writecsv


def dump(path,value):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(value,indent=2)+'\n',encoding='utf-8')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data',type=Path,default=ROOT/'cache/q311_history_offline')
    parser.add_argument('--report-dir',type=Path,default=HERE)
    args=parser.parse_args()
    destination=args.report_dir
    destination.mkdir(parents=True,exist_ok=True)
    approved=json.loads((HERE/'APPROVED_OPERATIONS.json').read_bytes())
    observed=json.loads((args.data/'OPERATIONS12_OBSERVED.json').read_bytes())
    prior={row['request_id']:row for row in readcsv(ROOT/'pipeline_v2/reviews/cm4_quality_q3_1/TURNS_72.csv')}
    historical, simulated=[],[]
    for op in sorted(observed,key=lambda row:row['request_id']):
        rid=op['request_id']; old=prior[rid]
        ids=dict(episode_id='operation:'+rid,query_case_id=op['query_case_id'],candidate_case_id=op['candidate_case_id'],need_id=op['need_id'])
        if any(ids[key]!=old[oldkey] for key,oldkey in (('query_case_id','query_case'),('candidate_case_id','candidate_case'),('need_id','need_id'))):
            raise ValueError('Historical operation binding drift')
        partial={field:{'observed':False} for field in TRACE_FIELDS}
        partial.update(need={'observed':True,'value':{'need_id':ids['need_id']}},
            source={'observed':True,'value':{'ledger_sha256':op['source_ledger_sha256']}},
            receipt={'observed':True,'value':{'status':old['receipt_status']}},
            next_action={'observed':True,'value':{'kept_action':old['following_action']}})
        historical.append(dict(**ids,request_id=rid,action_name=op['action_name'],classification='LOG_OBSERVED',kept_trace=[partial],omitted_trace=[]))
        # Two independent copies of a declared host fixture. This renderer is NOT
        # the historical Engine or a model-forward continuation after divergence.
        state=dict(feedback='FIXTURE_BEFORE',request_order=['fixture-prefix'],
            model_state={'need_id':ids['need_id'],'new_bytes':0,'read_requests':[],'cursor':0})
        keep,omit=deepcopy(state),deepcopy(state)
        keep['request_order'].append(rid)
        if op['action_name']=='read_case_passages':
            keep['feedback']='already_read'
            keep['model_state']['search_revisit_targets']=[ids['candidate_case_id']]
        else:
            keep['feedback']='query_context_revisited'
            keep['model_state']['read_requests'].append({'request_key':'fixture:'+rid,'status':'pending'})
            keep['model_state']['cursor']=1
        def snapshot(value,received):
            data=dict(need={'need_id':ids['need_id']},source={'source_kind':'SIMULATED_NATIVE_PROJECTION'},
                attribution={'subject':'UNRESOLVED_SUBJECT'},state=value,
                read_permissions={'kind':'SIMULATED_BOUNDED_READ_ONLY','case_id':ids['candidate_case_id'] if op['action_name']=='read_case_passages' else ids['query_case_id']},
                release={'keys':[]},receipt={'operation_received':received},aggregation={'existing_context':'FIXTURE_UNCHANGED'},
                next_action={'name':'fixture-next-inspect'},
                model_input={'renderer':'SIMULATED_PROJECTION_RENDERER','feedback':value['feedback'],'read_requests':value['model_state']['read_requests']})
            return {field:{'observed':True,'value':data[field]} for field in TRACE_FIELDS}
        simulated.append(dict(**ids,request_id=rid,action_name=op['action_name'],classification='SIMULATED',
                              kept_trace=[snapshot(keep,True)],omitted_trace=[snapshot(omit,False)]))
    outputs={}
    for label,operations in (('HISTORICAL',historical),('FIXTURE',simulated)):
        envelope=dict(version='cm4-q311-history-v1',selection=approved['selection'],
            selection_sha256=approved['selection_sha256'],source_inventory_sha256=approved['source_inventory_sha256'],operations=operations)
        source=destination/(label+'_REPLAY_INPUT.json'); output=destination/(label+'_REPLAY_RESULTS.json')
        dump(source,envelope)
        subprocess.check_call([sys.executable,'-B','-m','pipeline_v2.experiments.cm4_q311_history','replay',
                               '--input',str(source),'--output',str(output)],cwd=ROOT)
        outputs[label]=json.loads(output.read_bytes())
    assert len(outputs['HISTORICAL'])==len(outputs['FIXTURE'])==12
    assert all(row['outcome']=='UNKNOWN' for row in outputs['HISTORICAL'])
    assert all(row['outcome']=='DIFFERENT' and row['first_difference']['field']=='state' for row in outputs['FIXTURE'])
    assert all(not row['runtime_removal_authorized'] and row['live_savings_usd'] is None for rows in outputs.values() for row in rows)
    byhistorical={row['operation_request_id']:row for row in outputs['HISTORICAL']}
    table=[]
    for row in outputs['FIXTURE']:
        rid=row['operation_request_id']
        table.append(dict(request_id=rid,action_name=row['action_name'],query_case=row['query_case_id'],
            need_id=row['need_id'],historical_replay=byhistorical[rid]['outcome'],
            isolated_direct_omission_fixture=row['outcome'],first_fixture_difference=row['first_difference']['field'],
            fixture_source='DECLARED_EFFECT_MODEL_NOT_HISTORICAL_ENGINE_REPLAY',
            downstream_model_execution='NOT_RUN',live_savings='UNKNOWN',runtime_removal_authorized=False))
    writecsv(destination/'REPLAY12_MATRIX.csv',table)
    dump(destination/'REPLAY_SUMMARY.json',dict(approved_unique_request_ids=12,read_case_passages=3,read_query_citation_context=9,
        historical_unknown=12,fixture_first_difference_state=12,fixture_model='SIMULATED_PROJECTION_RENDERER',
        historical_counterfactual_trace_available=False,contract_change_60_deferred=True,redesign_303_deferred=True,
        model_forward_equivalence='UNKNOWN',provider_calls=0))


if __name__=='__main__':main()
