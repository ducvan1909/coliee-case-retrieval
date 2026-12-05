"""Explicit subprocess bootstrap for selected pipeline CLIs; imports no SDK."""
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from .core import ConfigurationError, ROOT, canonical

MODULES = frozenset({'pipeline_v2.m3','pipeline_v2.m3_full','pipeline_v2.m3_hybrid',
                     'pipeline_v2.m3_sparse','pipeline_v2.m3_search','pipeline_v2.m3_lexical',
                     'pipeline_v2.m3_opt','pipeline_v2.m3_opt_v2',
                     'pipeline_v2.experiments.cm4_modal_runtime.configured'})
GLOBAL_ENV = frozenset({'pipeline_v2.m3_full','pipeline_v2.m3_opt','pipeline_v2.m3_opt_v2'})


def build_launch(configuration, module, args, *, root=None, legacy_env_file=None, parent=None, resolved_snapshot_file=None):
    """Pure argv/environment construction. Values are never logged."""
    if module not in MODULES:
        raise ConfigurationError('Module is not allowed by configuration bootstrap')
    args=list(args)
    if any(not isinstance(arg,str) or '\x00' in arg for arg in args):
        raise ConfigurationError('Invalid module arguments')
    if any(arg=='--env-file' or arg.startswith('--env-file=') for arg in args):
        raise ConfigurationError('Select env file on the bootstrap, not child module')
    if module.endswith('.configured'):
        if resolved_snapshot_file is None:
            raise ConfigurationError('Configured child requires resolved snapshot content')
        if any(a in ('--config','--env-file','--configuration-snapshot') or a.startswith(('--config=','--env-file=','--configuration-snapshot=')) for a in args):
            raise ConfigurationError('Select configuration on the bootstrap')
        args=[*args,'--configuration-snapshot',str(resolved_snapshot_file)]
    needs_global=module in GLOBAL_ENV
    needs_local=(module=='pipeline_v2.m3_hybrid' and args[:1]==['search']) or (module=='pipeline_v2.m3_sparse' and args[:1]==['search-hybrid'])
    if needs_global or needs_local:
        if legacy_env_file is None:
            raise ConfigurationError('Legacy bootstrap requires an empty env file')
        if needs_global:
            args=['--env-file',str(legacy_env_file),*args]
        else:
            args=[*args,'--env-file',str(legacy_env_file)]
    environment=configuration.environment(parent)
    # Configured children receive content; legacy modules use only auth from this bridge.
    return [sys.executable,'-B','-m',module,*args],environment


def run_module(configuration,module,args,*,root=None,parent=None):
    """Runs only at the operator's explicit `configuration run` invocation."""
    root=Path(root or ROOT).resolve()
    with TemporaryDirectory(prefix='coliee-auth-') as temporary:
        empty=Path(temporary)/'empty.env';empty.write_text('',encoding='utf-8')
        resolved = Path(temporary)/'configuration.json'
        if module.endswith('.configured'):
            resolved.write_bytes(canonical(configuration.snapshot()))
        command,environment=build_launch(configuration,module,args,root=root,
                                         legacy_env_file=empty,parent=parent,
                                         resolved_snapshot_file=resolved if module.endswith('.configured') else None)
        return subprocess.run(command,env=environment,cwd=root,shell=False).returncode
