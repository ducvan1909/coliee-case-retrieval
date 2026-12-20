"""Fresh process bootstrap. Imports native modules only after fixed source roots."""
import json
from pathlib import Path
import sys
import traceback
import hashlib
import time

_STARTED=time.perf_counter()

def metrics(operation_wall=None,operation_cpu=None):
    result=dict(pid=__import__('os').getpid(),wall_seconds=time.perf_counter()-_STARTED,cpu_seconds=time.process_time())
    result.update(operation_wall_seconds=time.perf_counter()-(_STARTED if operation_wall is None else operation_wall),operation_cpu_seconds=time.process_time()-(0 if operation_cpu is None else operation_cpu))
    if sys.platform=='win32':
        import ctypes
        from ctypes import wintypes
        class Memory(ctypes.Structure):
            _fields_=[('cb',wintypes.DWORD),('PageFaultCount',wintypes.DWORD)]+[(name,ctypes.c_size_t) for name in ('PeakWorkingSetSize','WorkingSetSize','QuotaPeakPagedPoolUsage','QuotaPagedPoolUsage','QuotaPeakNonPagedPoolUsage','QuotaNonPagedPoolUsage','PagefileUsage','PeakPagefileUsage')]
        memory=Memory();memory.cb=ctypes.sizeof(memory)
        handle=ctypes.windll.kernel32.GetCurrentProcess
        handle.restype=wintypes.HANDLE
        query=ctypes.windll.psapi.GetProcessMemoryInfo
        query.argtypes=[wintypes.HANDLE,ctypes.POINTER(Memory),wintypes.DWORD]
        if not query(handle(),ctypes.byref(memory),memory.cb):raise ctypes.WinError()
        result.update(working_set_bytes=memory.WorkingSetSize,peak_working_set_bytes=memory.PeakWorkingSetSize)
    return result


