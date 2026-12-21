import copy
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from admission import Admission
from build_request import DEVICE, TYFZA1_DEVICE, TYFZA1_ARTIFACT_SHA256
from build_lock import PREFIX, REPOSITORY, check_tyfza1_lock, Tyfza1LockVerifier
from dispatcher import Dispatcher

REF = "refs/tags/niuma-build-fixture"
COMMIT = "a" * 40
LOCK = TYFZA1_ARTIFACT_SHA256

class BuildLockTests(unittest.TestCase):
    def setUp(self):
        self.data = {
            PREFIX+"git/ref/tags/niuma-build-fixture": {"ref": REF, "object": {"type": "commit", "sha": COMMIT}},
            PREFIX+"rulesets/1": {"id":1, "source_type":"Repository", "source":REPOSITORY,
                "target":"tag", "enforcement":"active", "bypass_actors":[],
                "conditions":{"ref_name":{"include":[REF],"exclude":[]}},
                "rules":[{"type":"update"},{"type":"deletion"}]},
            PREFIX+"environments/tyfza1-owner-build": {"name":"tyfza1-owner-build",
                "deployment_branch_policy":{"protected_branches":False,"custom_branch_policies":True},
                "protection_rules":[{"type":"required_reviewers","reviewers":[
                    {"type":"User","reviewer":{"login":"lulu2020"}}]}]},
            PREFIX+"environments/tyfza1-owner-build/deployment-branch-policies?per_page=100": {
                "total_count":1,"branch_policies":[{"name":REF.removeprefix("refs/tags/"),"type":"tag"}]},
            PREFIX+"contents/.github/workflows/repack-tyfza1.yml?ref="+COMMIT: {
                "type":"file","path":".github/workflows/repack-tyfza1.yml","sha":"c"*40},
            PREFIX+"releases/491634095": {"id":491634095,"tag_name":"resources-tyfza1-79bc56c-e5c2393",
                "draft":True,"prerelease":True,"assets":[{"id":917208335,
                    "name":"tyfza1-imagebuilder.zip","size":125444383,
                    "state":"uploaded","digest":"sha256:"+LOCK}]}}
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        policy=json.loads((Path(__file__).resolve().parents[1]/"catalog/build-policy.json").read_text())
        self.admission=Admission(Path(self.tmp.name)/"requests.db",policy)

    def check(self, device=TYFZA1_DEVICE, lock=LOCK):
        return check_tyfza1_lock(self.data.__getitem__,1,device,REF,COMMIT,lock)

    def test_exact_metadata(self):
        self.assertEqual(self.check(),())
        self.assertNotEqual(self.check(DEVICE),())
        self.assertNotEqual(self.check(lock="b"*64),())

    def test_missing_bypass_field_not_assumed_empty(self):
        self.data[PREFIX+"rulesets/1"].pop("bypass_actors")
        self.assertIn("tag-protection-not-proven",self.check())

    def test_rules_disabled_excluded_or_bypassed(self):
        for change in ({"enforcement":"evaluate"},{"bypass_actors":[{"actor_id":1}]},
                       {"conditions":{"ref_name":{"include":[REF],"exclude":[REF]}}},
                       {"rules":[{"type":"deletion"}]}):
            original=copy.deepcopy(self.data[PREFIX+"rulesets/1"])
            self.data[PREFIX+"rulesets/1"].update(change)
            self.assertIn("tag-protection-not-proven",self.check())
            self.data[PREFIX+"rulesets/1"]=original

    def test_environment_must_require_owner_and_exact_tag(self):
        key=PREFIX+"environments/tyfza1-owner-build"
        policy_key=key+"/deployment-branch-policies?per_page=100"
        original=copy.deepcopy(self.data[key])
        self.data[key]["protection_rules"]=[]
        self.assertIn("environment-protection-not-proven",self.check())
        self.data[key]=original
        for policies in ([{"name":"main","type":"branch"}],
                         [{"name":REF.removeprefix("refs/tags/")}],
                         [{"name":"niuma-build-*","type":"tag"}],
                         [{"name":REF.removeprefix("refs/tags/"),"type":"tag"},{"name":"main","type":"branch"}]):
            self.data[policy_key]={"total_count":len(policies),"branch_policies":policies}
            self.assertIn("environment-tag-policy-not-proven",self.check())

    def test_moved_tag_and_changed_archive(self):
        self.data[PREFIX+"git/ref/tags/niuma-build-fixture"]["object"]["sha"]="d"*40
        self.data[PREFIX+"releases/491634095"]["assets"][0]["digest"]="sha256:"+"0"*64
        self.assertIn("tag-commit-mismatch",self.check())
        self.assertIn("resource-metadata-mismatch",self.check())

    def test_unavailable_metadata_is_closed(self):
        del self.data[PREFIX+"rulesets/1"]
        self.assertEqual(self.check(),("metadata-unavailable",))

    def test_dispatcher_not_ready_without_real_verifier_and_x86_stays_closed(self):
        args=dict(ref=REF,workflow_commit=COMMIT,package_lock_sha256=LOCK,token="fixture",enabled=True)
        d=Dispatcher(self.admission,device=TYFZA1_DEVICE,**args)
        self.assertFalse(d.ready())
        verified=Tyfza1LockVerifier(self.data.__getitem__,1)
        x=Dispatcher(self.admission,device=DEVICE,lock_verifier=lambda *a: True,**args)
        self.assertFalse(x.ready())
        t=Dispatcher(self.admission,device=TYFZA1_DEVICE,lock_verifier=verified,**args)
        self.assertTrue(t.ready())
        self.data[PREFIX+"rulesets/1"]["enforcement"]="disabled"
        self.assertFalse(t.ready())

if __name__=="__main__":
    unittest.main()
