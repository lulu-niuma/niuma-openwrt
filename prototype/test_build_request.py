import unittest
import json
from pathlib import Path
from build_request import normalize, reserve_request, REQUIRED, OPTIONAL, TYFZA1_ARTIFACT_SHA256
from admission import Admission
from datetime import datetime, timezone
from tempfile import TemporaryDirectory

class BuildRequestTests(unittest.TestCase):
    def request(self, packages=None, profile="custom", device="x86-64-generic", **kw):
        trusted=dict(workflow_commit="a"*40,package_lock_sha256="b"*64)
        trusted.update(kw)
        return normalize(device,profile,[] if packages is None else packages,**trusted)

    def test_same_selection_same_identity(self):
        a=self.request(["curl","htop","curl"])
        b=self.request(["htop","curl"])
        self.assertEqual(a,b)
        self.assertEqual(a["workflow_inputs"]["extra_packages"],"curl htop")

    def test_equivalent_profiles(self):
        self.assertEqual(self.request(profile="diagnostics"),self.request(["iperf3","htop"]))
        self.assertEqual(self.request(profile="base"),self.request())

    def test_new_build_inputs_change_identity(self):
        a=self.request(["curl"])["fingerprint"]
        self.assertNotEqual(a,self.request(["htop"])["fingerprint"])
        self.assertNotEqual(a,self.request(["curl"],workflow_commit="c"*40)["fingerprint"])
        self.assertNotEqual(a,self.request(["curl"],package_lock_sha256="d"*64)["fingerprint"])

    def test_wrong_device_closed(self):
        for device in ("tyfza1-2p5g","unknown"):
            with self.assertRaises(ValueError): self.request(device=device)

    def test_verified_tyfza1_variants(self):
        a=self.request(device="tyfza1-2p5g",profile="original",package_lock_sha256=TYFZA1_ARTIFACT_SHA256)
        b=self.request(device="tyfza1-2p5g",profile="without-tcpdump",package_lock_sha256=TYFZA1_ARTIFACT_SHA256)
        self.assertNotEqual(a["fingerprint"],b["fingerprint"])
        self.assertEqual(b["workflow_inputs"]["source_run"],"50834093692")
        self.assertEqual(b["workflow_inputs"]["variant"],"without-tcpdump")
        self.assertEqual(b["identity"]["release_id"],491634095)
        self.assertEqual(b["identity"]["release_asset_id"],917208335)
        for profile,packages,lock in [("original",["curl"],TYFZA1_ARTIFACT_SHA256),("custom",[],TYFZA1_ARTIFACT_SHA256),("original",[],"b"*64)]:
            with self.assertRaises(ValueError):
                self.request(packages,device="tyfza1-2p5g",profile=profile,package_lock_sha256=lock)

    def test_invalid_packages(self):
        for packages in (["xray-core"],["-luci"],["curl\nhtop"],["curl;id"],"curl",[None],["curl"]*33):
            with self.assertRaises(ValueError): self.request(packages)

    def test_profile_conflict(self):
        with self.assertRaises(ValueError): self.request(["curl"],profile="base")
        with self.assertRaises(ValueError): self.request(profile="unknown")

    def test_lock_required(self):
        with self.assertRaises(ValueError): self.request(workflow_commit="main")
        with self.assertRaises(ValueError): self.request(package_lock_sha256="")

    def test_catalog_matches_allowlist(self):
        path=Path(__file__).resolve().parents[1]/"catalog/devices.json"
        devices=json.loads(path.read_text())["devices"]
        packages=next(d["packages"] for d in devices if d["id"]=="x86-64-generic")
        self.assertEqual(set(packages["required"]),REQUIRED)
        self.assertEqual(set(packages["optional"]),OPTIONAL)

class AdmissionIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.tmp=TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        policy=json.loads((Path(__file__).resolve().parents[1]/"catalog/build-policy.json").read_text())
        policy["access"]["public_submission_enabled"]=True
        self.admission=Admission(Path(self.tmp.name)/"requests.db",policy)
        self.now=datetime(2026,12,21,15,59,tzinfo=timezone.utc)
        self.payload=dict(device="x86-64-generic",profile="custom",extra_packages=["htop","curl"])
    def submit(self, rid, payload=None, role="normal"):
        return reserve_request(self.admission,"user1",role,rid,self.payload if payload is None else payload,self.now,workflow_commit="a"*40,package_lock_sha256="b"*64)
    def test_invalid_does_not_consume(self):
        for payload in (dict(self.payload,device="tyfza1-2p5g"),
                        dict(self.payload,extra_packages=["invalid"]),
                        dict(self.payload,role="admin"),
                        dict(self.payload,verified_cache=True)):
            with self.assertRaises(ValueError): self.submit("bad",payload)
        self.assertEqual(self.submit("1")["state"],"reserved")
        self.assertEqual(self.submit("2")["state"],"reserved")
        self.assertEqual(self.submit("3"),{"state":"quota-exceeded"})
    def test_tyfza1_long_term_resource_and_shared_quota(self):
        payload=dict(device="tyfza1-2p5g",profile="original",extra_packages=[])
        def submit(rid,now):
            return reserve_request(self.admission,"user1","normal",rid,payload,now,workflow_commit="a"*40,package_lock_sha256=TYFZA1_ARTIFACT_SHA256)
        with self.assertRaises(ValueError):
            submit("invalid-time",datetime(2027,1,5,12))
        self.assertEqual(submit("after-old-expiry",datetime(2027,1,5,12,tzinfo=timezone.utc))["state"],"reserved")
        self.assertEqual(submit("1",self.now)["state"],"reserved")
        self.assertEqual(self.submit("2")["state"],"reserved")
        self.assertEqual(submit("3",self.now)["state"],"quota-exceeded")

    def test_same_request_no_second_reservation(self):
        first=self.submit("1")
        self.assertEqual(first["state"],"reserved")
        self.assertEqual(first["build"]["workflow_inputs"]["extra_packages"],"curl htop")
        self.assertEqual(self.submit("1",dict(self.payload,extra_packages=["curl","htop","curl"])),{"state":"duplicate"})
        self.assertEqual(self.submit("1",dict(self.payload,extra_packages=["tcpdump"])),{"state":"conflict"})
        self.assertEqual(self.submit("2")["state"],"reserved")
        self.assertEqual(self.submit("3"),{"state":"quota-exceeded"})
    def test_closed_vip_and_invalid_request_id(self):
        self.assertEqual(self.submit("vip",role="vip"),{"state":"denied"})
        with self.assertRaises(ValueError): self.submit("")

if __name__=="__main__":
    unittest.main()
