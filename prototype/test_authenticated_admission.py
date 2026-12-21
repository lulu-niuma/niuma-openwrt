import json
import tempfile
import unittest
from pathlib import Path
from datetime import datetime, timezone
from urllib.parse import parse_qs, urlsplit
from admission import Admission
from github_login import GithubLogin
from authenticated_admission import AuthenticatedAdmission

class AuthenticatedAdmissionTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.db=Path(self.tmp.name)/"service.sqlite"
        self.now=datetime(2026,12,21,17,0,tzinfo=timezone.utc)
        self.policy=json.loads((Path(__file__).resolve().parents[1]/"catalog/build-policy.json").read_text())
        self.uid=100
        self.login=GithubLogin(self.db,"fixture","fixture","https://example.invalid/callback",
            admin_ids=(999,),transport=self.provider)
        self.payload=dict(device="x86-64-generic",profile="custom",extra_packages=["curl"])
    def provider(self,url,**kwargs):
        if url.endswith("access_token"): return {"access_token":"fixture"}
        return {"id":self.uid,"type":"User"}
    def session(self,uid):
        self.uid=uid
        started=self.login.start(int(self.now.timestamp()))
        state=parse_qs(urlsplit(started["url"]).query)["state"][0]
        return self.login.finish(state,started["browser_cookie"],"code",int(self.now.timestamp()))
    def service(self,opened=False):
        self.policy["access"]["public_submission_enabled"]=opened
        return AuthenticatedAdmission(self.login,Admission(self.db,self.policy),
            workflow_commit="a"*40,package_lock_sha256="b"*64)
    def submit(self,svc,session,rid,payload=None):
        return svc.submit(session,rid,self.payload if payload is None else payload,now=self.now)["state"]
    def test_closed_by_default_and_admin(self):
        svc=self.service()
        self.assertEqual(self.submit(svc,self.session(100),"a"),"denied")
        self.assertEqual(self.submit(svc,self.session(999),"a"),"reserved")
    def test_two_per_real_account_not_session(self):
        svc=self.service(True)
        one=self.session(100)
        two=self.session(100)
        other=self.session(101)
        self.assertEqual(self.submit(svc,one,"a"),"reserved")
        self.assertEqual(self.submit(svc,two,"b"),"reserved")
        self.assertEqual(self.submit(svc,two,"c"),"quota-exceeded")
        self.assertEqual(self.submit(svc,other,"c"),"reserved")
    def test_anonymous_and_role_spoof(self):
        svc=self.service(True)
        self.assertEqual(self.submit(svc,None,"a"),"unauthenticated")
        session=self.session(100)
        for extra in ({"role":"admin"},{"principal":"github:999"},{"verified_cache":True}):
            with self.assertRaises(ValueError):
                self.submit(svc,session,"a",dict(self.payload,**extra))
        self.assertEqual(self.submit(svc,session,"a"),"reserved")
    def test_logout(self):
        svc=self.service(True)
        session=self.session(100)
        self.login.logout(session)
        self.assertEqual(self.submit(svc,session,"a"),"unauthenticated")
if __name__=="__main__":
    unittest.main()
