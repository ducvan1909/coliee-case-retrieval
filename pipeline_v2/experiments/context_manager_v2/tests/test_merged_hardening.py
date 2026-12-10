"""Offline unit and integration tests for all merged CM4 hardening modules."""
from copy import deepcopy
from functools import partial
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from jsonschema.exceptions import ValidationError

from pipeline_v2.agent_harness import Budget, RunIdentity, SourceExcerpt, ToolResult
from pipeline_v2.agent_harness.contracts import HarnessError, WorkflowPaused, fingerprint
from pipeline_v2.agent_harness.openrouter_qwen import OpenRouterQwenTransport, OpenRouterTransportError
from pipeline_v2.experiments.cm4_modal_runtime import controller_budget, retrieval_policy
from pipeline_v2.experiments.context_manager_v2 import (
    action_contract,
    citation_contract,
    evidence_continuity,
    generation_recovery,
    grammar_compat,
    query_grounding,
    source_gate,
    survey_completion,
    survey_policy,
    survey_progress,
)
from pipeline_v2.experiments.context_manager_v2.engine import Engine
from pipeline_v2.experiments.context_manager_v2.tests import test_passage_review as fixtures
from pipeline_v2.tests.test_m6_adaptive import source


def _make_survey_engine(directory, text, *, recovery=True, integrity=True,
                        action_contract_enabled=True, grammar_compat_enabled=True):
    tools = fixtures.PassageTools()
    tools.a = source('A', text)
    raw = tools.a.text.encode('utf-8')
    parts = text.split('\n\n')
    paragraphs = []
    pos = 0
    for idx, part in enumerate(parts, 1):
        b = part.encode('utf-8')
        paragraphs.append({'handle': f'p{idx:06d}', 'span_bytes': [pos, pos + len(b)]})
        pos += len(b) + 2
    tools.query_paragraphs = tuple(paragraphs)
    with patch.object(
        fixtures,
        'Engine',
        partial(
            fixtures.Engine,
            survey_completion_policy=survey_policy.POLICY,
            decision_contract=citation_contract.VERSION,
            source_query_contract=source_gate.QUERY_CONTRACT,
            survey_boundary_policy='sentence_v1',
            survey_read_order='source_order',
            survey_pack_mode='single_v1',
            evidence_continuity_policy=evidence_continuity.PARAGRAPH,
            survey_batch_locality='paragraph_v1',
            retrieval_policy=retrieval_policy.GROUNDED_QUERY_POLICY,
            survey_integrity_policy=survey_completion.POLICY if integrity else None,
            generation_recovery_policy=generation_recovery.POLICY if recovery else None,
            action_contract_enabled=action_contract_enabled,
            grammar_compat_enabled=grammar_compat_enabled,
        ),
    ):
        engine, tools = fixtures.PassageReviewTests().make_engine(directory, tools=tools)
    engine.survey_first = True
    return engine, raw, tools.a.source_hash, paragraphs


