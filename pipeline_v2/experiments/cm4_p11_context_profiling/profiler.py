"""Call tree accounting using wall and process CPU clocks, including nested C calls."""
from collections import defaultdict
from contextlib import contextmanager
from pathlib import Path
from time import perf_counter_ns, process_time_ns
import sys

UNKNOWN = 'UNKNOWN'

def category(filename, name):
    path = filename.replace('\\', '/')
    if path.endswith('/copy.py'): return 'deepcopy'
    if path.endswith('/query_review.py'): return 'query_review.' + name if name in ('active', 'queries') else 'query_review.other'
    if path.endswith('/runtime_snapshot.py'): return 'runtime_sync' if name in ('sync', 'call', 'operation') else 'runtime_projection'
    if path.endswith('/ledger.py'): return 'ledger'
    if 'token' in name.lower() or 'tokeniz' in path.lower() or 'count_prompt' in name: return 'tokenization'
    if path.endswith('/payload_planning.py'): return 'cache'
    if 'evidence' in path or name in ('verify', '_verify', 'verify_sources_fresh'): return 'evidence_permissions'
    if name == 'context': return 'Engine.context'
    if 'fit' in name or name == '_pack_payload': return 'fitting'
    if name in ('_catalog', 'catalog', '_registry'): return 'menu'
    if 'payload' in name or 'compile_view' in name: return 'payload'
    if 'valid' in name or 'schema' in path: return 'validation'
    if name in ('_write', 'append', 'write_once'): return 'admission'
    return 'other'

class CallProfiler:
    """Inclusive rows overlap; exclusive rows partition the measured root interval.

    Callback bookkeeping is charged to surrounding intervals. Baseline pairing,
    rather than subtraction of an invented per-call cost, measures its overhead.
    """
    def __init__(self):
        self.stack = []
        self.rows = defaultdict(lambda: {'calls': 0, 'wall_inclusive_ns': 0, 'wall_exclusive_ns': 0,
                                        'cpu_inclusive_ns': 0, 'cpu_exclusive_ns': 0})
        self.event_visits = 0
        self.query_event_visits = 0
        self.event_iterations = 0
        self.event_reverse_visits = 0
        self.event_index_reads = 0
        self.event_slice_rows = 0
        self.query_fast_path_calls = 0
        self.query_fallback_calls = 0
        self.deepcopy_top_level = 0
        self.deepcopy_visits = 0
        self.old = None

    def _callback(self, frame, event, arg):
        if event not in ('call', 'return', 'c_call', 'c_return', 'c_exception'):
            return
        now, cpu = perf_counter_ns(), process_time_ns()
        if event in ('call', 'c_call'):
            if event == 'call':
                code = frame.f_code
                key = (code.co_filename, code.co_firstlineno, code.co_name)
                if key[0].replace('\\', '/').endswith('/copy.py') and key[2] == 'deepcopy':
                    self.deepcopy_visits += 1
                    if not any(x[0][2] == 'deepcopy' and x[0][0] == key[0] for x in self.stack):
                        self.deepcopy_top_level += 1
                if key[0].replace('\\', '/').endswith('/query_review.py') and key[2] == 'queries':
                    if getattr(frame.f_locals.get('events'), 'runtime', None) is None:
                        self.query_fallback_calls += 1
                    else:
                        self.query_fast_path_calls += 1
            else:
                key = ('<built-in>', 0, getattr(arg, '__qualname__', getattr(arg, '__name__', str(type(arg)))))
            self.stack.append([key, now, cpu, 0, 0])
        elif self.stack:
            key, wall, started_cpu, child_wall, child_cpu = self.stack.pop()
            wall, cpu = now - wall, cpu - started_cpu
            row = self.rows[key]
            row['calls'] += 1
            row['wall_inclusive_ns'] += wall
            row['cpu_inclusive_ns'] += cpu
            row['wall_exclusive_ns'] += max(0, wall - child_wall)
            row['cpu_exclusive_ns'] += max(0, cpu - child_cpu)
            if self.stack:
                self.stack[-1][3] += wall
                self.stack[-1][4] += cpu

    def __enter__(self):
        self.old = sys.getprofile()
        if self.old is not None:
            raise RuntimeError('Existing profiler hook; refuse to replace it')
        # Enable last so __enter__ does not create an unmatched return frame.
        sys.setprofile(self._callback)
        return self

    def __exit__(self, *exc):
        sys.setprofile(self.old)
        self.stack.clear()

    def report(self, wall_ns, cpu_ns):
        rows = []
        totals = defaultdict(lambda: {'calls': 0, 'wall_exclusive_ns': 0, 'cpu_exclusive_ns': 0})
        for (file, line, name), values in self.rows.items():
            # Profile only application work; profiler callbacks are not recursively profiled.
            label = category(file, name)
            row = {'file': file, 'line': line, 'function': name, 'category': label, **values}
            rows.append(row)
            for key in totals[label]: totals[label][key] += values[key]
        accounted_wall = sum(r['wall_exclusive_ns'] for r in rows)
        accounted_cpu = sum(r['cpu_exclusive_ns'] for r in rows)
        return {'functions': sorted(rows, key=lambda r: -r['wall_exclusive_ns']),
                'categories_exclusive': dict(totals),
                'wall_unallocated_ns': wall_ns - accounted_wall,
                'cpu_unallocated_ns': cpu_ns - accounted_cpu,
                'accounting': 'exclusive partitions; never sum inclusive times; signed residual exposes clock/hook boundary error',
                'event_rows_actually_yielded': self.event_visits,
                'query_event_rows_actually_yielded': self.query_event_visits,
                'event_iteration_calls': self.event_iterations,
                'event_reverse_rows_actually_yielded': self.event_reverse_visits,
                'event_index_reads': self.event_index_reads,
                'event_slice_rows_read': self.event_slice_rows,
                'query_runtime_fast_path_calls': self.query_fast_path_calls,
                'query_fallback_calls': self.query_fallback_calls,
                'deepcopy_top_level_calls': self.deepcopy_top_level,
                'deepcopy_object_visits_including_memo_hits': self.deepcopy_visits,
                'deepcopy_unique_allocated_objects': UNKNOWN,
                'deepcopy_serialized_bytes': UNKNOWN}

