"""Real sealed gen88 proof and normal worker/prepare, all provider IO forbidden."""
from copy import deepcopy
from pathlib import Path
import shutil
import socket
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from pipeline_v2.agent_harness.contracts import fingerprint
from pipeline_v2.agent_harness.ledger import Ledger,RunState
from pipeline_v2.experiments.cm4_modal_runtime import pre_effect as p,worker
from pipeline_v2.experiments.cm4_modal_runtime.bundle import read_json,write_once,digest
from pipeline_v2.experiments.context_manager_v2 import live,citation_contract
from pipeline_v2.deployments.modal_cm4_runtime import pre_effect_service as service
from .test_resume_service import MemoryOwners
from .test_recovery_worker import frozen_local_plan

ROOT=Path(__file__).resolve().parents[4]
ENVELOPE=ROOT/'cache/cm4-account-unknown-gen88-20261130'
EVIDENCE=ROOT/'cache/cm4-pre-effect-evidence-20261130'


def current_manifest():
    m=read_json(EVIDENCE/'source-manifest.json')
    names=set(m['code'])|{'pipeline_v2/experiments/cm4_modal_runtime/pre_effect.py',
        'pipeline_v2/experiments/cm4_modal_runtime/checkpoint_diagnostics.py',
        'pipeline_v2/checkpoint_tracking.py','pipeline_v2/deployments/modal_cm4_runtime/delta_checkpoints.py',
        'pipeline_v2/deployments/modal_cm4_runtime/delta_rehearsal_service.py',
        'pipeline_v2/deployments/modal_cm4_runtime/pre_effect_service.py'}
    for name in names:
        m['code'][name]=digest(ROOT/name);m['files'][name]={'sha256':m['code'][name],'bytes':(ROOT/name).stat().st_size}
    return m


class PreEffectTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.proof=p.inspect_source(ROOT,ENVELOPE,EVIDENCE)
        cls.contract=p.source_contract_from(cls.proof)

    def test_actual_source_and_abort_event_preserve_unknown_charge(self):
        self.assertEqual(self.proof['proof'],read_json(EVIDENCE/'proof.json'))
        self.assertEqual(self.contract,read_json(EVIDENCE/'contract.json'))
        state=RunState(Ledger(ENVELOPE/'restored/work/native/session').read())
        original=deepcopy(state.last_receipt);usage=state.usage()
        state.apply({'seq':1697,'kind':'request_aborted_before_provider',**p.abort_fields(self.proof)})
        self.assertEqual(state.last_receipt,original);self.assertEqual(state.usage()['unknown_receipts'],1)
        self.assertEqual(state.usage()['unresolved_unknown_receipts'],0)
        self.assertEqual(state.usage()['charged_input_tokens'],usage['charged_input_tokens'])

    def test_resealed_history_tampering_is_not_accepted(self):
        with TemporaryDirectory(dir=ROOT/'cache')as temporary:
            dest=Path(temporary);shutil.copytree(EVIDENCE,dest/'proof');e=dest/'proof'
            history=e/'recent-generations/00000000000000000086.json'
            value=read_json(history);value['reason']='changed';history.write_text(__import__('json').dumps(value))
            history.with_suffix('.sha256').write_text(digest(history))
            with self.assertRaisesRegex(ValueError,'history exact pin'):
                p.inspect_source(ROOT,ENVELOPE,e)

    def test_attestation_cannot_be_substituted(self):
        with TemporaryDirectory(dir=ROOT/'cache')as temporary:
            dest=Path(temporary)/'proof';shutil.copytree(EVIDENCE,dest)
            (dest/'probe/hash-exec.stdout.bin').write_bytes(b'forged')
            with self.assertRaisesRegex(ValueError,'stream bytes'):p.inspect_source(ROOT,ENVELOPE,dest)

    def test_campaign_grant_is_per_source_and_old_grant_unchanged(self):
        source=ENVELOPE/'restored/work';old=read_json(source/'account-migration-ready.json')['grant']
        owners=MemoryOwners({old['key']:deepcopy(old['value'])})
        config={'target_run_id':service.TARGET,'manifest_sha256':'a'*64,'source_contract':self.contract}
        value=service.claim_successor(owners,config,source,self.proof)
        self.assertEqual(owners.get(old['key']),old['value'])
        self.assertEqual(value['key'],'native-pre-effect:'+p.GEN)
        with self.assertRaises(RuntimeError):service.claim_successor(owners,{**config,'target_run_id':'other'},source,self.proof)

    def test_changed_old_campaign_grant_rejected(self):
        with self.assertRaises(RuntimeError):
            service.claim_successor(MemoryOwners({}),{'target_run_id':'target'},ENVELOPE/'restored/work',self.proof)

    def test_launch_caps_or_restart_tamper_rejected(self):
        config={'version':service.VERSION,'target_run_id':service.TARGET,'manifest_sha256':'a'*64,
            'source_contract':self.contract,'evidence_relative':'pre-effect-evidence/proof',
            'allow_provider_execution':True,'max_new_controller_calls':903,'allow_materialization':True,
            'fresh_case_restart_authorized':False}
        service.validate_config(config,'a'*64,service.TARGET)
        for key,value in [('max_new_controller_calls',904),('fresh_case_restart_authorized',True),('evidence_relative','../escape')]:
            with self.subTest(key=key),self.assertRaises(ValueError):service.validate_config({**config,key:value},'a'*64,service.TARGET)

    def test_actual_worker_can_prepare_and_admit_new_id_without_provider(self):
        with TemporaryDirectory(dir=ROOT/'cache')as temporary:
            base=Path(temporary);manifest=current_manifest();manifest_path=base/'manifest.json';write_once(manifest_path,manifest)
            work=base/'work';work.mkdir()
            # Reuse the source proof verified against the real complete export
            # in setUpClass; normal worker/Engine/guards/cache remain real.
            with patch.object(p,'inspect_source',return_value=self.proof):
                spec=p.continued_spec(ROOT,manifest_path,work,ENVELOPE,EVIDENCE,self.contract,authorized=True)
            for name in ('helper-rpc','waves'):shutil.copytree(ENVELOPE/'restored/work'/name,work/name)
            for name in ('helper-allowance.json','helper-allowance.json.sha256'):shutil.copyfile(ENVELOPE/'restored/work'/name,work/name)
            checks=[]
            def no_model(engine,transport,trace,**kwargs):
                state=engine.state();self.assertEqual(state.usage()['requests'],426);self.assertEqual(state.usage()['actions'],420)
                self.assertEqual(state.usage()['unknown_receipts'],1);self.assertEqual(state.usage()['unresolved_unknown_receipts'],0)
                self.assertFalse(state.final);self.assertEqual(citation_contract.reduce(engine.context())['prediction'],['004268.txt'])
                db=engine.harness.ledger.path/'events.sqlite3';before=digest(db)
                preview=engine.prepare(admit=False)
                self.assertEqual(digest(db),before)
                prepared=engine.prepare(admit=True)
                self.assertNotEqual(prepared['request_id'],p.REQUEST)
                admitted=engine.state().in_flight
                self.assertIsNone(admitted['retry_of']);self.assertNotEqual(admitted['request_id'],p.REQUEST)
                self.assertEqual(engine.state().usage()['requests'],427)
                checks.append({'preview_status':preview['status'],'new_request_id':prepared['request_id']})
            with patch.object(socket.socket,'connect',side_effect=AssertionError('No provider/network')),\
                    patch.object(live,'run_loop',side_effect=no_model),\
                    patch('pipeline_v2.sparse_bm25.index.load_plan',side_effect=frozen_local_plan),\
                    patch.object(p,'inspect_source',return_value=self.proof):
                result=worker.execute(spec,ROOT,work,lambda reason:None,manifest=manifest,
                    max_new_controller_calls=903,allow_materialization=True)
            self.assertEqual(len(checks),1);self.assertIsNone(result['error'])
            self.assertFalse(list((work/'effects').glob('*/attempt.json')))
            self.assertEqual(result['cache']['ready_items'],10)
            self.assertEqual(result['campaign_known_cost_floor'],{'input_tokens':2840156,'output_tokens':58592})
            self.assertTrue(result['pre_effect']['old_unknown_receipt_preserved'])


if __name__=='__main__':unittest.main()
