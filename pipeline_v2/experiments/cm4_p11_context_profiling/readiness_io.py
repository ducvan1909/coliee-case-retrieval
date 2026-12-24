"""Strict metadata readers for source readiness. No runtime imports or execution."""
from contextlib import closing
from hashlib import sha256
from pathlib import Path, PurePosixPath
import json
import os
import re
import sqlite3

HEX64 = re.compile(r'^[0-9a-f]{64}$')
HEX40 = re.compile(r'^[0-9a-f]{40}$')

class SourceError(ValueError):
    pass

def physical(path):
    value=str(Path(path).absolute())
    if os.name=='nt' and not value.startswith('\\\\?\\'):
        return Path('\\\\?\\UNC\\'+value[2:]) if value.startswith('\\\\') else Path('\\\\?\\'+value)
    return Path(value)

def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':'), allow_nan=False).encode('utf8')

def fingerprint(value): return sha256(canonical(value)).hexdigest()

def _pairs(pairs):
    result = {}
    for key,value in pairs:
        if key in result: raise SourceError('Duplicate JSON object key')
        result[key] = value
    return result

def parse_json(body):
    def invalid_constant(_value):raise SourceError('Non-finite JSON number is forbidden')
    try: return json.loads(body, object_pairs_hook=_pairs, parse_constant=invalid_constant)
    except (ValueError, UnicodeError) as exc: raise SourceError('Invalid JSON metadata: ' + type(exc).__name__) from None

def deny_credentials(path):
    parts = [part.lower() for part in Path(path).parts]
    leaf = parts[-1] if parts else ''
    if any(x in ('.aws', '.ssh', '.azure', '.gnupg') for x in parts) or leaf == '.env' or leaf.startswith('.env.') or leaf in ('credentials', 'credentials.json', 'credentials.ini', 'id_rsa', 'id_ed25519', 'secrets.json', 'secrets.toml'):
        raise SourceError('Credential path is forbidden')

def contained(root, relative):
    root = Path(root).resolve()
    if not isinstance(relative,str) or not relative or Path(relative).is_absolute() or ':' in relative:
        raise SourceError('Artifact path must be relative')
    parts = PurePosixPath(relative.replace('\\','/')).parts
    if '..' in parts: raise SourceError('Parent traversal is forbidden')
    path = root.joinpath(*parts)
    deny_credentials(path)
    cursor = path
    while cursor != root:
        if cursor.is_symlink() or (hasattr(cursor, 'is_junction') and cursor.is_junction()): raise SourceError('Linked artifact path is forbidden')
        cursor = cursor.parent
    resolved = path.resolve()
    if not resolved.is_relative_to(root): raise SourceError('Artifact escapes declared root')
    return resolved

