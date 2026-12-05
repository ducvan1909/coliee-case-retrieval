"""Explicit fresh runtime entry roots and recursive local Python import closure."""
import ast,importlib.util
from pathlib import Path

ENTRY_ROOTS=(
 'pipeline_v2.deployments.modal_cm4_runtime.app',
 'pipeline_v2.experiments.cm4_modal_runtime.handoff',
 'pipeline_v2.experiments.cm4_modal_runtime.worker',
 'pipeline_v2.compatibility.cm4_sources',
 'pipeline_v2.deployments.configured_controller.app',
 'pipeline_v2.deployments.configured_reranker.app',
)

def source_closure(root,entries=ENTRY_ROOTS):
    root=Path(root).resolve();pending=list(entries);selected=set();seen=set()
    def locate(name):
        base=root.joinpath(*name.split('.'))
        if base.with_suffix('.py').is_file():return base.with_suffix('.py')
        if (base/'__init__.py').is_file():return base/'__init__.py'
    while pending:
        module=pending.pop()
        if module in seen or not module.startswith('pipeline_v2'):continue
        seen.add(module);path=locate(module)
        if path is None:continue # namespace packages have no source
        relative=path.relative_to(root).as_posix()
        if {'tests','reviews','artifacts'}&set(path.relative_to(root).parts):continue
        selected.add(relative)
        package=module if path.name=='__init__.py' else module.rpartition('.')[0]
        # Include package initializers, but never every sibling module.
        for n in range(1,len(module.split('.'))):
            parent='.'.join(module.split('.')[:n]);pp=locate(parent)
            if pp is not None and pp.name=='__init__.py':pending.append(parent)
        tree=ast.parse(path.read_bytes(),filename=str(path))
        for node in ast.walk(tree):
            if isinstance(node,ast.Import):pending.extend(x.name for x in node.names)
            elif isinstance(node,ast.ImportFrom):
                base=node.module or ''
                if node.level:
                    base=importlib.util.resolve_name('.'*node.level+base,package)
                pending.append(base)
                pending.extend(base+'.'+x.name for x in node.names if x.name!='*')
    return selected
