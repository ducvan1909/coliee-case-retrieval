"""Local synthetic tests only. Never load historical run data or provider assets."""
from contextlib import closing
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter_ns, process_time_ns
from unittest.mock import patch
import json
import socket
import sqlite3
import sys
import threading
import tracemalloc
import unittest

from pipeline_v2.agent_harness.contracts import fingerprint
from pipeline_v2.experiments.cm4_p11_context_profiling.fixture import make_fixture
from pipeline_v2.experiments.cm4_p11_context_profiling.isolation import offline_guard, IsolationError
from pipeline_v2.experiments.cm4_p11_context_profiling.measurement import profile_spec, run_sample, summarize
from pipeline_v2.experiments.cm4_p11_context_profiling.profiler import CallProfiler, event_counters
from pipeline_v2.experiments.cm4_p11_context_profiling.replay import inspect, digest, write_json, ReplayError, load_events

class ProfilingTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def bundle(self, scenario='query', history=0):
        root = self.root / (scenario + str(history))
        make_fixture(root, scenario, history)
        return root / 'replay.json'

    def test_native_query_admission_parity_modes_and_allocations(self):
        spec = self.bundle()
        report = profile_spec(spec, self.root/'out', modes=('cold','resume','sync','steady'), admit=True, allocation=True)
        self.assertEqual(report['status'], 'PASS', report['blockers'])
        self.assertEqual(len(report['samples']), 4)
        from jsonschema import Draft202012Validator
        package = Path(__file__).parents[1]
        Draft202012Validator(json.loads((package/'replay.schema.json').read_bytes())).validate(json.loads(spec.read_bytes()))
        Draft202012Validator(json.loads((package/'report.schema.json').read_bytes())).validate(report)
        self.assertTrue(report['source_unchanged'])
        for sample in report['samples']:
            self.assertEqual(sample['parity']['status'], 'PASS')
            self.assertTrue(sample['allocation_parity'])
            self.assertEqual(sample['baseline']['semantic']['event_count_after'], 2)
            self.assertFalse(sample['historical_equivalent'])
            self.assertGreater(sample['profiled']['token_counter_calls'], 0)
        self.assertTrue((self.root/'out/samples.csv').is_file())

    def test_review_retrieval_and_policy_native_engine(self):
        for scenario in ('survey','retrieval','review','review_policy'):
            with self.subTest(scenario=scenario):
                spec = self.bundle(scenario, 2)
                report = profile_spec(spec, self.root/(scenario+'out'), modes=('resume',), admit=True)
                self.assertEqual(report['status'], 'PASS', report['blockers'])
                sample = report['samples'][0]
                self.assertEqual(sample['baseline']['status'], 'ready')
                self.assertEqual(sample['parity']['status'], 'PASS')
                if scenario == 'review_policy':
                    self.assertGreater(sample['baseline']['native_tokenization_calls'], 0)
                self.assertEqual(sample['profiled']['profile']['query_event_rows_actually_yielded'], 0)
                self.assertGreater(sample['profiled']['profile']['query_runtime_fast_path_calls'], 0)

    def test_actual_local_pinned_tokenizer_and_input_policy(self):
        spec = self.bundle('local_policy')
        report = profile_spec(spec,self.root/'tokenizer-out', modes=('resume',), admit=True)
        self.assertEqual(report['status'], 'PASS', report['blockers'])
        sample = report['samples'][0]
        self.assertGreater(sample['baseline']['native_tokenization_calls'], 0)
        self.assertEqual(sample['baseline']['semantic']['native_tokenizations'],sample['profiled']['semantic']['native_tokenizations'])
        self.assertEqual(sample['parity']['status'], 'PASS')

    def test_hash_revision_boundary_and_missing_artifact_fail_closed(self):
        path = self.bundle()
        original = json.loads(path.read_bytes())
        for mutate in ('hash','revision','boundary','missing'):
            spec = deepcopy(original)
            if mutate == 'hash': spec['artifacts']['events.json'] = '0'*64
            if mutate == 'revision': spec['source_revision'] = '0'*40
            if mutate == 'boundary': spec['boundaries'][0]['prefix_sha256'] = '0'*64
            if mutate == 'missing': spec['artifacts']['absent.json'] = '0'*64
            write_json(path,spec)
            result,_,_ = inspect(path)
            self.assertEqual(result['status'], 'BLOCKED', mutate)
        write_json(path,original)

    def test_prefix_changes_are_independent_and_no_future_suffix(self):
        path = self.bundle('query', 2)
        result,spec,events = inspect(path)
        original = fingerprint(events)
        from pipeline_v2.experiments.cm4_p11_context_profiling.replay import materialize
        target = self.root/'copy'
        session = materialize(path,spec,events,1,target)
        self.assertEqual(len(load_events(session/'events.sqlite3')),1)
        self.assertEqual(fingerprint(events),original)
        report=profile_spec(path,self.root/'cold-rejected',modes=('cold',))
        self.assertEqual(report['status'],'BLOCKED')
        self.assertIn('header-only',report['blockers'][0]['message'])

    def test_expected_unfit_exception_cleanup_and_repeat_no_handle_leak(self):
        for scenario in ('unfit','exception'):
            path=self.bundle(scenario,2)
            _,spec,events=inspect(path)
            for number in range(6):
                sample=run_sample(path,spec,events,len(events),'resume',bool(number%2), allocation=number==4, admit=True)
                self.assertEqual(sample['status'],'unfit' if scenario=='unfit' else 'exception')
                self.assertTrue(all(sample['cleanup'].values()))
            self.assertIsNone(sys.getprofile())
            self.assertFalse(tracemalloc.is_tracing())

    def test_nested_timing_exclusive_accounting(self):
        def child(): return sum(range(400))
        def parent(): return child()+child()
        profiler=CallProfiler()
        wall,cpu=perf_counter_ns(),process_time_ns()
        with profiler: parent()
        report=profiler.report(perf_counter_ns()-wall,process_time_ns()-cpu)
        outer=next(r for r in report['functions'] if r['function']=='parent')
        inner=next(r for r in report['functions'] if r['function']=='child')
        self.assertEqual(inner['calls'],2)
        self.assertGreaterEqual(outer['wall_inclusive_ns'],inner['wall_inclusive_ns'])
        self.assertGreaterEqual(outer['wall_inclusive_ns'],outer['wall_exclusive_ns']+inner['wall_inclusive_ns'])
        self.assertTrue(all(r['wall_exclusive_ns']>=0 for r in report['functions']))

    def test_event_actual_forward_reverse_index_and_hook_cleanup(self):
        from pipeline_v2.experiments.context_manager_v2.runtime_snapshot import EventLog
        from pipeline_v2.experiments.context_manager_v2 import query_review
        owned=dict(EventLog.__dict__)
        events=EventLog(type('Runtime',(),{'queries':{}})())
        events.extend({'kind':'irrelevant'} for _ in range(7))
        profiler=CallProfiler()
        original=query_review.queries
        with self.assertRaises(RuntimeError),event_counters(profiler):
            self.assertEqual(list(events),list(reversed(events)))
            events[0];events[1:3]
            self.assertEqual(query_review.queries(events,{}),{})
            self.assertEqual(query_review.queries(list(events),{}),{})
            raise RuntimeError('cleanup')
        self.assertEqual(profiler.event_reverse_visits,7)
        self.assertEqual(profiler.event_index_reads,1)
        self.assertEqual(profiler.event_slice_rows,2)
        self.assertEqual(profiler.query_event_visits,7)
        self.assertEqual(dict(EventLog.__dict__),owned)
        self.assertIs(query_review.queries,original)

    def test_cache_hit_miss_real_compile_memo(self):
        from pipeline_v2.experiments.context_manager_v2.payload_planning import CompileMemo
        memo=CompileMemo()
        profiler=CallProfiler()
        with profiler:
            first=memo.get_or_build('same',lambda:{'payload':['literal']})
            first['payload'].append('changed')
            second=memo.get_or_build('same',lambda:self.fail('cache hit'))
        self.assertEqual(second,{'payload':['literal']})
        self.assertEqual((memo.hits,memo.misses),(1,1))
        self.assertGreater(profiler.deepcopy_top_level,0)

    def test_no_egress_source_writes_thread_escape_or_uri_substring(self):
        scratch=self.root/'scratch';scratch.mkdir()
        source=self.root/'source.txt';source.write_text('unchanged')
        failures=[]
        def thread():
            try: source.write_text('bad')
            except IsolationError: failures.append('blocked')
        with offline_guard(scratch):
            with self.assertRaises(IsolationError): source.write_text('bad')
            with self.assertRaises(IsolationError): socket.create_connection(('example.invalid',443))
            with self.assertRaises(IsolationError): sqlite3.connect((self.root/'mode=ro.sqlite3').as_uri(),uri=True)
            worker=threading.Thread(target=thread);worker.start();worker.join()
            with closing(sqlite3.connect(scratch/'allowed.sqlite3')) as db: db.execute('CREATE TABLE ok(value)')
        self.assertEqual(failures,['blocked'])
        self.assertEqual(source.read_text(),'unchanged')
        source.write_text('allowed after scope')

    def test_existing_hooks_and_allocation_tracing_preserved(self):
        callback=lambda *args:None
        sys.setprofile(callback)
        try:
            with self.assertRaises(RuntimeError):
                with CallProfiler(): pass
            self.assertIs(sys.getprofile(),callback)
        finally:sys.setprofile(None)
        path=self.bundle();_,spec,events=inspect(path)
        tracemalloc.start()
        try:
            with self.assertRaises(ReplayError):run_sample(path,spec,events,1,'resume',allocation=True)
            self.assertTrue(tracemalloc.is_tracing())
        finally:tracemalloc.stop()

    def test_summary_excludes_non_equivalent_historical_and_empty_blockers(self):
        path=self.bundle();report=profile_spec(path,self.root/'result',modes=('resume',))
        report['inspection']['purpose']='historical_replay'
        write_json(self.root/'historical.json',report)
        result=summarize([self.root/'historical.json'],self.root/'summary')
        self.assertEqual(result['groups'],[])
        self.assertEqual(len(result['excluded']),1)
        self.assertTrue((self.root/'summary/summary.csv').is_file())

    def test_recorded_engine_positive_full_manifest_and_independent_pair(self):
        from pipeline_v2.experiments.cm4_p11_context_profiling.fixture import construct
        from pipeline_v2.experiments.cm4_p11_context_profiling.replay import TokenCounter, materialize
        from pipeline_v2.tests.test_m6_adaptive import Tools
        path = self.bundle()
        _,spec,events = inspect(path)
        scratch = self.root/'source-session'
        materialize(path,spec,events,1,scratch)
        counter = TokenCounter(spec['counter'])
        values = {}
        def count(body):
            result = counter(body)
            from hashlib import sha256
            values[sha256(body).hexdigest()] = result
            return result
        engine = construct(spec,scratch/'session',count)
        prepared = engine.prepare(admit=True)
        historical_events = engine.events()
        root = path.parent
        write_json(root/'events.json',historical_events)
        write_json(root/'expected.json',prepared['manifest'])
        tools = Tools()
        def excerpt(record):
            return {'__type__':'excerpt','value':{k:v for k,v in record.items() if k!='ref'}}
        header = historical_events[0]
        initial = header['initial_result']
        typed_initial = {'__type__':'tool_result','value':{
            'observation':initial['observation'], 'excerpts':[excerpt(r) for r in initial['excerpts']],
            'candidates':initial['candidates'],'source_requests':initial['source_requests']}}
        recorded_tools = {'__type__':'recorded_object','attributes':{
            'fingerprint':tools.fingerprint,'query_paragraphs':list(tools.query_paragraphs)},
            'methods':{'expand_source':{},'open_query':{},'verify_source':{
                fingerprint({'args':[row.case_id,row.source_hash],'kwargs':{}}):True for row in (tools.a,tools.b)}}}
        spec.update(adapter='recorded_engine',purpose='synthetic_fixture',counter={'mode':'recorded','values':values},
            constructor={'identity':header['config']['identity'],'tools':recorded_tools,
                'config':header['config']['m6']['config'],'initial_observation':typed_initial,
                'query_excerpt':excerpt(header['full_query']),'execution_mode':'offline',
                'counter_binding':'fixture-count-v1'},
            raw_sources={tools.a.case_id:'query.txt',tools.b.case_id:'candidate.txt'})
        (root/'query.txt').write_text(tools.a.text,encoding='utf8')
        (root/'candidate.txt').write_text(tools.b.text,encoding='utf8')
        spec['artifacts']={name:digest(root/name) for name in ('events.json','expected.json','query.txt','candidate.txt')}
        spec['boundaries']=[{'prefix':1,'prefix_sha256':fingerprint(historical_events[:1]),
            'position':'immediately_before_prepare','phase':'query','mode':'query',
            'proof':{'kind':'next_admission','event_sha256':fingerprint(historical_events[1]),'manifest':'expected.json'}}]
        write_json(path,spec)
        inspection,_,_ = inspect(path)
        self.assertEqual(inspection['status'],'READY',inspection)
        report = profile_spec(path,self.root/'recorded-result',modes=('resume',),admit=True,allocation=True)
        self.assertEqual(report['status'],'PASS',report['blockers'])
        sample = report['samples'][0]
        self.assertEqual(sample['baseline']['status'],'ready')
        self.assertTrue(all(sample['baseline']['historical_output_comparison'].values()))
        self.assertEqual(sample['parity']['status'],'PASS')
        # A known counter miss cannot silently fall back to a synthetic tokenizer.
        spec['counter']['values']={}
        write_json(path,spec)
        blocked = profile_spec(path,self.root/'recorded-missing-token',modes=('resume',),admit=True)
        self.assertEqual(blocked['status'],'BLOCKED')
        self.assertFalse(blocked['samples'][0]['historical_equivalent'])

    def test_sqlite_unbound_wal_or_journal_is_rejected(self):
        path=self.root/'source.sqlite3'
        with closing(sqlite3.connect(path)) as db:
            db.execute('CREATE TABLE events(seq INTEGER PRIMARY KEY, record BLOB NOT NULL)')
            db.commit()
        for suffix in ('-wal','-journal'):
            sidecar=Path(str(path)+suffix);sidecar.write_bytes(b'unbound')
            with self.assertRaises(ReplayError):load_events(path)
            sidecar.unlink()

    def test_invalid_top_level_and_counter_types_fail_fast_structured(self):
        path = self.bundle()
        original = json.loads(path.read_bytes())
        for index, value in enumerate(([], {**original, 'counter': []})):
            write_json(path, value)
            result, _, _ = inspect(path)
            self.assertEqual(result['status'], 'BLOCKED')
            self.assertTrue(any('Schema violation' in reason for reason in result['input_reasons']))
            report = profile_spec(path, self.root / ('invalid-types-' + str(index)))
            self.assertEqual(report['status'], 'BLOCKED')
            self.assertEqual(report['samples'], [])
            self.assertTrue((self.root / ('invalid-types-' + str(index)) / 'report.json').is_file())

    def test_recorded_adapter_missing_constructor_is_blocked(self):
        path=self.bundle();spec=json.loads(path.read_bytes());spec['adapter']='recorded_engine';spec['purpose']='historical_replay'
        spec['counter']={'mode':'recorded','values':{}}
        write_json(path,spec)
        result,_,_=inspect(path)
        self.assertEqual(result['status'],'BLOCKED')
        self.assertIn('recorded_engine requires constructor object',result['input_reasons'])

if __name__=='__main__':unittest.main()