class QueryGroundingTests(unittest.TestCase):
    def test_writer_visible_citation_outside_proposition_keeps_query_branch(self):
        from pipeline_v2.experiments.context_manager_v2 import shared_query_source_context
        source = 'The rule applies. See 2019 SCC 12.'
        raw = source.encode()
        digest = sha256(raw).hexdigest()
        query = 'rule 2019 SCC 12'
        row = {'case_id': '000001.txt', 'source_hash': digest, 'span_bytes': [0, len(raw)],
               'text': source, 'text_sha256': digest}
        shared = shared_query_source_context.freeze([row], query_case=row['case_id'],
            source_hash=digest, request_id='request', payload_sha256='payload', retrieval_query=query)
        decision = {'source_hash': digest, 'retrieval_query': query,
                    'proposition': {'span_bytes': [0, 17], 'text': source[:17]},
                    'query_source_context': shared}
        for verified_source in (raw, None):
            result = query_grounding.evaluate(decision, verified_source)
            self.assertFalse(result['fallback_to_source_only'])
            self.assertEqual(result['matched_source_spans']['2019 SCC 12'][0]['kind'], 'writer_context')
        shared['rows'][0]['text'] = source.lower()
        with self.assertRaises(HarnessError):
            query_grounding.evaluate(decision)

    def test_extracts_neutral_bracket_and_fcj_and_falls_back_on_unsupported(self):
        source = 'The court applied Smith v. Jones, 2019 SCC 12 and [2004] 1 S.C.R. 200 and [2001] F.C.J. No. 45.'
        raw = source.encode('utf-8')
        digest = sha256(raw).hexdigest()
        decision = {
            'source_hash': digest,
            'proposition': {'span_bytes': [0, len(raw)], 'text': source},
            'a_supports': [],
            'retrieval_query': 'standard of review 2019 SCC 12 [2004] 1 S.C.R. 200 [2001] F.C.J. No. 45',
        }
        ev = query_grounding.evaluate(decision, raw)
        self.assertEqual(ev['status'], 'supported_structured_identifiers')
        self.assertEqual(len(ev['supported_identifiers']), 3)
        self.assertEqual(ev['unsupported_identifiers'], [])

        hallucinated = {
            **decision,
            'retrieval_query': 'standard of review 2022 FCA 999',
            'query_source_context': {'query_case': '000001.txt', 'source_hash': digest, 'excerpts': []},
        }
        ev_bad = query_grounding.evaluate(hallucinated, raw)
        self.assertEqual(ev_bad['status'], 'unsupported_identifier')
        self.assertEqual(ev_bad['unsupported_identifiers'][0]['canonical'], '2022 FCA 999')

        need = {'a_sources': [{'case_id': '000001.txt'}], 'retrieval_branches': {'source': source}}
        retrieval_policy.bind_grounding(
            need, hallucinated, source, retrieval_policy.GROUNDED_QUERY_POLICY, raw
        )
        self.assertEqual(need['retrieval_branches'], {'source': source})
        self.assertTrue(need['query_grounding']['fallback_to_source_only'])
        self.assertEqual(need['query_grounding']['status'], 'unsupported_identifier')


