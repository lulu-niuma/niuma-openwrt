import unittest
import sqlite3
import tempfile
from pathlib import Path
from urllib.parse import urlsplit, parse_qs
from github_login import GithubLogin

class LoginTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.db=Path(self.tmp.name)/"users.db"
        self.calls=[]
        self.user_id=123
        self.account_type="User"
        self.fail_token=False
        self.login=GithubLogin(self.db,"test-client","test-secret","https://example.invalid/callback",admin_ids=(999,),transport=self.provider)
    def provider(self,url,**kwargs):
        self.calls.append((url,kwargs))
        if url.endswith("access_token"):
            return {"error":"bad_verification_code"} if self.fail_token else {"access_token":"test-user-token"}
        self.assertEqual(kwargs,{"token":"test-user-token"})
        return {"id":self.user_id,"type":self.account_type,"login":"not-a-trusted-role","site_admin":True}
    def start(self,now=1000):
        result=self.login.start(now)
        params=parse_qs(urlsplit(result["url"]).query,keep_blank_values=True)
        return params,result["browser_cookie"]
    def complete(self,now=1000):
        params,browser=self.start(now)
        return self.login.finish(params["state"][0],browser,"code",now)
    def test_login_and_pkce(self):
        params,browser=self.start()
        self.assertEqual(params["scope"],[""])
        self.assertEqual(params["code_challenge_method"],["S256"])
        self.assertEqual(len(params["code_challenge"][0]),43)
        session=self.login.finish(params["state"][0],browser,"code",1001)
        self.assertEqual(self.login.identity(session,1002),("github:123","normal"))
        import hashlib,base64
        verifier=self.calls[0][1]["form"]["code_verifier"]
        self.assertEqual(params["code_challenge"][0],base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode())
        self.assertNotIn("test-user-token",self.db.read_bytes().decode("latin1"))
        self.assertNotIn(session,self.db.read_bytes().decode("latin1"))
    def test_wrong_browser_and_state(self):
        p,b=self.start()
        with self.assertRaises(ValueError): self.login.finish(p["state"][0],"wrong","code",1001)
        with self.assertRaises(ValueError): self.login.finish("wrong",b,"code",1001)
        self.assertEqual(self.calls,[])
    def test_expired_and_replay(self):
        p,b=self.start()
        with self.assertRaises(ValueError): self.login.finish(p["state"][0],b,"code",1600)
        p,b=self.start(2000)
        self.login.finish(p["state"][0],b,"code",2001)
        with self.assertRaises(ValueError): self.login.finish(p["state"][0],b,"code",2002)
    def test_admin_by_numeric_id_only(self):
        self.user_id=999
        self.assertEqual(self.login.identity(self.complete(),1001),("github:999","admin"))
        self.user_id=123
        self.assertEqual(self.login.identity(self.complete(),1001),("github:123","normal"))
    def test_expired_session_and_logout(self):
        session=self.complete()
        self.assertIsNone(self.login.identity(session,29800))
        session=self.complete(30000)
        self.login.logout(session)
        self.assertIsNone(self.login.identity(session,30001))
    def test_provider_failure_and_invalid_account(self):
        self.fail_token=True
        with self.assertRaises(ValueError): self.complete()
        self.fail_token=False
        self.account_type="Bot"
        with self.assertRaises(ValueError): self.complete()
    def test_no_insecure_callback(self):
        with self.assertRaises(ValueError): GithubLogin(self.db,"id","secret","http://example.invalid/callback")
    def test_invalid_session(self):
        self.assertIsNone(self.login.identity("fake",1000))
        self.assertIsNone(self.login.identity(None,1000))

if __name__=="__main__":
    unittest.main()
