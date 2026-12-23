import io
import json
import unittest
from urllib.parse import urlencode
from http_api import Application, SESSION, STATE

ORIGIN="https://builder.example.invalid"
TOKEN="a"*43
BROWSER="b"*43
class LoginFixture:
    callback=ORIGIN+"/api/login/callback"
    def __init__(self):
        self.active=True
    def start(self,now):
        return {"url":"https://github.com/login/oauth/authorize?state=fixture","browser_cookie":BROWSER}
    def finish(self,state,browser,code,now):
        if (state,browser,code)!=("fixture",BROWSER,"fixture-code"):
            raise ValueError("Invalid callback")
        self.active=True
        return TOKEN
    def identity(self,session,now):
        return ("github:123","admin") if self.active and session==TOKEN else None
    def logout(self,session):
        if session==TOKEN:
            self.active=False

class ServiceFixture:
    def __init__(self):
        self.calls=[]
    def submit(self,session,rid,payload,now):
        self.calls.append((session,rid,payload))
        return {"state":"submitted","run_id":123}

class HttpTests(unittest.TestCase):
    def setUp(self):
        self.login=LoginFixture()
        self.service=ServiceFixture()
        self.app=Application(self.login,self.service,ORIGIN,clock=lambda:1800000000)
    def request(self,path,method="GET",body=b"",query="",cookies="",origin=ORIGIN,host="builder.example.invalid",content_type="application/json"):
        env=dict(REQUEST_METHOD=method,PATH_INFO=path,QUERY_STRING=query,HTTP_COOKIE=cookies,
                 HTTP_HOST=host,HTTP_ORIGIN=origin,CONTENT_TYPE=content_type,CONTENT_LENGTH=str(len(body)))
        env["wsgi.input"]=io.BytesIO(body)
        response={}
        def start(status,headers):
            response.update(status=int(status.split()[0]),headers=headers)
        raw=b"".join(self.app(env,start))
        response["raw"]=raw
        try:
            response["body"]=json.loads(raw) if raw else None
        except ValueError:
            response["body"]=None
        return response
    def test_login_and_cookie_flags(self):
        r=self.request("/api/login")
        self.assertEqual(r["status"],303)
        self.assertTrue(any("Secure; HttpOnly; SameSite=Lax" in v for k,v in r["headers"] if k=="Set-Cookie"))
        r=self.request("/api/login/callback",query=urlencode(dict(state="fixture",code="fixture-code")),cookies=STATE+"="+BROWSER)
        self.assertEqual(r["status"],303)
        self.assertIn(("Location","/"),r["headers"])
        self.assertTrue(any(v.startswith(SESSION+"="+TOKEN) for k,v in r["headers"] if k=="Set-Cookie"))
    def test_callback_requires_browser_cookie(self):
        q=urlencode(dict(state="fixture",code="fixture-code"))
        self.assertEqual(self.request("/api/login/callback",query=q)["status"],400)
        self.assertEqual(self.request("/api/login/callback",query=q+"&state=other",cookies=STATE+"="+BROWSER)["status"],400)
    def test_submit_and_origin(self):
        body=json.dumps({"request_id":"a","payload":{"device":"tyfza1-2p5g","profile":"original","extra_packages":[]}}).encode()
        args=dict(method="POST",body=body,cookies=SESSION+"="+TOKEN)
        self.assertEqual(self.request("/api/builds",origin="https://bad.invalid",**args)["status"],403)
        self.assertEqual(self.request("/api/builds",host="bad.invalid",**args)["status"],400)
        self.assertEqual(self.request("/api/builds",**args)["status"],202)
        self.assertEqual(len(self.service.calls),1)
    def test_invalid_body_and_session(self):
        c=SESSION+"="+TOKEN
        for body,status in [(b'{"request_id":"a","request_id":"b","payload":{}}',400),(b"x"*8193,413),(b'{}',400)]:
            self.assertEqual(self.request("/api/builds",method="POST",body=body,cookies=c)["status"],status)
        self.assertEqual(self.request("/api/builds",method="POST",cookies=c+"; "+c,body=b'{}')["status"],401)
        self.assertEqual(self.request("/api/builds",method="POST",cookies=c,body=b'{}',content_type="text/plain")["status"],415)
        self.assertEqual(self.service.calls,[])
    def test_app_page_requires_login(self):
        r=self.request("/api/app")
        self.assertEqual(r["status"],401)
        self.assertNotIn(b"PassWall",r["raw"])
        r=self.request("/api/app",cookies=SESSION+"="+TOKEN)
        self.assertEqual(r["status"],200)
        self.assertIn(b"login-gate-app",r["raw"])
        self.assertIn(b"PassWall",r["raw"])
        csp=[v for k,v in r["headers"] if k=="Content-Security-Policy"][0]
        self.assertIn("sha256-",csp)
        self.assertEqual(self.request("/api/app",query="x=1",cookies=SESSION+"="+TOKEN)["status"],400)
    def test_logout(self):
        c=SESSION+"="+TOKEN
        self.assertTrue(self.request("/api/me",cookies=c)["body"]["authenticated"])
        self.assertEqual(self.request("/api/logout",method="POST",cookies=c,origin="https://bad.invalid")["status"],403)
        self.assertEqual(self.request("/api/logout",method="POST",cookies=c)["status"],200)
        self.assertFalse(self.request("/api/me",cookies=c)["body"]["authenticated"])

if __name__=="__main__":
    unittest.main()