def main():
    initial=json.loads(sys.stdin.readline())
    if initial.get('op') != 'initialize':
        raise ValueError('Worker requires initialization')
    root=Path(initial['runtime_root']).resolve(strict=True)
    adapter=Path(initial['adapter_root']).resolve(strict=True)
    approved=('638ebda3692a0a97057db63a38004526883d7a71','a250c887cd636630c6b33bcf67c2e17d1c06d528','fcd2e0ffeab91742978bb5a20b3db72934b0a77c')
    if initial.get('runtime') not in approved:raise ValueError('Unapproved runtime')
    for source_root,key in ((root,'attestation'),(Path(initial['assets_root']).resolve(strict=True),'code')):
        pins=initial.get(key)
        if not isinstance(pins,dict) or not pins:raise ValueError('Missing full preimport attestation')
        for name,digest in pins.items():
            path=(source_root/name).resolve(strict=True)
            if not path.is_relative_to(source_root) or not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest()!=digest:raise ValueError('Preimport source pin differs')
    import importlib.abc
    import importlib.machinery
    adapter_pins=initial.get('adapter_pins',{})
    if not adapter_pins:raise ValueError('Missing supplemental source attestation')
    for name,digest in adapter_pins.items():
        path=(adapter/name).resolve(strict=True)
        if not path.is_relative_to(adapter) or hashlib.sha256(path.read_bytes()).hexdigest()!=digest:raise ValueError('Supplemental source differs')
    class AttestedLoader(importlib.machinery.SourceFileLoader):
        def __init__(self,fullname,path,expected):
            super().__init__(fullname,path)
            self.expected=expected
        def get_code(self,fullname):
            raw=Path(self.path).read_bytes()
            if hashlib.sha256(raw).hexdigest()!=self.expected:raise ImportError('Native source changed before execution: '+fullname)
            return compile(raw,self.path,'exec',dont_inherit=True)
    class SourceFence(importlib.abc.MetaPathFinder):
        def find_spec(self,fullname,path=None,target=None):
            if fullname!='pipeline_v2' and not fullname.startswith('pipeline_v2.'):return None
            spec=importlib.machinery.PathFinder.find_spec(fullname,path,target)
            if spec is None:return None
            origin=Path(spec.origin).resolve(strict=True) if spec.origin else None
            if origin is None:
                locations=list(spec.submodule_search_locations or ())
                if not locations:raise ImportError('Unattested native namespace: '+fullname)
                approved_locations=[]
                for location in locations:
                    directory=Path(location).resolve(strict=True)
                    approved_root,pins=(root,initial['attestation']) if directory.is_relative_to(root) else (adapter,adapter_pins)
                    if not directory.is_relative_to(approved_root):raise ImportError('Native namespace escaped source roots: '+fullname)
                    prefix=directory.relative_to(approved_root).as_posix()+'/'
                    if any(name.startswith(prefix) for name in pins):approved_locations.append(str(directory))
                if not approved_locations:raise ImportError('Native namespace has no attested source: '+fullname)
                spec.submodule_search_locations=approved_locations
                return spec
            if origin.is_relative_to(root):
                name=origin.relative_to(root).as_posix();expected=initial['attestation'].get(name)
            elif origin.is_relative_to(adapter):
                name=origin.relative_to(adapter).as_posix();expected=adapter_pins.get(name)
            else:raise ImportError('Native import escaped runtime view: '+fullname)
            if expected is None or hashlib.sha256(origin.read_bytes()).hexdigest()!=expected:raise ImportError('Native import source differs: '+fullname)
            spec.loader=AttestedLoader(fullname,str(origin),expected)
            return spec
    sys.meta_path.insert(0,SourceFence())
    import importlib.util
    package_path=root/'pipeline_v2/__init__.py'
    package_name=package_path.relative_to(root).as_posix()
    package_spec=importlib.util.spec_from_file_location('pipeline_v2',package_path,loader=AttestedLoader('pipeline_v2',str(package_path),initial['attestation'][package_name]),submodule_search_locations=[str(root/'pipeline_v2')])
    package=importlib.util.module_from_spec(package_spec)
    sys.modules['pipeline_v2']=package
    package_spec.loader.exec_module(package)
    import pipeline_v2
    import pipeline_v2.experiments
    pipeline_v2.experiments.__path__.append(str(adapter/'pipeline_v2/experiments'))
    from pipeline_v2.experiments.cm4_r32_multiworker.controller import verify,CASE_RUNTIME,runner_binding
    verify(root,initial['attestation']);verify(initial['assets_root'],initial['code'])
    from pipeline_v2.experiments.cm4_r32_multiworker.vendor.cm4_r32_pilot import native
    import pipeline_v2.experiments.context_manager_v2.engine as engine_module
    if not Path(engine_module.__file__).resolve().is_relative_to(root):
        raise ValueError('Native import outside pinned runtime')
    print(json.dumps(dict(ok=True,result=dict(runtime=initial['runtime'],engine=engine_module.__file__),metrics=metrics())),flush=True)
    for line in sys.stdin:
        operation_wall=time.perf_counter();operation_cpu=time.process_time()
        try:
            command=json.loads(line)
            expected_runner=runner_binding()
            if expected_runner['adapter_pins']!=adapter_pins:raise ValueError('Supplemental source changed since worker initialization')
            if command.get('op')=='prepare':
                verify(root,initial['attestation']);verify(initial['assets_root'],initial['code'])
                result=native.prepare(command['adapter'],command['selectors'],command['output'],command['policy'],command['assets_root'],runtime_views=command['runtime_views'],fixture=command['policy'].get('profile')=='TEST_NATIVE',runner_binding=expected_runner)
                print(json.dumps(dict(ok=True,result=result,metrics=metrics(operation_wall,operation_cpu))),flush=True)
                continue
            pilot=Path(command['root']).resolve(strict=True)
            if not (pilot/'registry.sqlite3').is_file():raise ValueError('Missing durable pilot registry')
            manifest=native.core.read(pilot/'MANIFEST.json')
            if manifest.get('runner_binding')!=expected_runner:raise ValueError('Supplemental runner or Python environment changed')
            view=manifest['runtime_views'][initial['runtime']]
            if Path(view['assets_root']).resolve()!=Path(initial['assets_root']).resolve() or Path(view['executing_root']).resolve()!=root:raise ValueError('Runtime view differs')
            sessions=manifest['sessions']
            if command['session_id']:
                sessions=[s for s in sessions if s['session_id']==command['session_id']]
            sessions=[s for s in sessions if CASE_RUNTIME.get(s['scope']['query_case_id'])==initial['runtime']]
            if not sessions:raise ValueError('Session runtime or scope differs')
            for session in sessions:
                plan=native.core.read(pilot/'sessions'/session['session_id']/'PLAN.json')
                if plan['manifest']['code']!=initial['code']:raise ValueError('Worker code differs from complete session PLAN pins')
            verify(root,initial['attestation']);verify(initial['assets_root'],initial['code'])
            factory=None
            if manifest['profile']=='TEST_NATIVE':
                from pipeline_v2.experiments.cm4_r32_multiworker.fixture_bootstrap import build
                factory=build
            fault=None
            if command.get('fixture_fault'):
                if manifest['profile']!='TEST_NATIVE':raise ValueError('Crash injection requires TEST_NATIVE')
                def fault(phase):
                    if phase==command['fixture_fault']:
                        import os
                        os._exit(86)
            op=command['op']
            if op=='execute':result=native.execute(pilot,command['session_id'],factory=factory,fault=fault)
            elif op=='status':result=native.status(pilot)
            elif op=='preflight':result=native.preflight(pilot,runtime=initial['runtime'],factory=factory)
            elif op=='resume':result=native.resume(pilot,runtime=initial['runtime'],factory=factory,fault=fault)
            else:raise ValueError('Unsupported operation')
            print(json.dumps(dict(ok=True,result=result,metrics=metrics(operation_wall,operation_cpu))),flush=True)
        except Exception as exc:
            print(json.dumps(dict(ok=False,error=type(exc).__name__+': '+str(exc),metrics=metrics(operation_wall,operation_cpu))),flush=True)

if __name__=='__main__':
    main()