class Reader:
    """Record all read hashes and verify identity/content again before output."""
    def __init__(self, source_root, runtime_root, sample_path=None):
        self.roots = {'source':Path(source_root).resolve(), 'runtime':Path(runtime_root).resolve()}
        self.files = {}
        self.sample_path = Path(sample_path).resolve() if sample_path else None
    def path(self, scope, relative): return contained(self.roots[scope], relative)
    def register(self, scope, relative):
        path=self.path(scope,relative)
        try:
            before=physical(path).stat();hasher=sha256()
            with physical(path).open('rb') as stream:
                for chunk in iter(lambda:stream.read(1024*1024),b''):hasher.update(chunk)
            after=physical(path).stat()
        except OSError as exc:raise SourceError('Missing/unreadable metadata: '+scope+':'+relative+' ('+type(exc).__name__+')') from None
        identity=(before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns)
        if identity!=(after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns):raise SourceError('Source changed while hashing')
        checksum=hasher.hexdigest();prior=self.files.get(str(path))
        if prior and (prior['sha256']!=checksum or prior['identity']!=identity):raise SourceError('Source changed between reads')
        self.files[str(path)]={'path':scope+':'+relative.replace(chr(92),'/'),'sha256':checksum,'identity':identity}
        return checksum
    def data(self, scope, relative):
        path = self.path(scope,relative)
        return self.absolute(path, scope + ':' + relative.replace('\\','/'))
    def absolute(self, path, label):
        path=Path(path);deny_credentials(path)
        if path.is_symlink():raise SourceError('Linked input is forbidden')
        try:
            before=physical(path).stat();body=physical(path).read_bytes();after=physical(path).stat()
        except OSError as exc:raise SourceError('Missing/unreadable metadata: ' + label + ' (' + type(exc).__name__ + ')') from None
        identity=(before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns)
        if identity != (after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns):raise SourceError('Source changed during metadata read: '+label)
        checksum=sha256(body).hexdigest()
        prior=self.files.get(str(path))
        if prior and (prior['sha256']!=checksum or prior['identity']!=identity):raise SourceError('Source changed between metadata reads: '+label)
        self.files[str(path)]={'path':label,'sha256':checksum,'identity':identity}
        return body
    def json(self, scope, relative):return parse_json(self.data(scope,relative))
    def jsonl(self, scope, relative):
        body=self.data(scope,relative)
        result=[]
        for line,raw in enumerate(body.splitlines(),1):
            if not raw.strip():continue
            value=parse_json(raw)
            if not isinstance(value,dict):raise SourceError('JSONL row is not an object at line '+str(line))
            result.append((line,value))
        return result
    def evidence(self, scope, relative, pointer='', seq=None, revision=None):
        path=self.path(scope,relative)
        record=self.files.get(str(path))
        if record is None:self.data(scope,relative);record=self.files[str(path)]
        return {'path':record['path'],'pointer':pointer,'sha256':record['sha256'],'seq':seq,'revision':revision}
    def verify_sidecar(self, scope, relative):
        path=self.path(scope,relative+'.sha256')
        if not path.exists():return None
        body=self.data(scope,relative+'.sha256').decode('ascii').strip().split()
        expected=sha256(self.data(scope,relative)).hexdigest()
        if not body or not HEX64.fullmatch(body[0]) or body[0]!=expected:raise SourceError('SHA-256 sidecar mismatch: '+relative)
        return self.evidence(scope,relative+'.sha256')
    def unchanged(self):
        failures=[]
        for name,record in list(self.files.items()):
            path=Path(name)
            try:
                stat=physical(path).stat()
                identity=(stat.st_dev,stat.st_ino,stat.st_size,stat.st_mtime_ns)
                hasher=sha256()
                with physical(path).open('rb') as stream:
                    for chunk in iter(lambda:stream.read(1024*1024),b''):hasher.update(chunk)
                checksum=hasher.hexdigest()
                if identity!=record['identity'] or checksum!=record['sha256']:failures.append(record['path'])
            except OSError:failures.append(record['path'])
        return failures
    def ledger(self, relative):
        path=self.path('source',relative)
        for suffix in ('-wal','-journal'):
            candidate=Path(str(path)+suffix)
            if candidate.exists() and candidate.stat().st_size:raise SourceError('Unbound SQLite '+suffix+'; supply a closed standalone source')
        self.register('source',relative)
        try:
            if path.suffix=='.json':events=parse_json(self.data('source',relative))
            else:
                with closing(sqlite3.connect(path.as_uri()+'?mode=ro&immutable=1',uri=True)) as db:
                    schema=db.execute('PRAGMA table_info(events)').fetchall()
                    if [(row[1],row[2].upper()) for row in schema] != [('seq','INTEGER'),('record','BLOB')]:raise SourceError('Unexpected events SQLite schema')
                    events=[]
                    for seq,record in db.execute('SELECT seq,record FROM events ORDER BY seq'):
                        value=parse_json(record)
                        if not isinstance(value,dict) or 'seq' in value:raise SourceError('Invalid ledger record/duplicate seq')
                        events.append({'seq':seq,**value})
        except sqlite3.Error as exc:raise SourceError('Corrupt/unsupported SQLite metadata: '+type(exc).__name__) from None
        if not isinstance(events,list) or not events or any(not isinstance(row,dict) or (type(row.get('seq'))is not int or row.get('seq')!=index) for index,row in enumerate(events,1)):
            raise SourceError('Ledger requires contiguous event sequence from 1')
        if events[0].get('kind')!='run_created':raise SourceError('Ledger has no run_created header')
        return events

def git_metadata_revision(reader):
    """Read Git HEAD/refs only. Never run Git or load checkout Python/config/hooks."""
    root=reader.roots['runtime'];dot=root/'.git'
    if dot.is_dir():gitdir=dot
    elif dot.is_file():
        line=reader.absolute(dot,'runtime:.git').decode('utf8').strip()
        if not line.startswith('gitdir: '):raise SourceError('Invalid linked checkout .git metadata')
        gitdir=(root/line[8:]).resolve()
    else:raise SourceError('Runtime directory is not a Git checkout')
    head=reader.absolute(gitdir/'HEAD','runtime-git:HEAD').decode('ascii').strip()
    if HEX40.fullmatch(head):return head
    if not head.startswith('ref: refs/') or '..' in head:raise SourceError('Unsupported runtime HEAD metadata')
    reference=head[5:]
    common=gitdir
    if (gitdir/'commondir').exists():
        common=(gitdir/reader.absolute(gitdir/'commondir','runtime-git:commondir').decode('utf8').strip()).resolve()
    for parent in (gitdir,common):
        candidate=contained(parent,reference)
        if candidate.is_file():
            value=reader.absolute(candidate,'runtime-git:'+reference).decode('ascii').strip()
            if HEX40.fullmatch(value):return value
        packed=parent/'packed-refs'
        if packed.is_file():
            for line in reader.absolute(packed,'runtime-git:packed-refs').decode('ascii').splitlines():
                parts=line.split()
                if len(parts)==2 and parts[1]==reference and HEX40.fullmatch(parts[0]):return parts[0]
    raise SourceError('Runtime branch reference is unavailable')
