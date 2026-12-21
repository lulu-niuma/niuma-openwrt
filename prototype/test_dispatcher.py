import json
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from datetime import datetime, timezone
from admission import Admission
from build_request import reserve_request
from dispatcher import Dispatcher, REPO

class DispatcherTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        policy=json.loads((Path(__file__).resolve().parents[1]/"catalog/build-policy.json").read_text())
        policy["access"]["public_submission_enabled"]=True
        self.admission=Admission(Path(self.tmp.name)/"db.sqlite",policy)
        self.payload=dict(device="x86-64-generic",profile="custom",extra_packages=["curl"])
        self.locks=dict(workflow_commit="a"*40,package_lock_sha256="b"*64)
        self.now=datetime(2026,12,21,17,0,tzinfo=timezone.utc)
        self.calls=[]
        self.response=dict(workflow_run_id=123,run_url="https://api.github.com/repos/"+REPO+"/actions/runs/123",html_url="https://github.com/"+REPO+"/actions/runs/123")
    def reserve(self,rid):
        return reserve_request(self.admission,"user","normal",rid,self.payload,self.now,**self.locks)["state"]
    def transport(self,ref,inputs,token):
        self.calls.append((ref,inputs,token))
        if isinstance(self.response,Exception): raise self.response
        return self.response
    def dispatcher(self,enabled=True):
        return Dispatcher(self.admission,ref="refs/tags/niuma-build-fixture",token="fixture",enabled=enabled,transport=self.transport,lock_verifier=lambda *args: True,**self.locks)
    def test_disabled_default(self):
        self.reserve("a")
        self.assertEqual(self.dispatcher(False).dispatch("user","a",self.payload),{"state":"disabled"})
        self.assertEqual(self.calls,[])
    def test_concurrent_only_one_network_call(self):
        self.reserve("a")
        d=self.dispatcher()
        with ThreadPoolExecutor(max_workers=8) as pool:
            results=list(pool.map(lambda i:d.dispatch("user","a",self.payload),range(8)))
        self.assertEqual(len(self.calls),1)
        self.assertEqual(sum(r["state"]=="submitted" for r in results),1)
        self.assertEqual(sum(r["state"]=="not-claimed" for r in results),7)
    def test_uncertain_no_retry_or_refund(self):
        self.reserve("a")
        self.response=TimeoutError()
        d=self.dispatcher()
        self.assertEqual(d.dispatch("user","a",self.payload),{"state":"uncertain"})
        self.assertEqual(d.dispatch("user","a",self.payload),{"state":"not-claimed"})
        self.assertEqual(self.reserve("b"),"reserved")
        self.assertEqual(self.reserve("c"),"quota-exceeded")
        self.assertEqual(len(self.calls),1)
    def test_wrong_payload_or_principal(self):
        self.reserve("a")
        d=self.dispatcher()
        self.assertEqual(d.dispatch("user","a",dict(self.payload,extra_packages=["htop"])),{"state":"not-claimed"})
        self.assertEqual(d.dispatch("other","a",self.payload),{"state":"not-claimed"})
        self.assertEqual(self.calls,[])
    def test_malformed_response(self):
        self.reserve("a")
        self.response=dict(self.response,html_url="https://example.invalid")
        d=self.dispatcher()
        self.assertEqual(d.dispatch("user","a",self.payload),{"state":"uncertain"})
        self.assertEqual(d.dispatch("user","a",self.payload),{"state":"not-claimed"})
    def test_crash_after_claim(self):
        self.reserve("a")
        normalized=__import__("build_request").normalize(**self.payload,**self.locks)
        self.assertTrue(self.admission.claim_dispatch("user","a",normalized["fingerprint"]))
        self.assertEqual(self.dispatcher().dispatch("user","a",self.payload),{"state":"not-claimed"})
        self.assertEqual(self.calls,[])
if __name__=="__main__":
    unittest.main()
