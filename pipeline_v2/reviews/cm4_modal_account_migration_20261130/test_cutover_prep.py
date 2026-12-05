from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase,main
from unittest.mock import patch
from . import fence_source as fence,target_runtime as target


class CutoverPrepTests(TestCase):
    def test_fence_cancels_only_exact_input_and_retains_owner(self):
        calls=[];owners=SimpleNamespace(get=lambda key:fence.EXPECTED_OWNER)
        call=SimpleNamespace(cancel=lambda **kwargs:calls.append(kwargs))
        with TemporaryDirectory() as temporary,patch.object(fence,'verify_backup'),patch.object(fence,'_source_metadata'):
            output=Path(temporary)/'fence'
            result=fence.fence(Path(temporary),output,object(),owners,call,confirmed=True,source_workspace='old-actual-workspace')
            self.assertEqual(calls,[{'terminate_containers':False}])
            self.assertTrue(result['owner_and_grants_retained'])
            self.assertFalse(result['terminal_receipt_observed'])
            with self.assertRaises(ValueError):fence.fence(Path(temporary),output,object(),owners,call,confirmed=True,source_workspace='old-actual-workspace')

    def test_wrong_owner_or_no_confirmation_never_cancels(self):
        calls=[];call=SimpleNamespace(cancel=lambda **kw:calls.append(kw))
        with TemporaryDirectory() as temporary,patch.object(fence,'verify_backup'),patch.object(fence,'_source_metadata'):
            for confirmed in (False,True):
                with self.assertRaises((ValueError,RuntimeError)):
                    fence.fence(temporary,Path(temporary)/'new',object(),SimpleNamespace(get=lambda k:{}),call,confirmed=confirmed,source_workspace='old-actual-workspace')
            self.assertEqual(calls,[])

    def test_target_profile_workspace_and_env_overrides_rejected(self):
        for args in [('aitestvip1','old','main','aitestvip1',{}),('new','new','main','old',{}),
                     ('new','new','main','new',{'MODAL_TOKEN_ID':'not-a-real-token'})]:
            profile,workspace,environment,current,environ=args
            with self.assertRaises(ValueError):target.require_target(profile,workspace,environment,current_profile=current,environ=environ)

    def test_target_capture_binds_distinct_ids_without_model_calls(self):
        with TemporaryDirectory() as temporary,patch.dict('os.environ',{},clear=True),patch.object(target,'old_source_workspace',return_value='old-actual-workspace'):
            lookup=lambda app,cls,method,environment:'fu-'+method
            path=Path(temporary)/'target.json'
            result=target.capture(path,'cm4-new','new-workspace','main',identity_lookup=lambda e:{'workspace':'new-workspace','environment':e},method_lookup=lookup,current_profile='cm4-new')
            self.assertEqual(len(set(result['function_ids'].values())),4)
            self.assertEqual(result['new_model_requests'],0)
            self.assertFalse(result['migration_execution_authorized'])
            with self.assertRaises(ValueError):target.capture(Path(temporary)/'bad.json','cm4-new','new-workspace','main',identity_lookup=lambda e:{'workspace':'aitestvip1','environment':e},method_lookup=lookup,current_profile='cm4-new')

    def test_identity_only_before_deploy_and_old_ids_rejected(self):
        with TemporaryDirectory() as temporary,patch.dict('os.environ',{},clear=True),patch.object(target,'old_source_workspace',return_value='old-actual-workspace'):
            args=('cm4-new','new-workspace','main')
            identity=lambda e:{'workspace':'new-workspace','environment':e}
            result=target.identify(Path(temporary)/'identity.json',*args,identity_lookup=identity,current_profile='cm4-new')
            self.assertFalse(result['migration_execution_authorized'])
            with self.assertRaises(ValueError):
                target.capture(Path(temporary)/'ids.json',*args,identity_lookup=identity,
                    method_lookup=lambda *args:next(iter(target.OLD_IDS)),current_profile='cm4-new')

    def test_different_profile_cannot_reuse_source_workspace(self):
        with patch.object(target,'old_source_workspace',return_value='different-from-profile'):
            with self.assertRaisesRegex(ValueError,'same authenticated workspace'):
                target.require_target('cm4-new','different-from-profile','main',current_profile='cm4-new',environ={})


if __name__=='__main__':main()
