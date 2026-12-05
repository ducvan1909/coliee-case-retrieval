"""Duplicate-only formatting recovery and immutable, no-resend continuation."""
from copy import deepcopy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from jsonschema import ValidationError
from pipeline_v2.agent_harness.contracts import HarnessError, ModelReply
from pipeline_v2.experiments.context_manager_v2.citation_contract import final_fields
from pipeline_v2.experiments.cm4_citation_probe import core as probe
from pipeline_v2.experiments.cm4_citation_probe.tests import test_probe as fixtures
from pipeline_v2.experiments.cm4_citation_p1 import core


def schema():
    fields = final_fields(['a1','a2','a3'],['b1','b2'],['b1','b2','b3'])
    return {'type':'object','properties':{'action':{'const':'conclude_candidate'},
            'args':{'type':'object','properties':fields,'required':list(fields),'additionalProperties':False}},
            'required':['action','args'],'additionalProperties':False}


def action():
    return {'action':'conclude_candidate','args':{'citation_relation':'cites_B','a_refs':['a1'],
            'identity_refs':['b1'],'b_refs':['b2','b1','b2'],'reason':'Structural fixture; not a semantic label.'}}


class NormalizeTests(unittest.TestCase):
    def test_exact_stable_per_role_dedup_preserves_every_other_field_and_ref_set(self):
        raw = action()
        raw['args']['a_refs'] = ['a2','a1','a2']
        before = deepcopy(raw)
        recovered, audit = core.normalize_role_refs(json.dumps(raw), schema())
        self.assertEqual(raw,before)
        self.assertEqual(recovered['args']['b_refs'],['b2','b1'])
        self.assertEqual(recovered['args']['a_refs'],['a2','a1'])
        self.assertEqual(recovered['args']['identity_refs'],['b1'])
        self.assertEqual(audit['removed_indexes'],{'a_refs':[2],'b_refs':[2]})
        self.assertEqual(audit['removed_count'],2)
        for role in ('a_refs','identity_refs','b_refs'):
            self.assertEqual(set(recovered['args'][role]),set(raw['args'][role]))
        for key in ('citation_relation','reason'):
            self.assertEqual(recovered['args'][key],raw['args'][key])
        self.assertEqual(core.normalize_role_refs(recovered,schema())[1]['removed_count'],0)

    def test_policy_is_relation_independent_and_keeps_cross_role_identity_refs(self):
        for label in ('cites_B','cites_other','unresolved'):
            raw = action(); raw['args']['citation_relation'] = label
            recovered, audit = core.normalize_role_refs(raw,schema())
            self.assertEqual(recovered['args']['citation_relation'],label)
            self.assertIn('b1',recovered['args']['b_refs'])
            self.assertIn('b1',recovered['args']['identity_refs'])
            self.assertEqual(audit['removed_count'],1)

    def test_raw_schema_must_pass_before_any_cleanup(self):
        variants = []
        raw = action(); raw['args']['b_refs'] = ['b1']*4; variants.append(raw)
        raw = action(); raw['args']['b_refs'] = ['UNOFFered','UNOFFered']; variants.append(raw)
        raw = action(); raw['args']['a_refs'] = ['b1']; variants.append(raw)
        raw = action(); raw['args']['a_refs'] = []; variants.append(raw)
        raw = action(); raw['args']['reason'] = 'x'*241; variants.append(raw)
        raw = action(); raw['args']['extra'] = 'not allowed'; variants.append(raw)
        for raw in variants:
            with self.subTest(raw=raw), self.assertRaises(ValidationError):
                core.normalize_role_refs(raw,schema())

    def test_truncated_or_duplicate_json_keys_are_not_salvaged(self):
        encoded = json.dumps(action())
        with self.assertRaises(json.JSONDecodeError):
            core.normalize_role_refs(encoded[:-4],schema())
        duplicate_key = encoded.replace('"action": "conclude_candidate"',
            '"action": "conclude_candidate", "action": "conclude_candidate"')
        with self.assertRaises(HarnessError):
            core.normalize_role_refs(duplicate_key,schema())


class DuplicateTransport(fixtures.ScriptedTransport):
    def send_frozen(self,*args):
        reply = super().send_frozen(*args)
        value = json.loads(reply.action)
        ref = value['args']['b_refs'][0]
        value['args']['b_refs'] = [ref,ref]
        return ModelReply(action=json.dumps(value),input_tokens=reply.input_tokens,
                          output_tokens=reply.output_tokens,latency_ms=reply.latency_ms)


@unittest.skipUnless((fixtures.ASSETS/'tokenizer.json').exists() and (fixtures.DIAG/'index.json').exists(),
                     'Pinned local assets unavailable')
