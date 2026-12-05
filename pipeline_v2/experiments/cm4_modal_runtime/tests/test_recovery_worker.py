"""Normal worker construction/dispatch/cache integration, with all network forbidden."""
from pathlib import Path
from tempfile import TemporaryDirectory
import socket
import unittest
from unittest.mock import patch

from pipeline_v2.experiments.cm4_modal_runtime.tests.test_recovery import ROOT,CP,GPU,OLD
from pipeline_v2.experiments.cm4_modal_runtime.tests.test_recovery_service import current_manifest
from pipeline_v2.experiments.cm4_modal_runtime import recovery,worker
from pipeline_v2.experiments.cm4_modal_runtime.bundle import write_once,read_json
from pipeline_v2.deployments.modal_cm4_runtime.recovery_service import carry_helpers
from pipeline_v2.experiments.context_manager_v2 import live,citation_contract


def frozen_local_plan(root,run_dir):
    # Isolate recovery integration from a repeated multi-GB corpus seal scan.
    # Cloud extraction still performs the unchanged complete inventory checks.
    # The real sparse reader checks its own bindings; source spans are verified
    # by recovery.inspect_source and the normal conclusion dispatcher.
    from pipeline_v2.optimization_v2.index import PersistentBM25
    directory=Path(root)/run_dir
    return Path(root),directory,read_json(directory/'manifest.json'),PersistentBM25(directory/'lexical.sqlite3')


class WorkerRecoveryTests(unittest.TestCase):
    def test_actual_worker_dispatches_recovered_action_once_before_any_new_inference(self):
        with TemporaryDirectory(dir=ROOT/'cache') as temporary:
            base=Path(temporary)
            manifest=current_manifest()
            manifest_path=base/'manifest.json'
            write_once(manifest_path,manifest)
            contract=recovery.source_contract(CP,GPU,OLD)
            work=base/'work';work.mkdir()
            spec=recovery.recovered_spec(ROOT,manifest_path,work,CP/'restored/work',contract,
                authorized=True,raw_path=GPU/'provider-result.json',source_manifest_path=OLD)
            carry_helpers(CP/'restored/work',work)
            checks=[]
            def no_new_model(engine,transport,trace,**kwargs):
                state=engine.state()
                self.assertEqual(state.usage()['requests'],300)
                self.assertEqual(state.usage()['actions'],295)
                self.assertFalse(state.pending_action)
                summary=citation_contract.reduce(engine.context())
                self.assertEqual(summary['citation_decisions'],101)
                self.assertEqual(summary['unresolved_citation_decisions'],90)
                self.assertEqual(summary['prediction'],['004268.txt'])
                self.assertEqual(engine._events()[-1]['status'],'success')
                checks.append(True)
            with patch.object(socket.socket,'connect',side_effect=AssertionError('Provider/network forbidden')),patch.object(live,'run_loop',side_effect=no_new_model),patch('pipeline_v2.sparse_bm25.index.load_plan',side_effect=frozen_local_plan):
                result=worker.execute(spec,ROOT,work,lambda _:None,manifest=manifest,
                    max_new_controller_calls=1029,allow_materialization=True)
            self.assertEqual(checks,[True])
            self.assertIsNone(result['error'])
            self.assertEqual(result['new_known_cost_floor'],{'input_tokens':0,'output_tokens':0})
            self.assertEqual(result['campaign_known_cost_floor'],{'input_tokens':2301944,'output_tokens':47953})
            self.assertEqual(result['components']['controller']['requests'],300)
            self.assertFalse(list((work/'effects').glob('*/attempt.json')))


if __name__=='__main__':unittest.main()
