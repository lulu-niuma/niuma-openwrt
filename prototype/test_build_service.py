import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from datetime import datetime, timezone
from admission import Admission
from build_request import DEVICE, TYFZA1_DEVICE, TYFZA1_ARTIFACT_SHA256
from dispatcher import Dispatcher, REPO
from build_service import BuildService

class LoginFixture:
    def identity(self,session,now):
        return ("github:123","normal") if session=="valid" else None

class BuildServiceTests(unittest.TestCase):
    def setUp(self):
        self.tmp=TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        policy=json.loads((Path(__file__).resolve().parents[1]/"catalog/build-policy.json").read_text())
        policy["access"]["public_submission_enabled"]=True
        self.admission=Admission(Path(self.tmp.name)/"requests.db",policy)
        self.now=datetime(2026,12,21,19,tzinfo=timezone.utc)
        self.calls=[]
        def route(device,lock):
            def transport(ref,inputs,token):
                self.calls.append((device,ref,inputs))
                rid=len(self.calls)
                return dict(workflow_run_id=rid,run_url=f"https://api.github.com/repos/{REPO}/actions/runs/{rid}",html_url=f"https://github.com/{REPO}/actions/runs/{rid}")
            return Dispatcher(self.admission,device=device,ref="refs/tags/niuma-build-fixture",workflow_commit="a"*40,package_lock_sha256=lock,token="fixture",enabled=True,transport=transport,lock_verifier=lambda *args: True)
        self.routes={DEVICE:route(DEVICE,"b"*64),TYFZA1_DEVICE:route(TYFZA1_DEVICE,TYFZA1_ARTIFACT_SHA256)}
        self.service=BuildService(LoginFixture(),self.admission,self.routes,enabled=True,admin_only=False)
        self.x86=dict(device=DEVICE,profile="custom",extra_packages=["curl"])
        self.ty=dict(device=TYFZA1_DEVICE,profile="without-tcpdump",extra_packages=[])
    def submit(self,rid,payload,session="valid"):
        return self.service.submit(session,rid,payload,now=self.now)
    def test_device_routing_and_shared_quota(self):
        self.assertEqual(self.submit("a",self.x86)["state"],"submitted")
        self.assertEqual(self.submit("b",self.ty)["state"],"submitted")
        self.assertEqual(self.submit("c",self.ty)["state"],"quota-exceeded")
        self.assertEqual(len(self.calls),2)
        self.assertEqual(self.calls[0][0],DEVICE)
        self.assertEqual(self.calls[0][2],{"profile":"custom","extra_packages":"curl"})
        self.assertEqual(self.calls[1][0],TYFZA1_DEVICE)
        self.assertEqual(self.calls[1][2]["source_run"],"50834093692")
        self.assertEqual(self.calls[1][2]["variant"],"without-tcpdump")
    def test_duplicate_and_cross_device_conflict(self):
        self.assertEqual(self.submit("a",self.ty)["state"],"submitted")
        self.assertEqual(self.submit("a",self.ty)["state"],"duplicate")
        self.assertEqual(self.submit("a",self.x86)["state"],"conflict")
        self.assertEqual(len(self.calls),1)
    def test_default_disabled_and_invalid_requests(self):
        disabled=BuildService(LoginFixture(),self.admission,self.routes)
        self.assertEqual(disabled.submit("valid","a",self.ty,now=self.now)["state"],"disabled")
        self.assertEqual(self.submit("a",self.ty,session="bad")["state"],"unauthenticated")
        self.assertEqual(self.submit("a",dict(self.ty,device="unknown"))["state"],"device-disabled")
        with self.assertRaises(ValueError):
            self.submit("a",dict(self.ty,role="admin"))
        with self.assertRaises(ValueError):
            self.submit("a",dict(self.ty,extra_packages=["curl"]))
        self.assertEqual(self.calls,[])
        self.assertEqual(self.submit("a",self.ty)["state"],"submitted")
    def test_mismatched_route_rejected(self):
        with self.assertRaises(ValueError):
            BuildService(LoginFixture(),self.admission,{TYFZA1_DEVICE:self.routes[DEVICE]})
        with self.assertRaises(ValueError):
            self.routes[DEVICE].dispatch("github:123","a",self.ty)

if __name__=="__main__":
    unittest.main()
