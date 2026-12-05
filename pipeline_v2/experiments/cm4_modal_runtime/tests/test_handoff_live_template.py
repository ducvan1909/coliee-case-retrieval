"""Launch-template transformation with real stage validators, no provider calls."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase,skipUnless

from pipeline_v2.experiments.cm4_modal_runtime import handoff_prepare as prepare
from pipeline_v2.experiments.cm4_modal_runtime.bundle import digest,read_json,write_once

ROOT=Path(__file__).resolve().parents[4]
OLD_B=ROOT/'cache/sbr2/launch.json'


class LiveTemplateTests(TestCase):
    def check_template(self,stage,template):
        before=deepcopy(template)
        with TemporaryDirectory(prefix='handoff-template-')as d:
            root=Path(d);base=root/'base.json';write_once(base,{'fixture':'request parsing only'})
            request=root/'request.json'
            write_once(request,{'version':prepare.REQUEST_VERSION,'stage':stage,
                'base_manifest':str(base),'base_manifest_sha256':digest(base),'launch_template':template})
            normalized,snapshot,_=prepare._request(root,request)
            run,launch=prepare._launch(normalized,snapshot,'b'*64)
            self.assertEqual(run,template['target_run_id'])
            self.assertEqual(launch['manifest_sha256'],'b'*64)
            self.assertEqual({k:v for k,v in launch.items()if k!='manifest_sha256'},
                             {k:v for k,v in before.items()if k!='manifest_sha256'})
            prepare._validate_launch(stage,launch,'b'*64,run)
            self.assertEqual(template,before)
            tampered=deepcopy(launch);tampered['max_new_controller_calls']+=1
            with self.assertRaises(ValueError):prepare._validate_launch(stage,tampered,'b'*64,run)
            return launch

    def test_fresh_survey_template_keeps_contract_and_budget_with_real_validator(self):
        from pipeline_v2.deployments.modal_cm4_runtime.fresh_case_service import launch as fresh_launch
        template=fresh_launch('a'*64)
        launch=self.check_template('fresh-case',template)
        self.assertEqual(launch['runtime_profile'],template['runtime_profile'])
        self.assertNotIn('survey_ab',launch)
        self.assertEqual(launch['query_contract'],template['query_contract'])
        self.assertEqual(launch['max_new_controller_calls'],1109)

    @skipUnless(OLD_B.exists(),'Historical approved B launch template unavailable')
    def test_b_template_keeps_nested_source_manifest_and_remaining_allowance(self):
        template=read_json(OLD_B)
        launch=self.check_template('survey-b-resume',template)
        self.assertEqual(launch['source_contract'],template['source_contract'])
        self.assertEqual(launch['max_new_controller_calls'],1096)
        self.assertIs(launch['allowance_reset'],False)
