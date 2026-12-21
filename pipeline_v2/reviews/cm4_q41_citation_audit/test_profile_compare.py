"""Independent small controls for audit profile/coverage interpretation."""
import dataclasses
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
import unittest
import sys

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
sys.path.insert(0,str(ROOT))
spec=importlib.util.spec_from_file_location('q41_profile_compare',HERE/'profile_compare.py')
comparison=importlib.util.module_from_spec(spec);spec.loader.exec_module(comparison)
from pipeline_v2.experiments.context_manager_v2.case_identity_profile import build_profile,validate_profile
from pipeline_v2.experiments.context_manager_v2.case_profile_projection import project


class ProfileInterpretationTests(unittest.TestCase):
    def test_disjoint_visible_spans_do_not_invent_gap_coverage(self):
        self.assertEqual(comparison.remaining([0,12],[[0,3],[8,12]]),[[3,8]])
        self.assertEqual(comparison.remaining([0,12],[[0,8],[4,12]]),[])

    def test_serialized_profile_keeps_hash_and_raw_offsets(self):
        raw=b'Court: Federal Court\nNeutral Citation: 2010 FC 12\n[1]\nJustice Alice Smith: Reasons.'
        profile=build_profile('001001.txt','candidate case','fixture',sha256(raw).hexdigest(),raw)
        rebuilt=comparison.profile_object(json.loads(json.dumps(profile.to_dict())))
        validate_profile(rebuilt,raw,expected_hash=sha256(raw).hexdigest(),expected_role='candidate case')
        self.assertEqual(rebuilt,profile)

    def test_same_width_source_mutation_does_not_validate(self):
        raw=b'[1]\nRouleau, J.\n: Reasons.'
        profile=build_profile('001001.txt','candidate case','fixture',sha256(raw).hexdigest(),raw)
        with self.assertRaises(ValueError):validate_profile(profile,raw.replace(b'Reasons',b'Changed'))

    def test_inferred_judge_is_not_projected_as_explicit(self):
        raw=b'[1]\nRouleau, J.\n: Reasons.'
        profile=build_profile('001001.txt','candidate case','fixture',sha256(raw).hexdigest(),raw)
        self.assertEqual(profile.field('judges').status,'inferred')
        self.assertEqual(project(profile,raw,fields=('judges',)),())

    def test_raw_storage_name_is_not_used_as_source_hash(self):
        raw=b'[1]\nReasons.'
        with self.assertRaises(ValueError):build_profile('001001.txt','candidate case','fixture','f'*64,raw)


if __name__=='__main__':unittest.main()
