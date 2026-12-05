"""Mock-only deployment, package closure, Qdrant and CLI bootstrap tests."""
from contextlib import ExitStack
import importlib
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
import types
import unittest
from unittest.mock import patch

from pipeline_v2.configuration import load_configuration, profile_closure
from pipeline_v2.configuration import deployment as deployment_config
from pipeline_v2.configuration import bootstrap
from pipeline_v2.experiments.cm4_modal_runtime import bundle
from pipeline_v2.deployments.modal_cm4_runtime import qdrant_service
from pipeline_v2.deployments.modal_cm4_runtime import configured_service

ROOT = Path(__file__).resolve().parents[2]


class Image:
    def __init__(self):
        self.operations = []

    def env(self, values):
        self.operations.append(('env', values)); return self

    def workdir(self, path):
        self.operations.append(('workdir', path)); return self

    def add_local_file(self, source, destination):
        self.operations.append(('add_local_file', str(source), destination)); return self

    def pip_install(self, *packages):
        self.operations.append(('pip_install', packages)); return self


class ModalStub(types.ModuleType):
    def __init__(self):
        super().__init__('modal')
        self.apps = []
        self.volumes = []
        self.images = []
        self.App = self._app
        self.Volume = types.SimpleNamespace(from_name=self._volume)
        self.Image = types.SimpleNamespace(from_registry=self._registry,
                                           debian_slim=self._debian_slim)

    def _app(self, name):
        app = types.SimpleNamespace(name=name, classes=[])
        def cls(**kwargs):
            def decorate(value):
                app.classes.append((value, kwargs)); return value
            return decorate
        app.cls = cls
        self.apps.append(app)
        return app

    def _volume(self, name, **kwargs):
        self.volumes.append((name, kwargs))
        return types.SimpleNamespace(name=name)

    def _registry(self, image, **kwargs):
        value = Image(); value.operations.append(('registry', image, kwargs)); self.images.append(value)
        return value

    def _debian_slim(self, **kwargs):
        value = Image(); value.operations.append(('debian_slim', kwargs)); self.images.append(value)
        return value

    @staticmethod
    def cls(**kwargs):
        return lambda value: value

    @staticmethod
    def enter():
        return lambda value: value

    @staticmethod
    def method():
        return lambda value: value


class FakeProcess:
    def __init__(self, command):
        self.command = command
        self.terminated = False
        self.killed = False

    def poll(self):
        return None

    def terminate(self):
        self.terminated = True

    def wait(self, timeout=None):
        return 0

    def kill(self):
        self.killed = True


class FakeOwners:
    def __init__(self):
        self.values = {}

    def get(self, key):
        return self.values.get(key)

    def put(self, key, value, *, skip_if_exists=False):
        if skip_if_exists and key in self.values:
            return False
        self.values[key] = value
        return True

    def pop(self, key):
        return self.values.pop(key, None)


class ConfigurationDeploymentTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / 'repo'
        for name in ('runtime', 'models', 'policies'):
            shutil.copytree(ROOT/'pipeline_v2/configs'/name,
                            self.root/'pipeline_v2/configs'/name)
        self.env = self.root/'pipeline_v2/.env'
        self.env.parent.mkdir(parents=True, exist_ok=True)
        self.env.write_text('COLIEE_AUTH_MODE=sdk_profile\nMODAL_PROFILE=local\n',encoding='utf-8')
        self.cfg = load_configuration(self.root, env_file=self.env, environ={})

    def test_profile_closure_is_exact_transitive_allowlist_and_overlay_is_versioned(self):
        closure = profile_closure(self.root)
        self.assertEqual(len(closure), 5)
        self.assertTrue(all(name.startswith(('pipeline_v2/configs/runtime/',
                         'pipeline_v2/configs/models/', 'pipeline_v2/configs/policies/'))
                            for name in closure))
        self.assertNotIn('pipeline_v2/.env', closure)
        names = list(closure)
        self.assertTrue(all(bundle.overlay_source_allowed(name, configuration=True) for name in names))
        self.assertTrue(all(not bundle.overlay_source_allowed(name, configuration=False) for name in names))
        self.assertFalse(bundle.overlay_source_allowed('pipeline_v2/.env', configuration=True))
        with self.assertRaises(ValueError):
            bundle.overlay_source_allowed('pipeline_v2/configs/runtime/../secret.json',
                                          configuration=True)

    def test_profile_closure_tracks_alias_dependencies_and_rejects_env_paths(self):
        entry_path=self.root/'pipeline_v2/configs/runtime/current.json'
        entry=json.loads(entry_path.read_text(encoding='utf-8'))
        entry['policy']='pipeline_v2/configs/policies/alternate.json'
        alternate=self.root/entry['policy']
        alternate.write_bytes((self.root/'pipeline_v2/configs/policies/cm4-current.json').read_bytes())
        entry_path.write_text(json.dumps(entry),encoding='utf-8')
        closure=profile_closure(self.root)
        self.assertIn('pipeline_v2/configs/policies/alternate.json',closure)
        self.assertNotIn('pipeline_v2/configs/policies/cm4-current.json',closure)
        entry['policy']='pipeline_v2/.env'
        entry_path.write_text(json.dumps(entry),encoding='utf-8')
        with self.assertRaises(Exception):
            profile_closure(self.root)

    def test_configured_deployment_imports_require_snapshot_and_follow_storage_serving_profiles(self):
        snapshot_path=self.root/'snapshot.json'
        snapshot_path.write_text(json.dumps(self.cfg.snapshot()),encoding='utf-8')
        fake=ModalStub()
        saved={name:sys.modules.pop(name,None) for name in (
            'pipeline_v2.deployments.configured_controller.app',
            'pipeline_v2.deployments.configured_reranker.app')}
        try:
            with patch.dict(sys.modules,{'modal':fake}), patch.dict(os.environ,{
                deployment_config.SNAPSHOT_ENV:str(snapshot_path),
                deployment_config.HASH_ENV:self.cfg.fingerprint,
            },clear=False):
                controller=importlib.import_module('pipeline_v2.deployments.configured_controller.app')
                reranker=importlib.import_module('pipeline_v2.deployments.configured_reranker.app')
                self.assertEqual(controller.APP_NAME,self.cfg.snapshot()['target']['apps']['controller']['app'])
                self.assertEqual(reranker.APP_NAME,self.cfg.snapshot()['target']['apps']['reranker']['app'])
                self.assertEqual(fake.volumes,[(self.cfg.snapshot()['target']['storage']['controller_cache'],{'create_if_missing':True}),
                    (self.cfg.snapshot()['target']['storage']['reranker_cache'],{'create_if_missing':True})])
                self.assertEqual(controller.SERVING,self.cfg.snapshot()['models']['controller']['serving'])
                self.assertEqual(reranker.SERVING,self.cfg.snapshot()['models']['reranker']['serving'])
                self.assertEqual(len(fake.apps),2)
                self.assertTrue(all(app.classes for app in fake.apps))
            for module in (controller,reranker):
                sys.modules.pop(module.__name__,None)
        finally:
            for name,module in saved.items():
                if module is not None:sys.modules[name]=module

    def test_present_but_wrong_or_missing_snapshot_fails_without_legacy_fallback(self):
        with self.assertRaises(Exception):
            deployment_config.read_deployment_snapshot(environ={deployment_config.SNAPSHOT_ENV:str(self.root/'missing.json')})
        with self.assertRaises(Exception):
            deployment_config.read_deployment_snapshot(environ={})

    def _launch(self):
        snapshot = self.cfg.snapshot()
        ids = {role: 'fu-Test'+role for role in ('controller','embedding','reranker','cpu')}
        snapshot['target']['function_ids'] = ids
        receipts = {role: {'workspace':snapshot['target']['workspace'],
            'environment':snapshot['target']['environment'],
            **snapshot['target']['apps'][role], 'function_id':ids[role],
            'source_sha256':'a'*64} for role in ids}
        return {'version':configured_service.VERSION, 'manifest_sha256':'b'*64,
            'target_run_id':'run-configured-1', 'configuration':snapshot,
            'deployment_receipts':receipts, 'query_id':'T001.txt',
            'allow_provider_execution':True,
            'max_new_controller_calls':snapshot['policy']['controller_requests']}

    def test_validate_launch_binds_run_manifest_scope_and_deployed_snapshot(self):
        launch=self._launch()
        checked=configured_service.validate_launch(launch,'b'*64,'run-configured-1',
            self.cfg.snapshot())
        self.assertEqual(checked,launch)
        bad=__import__('copy').deepcopy(launch)
        bad['max_new_controller_calls'] += 1
        with self.assertRaises(ValueError):
            configured_service.validate_launch(bad,'b'*64,'run-configured-1',self.cfg.snapshot())
        with self.assertRaises(ValueError):
            configured_service.validate_launch(launch,'c'*64,'run-configured-1',self.cfg.snapshot())
        deployed=__import__('copy').deepcopy(self.cfg.snapshot())
        deployed['policy']['controller_requests'] += 1
        with self.assertRaises(ValueError):
            configured_service.validate_launch(launch,'b'*64,'run-configured-1',deployed)

    def test_terminal_repeat_does_not_reacquire_or_reset_configured_grant(self):
        launch=self._launch(); owners=FakeOwners()
        identity={'input_id':'in-invocation','function_call_id':'fc-invocation',
                  'task_id':'ta-task1'}
        with patch.object(configured_service.worker_restart,'runtime_identity',return_value=identity):
            first,_=configured_service.claim(owners,launch,identity)
            before={key:__import__('copy').deepcopy(value) for key,value in owners.values.items()}
            owners.put(first['key']+':terminal',{'run_id':launch['target_run_id']},skip_if_exists=True)
            after_terminal={key:__import__('copy').deepcopy(value) for key,value in owners.values.items()}
            with self.assertRaisesRegex(RuntimeError,'terminal'):
                configured_service.claim(owners,launch,identity)
        self.assertEqual(after_terminal[first['key']],before[first['key']])
        self.assertEqual(owners.values[first['key']],before[first['key']])
        self.assertEqual(owners.values['global-cpu-owner'],before['global-cpu-owner'])

    def test_changed_config_same_run_id_is_rejected_before_second_grant(self):
        launch=self._launch(); owners=FakeOwners()
        identity={'input_id':'in-invocation','function_call_id':'fc-invocation',
                  'task_id':'ta-task1'}
        with patch.object(configured_service.worker_restart,'runtime_identity',return_value=identity):
            configured_service.claim(owners,launch,identity)
            original_grants={key:value for key,value in owners.values.items()
                             if key.startswith('configured-experiment:') and not key.endswith(':terminal')}
            changed=__import__('copy').deepcopy(launch)
            changed['query_id']='T002.txt'
            with self.assertRaisesRegex(RuntimeError,'Run identifier'):
                configured_service.claim(owners,changed,identity)
        current_grants={key:value for key,value in owners.values.items()
                        if key.startswith('configured-experiment:') and not key.endswith(':terminal')}
        self.assertEqual(current_grants,original_grants)

    def test_sidecar_config_health_and_snapshot_urls_share_overridden_endpoint(self):
        resources=self.cfg.snapshot()['resources']
        resources.update(sidecar_http_port=6433,sidecar_grpc_port=6434,
                         qdrant_binary='/mock/qdrant')
        requested=[]
        def fake_get(url,timeout):
            requested.append((url,timeout))
            if len(requested)==1:
                raise qdrant_service.requests.ConnectionError()
            return types.SimpleNamespace(raise_for_status=lambda:None,
                                         json=lambda:{'version':'1.20.0'})
        process=FakeProcess(None)
        calls=[]
        def popen(command,**kwargs):
            process.command=command;calls.append((command,kwargs));return process
        with tempfile.TemporaryDirectory() as directory, \
             patch.object(qdrant_service.requests,'get',side_effect=fake_get), \
             patch.object(qdrant_service.subprocess,'Popen',side_effect=popen), \
             patch.object(qdrant_service,'sleep',lambda _:None):
            with qdrant_service.sidecar(Path(directory),snapshot='/cache/snapshot',
                                        collection='col',resources=resources):
                config=json.loads((Path(directory)/'config.yaml').read_text(encoding='utf-8'))
                self.assertEqual(config['service'],{'host':'127.0.0.1','http_port':6433,'grpc_port':6434})
            self.assertTrue(process.terminated)
        self.assertEqual([url for url,_ in requested],
                         ['http://127.0.0.1:6433/','http://127.0.0.1:6433/'])
        self.assertEqual(calls[0][0][:2],['/mock/qdrant','--config-path'])
        self.assertIn('/cache/snapshot:col',calls[0][0])

    def test_cli_bootstrap_preserves_module_argv_and_cleans_stale_auth_without_secret_files(self):
        command,environment=bootstrap.build_launch(self.cfg,'pipeline_v2.m3',['search','--help'],
            parent={'MODAL_TOKEN_ID':'stale-id','MODAL_TOKEN_SECRET':'stale-secret','MODAL_PROFILE':'wrong',
                    'KEEP':'yes'})
        self.assertEqual(command[-2:],['search','--help'])
        self.assertEqual(environment['MODAL_PROFILE'],'local')
        self.assertNotIn('MODAL_TOKEN_ID',environment)
        self.assertNotIn('MODAL_TOKEN_SECRET',environment)
        self.assertEqual(environment['KEEP'],'yes')
        self.assertNotIn('stale-secret',json.dumps(environment))

    def test_cli_run_uses_explicit_module_and_does_not_write_or_send_configuration_file(self):
        with patch.object(bootstrap.subprocess,'run',return_value=types.SimpleNamespace(returncode=7)) as run:
            status=bootstrap.run_module(self.cfg,'pipeline_v2.m3',['search','--help'],
                                        root=self.root,parent={'MODAL_TOKEN_SECRET':'stale'})
        self.assertEqual(status,7)
        args,kwargs=run.call_args
        self.assertEqual(args[0][-3:],['pipeline_v2.m3','search','--help'])
        self.assertEqual(kwargs['cwd'],self.root)
        self.assertFalse(kwargs['shell'])
        child_env=kwargs['env']
        self.assertNotIn('MODAL_TOKEN_SECRET',child_env)
        self.assertNotIn('COLIEE_CONFIG_BOOTSTRAP',child_env)
        self.assertFalse((self.root/'pipeline_v2/.env.generated').exists())

    def test_configured_cli_passes_resolved_snapshot_content_to_child(self):
        observed={}
        def fake_run(command,**kwargs):
            observed['command']=command
            observed['environment']=kwargs['env']
            observed['cwd']=kwargs['cwd']
            snapshot_arg=command[command.index('--configuration-snapshot')+1]
            observed['snapshot']=json.loads(Path(snapshot_arg).read_text(encoding='utf-8'))
            return types.SimpleNamespace(returncode=0)
        with patch.object(bootstrap.subprocess,'run',side_effect=fake_run):
            status=bootstrap.run_module(self.cfg,'pipeline_v2.experiments.cm4_modal_runtime.configured',
                ['inspect','--manifest','manifest.json','--workdir','work','--spec','spec.json'],
                root=self.root,parent={'MODAL_PROFILE':'profile-B','MODAL_TOKEN_SECRET':'stale-secret'})
        self.assertEqual(status,0)
        self.assertEqual(observed['snapshot'],self.cfg.snapshot())
        self.assertEqual(observed['environment']['MODAL_PROFILE'],'local')
        self.assertNotIn('MODAL_TOKEN_SECRET',observed['environment'])
        self.assertIn('--configuration-snapshot',observed['command'])
        self.assertNotIn('--config',observed['command'])
        self.assertEqual(observed['cwd'],self.root)

    def test_portable_spec_allows_only_checkout_path_relocation(self):
        from pipeline_v2.experiments.cm4_modal_runtime.configured import relocate_spec
        original={'version':'cm4-configured-fresh-v1','configuration_sha256':'a'*64,
                  'data_root':'G:/checkout-A','workdir':'G:/checkout-A/work',
                  'job_dir':'G:/checkout-A/work/native','query_id':'T001.txt',
                  'settings':{'search_limit':50}}
        moved={**original,'data_root':'H:/checkout-B','workdir':'H:/checkout-B/work',
               'job_dir':'H:/checkout-B/work/native'}
        self.assertEqual(relocate_spec(original,moved),moved)
        semantic_change={**moved,'query_id':'T002.txt'}
        with self.assertRaisesRegex(ValueError,'semantics'):
            relocate_spec(original,semantic_change)

    def test_terminal_result_finalization_keeps_grant_and_releases_only_matching_owner(self):
        launch=self._launch();owners=FakeOwners()
        identity={'input_id':'in-invocation','function_call_id':'fc-invocation',
                  'task_id':'ta-task1'}
        with patch.object(configured_service.worker_restart,'runtime_identity',return_value=identity):
            grant,_=configured_service.claim(owners,launch,identity)
        matching=grant['value']['owner']
        owners.put('global-cpu-owner',matching,skip_if_exists=True)
        result={'status':'complete','safe_to_resume':False,'saved':True}
        self.assertEqual(configured_service.finalize_terminal(owners,grant,result,
                         launch['target_run_id']),result)
        self.assertIsNone(owners.get('global-cpu-owner'))
        self.assertEqual(owners.get(grant['key']),grant['value'])
        marker=owners.get(grant['key']+':terminal')
        self.assertEqual(marker['run_id'],launch['target_run_id'])
        owners.put('global-cpu-owner',{'other':'owner'},skip_if_exists=True)
        configured_service.finalize_terminal(owners,grant,result,launch['target_run_id'])
        self.assertEqual(owners.get('global-cpu-owner'),{'other':'owner'})

    def test_qdrant_endpoint_rejects_non_loopback_and_bad_ports(self):
        for resources in ({'sidecar_host':'example.com'},
                          {'sidecar_http_port':70000},
                          {'sidecar_http_port':6333,'sidecar_grpc_port':6333}):
            with self.subTest(resources=resources), self.assertRaises(ValueError):
                qdrant_service.sidecar_endpoint(resources)


if __name__=='__main__':
    unittest.main()
