"""Opt-in process-local writer registry for cloud checkpoint consistent cuts.

No active registry means legacy behavior. The worker is single-owner; mutation
locks cover correctness writes, while telemetry is deliberately unregistered.
"""
from contextlib import contextmanager
from functools import wraps
from pathlib import Path
from threading import RLock
import sys

_active=None
_lock=RLock()


def mutation(function):
    @wraps(function)
    def wrapped(*args,**kwargs):
        with _lock:
            try:return function(*args,**kwargs)
            except BaseException:
                if _active is not None:_active.failed=True
                raise
    return wrapped


class Registry:
    def __init__(self,roots,*,excluded=()):
        self.roots={label:Path(path).resolve()for label,path in roots.items()}
        self.excluded=tuple(excluded)
        self.files=set();self.databases=set();self.stores={};self.failed=False

    def relative(self,path):
        path=Path(path)
        if path.is_symlink():raise ValueError('Tracked path is a symlink')
        resolved=path.resolve()
        for label,root in self.roots.items():
            if resolved.is_relative_to(root):
                name=label+'/'+resolved.relative_to(root).as_posix()
                if any(name==prefix or name.startswith(prefix+'/')for prefix in self.excluded):
                    raise ValueError('Attempt to mutate immutable checkpoint reference')
                return name
        return None  # Reads/writes of immutable bundled historical caches.

    def file(self,path,*,replace=False):
        name=self.relative(path)
        if name:
            if name.endswith(('.sqlite3','.db')):raise ValueError('SQL store registered as ordinary file')
            self.files.add((name,bool(replace)))

    def database(self,path):
        name=self.relative(path)
        if not name:return
        if name=='work/native/session/events.sqlite3':
            self.stores[name]={'path':name,'table':'events','id_column':'seq','payload_column':'record'}
        elif name=='work/native/embedding_events.sqlite3':
            self.stores[name]={'path':name,'table':'events','id_column':'id','payload_column':'body'}
        else:self.databases.add(name)

    @contextmanager
    def barrier(self):
        with _lock:
            if self.failed:raise RuntimeError('Writer registry poisoned after failed checkpoint')
            changes={'files':[{'path':n,'replace':r}for n,r in sorted(self.files)],
                'databases':sorted(self.databases),'stores':list(self.stores.values()),'writer_quiescent':True}
            try:
                yield changes
            except BaseException:
                self.failed=True;raise
            else:
                self.files.clear();self.databases.clear()


@contextmanager
def activate(registry):
    global _active
    with _lock:
        if _active is not None:raise RuntimeError('Checkpoint writer registry already active')
        _active=registry
    # This module's source is pinned in paid historical helper bindings. Wrap
    # its writer only for this isolated worker rather than changing old pins.
    from pipeline_v2.experiments.cm4_modal_runtime.compute import storage
    original=storage.write
    @mutation
    def tracked_storage(path,value):
        result=original(path,value)
        file_written(path);file_written(Path(path).with_name(Path(path).name+'.sha256'))
        return result
    storage.write=tracked_storage
    from pipeline_v2.retrieval import common,cache
    from pipeline_v2.m6_hybrid import EmbeddingJournal
    from pipeline_v2 import retrieval_diagnostics
    original_json=common.write_json;method_changes=[]
    @mutation
    def tracked_json(path,value,replace=False):
        result=original_json(path,value,replace=replace)
        file_written(path,replace=replace);return result
    def aliases(before,after):
        for name,module in list(sys.modules.items()):
            if name=='pipeline_v2'or name.startswith('pipeline_v2.'):
                for key,value in list(vars(module).items()):
                    if value is before:setattr(module,key,after)
    aliases(original_json,tracked_json)
    original_capture=retrieval_diagnostics.capture
    @mutation
    @wraps(original_capture)
    def tracked_capture(run_dir,**kwargs):
        value=original_capture(run_dir,**kwargs)
        file_written(Path(run_dir)/value['diagnostic_path'])
        return value
    aliases(original_capture,tracked_capture)
    def wrap_db(cls,name,field,vector=False):
        original_method=getattr(cls,name)
        @mutation
        @wraps(original_method)
        def method(instance,*args,**kwargs):
            result=original_method(instance,*args,**kwargs)
            database_written(getattr(instance,field))
            if vector:
                base=instance._base(args[0]if args else kwargs['ids'])
                if base.with_suffix('.npz').exists():file_written(base.with_suffix('.npz'))
            return result
        method_changes.append((cls,name,original_method));setattr(cls,name,method)
    for name in ('__init__','begin','finish'):wrap_db(cache.Cache,name,'db')
    wrap_db(cache.Cache,'commit_batch','db',vector=True)
    for name in ('append','start_operation','reserve'):wrap_db(EmbeddingJournal,name,'path')
    try:yield registry
    finally:
        with _lock:
            for cls,name,method in reversed(method_changes):setattr(cls,name,method)
            aliases(tracked_json,original_json)
            aliases(tracked_capture,original_capture)
            storage.write=original
            _active=None


def file_written(path,*,replace=False):
    if _active is not None:_active.file(path,replace=replace)


def database_written(path_or_connection):
    if _active is None:return
    if hasattr(path_or_connection,'execute'):
        rows=path_or_connection.execute('PRAGMA database_list').fetchall()
        path=next(row[2]for row in rows if row[1]=='main')
    else:path=path_or_connection
    _active.database(path)
