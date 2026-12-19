"""History-origin guards reject self-attested decisions and malformed prefixes."""
import json, tempfile, unittest
from pathlib import Path
from pipeline_v2.experiments.cm4_r31_observation.core import history_lineage, MissingProducer

class HistoryLineageTests(unittest.TestCase):
    def packet(self):
        return {'decision_ref':'need-ref','decision':{'status':'approved','decision_revision':1,
            'source_query_contract':'cm4-source-bound-v5','source_hash':'a'*64,'source_ref':'paragraph-1',
            'paragraph_handle':'handle-1','proposition':{'text':'text','span_bytes':[0,4]},'a_supports':[],
            'retrieval_query':'query','requested_args':{'decision':'search_needed','retrieval_query':'query'}},
            'session':{'query_action_id':'search-action'},'action':{'action':'search_corpus','args':{'text':'canonical'}}}

    def test_snapshot_without_original_successful_decision_is_missing(self):
        packet=self.packet()
        events=[{'seq':1,'kind':'action_started','action_id':'search-action','action':packet['action']},
                {'seq':2,'kind':'action_result','action_id':'search-action','status':'success'}]
        with tempfile.TemporaryDirectory() as tmp:
            prefix=Path(tmp)/'prefix.jsonl';prefix.write_text(''.join(json.dumps(e)+'\n' for e in events),encoding='utf-8')
            with self.assertRaisesRegex(ValueError,'Search precedes accepted source decision'):
                history_lineage(packet,prefix)

    def test_result_before_start_is_invalid(self):
        packet=self.packet()
        events=[{'seq':1,'kind':'action_result','action_id':'search-action','status':'success'}]
        with tempfile.TemporaryDirectory() as tmp:
            prefix=Path(tmp)/'prefix.jsonl';prefix.write_text(json.dumps(events[0])+'\n',encoding='utf-8')
            with self.assertRaisesRegex(ValueError,'Unbound/duplicate action result'):
                history_lineage(packet,prefix)

if __name__=='__main__':unittest.main()
