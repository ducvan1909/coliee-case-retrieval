"""Synthetic-only B reconciliation packet. Never use with actual measurement."""
from pathlib import Path
import json
from pipeline_v2.experiments.cm4_controlled_rerank import continuation as c
from pipeline_v2.experiments.cm4_controlled_rerank.contracts import read
from pipeline_v2.experiments.cm4_controlled_rerank.replacement import DECISION_COMMIT
from pipeline_v2.experiments.cm4_controlled_rerank.reconciliation_proof import request_id

def configure(root):
    root=Path(root).resolve();config=read(root/'config_unknown.json')
    _,state,_=c.load_context(root/'config_unknown.json')
    if state['bundle']['mode']!='mock':raise ValueError('Synthetic fixture only')
    row=state['unresolved'][0];arm=state['arms'][row['logical']]
    record=dict(schema='CM4_REPLACEMENT_MOCK_V1',mode='mock',decision_commit=DECISION_COMMIT,
        parent_digest=state['parent_digest'],parent_key=state['parent_key'],attempt_id=row['id'],
        logical_id=row['logical'],request_id=request_id(arm,state['bundle']['scorer']),
        registry_root=str(Path(state['policy']['registry_root']).resolve()),writer_stopped=True,
        backend_checked=True,active=False,admission_found=False,submission_found=False,receipt_found=False)
    packet=root/'replacement_reconciliation.json';packet.write_text(json.dumps(record),encoding='utf-8')
    config['replacement_b']={'mode':'mock','reconciliation':str(packet)}
    path=root/'config_replacement.json';path.write_text(json.dumps(config),encoding='utf-8');return path

def create_fixture(root,phase='before-admission'):
    from unittest.mock import patch
    from pipeline_v2.reviews.cm4_quality_r2_7e import make_fixture as old
    original=old.vector_group
    def vectors(arms,padded,raw):
        return original(arms,padded,{25000:25219,600000:740257}.get(raw,raw))
    with patch.object(old,'vector_group',side_effect=vectors):return old.create_fixture(root,phase)