class GrammarCompatAndOpenRouterTests(unittest.TestCase):
    def test_compatible_schema_strips_supported_pattern_and_rejects_unknown(self):
        schema = {
            'type': 'object',
            'properties': {
                'reason': {'type': 'string', 'minLength': 4, 'maxLength': 160, 'pattern': r'^\S[\s\S]{2,}\S$'},
                'unresolved_reason': {'type': 'string', 'minLength': 1, 'maxLength': 240, 'pattern': r'\S'},
                'pure_pattern': {'type': 'string', 'pattern': r'^[a-z]+$'},
            },
        }
        out = grammar_compat.compatible_schema(schema)
        self.assertNotIn('pattern', out['properties']['reason'])
        self.assertEqual(out['properties']['reason']['minLength'], 4)
        self.assertNotIn('pattern', out['properties']['unresolved_reason'])
        self.assertEqual(out['properties']['pure_pattern']['pattern'], r'^[a-z]+$')

        unsupported = {
            'type': 'object',
            'properties': {
                'other_field': {'type': 'string', 'minLength': 2, 'pattern': r'^\w+$'},
            },
        }
        with self.assertRaises(WorkflowPaused) as ctx:
            grammar_compat.compatible_schema(unsupported)
        self.assertEqual(ctx.exception.detail, 'grammar_compat:unsupported_pattern_length_constraint')

    def test_host_check_reason_enforces_stripped_constraints(self):
        grammar_compat.check_reason({'action': 'release_requested_evidence', 'args': {'reason': 'already read'}})
        with self.assertRaises(ValidationError):
            grammar_compat.check_reason({'action': 'release_requested_evidence', 'args': {'reason': '    '}})
        with self.assertRaises(ValidationError):
            grammar_compat.check_reason({'action': 'release_requested_evidence', 'args': {'reason': ' ab '}})
        with self.assertRaises(ValidationError):
            grammar_compat.check_reason(
                {'action': 'conclude_search_query', 'args': {'unresolved_reason': '   '}},
                unresolved=True,
            )
        grammar_compat.check_reason(
            {'action': 'conclude_search_query', 'args': {'unresolved_reason': 'not cited in query'}},
            unresolved=True,
        )

    def test_openrouter_classifies_http200_error400_before_endpoint_mismatch(self):
        transport = object.__new__(OpenRouterQwenTransport)
        transport.api = {
            'model': 'qwen/qwen3.8-27b',
            'provider': 'chutes',
            'prompt_price_usd_per_million': 0.0234,
            'completion_price_usd_per_million': 0.75,
        }
        transport.last_call_id = None
        raw = {
            'status_code': 200,
            'http_elapsed_ms': 42,
            'body': json.dumps({
                'error': {'code': 400, 'message': 'XGrammar incompatible pattern + minLength'},
            }),
        }
        receipt = {}
        with self.assertRaises(OpenRouterTransportError) as ctx:
            transport._reply(raw, receipt, 1024)
        self.assertEqual(str(ctx.exception), 'openrouter_upstream_invalid_request')
        self.assertFalse(ctx.exception.unknown)

        # Wrong provider without an error envelope still triggers openrouter_endpoint_mismatch
        raw_mismatch = {
            'status_code': 200,
            'http_elapsed_ms': 25,
            'body': json.dumps({
                'id': 'gen-1', 'model': 'qwen/qwen3.8-27b', 'provider': 'other-host',
                'choices': [{'finish_reason': 'stop', 'message': {'content': '{}'}}],
                'usage': {'prompt_tokens': 10, 'completion_tokens': 2},
            }),
        }
        with self.assertRaises(OpenRouterTransportError) as ctx2:
            transport._reply(raw_mismatch, {}, 1024)
        self.assertEqual(str(ctx2.exception), 'openrouter_endpoint_mismatch')

    def test_controller_budget_pauses_nonterminally_on_confirmed_invalid_request_receipt(self):
        fake_state = SimpleNamespace(
            last_receipt={'status': 'error', 'error': 'openrouter_upstream_invalid_request'},
            requests={},
        )
        with self.assertRaises(WorkflowPaused) as ctx:
            controller_budget._usage_reason(
                fake_state, {'max_requests': None, 'max_input_tokens': None}, provider_usage=True
            )
        self.assertEqual(ctx.exception.detail, 'grammar_compat:upstream_invalid_request')


