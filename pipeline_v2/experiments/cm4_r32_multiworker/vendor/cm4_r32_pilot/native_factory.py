"""Pinned native Engine factory without full-case runner or helper materialization."""
from contextlib import contextmanager,ExitStack
from pathlib import Path
from pipeline_v2.agent_harness.contracts import RunIdentity,UnlimitedBudget,fingerprint
from pipeline_v2.agent_harness.selection import select_supported_cases,selector_fingerprint
from pipeline_v2.m6 import UnlimitedAdaptiveConfig
from pipeline_v2.m6_hybrid import UnlimitedEmbeddingBudget
from pipeline_v2.experiments.context_manager_v2 import live,citation_contract
from pipeline_v2.experiments.context_manager_v2.engine import Engine
from pipeline_v2.experiments.context_manager_v2.dual_search import DualSearch
from pipeline_v2.experiments.context_manager_v2.prompt_profiles import InputPolicy
from pipeline_v2.experiments.cm4_local_runtime.runner import durable_api_transport,NoDirectRerank
from . import core

def verify_runtime_code(assets_root,code,*,executing_root=None):
    """Check all frozen source pins at both the asset and executing checkouts."""
    assets_root=Path(assets_root).resolve()
    executing_root=Path(executing_root).resolve() if executing_root is not None else Path(__import__('pipeline_v2').__file__).resolve().parent.parent
    core.check(bool(code),'Missing frozen runtime code pins')
    for name,expected in code.items():
        for root,label in ((assets_root,'asset'),(executing_root,'executing')):
            path=(root/name).resolve()
            core.check(path.is_relative_to(root),'Runtime code pin outside checkout')
            core.check(path.is_file() and core.digest(path)==expected,'Frozen '+label+' runtime code differs: '+name)


@contextmanager
def build(assets_root,directory,plan,session,observation):
    root=Path(assets_root);directory=Path(directory);cfg=plan['settings'];options=plan['options']
    verify_runtime_code(root,plan['manifest']['code'])
    # This transport has no upstream retry or provider-wait wrapper.
    transport=durable_api_transport(root,directory/'transport',plan,lambda *args,**kwargs:None,max_upstream_retries=0)
    policy=InputPolicy(transport,catalog_profile=options['catalog_profile'],instruction_profile=options['instruction_profile'],survey_completion_policy=options['survey_completion_policy'],decision_contract=citation_contract.VERSION,citation_prompt_version='citation_v2',source_query_contract=options['source_query_contract'],evidence_continuity_policy=options.get('evidence_continuity_policy','legacy_v1'),source_need_decision_policy=options.get('source_need_decision_policy','legacy_v1'),**({'survey_integrity_policy':options['survey_integrity_policy']} if 'survey_integrity_policy' in options else {}))
    with ExitStack() as stack:
        stack.callback(transport.session.close)
        lexical=live.SparseSession(root);stack.callback(lexical.close)
        sources=live.SourceToolsSession(root,snapshot=lexical);stack.callback(sources.close)
        actual={'full_manifest_sha256':lexical.binding['manifest.json'],'sparse_manifest_sha256':lexical.index_binding['manifest.json'],'embedding_fingerprint':lexical.manifest['embedding_fingerprint'],'collection':lexical.manifest['collection']}
        core.check(actual==plan['manifest']['retrieval']['expected_snapshot'],'Frozen corpus/index differs')
        tools=live.MapFirstQueryTools(sources,lexical,plan['query_id'],byte_budget=cfg['byte_budget'],map_limit=cfg['map_limit'],navigation_config=live.QueryNavigationConfig(**cfg['query_navigation']),count_tokens=transport.count_tokens,output_token_cap=cfg['budget']['max_output_tokens'])
        initial,whole=tools.query_start();core.check(whole.source_hash==plan['source_sha256'],'Query source differs')
        class NoSearch(live.HybridSearch):
            def search(self,*args,**kwargs):raise RuntimeError('Pilot forbids retrieval/helper egress')
        hybrid=NoSearch(root,directory,UnlimitedEmbeddingBudget(**cfg['embedding_budget']),expected_snapshot=actual);stack.callback(hybrid.close)
        dual=DualSearch(NoDirectRerank(),fallback=lambda *a,**k:(_ for _ in ()).throw(RuntimeError('Pilot forbids retrieval fallback')),pool_limit=plan['configuration']['policy']['pool_limit'],review_limit=plan['configuration']['policy']['review_limit'])
        mapping=core.read(directory/'mapping.json')
        identity=RunIdentity(mapping['ledger_run_id'],plan['query_id'],whole.source_hash,fingerprint(lexical.binding),fingerprint(lexical.index_binding),fingerprint(plan),fingerprint(plan['effective_controller']),transport.prompt_fingerprint,tools.fingerprint,transport.tokenizer_fingerprint)
        allowed={plan['query_id']}|{h['case_id'] for h in observation['hits']}
        def raw_reader(case):
            name='data/task1_train_files_2026/cases/'+case
            core.check(case in allowed and Path(case).name==case and name in plan['manifest']['files'],'Source outside pilot shortlist')
            path=root/name;core.check(core.digest(path)==plan['manifest']['files'][name]['sha256'],'Source drift');return path.read_bytes()
        engine=Engine(directory/'native',identity=identity,tools=tools,count_tokens=transport.count_tokens,raw_reader=raw_reader,config=UnlimitedAdaptiveConfig(**cfg['adaptive_config']),initial_observation=initial,query_excerpt=whole,hybrid_search=hybrid,counter_binding=fingerprint([transport.tokenizer_fingerprint,transport.prompt_fingerprint]),execution_mode='live',run_binding=core.compat.events((directory/'prefix.jsonl').read_bytes())[0]['config']['cm23']['run_binding'],gate_enabled=True,controller_budget=UnlimitedBudget(**cfg['budget']),embedding_profile=lexical.manifest['profile'],input_policy=policy,survey_completion_policy=options['survey_completion_policy'],decision_contract=citation_contract.VERSION,loop_guard_mode=options['loop_guard_mode'],source_query_contract=options['source_query_contract'],selector=select_supported_cases,selector_fingerprint=selector_fingerprint(),dual_search=dual,action_contract_enabled=bool(options.get('action_contract_enabled',True)),grammar_compat_enabled=bool(options.get('grammar_compat_enabled',True)),**live.survey_runtime_options(options),**{key:options[key] for key in ('query_source_context_policy','survey_batch_locality','evidence_continuity_policy','survey_integrity_policy','generation_recovery_policy','retrieval_policy') if key in options})
        engine.identity_check_enabled=True;engine.survey_first=True
        from pipeline_v2.experiments.cm4_modal_runtime.controller_budget import install_controller_budget
        install_controller_budget(engine,provider_usage=True)
        yield engine,transport