@contextmanager
def event_counters(profiler):
    """Count yields, preserving EventLog identity/runtime and query fast path."""
    from pipeline_v2.experiments.context_manager_v2.runtime_snapshot import EventLog
    from pipeline_v2.experiments.context_manager_v2 import query_review
    owned = {name: EventLog.__dict__.get(name) for name in ('__iter__', '__reversed__', '__getitem__')}
    old_iter = EventLog.__iter__
    old_reverse = EventLog.__reversed__
    old_getitem = EventLog.__getitem__
    old_queries = query_review.queries
    def iterate(events):
        profiler.event_iterations += 1
        for event in old_iter(events):
            profiler.event_visits += 1
            yield event
    def reverse(events):
        profiler.event_iterations += 1
        for event in old_reverse(events):
            profiler.event_reverse_visits += 1
            yield event
    def getitem(events, key):
        value = old_getitem(events, key)
        if isinstance(key, slice): profiler.event_slice_rows += len(value)
        else: profiler.event_index_reads += 1
        return value
    class CountedEvents:
        def __init__(self, value): self.value = value
        def __getattr__(self, key): return getattr(self.value, key)
        def __iter__(self):
            for event in self.value:
                profiler.query_event_visits += 1
                yield event
    def queries(events, context):
        return old_queries(CountedEvents(events), context)
    EventLog.__iter__, EventLog.__reversed__, EventLog.__getitem__, query_review.queries = iterate, reverse, getitem, queries
    try:
        yield
    finally:
        query_review.queries = old_queries
        for name, value in owned.items():
            if value is None: delattr(EventLog, name)
            else: setattr(EventLog, name, value)