class SurveyCompletionAndProgressTests(unittest.TestCase):
    def test_readiness_and_closure_attested_deferred_projection(self):
        digest = 'a' * 64
        paragraphs = [{'handle': 'p000001', 'span_bytes': [0, 100]}, {'handle': 'p000002', 'span_bytes': [102, 200]}]
        prop = {'span_bytes': [0, 100], 'text': 'First paragraph legal test.'}
        row1 = {
            'source_hash': digest, 'paragraph_handle': 'p000001',
            'status': 'search_deferred', 'decision': 'search_needed',
            'proposition': prop, 'visible_span_bytes': [0, 100],
            'settled_spans': [[0, 100]], 'a_supports': [],
            'source_query_contract': source_gate.QUERY_CONTRACT,
            'retrieval_query': 'legal test',
        }
        row2 = {
            'source_hash': digest, 'paragraph_handle': 'p000002',
            'status': 'screened', 'decision': 'no_search_needed',
            'visible_span_bytes': [102, 200], 'settled_spans': [[102, 200]],
        }
        closure_id = 'closure-1'
        context = {
            'survey': {
                'policy': survey_policy.POLICY,
                'phase': 'retrieval',
                'completion': closure_id,
                'integrity_policy': survey_completion.POLICY,
                'integrity_source_hash': digest,
                'integrity_domain': [{'span_bytes': p['span_bytes']} for p in paragraphs],
                'consumed': {},
                'closures': [{
                    'closure_id': closure_id,
                    'permits': {
                        'need-1': {
                            'decision_fingerprint': survey_policy.decision_identity(row1),
                            'query_text': source_gate.query_text(row1),
                            'decision': {'source_hash': digest},
                        },
                    },
                }],
            },
            'source_gate': {'need-1': row1, 'need-2': row2},
        }
        # Closure-attested deferred search projects as ready
        snap = survey_completion.readiness(context, paragraphs=paragraphs, digest=digest)
        self.assertTrue(snap['ready'])
        self.assertEqual(snap['unassessed_bytes'], 0)

        fake_engine = SimpleNamespace(harness=SimpleNamespace(
            query_paragraphs=paragraphs, identity=SimpleNamespace(query_source_hash=digest),
        ))
        fake_state = SimpleNamespace(in_flight=None, pending_action=None, active_action=None, pending_assessments={})
        self.assertTrue(survey_completion.deferred_outcome_proof(
            fake_engine, context, fake_state, {'stop_reason': 'complete', 'fallback': False}
        ))

        # Tampered closure -> not ready and proof fails
        tampered = deepcopy(context)
        tampered['survey']['closures'][0]['permits']['need-1']['query_text'] = 'changed'
        self.assertFalse(survey_completion.readiness(tampered, paragraphs=paragraphs, digest=digest)['ready'])
        self.assertFalse(survey_completion.deferred_outcome_proof(
            fake_engine, tampered, fake_state, {'stop_reason': 'complete', 'fallback': False}
        ))

    def test_survey_progress_diagnostic_identifies_unread_spans(self):
        digest = 'b' * 64
        context = {
            'mode': 'query_span',
            'query_span_record': {'span_bytes': [0, 50]},
            'survey': {
                'policy': survey_policy.POLICY,
                'phase': 'survey',
                'integrity_policy': survey_completion.POLICY,
                'integrity_source_hash': digest,
                'integrity_domain': [{'span_bytes': [0, 100]}, {'span_bytes': [102, 200]}],
            },
            'source_gate': {
                'n1': {'source_hash': digest, 'status': 'screened', 'decision': 'no_search_needed', 'settled_spans': [[0, 100]]},
            },
        }
        state = SimpleNamespace(delivered_excerpts={'r1': {'source_hash': digest, 'span_bytes': [0, 100]}})
        caps = {}
        proj = survey_progress.projection(state, context, caps)
        self.assertEqual(proj['assessed_spans'], [[0, 100]])
        self.assertEqual(proj['unassessed_spans'], [[102, 200]])
        diag = survey_progress.diagnostic(state, context)
        self.assertEqual(diag['new_source_read_spans'], [[102, 200]])


class GenerationRecoveryTests(unittest.TestCase):
    def test_query_schema_guard_and_overlong_query_only(self):
        schema = {
            'type': 'object',
            'anyOf': [{
                'type': 'object',
                'additionalProperties': False,
                'required': ['action', 'args'],
                'properties': {
                    'action': {'const': 'assess_source_need'},
                    'args': {
                        'type': 'object',
                        'additionalProperties': False,
                        'required': ['retrieval_query'],
                        'properties': {'retrieval_query': {'type': 'string'}},
                    },
                },
            }],
        }
        guarded = generation_recovery.query_schema_guard(deepcopy(schema), generation_recovery.POLICY)
        self.assertEqual(guarded['anyOf'][0]['properties']['args']['properties']['retrieval_query']['maxLength'], 640)
        long_action = {'action': 'assess_source_need', 'args': {'retrieval_query': 'x' * 700}}
        self.assertTrue(generation_recovery.overlong_query_only(long_action, guarded, generation_recovery.POLICY))
        ok_action = {'action': 'assess_source_need', 'args': {'retrieval_query': 'short query'}}
        self.assertFalse(generation_recovery.overlong_query_only(ok_action, guarded, generation_recovery.POLICY))

    def test_confirmed_length_validates_openrouter_evidence(self):
        admission = {'output_token_cap': 1024}
        telemetry = SimpleNamespace(input_tokens=500, output_tokens=1024, latency_ms=100, unknown=False)
        metadata = {
            'http_status': 200, 'finish_reason': 'length', 'submission_attempted': True,
            'call_id': 'gen-123', 'reasoning_output_present': False,
            'api_usage': {'completion_tokens_details': {'reasoning_tokens': 0}},
        }
        self.assertTrue(generation_recovery.confirmed_length('openrouter_length_truncated', metadata, telemetry, admission))
        bad_meta = {**metadata, 'api_usage': {'completion_tokens_details': {'reasoning_tokens': 5}}}
        self.assertFalse(generation_recovery.confirmed_length('openrouter_length_truncated', bad_meta, telemetry, admission))
        self.assertFalse(generation_recovery.confirmed_length(
            'openrouter_length_truncated', metadata,
            SimpleNamespace(input_tokens=500, output_tokens=1024, latency_ms=100, unknown=True), admission
        ))

    def test_review_phase_recovery_tracks_failures_and_exhausts(self):
        digest = 'c' * 64
        events = []
        fake_engine = SimpleNamespace(
            generation_recovery_policy=generation_recovery.POLICY,
            harness=SimpleNamespace(identity=SimpleNamespace(query_source_hash=digest)),
            _events=lambda: events,
        )
        context = {
            'survey': {'phase': 'retrieval'},
            'need_id': 'need-1',
            'candidate_id': None,
            'query_conclusions': {},
            'candidate_conclusions': {},
            'source_gate_searches': {},
        }
        manifest = {'context': context, 'coverage': [], 'excerpts': [], 'wire_aliases': {}, 'schema': {}, 'dispatch_m6': {}}
        for idx in (1, 2, 3):
            marker = generation_recovery.record(fake_engine, manifest, f'req-{idx}')
            self.assertEqual(marker['version'], generation_recovery.REVIEW_VERSION)
            self.assertEqual(marker['failures'], idx)
            self.assertEqual(marker['exhausted'], idx > 2)
            events.append({'kind': 'request_result', 'cm_generation_recovery': marker})


