"""Closed new experiment order, one CPU deploy, and collect-only re-entry."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from contextlib import redirect_stdout
from io import StringIO
import unittest
from unittest.mock import patch

from pipeline_v2.agent_harness.contracts import fingerprint
from pipeline_v2.experiments.cm4_modal_runtime import campaign
from pipeline_v2.experiments.cm4_modal_runtime.bundle import read_json,write_once,digest
from pipeline_v2.experiments.cm4_modal_runtime import handoff_operator
from pipeline_v2.deployments.modal_cm4_runtime import query_compare_service as service
from .test_resume_service import MemoryOwners


class QueryUpgradeCampaignTests(unittest.TestCase):
    def test_new_campaign_pins_two_scopes_and_dry_run_never_spawns(self):
        with TemporaryDirectory(dir=Path.cwd()/'cache')as directory:
            root=Path(directory);packages=[]
            for stage in ('attribution-query-supplement','fresh-case'):
                folder=root/'cache/cm4-prepared'/stage;folder.mkdir(parents=True)
                write_once(folder/'plan.json',{'stage':stage,'bundle_id':'a'*24,'profile':'vanmmm400','environment':'main'})
                packages.append({'stage':stage,'package':str(folder.relative_to(root)),
                                 'plan_sha256':digest(folder/'plan.json'),'bundle_id':'a'*24})
            value={'version':'cm4-attribution-query-supplement-campaign-v2','order':[p['stage']for p in packages],
                   'packages':packages,'controller_calls_in_t1':4,'inference_actor':'AG/user','prepare_provider_calls':0}
            path=root/'campaign.json';write_once(path,value)
            path.with_suffix('.sha256').write_text(digest(path)+'\n',encoding='ascii')
            self.assertEqual(campaign.load(path,root),value)
            with patch.object(campaign.subprocess,'run',side_effect=AssertionError('No process')):
                stream=StringIO()
                with redirect_stdout(stream):result=campaign.run(path,root,dry_run=True)
                self.assertEqual(result['status'],'DRY_RUN')
                self.assertEqual(stream.getvalue().count('"step": "deploy_cpu"'),1)
            first=root/packages[0]['package'];execution=first/'execution'
            execution.mkdir();write_once(execution/'submission.json',{'call_id':'fc-saved'})
            steps=campaign.plan_steps(first,root)
            self.assertEqual([name for name,_ in steps],['collect'])
            (execution/'submission.json').unlink();write_once(execution/'admission.json',{'unknown':True})
            with self.assertRaisesRegex(ValueError,'unknown'):campaign.plan_steps(first,root)

    def test_new_comparison_preflight_rejects_old_owner_and_new_grant(self):
        with TemporaryDirectory(dir=Path.cwd()/'cache')as directory:
            root=Path(directory);config=service.launch('a'*64);write_once(root/'launch.json',config)
            plan={'stage':service.STAGE,'manifest_sha256':'a'*64,'target_run_id':service.RUN}
            owners=MemoryOwners({})
            handoff_operator._preflight(owners,plan,root)
            owners.entries['global-cpu-owner']={'old':'retained'}
            with self.assertRaises(RuntimeError):handoff_operator._preflight(owners,plan,root)
            self.assertEqual(owners.get('global-cpu-owner'),{'old':'retained'})
