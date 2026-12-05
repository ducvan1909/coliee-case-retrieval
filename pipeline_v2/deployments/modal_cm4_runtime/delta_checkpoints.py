"""Sealed base + logical SQLite tails and registered artifact deltas.

Single-owner only. Correctness writers must be paused for write(); unknown
commit outcomes poison this writer. V1 snapshots remain immutable/readable.
"""
import base64
from contextlib import closing
from copy import deepcopy
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import sqlite3
from functools import wraps
from tempfile import TemporaryDirectory
from time import perf_counter

from .checkpoints import Checkpoints,safe_relative,digest,encode,LOCK_NAMES,APPEND_ONLY_TELEMETRY

VERSION='cm4-cloud-checkpoint-delta-v1'
KNOWN_STORES={'work/native/session/events.sqlite3':('events','seq','record'),
    'work/native/embedding_events.sqlite3':('events','id','body')}


def phase(name):
    def decorate(function):
        @wraps(function)
        def measured(self,*args,**kwargs):
            started=perf_counter()
            try:return function(self,*args,**kwargs)
            finally:
                key=name+'_seconds';self.last_stats[key]=self.last_stats.get(key,0)+perf_counter()-started
        return measured
    return decorate


def contained(root,name):
    safe_relative(name);root=Path(root).resolve();path=root/name
    if path.is_symlink()or not path.resolve().is_relative_to(root):raise ValueError('Checkpoint path escapes root')
    for parent in path.parents:
        if parent==root:break
        if parent.is_symlink():raise ValueError('Checkpoint symlink ancestor')
    return path


def _pack(value):
    if isinstance(value,bytes):return {'bytes':base64.b64encode(value).decode('ascii')}
    if isinstance(value,str):return {'text':value}
    raise ValueError('Append store payload must be bytes or text')


def _unpack(value):
    if set(value)=={'bytes'}:return base64.b64decode(value['bytes'],validate=True)
    if set(value)=={'text'}and isinstance(value['text'],str):return value['text']
    raise ValueError('Invalid SQL tail payload')