class ContinuationTests(unittest.TestCase):
    def parent(self,directory):
        base = Path(directory)
        diagnostic = base/'diagnostic'; diagnostic.mkdir()
        rows = [r for r in probe.read(fixtures.DIAG/'index.json') if r['decision_request_id']][:3]
        (diagnostic/'index.json').write_text(json.dumps(rows),encoding='utf-8')
        for row in rows:
            folder = diagnostic/'requests'/row['decision_request_id']; folder.mkdir(parents=True)
            for name in ('payload.json','admission.json','manifest.json'):
                (folder/name).write_bytes((fixtures.DIAG/'requests'/row['decision_request_id']/name).read_bytes())
        v1, v2, parent = base/'v1',base/'v2',base/'parent'
        probe.prepare(fixtures.ROOT,v1,diagnostic=diagnostic,expected_count=3)
        probe.run(v1,transport=fixtures.ScriptedTransport())
        probe.prepare(fixtures.ROOT,v2,diagnostic=diagnostic,expected_count=3,
                      citation_prompt='citation_v2',reference_run=v1)
        probe.run(v2,transport=fixtures.ScriptedTransport())
        plan = core.prepare(fixtures.ROOT,parent,reference_run=v2,expected_count=3)
        core.run(parent,limit=1,transport=fixtures.ScriptedTransport())
        with self.assertRaises(HarnessError):
            core.run(parent,transport=DuplicateTransport())
        return parent,plan

    def test_new_namespace_has_only_unadmitted_jobs_and_exact_frozen_requests(self):
        with TemporaryDirectory() as directory:
            parent,old = self.parent(directory)
            frozen = {str(p.relative_to(parent)):probe.digest(p.read_bytes()) for p in parent.rglob('*') if p.is_file()}
            destination = Path(directory)/'continue'
            plan = core.prepare_continuation(fixtures.ROOT,destination,parent_run=parent)
            self.assertEqual(plan['initial_submissions'],1)
            self.assertEqual(plan['jobs'][0]['job_id'],old['jobs'][2]['job_id'])
            self.assertEqual(plan['parent_summary']['status_counts']['invalid'],1)
            self.assertEqual(plan['parent_summary']['status_counts']['success'],1)
            recovered = probe.read(destination/'parent_recovery.json')['records']
            self.assertEqual(len(recovered),1)
            self.assertEqual(recovered[0]['normalization']['removed_count'],1)
            self.assertEqual(recovered[0]['status'],'offline_derived_from_parent_invalid')
            self.assertEqual(recovered[0]['canonical_edges_written'],0)
            job = plan['jobs'][0]
            for name in ('payload.json','schema.json','spec.json','evidence.json'):
                self.assertEqual((destination/'requests'/job['job_id']/name).read_bytes(),
                                 (parent/'requests'/job['job_id']/name).read_bytes())
            self.assertEqual(frozen,{str(p.relative_to(parent)):probe.digest(p.read_bytes())
                                     for p in parent.rglob('*') if p.is_file()})
            self.assertFalse(list(destination.glob('requests/*/admission.json')))

    def test_future_duplicates_are_audited_without_resend_or_raw_rewrite(self):
        with TemporaryDirectory() as directory:
            parent,_ = self.parent(directory)
            destination = Path(directory)/'continue'
            plan = core.prepare_continuation(fixtures.ROOT,destination,parent_run=parent)
            transport = DuplicateTransport()
            result = core.run(destination,transport=transport)
            self.assertTrue(result['all_success'])
            self.assertEqual(result['normalized_decision_count'],1)
            self.assertEqual(result['raw_duplicate_ref_count'],1)
            job = plan['jobs'][0]
            saved = probe.read(destination/'requests'/job['job_id']/'result.json')
            raw = json.loads(saved['raw_reply'])
            self.assertEqual(len(raw['args']['b_refs']),2)
            self.assertEqual(len(saved['action']['args']['b_refs']),1)
            core.run(destination,transport=transport)
            self.assertEqual(transport.calls,1)
            self.assertEqual(core.summarize(parent,allow_code_drift=True)['status_counts']['invalid'],1)

    def test_parent_inventory_or_recovery_tamper_blocks_before_any_call(self):
        with TemporaryDirectory() as directory:
            parent,old = self.parent(directory)
            destination = Path(directory)/'continue'
            core.prepare_continuation(fixtures.ROOT,destination,parent_run=parent)
            transport = fixtures.ScriptedTransport()
            new_admission = parent/'requests'/old['jobs'][2]['job_id']/'admission.json'
            probe.write_once(new_admission,core._admission(old['jobs'][2]))
            with self.assertRaises(HarnessError):
                core.run(destination,transport=transport)
            new_admission.unlink()
            recovery = destination/'parent_recovery.json'; recovery.write_bytes(b'{}')
            with self.assertRaises(HarnessError):
                core.run(destination,transport=transport)
            self.assertEqual(transport.calls,0)
            self.assertFalse(list(destination.glob('requests/*/admission.json')))

    def test_pending_unknown_and_nonduplicate_invalid_cannot_be_skipped(self):
        with TemporaryDirectory() as directory:
            parent,old = self.parent(directory)
            destination = Path(directory)/'continue'
            last = parent/'requests'/old['jobs'][2]['job_id']
            probe.write_once(last/'admission.json',core._admission(old['jobs'][2]))
            with self.assertRaises(HarnessError):
                core.prepare_continuation(fixtures.ROOT,destination,parent_run=parent)
            (last/'admission.json').unlink()
            invalid = parent/'requests'/old['jobs'][1]['job_id']
            original = probe.read(invalid/'result.json')
            for variant in ('unknown','not_duplicate','bad_receipt'):
                result = deepcopy(original)
                if variant=='unknown':
                    result['status'] = 'unknown'
                elif variant=='not_duplicate':
                    raw = json.loads(result['raw_reply'])
                    raw['args']['b_refs'] = raw['args']['b_refs'][:1]
                    result['raw_reply'] = json.dumps(raw)
                else:
                    result['receipt']['revision'] = 'wrong revision'
                (invalid/'result.json').write_text(json.dumps(result),encoding='utf-8')
                (invalid/'result.sha256.json').write_text(json.dumps({
                    'sha256':probe.digest((invalid/'result.json').read_bytes())}),encoding='utf-8')
                with self.assertRaises(HarnessError):
                    core.prepare_continuation(fixtures.ROOT,destination,parent_run=parent)
                self.assertFalse(destination.exists())
            (invalid/'result.json').write_text(json.dumps(original),encoding='utf-8')
            (invalid/'result.sha256.json').write_text(json.dumps({
                'sha256':probe.digest((invalid/'result.json').read_bytes())}),encoding='utf-8')
            # Even resealed records cannot manufacture a nonsequential parent schedule.
            reordered = deepcopy(old)
            reordered['jobs'] = [old['jobs'][0],old['jobs'][2],old['jobs'][1]]
            (parent/'plan.json').write_text(json.dumps(reordered),encoding='utf-8')
            (parent/'plan.sha256.json').write_text(json.dumps({
                'sha256':probe.digest((parent/'plan.json').read_bytes())}),encoding='utf-8')
            with self.assertRaises(HarnessError):
                core.prepare_continuation(fixtures.ROOT,destination,parent_run=parent)
            self.assertFalse(destination.exists())

    def test_default_adapter_runs_continuation_and_records_raw_duplicates(self):
        with TemporaryDirectory() as directory:
            parent,_ = self.parent(directory)
            destination = Path(directory)/'continue'
            plan = core.prepare_continuation(fixtures.ROOT,destination,parent_run=parent)
            job = plan['jobs'][0]
            fields = probe.read(destination/'requests'/job['job_id']/'schema.json')['anyOf'][0]['properties']['args']['properties']
            args = {'citation_relation':'unresolved', 'reason':'SDK mocked structural check, not a semantic finding.'}
            for role in ('a_refs','identity_refs','b_refs'):
                args[role] = fields[role]['items']['enum'][:1]
            args['b_refs'] *= 2
            raw = json.dumps({'action':'conclude_candidate','args':args})
            call = Mock(object_id='fc-local-continuation')
            call.get.return_value = {'text':raw,'input_tokens':job['input_tokens'],'output_tokens':80,
                'latency_seconds':0.01,'finish_reason':'stop','gpu':'NVIDIA L40S',
                'model':core.MODEL,'revision':core.MODEL_REVISION,'vllm_version':core.VLLM_VERSION}
            with patch('modal.Cls.from_name') as lookup:
                remote = lookup.return_value.return_value
                remote.generate.hydrate.return_value.object_id = plan['controller_function_id']
                remote.generate.spawn.return_value = call
                result = core.run(destination)
                remote.generate.spawn.assert_called_once()
            self.assertTrue(result['all_success'])
            self.assertEqual(result['normalized_decision_count'],1)
            self.assertEqual(probe.read(destination/'requests'/job['job_id']/'result.json')['raw_reply'],raw)


if __name__=='__main__':
    unittest.main()