class ActionContractTests(unittest.TestCase):
    def test_rejected_model_schema_detection(self):
        self.assertTrue(action_contract.rejected_model_schema({
            'schema_validation': 'rejected', 'error': 'response_rejected:ValidationError',
        }))
        self.assertFalse(action_contract.rejected_model_schema({
            'schema_validation': 'rejected', 'error': 'response_rejected:ValidationError', 'telemetry_error': 'missing',
        }))
        self.assertFalse(action_contract.rejected_model_schema({
            'schema_validation': 'passed', 'error': 'response_rejected:ValidationError',
        }))

    def test_project_hides_finalize_deduplicates_reads_and_adds_release(self):
        digest = 'd' * 64
        pending_row = {
            'request_key': 'req-k1', 'case_id': '000002.txt', 'source_hash': digest,
            'requested_span': [0, 200], 'role': 'candidate_identity', 'status': 'pending',
        }
        orig_pending = action_contract.pending_requests
        orig_delivered = action_contract.passage_review.delivered
        try:
            action_contract.pending_requests = lambda e, c, q: [deepcopy(pending_row)]
            action_contract.passage_review.delivered = lambda e, case, d: [[0, 100]]
            fake_engine = SimpleNamespace(_branch=Engine._branch)
            compiled = (
                {
                    'available_tools': [
                        {'name': 'conclude_candidate', 'parameters': {'type': 'object', 'properties': {'release_requests': {}}, 'required': []}},
                        {'name': 'request_identity_check', 'parameters': {'type': 'object', 'properties': {}, 'required': []}},
                        {'name': 'read_candidate_identity', 'parameters': {
                            'type': 'object',
                            'properties': {'target_ref': {'type': 'string', 'enum': ['t_done', 't_miss_1', 't_miss_dup']}},
                            'required': ['target_ref'],
                        }},
                    ],
                    'm6': {},
                    'last_action_feedback': {},
                },
                {
                    'type': 'object',
                    'anyOf': [
                        Engine._branch('conclude_candidate', {'release_requests': {}}),
                        Engine._branch('request_identity_check', {}),
                        Engine._branch('read_candidate_identity', {'target_ref': {'type': 'string', 'enum': ['t_done', 't_miss_1', 't_miss_dup']}}),
                    ],
                },
                {
                    't_done': {'case_id': '000002.txt', 'source_hash': digest, 'span_bytes': [0, 80]},
                    't_miss_1': {'case_id': '000002.txt', 'source_hash': digest, 'span_bytes': [100, 200]},
                    't_miss_dup': {'case_id': '000002.txt', 'source_hash': digest, 'span_bytes': [100, 200]},
                },
                [],
            )
            payload, schema, _, _ = action_contract.project(fake_engine, {}, {}, compiled)
            names = [t['name'] for t in payload['available_tools']]
            self.assertNotIn('conclude_candidate', names)
            self.assertNotIn('request_identity_check', names)
            self.assertIn('read_candidate_identity', names)
            self.assertIn(action_contract.RELEASE, names)
            read_tool = next(t for t in payload['available_tools'] if t['name'] == 'read_candidate_identity')
            self.assertEqual(read_tool['parameters']['properties']['target_ref']['enum'], ['t_miss_1'])
        finally:
            action_contract.pending_requests = orig_pending
            action_contract.passage_review.delivered = orig_delivered