class DeltaCheckpoints:
    def __init__(self,destination,roots,commit,binding,*,immutable_references=()):
        self.destination=Path(destination);self.roots={k:Path(v).resolve()for k,v in roots.items()}
        if self.destination.is_symlink()or any(Path(v).is_symlink()for v in roots.values()):raise ValueError('Symlink roots forbidden')
        for label in self.roots:
            safe_relative(label)
            if '/'in label:raise ValueError('Root name must be single component')
        self.commit=commit;self.binding=deepcopy(binding);self.refs=deepcopy(list(immutable_references))
        self.failed=False;self.head=None;self.state={'files':{},'stores':{}};self._loaded=False
        self.stats={};self.last_stats={}

    def _path(self,name):
        p=safe_relative(name)
        if len(p.parts)<2 or p.parts[0]not in self.roots:raise ValueError('Unknown mutable root')
        return contained(self.roots[p.parts[0]],'/'.join(p.parts[1:]))

    def _excluded(self,name):
        return (name in APPEND_ONLY_TELEMETRY or any(name==r['target_prefix']or name.startswith(r['target_prefix']+'/')for r in self.refs))

    @phase('blob_persist')
    def _blob(self,raw):
        h=sha256(raw).hexdigest();path=self.destination/'blobs'/h
        path.parent.mkdir(parents=True,exist_ok=True)
        if not path.exists():
            with path.open('xb')as stream:stream.write(raw)
            self.last_stats['blob_bytes_written']+=len(raw)
        elif path.is_symlink()or path.stat().st_size!=len(raw)or digest(path)!=h:raise ValueError('Corrupt existing blob')
        self.last_stats['bytes_read']+=len(raw)
        return {'sha256':h,'bytes':len(raw)}

    def _read_blob(self,record):
        if (not isinstance(record,dict)or set(record)!={'sha256','bytes'}or not isinstance(record['sha256'],str)
                or len(record['sha256'])!=64 or any(c not in '0123456789abcdef'for c in record['sha256'])
                or type(record['bytes'])is not int or record['bytes']<0):raise ValueError('Invalid blob descriptor')
        path=contained(self.destination/'blobs',record['sha256']);raw=path.read_bytes()
        if len(raw)!=record['bytes']or sha256(raw).hexdigest()!=record['sha256']:raise ValueError('Checkpoint blob differs')
        return raw

    @phase('artifact_or_snapshot')
    def _file(self,name,*,database=False):
        path=self._path(name)
        if self._excluded(name):raise ValueError('Immutable/telemetry path registered as active state')
        before=path.stat()
        if database:
            with TemporaryDirectory(prefix='cm4-delta-db-')as directory:
                target=Path(directory)/'backup.sqlite3'
                with closing(sqlite3.connect(path.as_uri()+'?mode=ro',uri=True))as src,closing(sqlite3.connect(target))as dst:src.backup(dst)
                raw=target.read_bytes()
            self.last_stats['sqlite_backup_bytes']+=len(raw)
        else:
            raw=path.read_bytes();after=path.stat()
            if (before.st_size,before.st_mtime_ns)!=(after.st_size,after.st_mtime_ns):raise ValueError('Artifact changed during checkpoint')
        return self._blob(raw)

    @phase('sql_export')
    def _store(self,name,cursor=None):
        if name not in KNOWN_STORES:raise ValueError('Unregistered append store schema')
        table,key,column=KNOWN_STORES[name];path=self._path(name)
        with closing(sqlite3.connect(path.as_uri()+'?mode=ro',uri=True))as db:
            db.execute('BEGIN')
            schema=db.execute("SELECT type,name,sql FROM sqlite_master WHERE sql IS NOT NULL AND name NOT LIKE 'sqlite_%' ORDER BY type,name").fetchall()
            schema_hash=sha256(encode(schema)).hexdigest()
            high=db.execute(f'SELECT COALESCE(MAX({key}),0) FROM {table}').fetchone()[0]
            anchor=db.execute(f'SELECT {column} FROM {table} WHERE {key}=?',(high,)).fetchone()
            anchor_hash=sha256(encode(_pack(anchor[0]))).hexdigest()if anchor else None
            if cursor is None:
                count=db.execute(f'SELECT COUNT(*) FROM {table}').fetchone()[0]
                if count!=high:raise ValueError('Append store has missing base sequence')
                return {'last':high,'rows':count,'schema_sha256':schema_hash,'table':table,'id_column':key,'payload_column':column,
                    'tail_anchor_sha256':anchor_hash}
            old_anchor=db.execute(f'SELECT {column} FROM {table} WHERE {key}=?',(cursor['last'],)).fetchone()
            old_hash=sha256(encode(_pack(old_anchor[0]))).hexdigest()if old_anchor else None
            if schema_hash!=cursor['schema_sha256']or high<cursor['last']or old_hash!=cursor['tail_anchor_sha256']:
                raise ValueError('Append-only SQL schema/count/head changed')
            rows=db.execute(f'SELECT {key},{column} FROM {table} WHERE {key}>? ORDER BY {key}',(cursor['last'],)).fetchall()
            if [r[0]for r in rows]!=list(range(cursor['last']+1,high+1)):raise ValueError('SQL tail has missing sequence')
            return rows,{**cursor,'last':high,'rows':high,'tail_anchor_sha256':anchor_hash}

    def _scan(self):
        self.last_stats['full_scans']+=1
        for label,root in self.roots.items():
            if not root.exists():continue
            for directory,dirs,files in os.walk(root):
                relative=Path(directory).relative_to(root).as_posix()
                prefix=label+('/'+relative if relative!='.'else'')
                keep=[]
                for name in sorted(dirs):
                    child=Path(directory)/name;full=prefix+'/'+name
                    if child.is_symlink():raise ValueError('Symlink state directory')
                    if not self._excluded(full):keep.append(name)
                dirs[:]=keep
                for name in sorted(files):
                    full=prefix+'/'+name
                    if name in LOCK_NAMES or name.endswith(('-wal','-shm','-journal'))or self._excluded(full):continue
                    yield full

    def _validate_refs(self,*,restore=False):
        targets=[]
        for ref in self.refs:
            if set(ref)!={'target_prefix','checkpoint_path','generation_sha256','source_prefix'}:raise ValueError('Invalid immutable reference')
            target=ref['target_prefix'];self._path(target);safe_relative(ref['source_prefix'])
            if any(target==p or target.startswith(p+'/')or p.startswith(target+'/')for p in targets):raise ValueError('Overlapping immutable references')
            targets.append(target)
            origin=Path(ref['checkpoint_path']);gen=origin/'generations'
            matches=[]
            for path in gen.glob('*.json'):
                if path.is_symlink():raise ValueError('Parent checkpoint symlink')
                if digest(path)==ref['generation_sha256']:matches.append(path)
            if len(matches)!=1:raise ValueError('Pinned immutable parent generation unavailable')
            path=matches[0];raw=path.read_bytes()
            if path.with_suffix('.sha256').read_text().strip()!=ref['generation_sha256']:raise ValueError('Parent seal differs')
            meta=json.loads(raw)
            if meta['version']!='cm4-cloud-checkpoint-v1':raise ValueError('Parent reference requires V1 sealed base')
            source=ref['source_prefix'];found=False
            for name,record in meta['files'].items():
                if name!=source and not name.startswith(source+'/'):continue
                found=True;blob=contained(origin/'blobs',record['sha256'])
                if blob.stat().st_size!=record['bytes']or digest(blob)!=record['sha256']:raise ValueError('Parent content differs')
                target_name=target+name[len(source):]
                if restore:
                    dst=self._path(target_name);dst.parent.mkdir(parents=True,exist_ok=True)
                    with blob.open('rb')as src,dst.open('xb')as out:shutil.copyfileobj(src,out)
            if not found:raise ValueError('Empty parent reference')

    def _chain(self):
        folder=self.destination/'generations'
        if self.destination.is_symlink()or folder.is_symlink():raise ValueError('Checkpoint metadata symlink')
        paths=sorted(folder.glob('*.json'))
        # A seal-only or unsealed latest file is never silently ignored.
        if {p.stem for p in folder.glob('*.sha256')}!={p.stem for p in paths}:raise ValueError('Incomplete checkpoint publication')
        result=[];previous=None
        for index,path in enumerate(paths,1):
            raw=path.read_bytes();h=sha256(raw).hexdigest()
            if (int(path.stem)!=index or path.with_suffix('.sha256').read_text().strip()!=h):raise ValueError('Checkpoint sequence/seal differs')
            value=json.loads(raw)
            if value['version']!=VERSION or value['ordinal']!=index or value['binding']!=self.binding or value['parent_sha256']!=previous:
                raise ValueError('Checkpoint parent/binding differs')
            if index==1:
                if value['kind']!='base':raise ValueError('Missing initial base')
                self.refs=deepcopy(value['immutable_references'])
            elif value.get('immutable_references')!=self.refs:raise ValueError('Immutable parent references changed')
            result.append((value,h));previous=h
        return result

    def latest(self):
        state={'files':{},'stores':{}};chain=self._chain()
        for value,h in chain:
            if value['kind']=='base':state={'files':deepcopy(value['files']),'stores':deepcopy(value['stores'])}
            elif value['kind']=='delta':
                for name,record in value['files'].items():state['files'][name]=deepcopy(record)
                for name,record in value['store_snapshots'].items():state['stores'][name]=deepcopy(record)
                for name,tail in value['tails'].items():
                    before=state['stores'][name]
                    if tail['from']!=before['last']or tail['cursor']['schema_sha256']!=before['schema_sha256']:raise ValueError('SQL cursor chain differs')
                    rows=json.loads(self._read_blob(tail['blob']))
                    if [r[0]for r in rows]!=list(range(tail['from']+1,tail['cursor']['last']+1)):raise ValueError('Missing/truncated SQL tail')
                    for _,payload in rows:_unpack(payload)
                    state['stores'][name]=deepcopy(tail['cursor'])
            else:raise ValueError('Unknown checkpoint kind')
            for name,record in value['files'].items():self._path(name);self._read_blob(record)
            for name in value.get('stores',{}):self._path(name)
            for name,snap in value.get('store_snapshots',{}).items():
                if name not in value['files']:raise ValueError('SQL snapshot file missing')
            self.head={'ordinal':value['ordinal'],'sha256':h}
        if chain:self._validate_refs()
        self.state=state;self._loaded=True
        return None if not chain else {**deepcopy(chain[-1][0]),'sha256':chain[-1][1],'materialized':deepcopy(state)}

    def recover_interrupted_publication(self,restart_proof):
        """Preserve only a final JSON-without-seal after verified writer death.

        Default latest/restore remain strict. The service must authenticate the
        same input and attest the immediately preceding task before this call.
        Sealed corruption, gaps and seal-only loss are never repaired here.
        """
        from pipeline_v2.experiments.cm4_modal_runtime.worker_restart import VERSION as RESTART_VERSION,validate_identity
        if not isinstance(restart_proof,dict)or restart_proof.get('version')!=RESTART_VERSION:
            raise ValueError('Explicit authenticated restart proof required')
        validate_identity(restart_proof.get('identity'))
        if restart_proof.get('previous_writer_terminal')is not True:
            raise ValueError('Previous writer terminal proof required')
        previous_task=restart_proof.get('previous_task',{})
        if (restart_proof.get('binding')!=self.binding or not isinstance(previous_task,dict)
                or not previous_task.get('task_id') or previous_task['task_id']==restart_proof['identity']['task_id']
                or type(previous_task.get('finished_at'))not in(int,float)or previous_task['finished_at']<=0
                or previous_task.get('status')not in ('GENERIC_STATUS_TERMINATED','GENERIC_STATUS_SUCCESS',
                    'GENERIC_STATUS_FAILURE','GENERIC_STATUS_TIMEOUT')):
            raise ValueError('Restart predecessor/binding proof differs')
        folder=self.destination/'generations'
        archive=self.destination/'interrupted-publications'
        if (self.destination.is_symlink()or folder.is_symlink()or archive.is_symlink()
                or not folder.resolve().is_relative_to(self.destination.resolve())
                or not archive.resolve().is_relative_to(self.destination.resolve())):
            raise ValueError('Checkpoint recovery directory symlink or escape')
        jsons={p.stem:p for p in folder.glob('*.json')};seals={p.stem:p for p in folder.glob('*.sha256')}
        if jsons.keys()==seals.keys():return self.latest()
        orphans=set(jsons)-set(seals)
        if set(seals)-set(jsons)or len(orphans)!=1:raise ValueError('Not a single interrupted trailing publication')
        orphan=next(iter(orphans));paired=sorted(seals)
        if (not orphan.isdigit() or orphan!=f'{len(paired)+1:020d}'
                or paired!=[f'{i:020d}'for i in range(1,len(paired)+1)]):
            raise ValueError('Interrupted publication is not a contiguous trailing JSON')
        previous=None
        for index,name in enumerate(paired,1):
            path=jsons[name]
            if path.is_symlink()or seals[name].is_symlink():raise ValueError('Checkpoint metadata symlink')
            raw=path.read_bytes();value=json.loads(raw);h=sha256(raw).hexdigest()
            if (seals[name].read_text().strip()!=h or value.get('version')!=VERSION
                    or value.get('ordinal')!=index or value.get('binding')!=self.binding
                    or value.get('parent_sha256')!=previous):
                raise ValueError('Sealed prefix corrupted; cannot quarantine its tail')
            previous=h
        path=jsons[orphan]
        if path.is_symlink():raise ValueError('Checkpoint metadata symlink')
        raw=path.read_bytes();h=sha256(raw).hexdigest()
        try:value=json.loads(raw)
        except (ValueError,UnicodeError):value=None
        if value is not None and (not isinstance(value,dict)or value.get('binding')!=self.binding
                or value.get('ordinal')!=len(paired)+1 or value.get('parent_sha256')!=previous):
            raise ValueError('Foreign interrupted publication')
        evidence=archive/(orphan+'-'+h)
        if evidence.is_symlink()or not evidence.resolve().is_relative_to(archive.resolve()):
            raise ValueError('Interrupted forensic directory symlink or escape')
        evidence.mkdir(parents=True,exist_ok=True)
        saved=evidence/path.name
        if saved.is_symlink():raise ValueError('Interrupted forensic file symlink')
        if saved.exists():
            if saved.read_bytes()!=raw:raise ValueError('Interrupted forensic bytes changed')
        else:
            with saved.open('xb')as stream:stream.write(raw)
        marker=evidence/'proof.json'
        if marker.is_symlink():raise ValueError('Interrupted forensic proof symlink')
        proof={'version':RESTART_VERSION,'binding':self.binding,'unsealed_sha256':h,
            'unsealed_bytes':len(raw),'previous_sealed_sha256':previous,'restart':restart_proof}
        if marker.exists():
            prior=json.loads(marker.read_bytes())
            if any(prior.get(k)!=proof[k]for k in ('version','binding','unsealed_sha256',
                    'unsealed_bytes','previous_sealed_sha256')):
                raise ValueError('Interrupted forensic proof changed')
            if prior!=proof:
                # A second preemption can occur after forensic commit but
                # before active-tail removal. Preserve the first proof and
                # append this authenticated takeover without overwriting it.
                reentry=evidence/('reentry-'+restart_proof['identity']['task_id']+'.json')
                if reentry.is_symlink():raise ValueError('Interrupted reentry proof symlink')
                if reentry.exists():
                    if json.loads(reentry.read_bytes())!=proof:raise ValueError('Forensic reentry differs')
                else:
                    with reentry.open('x',encoding='utf-8')as stream:json.dump(proof,stream,sort_keys=True)
        else:
            with marker.open('x',encoding='utf-8')as stream:json.dump(proof,stream,sort_keys=True)
        self.commit()  # forensic bytes are durable before removal from active chain
        path.unlink()
        self.commit()
        self._loaded=False;self.head=None
        return self.latest()

    def write(self,reason,changes=None):
        if self.failed:raise RuntimeError('Delta checkpoint poisoned after uncertain/failed publication')
        started=perf_counter();self.last_stats={'bytes_read':0,'blob_bytes_written':0,'sqlite_backup_bytes':0,'tail_rows':0,'full_scans':0}
        try:
            if not self._loaded:self.latest()
            is_base=self.head is None
            if not is_base and (not isinstance(changes,dict)or changes.get('writer_quiescent')is not True):
                raise ValueError('Explicit registered changes and consistent-cut barrier required')
            value={'version':VERSION,'ordinal':1 if is_base else self.head['ordinal']+1,'binding':self.binding,
                'parent_sha256':None if is_base else self.head['sha256'],'reason':str(reason)[:240],
                'kind':'base'if is_base else'delta','immutable_references':self.refs,'files':{},'stores':{},'store_snapshots':{},'tails':{}}
            # Descriptors are immutable; don't deepcopy historical payloads.
            newstate={'files':dict(self.state['files']),'stores':dict(self.state['stores'])}
            if is_base:
                self._validate_refs()
                for name in self._scan():
                    record=self._file(name,database=name.endswith(('.sqlite3','.db')))
                    value['files'][name]=record;newstate['files'][name]=record
                    if name in KNOWN_STORES:
                        cursor=self._store(name);value['stores'][name]=cursor;newstate['stores'][name]=cursor
            else:
                if set(changes)-{'files','databases','stores','writer_quiescent'}:raise ValueError('Unknown registry fields')
                for item in changes.get('files',[]):
                    item={'path':item,'replace':False}if isinstance(item,str)else item
                    if set(item)!={'path','replace'}or type(item['replace'])is not bool:raise ValueError('Invalid registered artifact')
                    name=item['path'];record=self._file(name)
                    if name in newstate['files']and record!=newstate['files'][name]and not item['replace']:raise ValueError('Registered immutable artifact changed')
                    value['files'][name]=record;newstate['files'][name]=record
                for name in changes.get('databases',[]):
                    if name in KNOWN_STORES:raise ValueError('Append store may not use full-backup fallback')
                    record=self._file(name,database=True);value['files'][name]=record;newstate['files'][name]=record
                descriptors={d['path']:d for d in changes.get('stores',[])}
                for name,d in descriptors.items():
                    if name not in KNOWN_STORES or d!={'path':name,'table':KNOWN_STORES[name][0],'id_column':KNOWN_STORES[name][1],'payload_column':KNOWN_STORES[name][2]}:
                        raise ValueError('Append store registry schema differs')
                    if name not in newstate['stores']:
                        record=self._file(name,database=True);cursor=self._store(name)
                        value['files'][name]=record;newstate['files'][name]=record
                        value['store_snapshots'][name]=cursor;newstate['stores'][name]=cursor
                for name,cursor in list(newstate['stores'].items()):
                    rows,newcursor=self._store(name,cursor)
                    if rows:
                        raw=encode([[key,_pack(payload)]for key,payload in rows]);self.last_stats['tail_rows']+=len(rows)
                        value['tails'][name]={'from':cursor['last'],'cursor':newcursor,'blob':self._blob(raw)}
                        newstate['stores'][name]=newcursor
            self.destination.mkdir(parents=True,exist_ok=True);folder=self.destination/'generations';folder.mkdir(exist_ok=True)
            serialize_started=perf_counter()
            path=folder/f"{value['ordinal']:020d}.json";raw=encode(value);h=sha256(raw).hexdigest()
            self.last_stats['serialize_seconds']=perf_counter()-serialize_started
            with path.open('xb')as out:out.write(raw)
            with path.with_suffix('.sha256').open('x',encoding='ascii')as out:out.write(h)
            commit_started=perf_counter();self.commit();self.last_stats['commit_seconds']=perf_counter()-commit_started
            self.state=newstate;self.head={'ordinal':value['ordinal'],'sha256':h};self._loaded=True
            self.last_stats['elapsed_seconds']=perf_counter()-started
            for k,v in self.last_stats.items():self.stats[k]=self.stats.get(k,0)+v
            return {**self.head,'version':VERSION,'metrics':deepcopy(self.last_stats)}
        except BaseException:
            self.failed=True;raise

    def restore(self):
        value=self.latest()
        if value is None:return None
        if any(root.exists()and any(root.iterdir())for root in self.roots.values()):raise ValueError('Restore requires empty roots')
        chain=self._chain();self._validate_refs(restore=True)
        for generation,h in chain:
            for name,record in generation['files'].items():
                target=self._path(name);target.parent.mkdir(parents=True,exist_ok=True)
                raw=self._read_blob(record)
                with target.open('wb')as out:out.write(raw)
            for name,tail in generation['tails'].items():
                table,key,column=KNOWN_STORES[name];rows=json.loads(self._read_blob(tail['blob']));path=self._path(name)
                with closing(sqlite3.connect(path))as db,db:
                    maximum=db.execute(f'SELECT COALESCE(MAX({key}),0) FROM {table}').fetchone()[0]
                    if maximum!=tail['from']:raise ValueError('Restore SQL tail is duplicate/missing')
                    db.executemany(f'INSERT INTO {table}({key},{column}) VALUES (?,?)',[(n,_unpack(v))for n,v in rows])
        for name,cursor in self.state['stores'].items():
            if self._store(name)!=cursor:raise ValueError('Restored SQL cursor/schema differs')
        return value

    def compact(self,reason):
        """Export an independent V1 snapshot explicitly, never on provider path."""
        if self.failed:raise RuntimeError('Cannot compact poisoned writer')
        destination=self.destination/'compactions'/f"{self.head['ordinal']:020d}"
        cp=Checkpoints(destination,self.roots,self.commit,self.binding)
        return cp.write(reason)

    def flush_telemetry(self):
        """Terminal-only log export, separate from correctness generations.

        Best effort: no provider may rely on this result to authorize dispatch.
        A crash can lose telemetry since the last export, never a receipt.
        """
        from .checkpoints import _telemetry_prefix
        folder=self.destination/'telemetry';folder.mkdir(parents=True,exist_ok=True)
        ordinal=max([int(p.stem)for p in folder.glob('*.json')],default=0)+1
        records={};started=perf_counter()
        try:
            with TemporaryDirectory(prefix='cm4-telemetry-')as directory:
                for name in sorted(APPEND_ONLY_TELEMETRY):
                    if name.split('/')[0]not in self.roots:continue
                    source=self._path(name)
                    if not source.exists():continue
                    temporary=Path(directory)/'prefix'
                    if temporary.exists():temporary.unlink()
                    _telemetry_prefix(source,temporary,{})
                    records[name]=self._blob(temporary.read_bytes())
            value={'version':'cm4-telemetry-export-v1','binding':self.binding,'correctness_head':self.head,
                'files':records,'elapsed_seconds':perf_counter()-started,'scope':'diagnostics only; not dispatch authorization'}
            raw=encode(value);path=folder/f'{ordinal:020d}.json'
            with path.open('xb')as out:out.write(raw)
            with path.with_suffix('.sha256').open('x',encoding='ascii')as out:out.write(sha256(raw).hexdigest())
            self.commit()
            return {'status':'TELEMETRY_EXPORTED','ordinal':ordinal,'bytes':sum(v['bytes']for v in records.values())}
        except BaseException as exc:
            return {'status':'TELEMETRY_EXPORT_FAILED','error_type':type(exc).__name__,'correctness_head':self.head}
