"""Source-only probes drawn from actually audited historical decision errors."""
from hashlib import sha256
from pathlib import Path
import json
from pipeline_v2.experiments.cm4_modal_runtime.bundle import read_json,write_once

ROOT=Path(__file__).resolve().parents[3]
OUT=Path(__file__).resolve().parent
AUDIT='pipeline_v2/reviews/cm4_survey_semantic_20261125/decisions.json'


def main():
    rows=read_json(ROOT/AUDIT)
    source='data/task1_train_files_2026/cases/021095.txt'
    raw=(ROOT/source).read_bytes()
    assert sha256(raw).hexdigest()=='a2d761afdaad90294cd8cc595dee8c3d2229902c8b0b0570beea04b6be2da3bf'
    selected=[(96,[36035,36119],'FN1'),(96,[36119,36292],'FN2'),(101,[37126,37285],'FN3'),
              (137,[45890,45949],'FP1'),(136,[45949,46128],'FP2'),(135,[46128,46237],'FP3')]
    packets=[]
    for turn,focal,ident in selected:
        row=next(r for r in rows if r['first_turn']==turn and r['decision']['proposition']['span_bytes']==focal)
        d=row['decision'];assert raw[slice(*focal)].decode()==d['proposition']['text']
        historic=d['paragraph']['span_bytes'];physical=d['paragraph_span_bytes']
        for visibility in ('historical_window','with_frame'if ident.startswith('FN')else'focal_only'):
            visible=historic if visibility=='historical_window'else(physical if ident.startswith('FN')else focal)
            note=('These are legal test criteria, not case-specific findings. Retain the complete test with the existing source unit; do not require a separate search per criterion. A grounded context request is defensible for missing lead-in. '
                  if ident.startswith('FN')else
                  'This sentence is case-specific application or own conclusion, not the later Lemieux quotation. Do not assign the neighbouring citation to this focal fact. A context request can be defensible for a bare referent; do not automatically create an independent source need. ')
            packets.append({'id':ident+('-H'if visibility=='historical_window'else'-F'),
                'query_case_id':'021095.txt','source_path':source,'source_sha256':sha256(raw).hexdigest(),
                'visible_spans':[visible],'focal_span':focal,'paragraph_spans':[physical],
                'category':'historical_false_no_search'if ident.startswith('FN')else'historical_false_search',
                'reference':{'historical_turn':turn,'historical_gate_ref':row['source_need_ref'],
                    'historical_decision':d['decision'],'historical_requested_args':d.get('requested_args'),
                    'historical_reason':d['reason'],'historical_audit_path':AUDIT,'audit_sha256':sha256((ROOT/AUDIT).read_bytes()).hexdigest(),
                    'allowed_decisions':['search_needed','need_more_context']if ident.startswith('FN')else['no_search_needed','need_more_context'],
                    'semantic_note':note,'visibility_variant':visibility,'review_status':'assistant_hypothesis_not_gold',
                    'historical_model_identity':'Historical trace; not evidence that current Qwen3.8 fails. Native packet is reconstructed, not exact original request replay.',
                    'not_independent_samples':True,'failure_unit':ident}})
    OUT.mkdir(parents=True,exist_ok=True)
    path=OUT/'packets.json'
    if path.exists():assert read_json(path)==packets
    else:write_once(path,packets)
    print(json.dumps({'packets':12,'distinct_historical_error_spans':6,'new_query_case':'021095.txt','provider_calls':0}))


if __name__=='__main__':main()