class EngineMergedIntegrationTests(unittest.TestCase):
    def test_atomic_cm_context_survives_restart_and_repeated_context_recovers(self):
        text = (
            '[1] The applicant submits that the decision in 2019 SCC 12 governs the standard of review.\n\n'
            '[2] The respondent replies that the factual record is distinguishable.'
        )
        with TemporaryDirectory() as directory:
            engine, _, _, _ = _make_survey_engine(directory, text)
            p1 = engine.prepare()
            self.assertEqual(p1['status'], 'ready')
            # Verify request_admitted persisted cm_context atomically
            admitted = [e for e in engine.events() if e['kind'] == 'request_admitted'][-1]
            self.assertIn('cm_context', admitted)
            self.assertEqual(fingerprint(admitted['cm_context']), fingerprint(p1['manifest']['context']))

            # Simulate confirmed length truncation -> batch_item_limit shrinks from 3 to 2
            engine.reply(
                p1['request_id'],
                None,
                status='error',
                error='openrouter_length_truncated',
                telemetry=SimpleNamespace(input_tokens=200, output_tokens=1024, latency_ms=10, unknown=False),
                transport_metadata={
                    'http_status': 200, 'finish_reason': 'length', 'submission_attempted': True,
                    'call_id': 'gen-len-1', 'reasoning_output_present': False,
                    'api_usage': {'completion_tokens_details': {'reasoning_tokens': 0}},
                },
            )
            p2 = engine.prepare()
            self.assertEqual(p2['status'], 'ready')
            self.assertEqual(p2['manifest']['context']['batch_item_limit'], 2)

            # First need_more_context succeeds and creates a context request
            para_ref = next(iter(p2['payload']['m6']['a_paragraphs']))
            engine.reply(p2['request_id'], {
                'action': 'assess_source_need',
                'args': {
                    'paragraph_ref': para_ref,
                    'decision': 'need_more_context',
                    'attribution': 'party',
                    'reason_code': 'attribution_unclear',
                    'reason': 'Need surrounding paragraph context.',
                    'context_complete': False,
                },
            })
            engine.execute_pending()

            # Restart a brand-new Engine on the same ledger directory and verify context survival
            engine2, _, _, _ = _make_survey_engine(directory, text)
            p3 = engine2.prepare()
            self.assertEqual(p3['status'], 'ready')
            # Repeated need_more_context via literal quote of the same span -> nonterminal repeated_source_context recovery
            para_ref3 = next(iter(p3['payload']['m6']['a_paragraphs']))
            engine2.reply(p3['request_id'], {
                'action': 'assess_source_need',
                'args': {
                    'paragraph_ref': para_ref3,
                    'proposition_quote': '[1] The applicant submits that the decision in 2019 SCC 12 governs the standard of review.',
                    'decision': 'need_more_context',
                    'attribution': 'party',
                    'reason_code': 'attribution_unclear',
                    'reason': 'Repeating the same context request.',
                    'context_complete': False,
                },
            })
            receipt = engine2.state().last_receipt
            self.assertEqual(receipt['status'], 'malformed')
            self.assertEqual(receipt['error'], 'repeated_source_context')
            self.assertIsNone(engine2.state().final)
            self.assertEqual(receipt['cm_generation_recovery']['failures'], 2)

            # 3rd failure in same paragraph (overlong retrieval_query) exhausts shared paragraph allowance -> generation_paused
            p4 = engine2.prepare()
            self.assertEqual(p4['status'], 'ready')
            self.assertEqual(p4['manifest']['context']['batch_item_limit'], 1)
            seg_ref = next(
                ref for ref, row in p4['payload']['m6']['source_gate_segments'].items()
                if row.get('proposition_selectable', True)
            )
            engine2.reply(p4['request_id'], {
                'action': 'assess_source_need',
                'args': {
                    'paragraph_ref': next(iter(p4['payload']['m6']['a_paragraphs'])),
                    'proposition_ref': seg_ref,
                    'decision': 'search_needed',
                    'attribution': 'party',
                    'reason_code': 'authority_reference',
                    'retrieval_query': 'a ' * 400,
                    'context_complete': True,
                },
            })
            p5 = engine2.prepare()
            self.assertEqual(p5['status'], 'generation_paused')
            self.assertEqual(p5['diagnostic']['code'], 'generation_recovery_exhausted')
            self.assertEqual(p5['diagnostic']['recovery']['failures'], 3)

    def test_sticky_source_context_and_nonterminal_schema_rejection_pause(self):
        text = (
            '[1] The applicant submits that the decision in 2019 SCC 12 governs the standard of review.\n\n'
            '[2] The respondent replies that the factual record is distinguishable.'
        )
        with TemporaryDirectory() as directory:
            engine, _, _, _ = _make_survey_engine(directory, text)
            p1 = engine.prepare()
            para_ref = next(iter(p1['payload']['m6']['a_paragraphs']))
            engine.reply(p1['request_id'], {
                'action': 'assess_source_need',
                'args': {
                    'paragraph_ref': para_ref,
                    'decision': 'need_more_context',
                    'attribution': 'party',
                    'reason_code': 'attribution_unclear',
                    'reason': 'Need neighbor paragraph to confirm speaker.',
                    'context_complete': False,
                },
            })
            engine.execute_pending()

            p2 = engine.prepare()
            ctx_opts = p2['payload']['m6'].get('source_context_options') or {}
            self.assertTrue(ctx_opts)
            ctx_ref = next(iter(ctx_opts))
            engine.reply(p2['request_id'], {
                'action': 'read_source_context',
                'args': {'context_ref': ctx_ref},
            })
            engine.execute_pending()
            self.assertTrue(engine.context().get('sticky_source_context_spans'))

            # Next prepared view delivers neighbor bytes read-only and hides duplicate read_source_context
            p3 = engine.prepare()
            self.assertTrue(p3['manifest']['dispatch_m6'].get('survey_read_only_context_refs'))
            self.assertNotIn('read_source_context', [t['name'] for t in p3['payload']['available_tools']])

            # Settling paragraph 1 prunes sticky_source_context_spans
            seg_ref = next(
                ref for ref, row in p3['payload']['m6']['source_gate_segments'].items()
                if row.get('proposition_selectable', True)
            )
            engine.reply(p3['request_id'], {
                'action': 'assess_source_need',
                'args': {
                    'paragraph_ref': next(iter(p3['payload']['m6']['a_paragraphs'])),
                    'proposition_ref': seg_ref,
                    'decision': 'no_search_needed',
                    'attribution': 'party',
                    'reason_code': 'procedural_history',
                    'reason': 'Settling paragraph after reading neighbor context.',
                    'context_complete': True,
                },
            })
            engine.execute_pending()
            self.assertEqual(engine.context().get('sticky_source_context_spans'), [])

            # Schema-invalid reply pauses nonterminally via WorkflowPaused and survives restart
            p4 = engine.prepare()
            with self.assertRaises(WorkflowPaused) as ctx:
                engine.reply(p4['request_id'], {'action': 'nonexistent_tool', 'args': {}})
            self.assertEqual(ctx.exception.detail, 'action_contract:schema_rejected')
            self.assertIsNone(engine.state().final)

            restarted, _, _, _ = _make_survey_engine(directory, text)
            with self.assertRaises(WorkflowPaused) as ctx2:
                restarted.prepare()
            self.assertEqual(ctx2.exception.detail, 'action_contract:schema_rejected')


if __name__ == '__main__':
    unittest.main()
