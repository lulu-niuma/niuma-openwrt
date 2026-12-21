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
    def test_quota_identity_isolation_and_beijing_midnight(self):
        from datetime import datetime, timezone
        import sqlite3
        app = self.app(dict(self.env,NIUMA_ADMIN_IDS="999"))
        app.clock = lambda: 1797868799
        start = self.request(app,"/api/login")
        state = parse_qs(urlsplit(dict(start["headers"])["Location"]).query)["state"][0]
        callback = self.request(app,"/api/login/callback",
                                query=urlencode(dict(state=state,code="fixture-code")),
                                cookies=self.cookie(start,STATE))
        session = self.cookie(callback,SESSION)
        self.assertEqual(self.request(app,"/api/quota")["status"],401)
        q = self.request(app,"/api/quota",cookies=session)["body"]
        self.assertEqual(q["limit"],2)
        self.assertEqual(q["remaining"],2)
        self.assertFalse(q["submission_enabled"])
        # Set up a historical ledger snapshot, without real dispatch.
        with sqlite3.connect(Path(self.tmp.name)/"pilot.sqlite3") as db:
            db.executemany("INSERT INTO requests(principal,request_id,day,fingerprint,state) VALUES(?,?,?,?,?)",
                           [("github:123","a",q["day"],"a","uncertain"),
                            ("github:123","b",q["day"],"b","rejected"),
                            ("github:456","a",q["day"],"a","submitted")])
        updated = self.request(app,"/api/quota",cookies=session)["body"]
        self.assertEqual((updated["used"],updated["remaining"]),(1,1))
        # Explicitly cross the next Beijing midnight.
        local = datetime.fromtimestamp(app.clock(),timezone.utc).astimezone(
            __import__("zoneinfo").ZoneInfo("Asia/Shanghai"))
        from datetime import timedelta
        midnight = (local+timedelta(days=1)).replace(hour=0,minute=0,second=0,microsecond=0)
        app.clock = lambda: int(midnight.timestamp())
        # Session may expire before midnight: verify reset directly on trusted ledger.
        reset = app.service.admission.quota("github:123","normal",midnight)
        self.assertEqual((reset["used"],reset["remaining"]),(0,2))
        self.assertNotEqual(reset["day"],q["day"])
        self.assertIsNone(app.service.admission.quota("github:999","admin",midnight)["limit"])

    def test_recent_requests_are_private_bounded_and_read_only(self):
        import sqlite3
        app = self.app()
        start = self.request(app,"/api/login")
        state = parse_qs(urlsplit(dict(start["headers"])["Location"]).query)["state"][0]
        callback = self.request(app,"/api/login/callback",
                                query=urlencode(dict(state=state,code="fixture-code")),
                                cookies=self.cookie(start,STATE))
        session = self.cookie(callback,SESSION)
        self.assertEqual(self.request(app,"/api/builds")["status"],401)
        self.assertEqual(self.request(app,"/api/builds",cookies=session)["body"],{"requests":[],"limit":50})
        dbpath = Path(self.tmp.name)/"pilot.sqlite3"
        with sqlite3.connect(dbpath) as db:
            db.executemany("INSERT INTO requests(principal,request_id,day,fingerprint,state,run_id) VALUES(?,?,?,?,?,?)",
                [("github:123","old"+str(i),"2026-12-21","private-fingerprint","reserved",None) for i in range(52)]
                + [("github:123","confirmed","2026-12-22","private-fingerprint","submitted",9007199254740993),
                   ("github:123","unknown","2026-12-22","private-fingerprint","uncertain",None),
                   ("github:456","other-user","2026-12-22","private-fingerprint","submitted",321)])
        r = self.request(app,"/api/builds",cookies=session)
        self.assertEqual(r["status"],200)
        self.assertEqual(len(r["body"]["requests"]),50)
        self.assertEqual(r["body"]["requests"][0],{"request_id":"unknown","day":"2026-12-22","state":"uncertain","state_label":"提交结果待核实","run_id":None,"run_url":None,"download_state":"unavailable","download_note":"暂无可下载产物。"})
        self.assertEqual(r["body"]["requests"][1]["run_id"],"9007199254740993")
        self.assertNotIn("other-user",str(r["body"]))
        self.assertNotIn("private-fingerprint",str(r["body"]))
        self.assertEqual(self.request(app,"/api/builds",query="principal=github:456",cookies=session)["status"],400)
        self.assertEqual(len(self.calls),2)
        self.assertEqual(self.request(app,"/api/logout",method="POST",cookies=session)["status"],200)
        self.assertEqual(self.request(app,"/api/builds",cookies=session)["status"],401)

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
