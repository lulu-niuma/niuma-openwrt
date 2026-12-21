import io
import json
import tempfile
import unittest
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlsplit
from pilot_app import create_app
from http_api import STATE, SESSION

ORIGIN = "https://pilot.example.invalid"

class PilotTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.env = dict(NIUMA_ORIGIN=ORIGIN, NIUMA_OAUTH_CLIENT_ID="fixture-id",
                        NIUMA_OAUTH_CLIENT_SECRET="fixture-secret",
                        NIUMA_ADMIN_IDS="123", NIUMA_STATE_DIR=self.tmp.name)
        self.calls = []
    def provider(self, url, **kwargs):
        self.calls.append(url)
        if url.endswith("/access_token"):
            self.assertEqual(kwargs["form"]["client_secret"], "fixture-secret")
            return {"access_token":"fixture-token"}
        self.assertEqual(kwargs, {"token":"fixture-token"})
        return {"id":123, "type":"User"}
    def app(self, env=None):
        return create_app(self.env if env is None else env, transport=self.provider)
    def request(self, app, path, *, method="GET", query="", cookies="", data=None):
        raw = b"" if data is None else json.dumps(data).encode()
        env = dict(REQUEST_METHOD=method, PATH_INFO=path, QUERY_STRING=query,
                   HTTP_HOST="pilot.example.invalid", HTTP_ORIGIN=ORIGIN,
                   HTTP_COOKIE=cookies, CONTENT_TYPE="application/json",
                   CONTENT_LENGTH=str(len(raw)))
        env["wsgi.input"] = io.BytesIO(raw)
        result = {}
        def respond(status, headers):
            result.update(status=int(status.split()[0]), headers=headers)
        body = b"".join(app(env, respond))
        result["body"] = json.loads(body) if body else None
        return result
    def cookie(self, result, name):
        return next(value.split(";",1)[0] for key,value in result["headers"]
                    if key == "Set-Cookie" and value.startswith(name+"="))
    def test_persistent_login_and_no_build_dispatch(self):
        app = self.app()
        start = self.request(app, "/api/login")
        self.assertEqual(start["status"], 303)
        location = dict(start["headers"])["Location"]
        state = parse_qs(urlsplit(location).query)["state"][0]
        callback = self.request(self.app(), "/api/login/callback",
                                query=urlencode(dict(state=state,code="fixture-code")),
                                cookies=self.cookie(start,STATE))
        self.assertEqual(callback["status"],303)
        session = self.cookie(callback,SESSION)
        app = self.app()
        self.assertEqual(self.request(app,"/api/me",cookies=session)["body"],
                         {"authenticated":True,"role":"admin"})
        response = self.request(app,"/api/builds",method="POST",cookies=session,
                                data={"request_id":"test","payload":{"device":"x86-64-generic",
                                      "profile":"base","extra_packages":[]}})
        self.assertEqual(response["status"],503)
        self.assertEqual(response["body"],{"state":"disabled"})
        self.assertEqual(len(self.calls),2)
        db = Path(self.tmp.name)/"pilot.sqlite3"
        self.assertEqual(db.stat().st_mode & 0o777,0o600)
        self.assertNotIn(b"fixture-secret",db.read_bytes())
        self.assertNotIn(b"fixture-token",db.read_bytes())
        self.assertEqual(self.request(app,"/api/logout",method="POST",cookies=session)["status"],200)
        self.assertFalse(self.request(self.app(),"/api/me",cookies=session)["body"]["authenticated"])
    def test_missing_configuration_and_build_enable_fail_closed(self):
        for key in self.env:
            env = dict(self.env)
            del env[key]
            with self.subTest(key=key), self.assertRaises(ValueError):
                self.app(env)
        with self.assertRaises(ValueError):
            self.app(dict(self.env,NIUMA_ENABLE_BUILDS="1"))
        for bad in ("0","-1","123,","9223372036854775808"):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                self.app(dict(self.env,NIUMA_ADMIN_IDS=bad))
        self.assertEqual(self.calls,[])
    def test_private_storage_required(self):
        root = Path(self.tmp.name)
        root.chmod(0o755)
        with self.assertRaises(ValueError):
            self.app()
        root.chmod(0o700)
        db = root/"pilot.sqlite3"
        db.symlink_to(root/"missing")
        with self.assertRaises(ValueError):
            self.app()
        db.unlink()
        db.touch(mode=0o644)
        with self.assertRaises(ValueError):
            self.app()
        self.assertEqual(self.calls,[])

if __name__ == "__main__":
    unittest.main()
