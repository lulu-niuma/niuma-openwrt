import unittest
import json
from pathlib import Path
from build_request import normalize, REQUIRED, OPTIONAL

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

if __name__=="__main__":
    unittest.main()
