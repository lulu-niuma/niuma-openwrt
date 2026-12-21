"""Offline task-status/download query tests. No dispatch, no real runs."""
import io
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path

from admission import Admission, STATE_LABELS, DOWNLOAD_NOTE
from build_service import BuildService
from http_api import Application, SESSION

ORIGIN = "https://builder.example.invalid"
TOKENS = {"a" * 43: ("github:123", "normal"), "b" * 43: ("github:456", "normal")}


class LoginFixture:
    callback = ORIGIN + "/api/login/callback"

    def identity(self, session, now):
        return TOKENS.get(session)

    def logout(self, session):
        pass


class TaskStatusQueryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        policy = json.loads((Path(__file__).parent.parent / "catalog" / "build-policy.json").read_text())
        self.db = str(Path(self.tmp.name) / "ledger.sqlite3")
        admission = Admission(self.db, policy)
        rows = [
            ("github:123", "res-1", "2026-12-22", "f", "reserved", None),
            ("github:123", "unc-1", "2026-12-22", "f", "uncertain", None),
            ("github:123", "rej-1", "2026-12-22", "f", "rejected", None),
            ("github:123", "sub-1", "2026-12-22", "f", "submitted", 50800000001),
            ("github:456", "other-1", "2026-12-22", "f", "submitted", 50800000002),
        ]
        with sqlite3.connect(self.db) as db:
            db.executemany(
                "INSERT INTO requests(principal,request_id,day,fingerprint,state,run_id)"
                " VALUES(?,?,?,?,?,?)", rows)
        service = BuildService(LoginFixture(), admission, {})
        self.assertFalse(service.enabled)  # submission stays disabled
        self.app = Application(LoginFixture(), service, ORIGIN, clock=lambda: 1800000000)

    def request(self, path, token=None, query=""):
        env = dict(REQUEST_METHOD="GET", PATH_INFO=path, QUERY_STRING=query,
                   HTTP_HOST="builder.example.invalid", HTTP_ORIGIN=ORIGIN,
                   HTTP_COOKIE=(SESSION + "=" + token) if token else "",
                   CONTENT_TYPE="application/json", CONTENT_LENGTH="0")
        env["wsgi.input"] = io.BytesIO(b"")
        response = {}

        def start(status, headers):
            response.update(status=int(status.split()[0]))

        raw = b"".join(self.app(env, start))
        response["body"] = json.loads(raw) if raw else None
        return response

    def test_four_states_labels_and_download_fields(self):
        expected = {
            "res-1": ("reserved", "unavailable", None),
            "unc-1": ("uncertain", "unavailable", None),
            "rej-1": ("rejected", "unavailable", None),
            "sub-1": ("submitted", "check-run-page",
                      "https://github.com/lulu-niuma/niuma-openwrt/actions/runs/50800000001"),
        }
        for rid, (state, download, run_url) in expected.items():
            with self.subTest(rid=rid):
                r = self.request("/api/builds/" + rid, "a" * 43)
                self.assertEqual(r["status"], 200)
                self.assertEqual(r["body"]["state"], state)
                self.assertEqual(r["body"]["state_label"], STATE_LABELS[state])
                self.assertEqual(r["body"]["download_state"], download)
                self.assertEqual(r["body"]["run_url"], run_url)
                self.assertNotIn("fingerprint", str(r["body"]))
        submitted = self.request("/api/builds/sub-1", "a" * 43)["body"]
        self.assertIn("待查实际编译结果", submitted["state_label"])
        self.assertNotIn("编译成功", submitted["state_label"])
        self.assertEqual(submitted["download_note"], DOWNLOAD_NOTE)
        self.assertIn("过期", submitted["download_note"])
        # List and detail agree row for row.
        listed = {r["request_id"]: r for r in self.request("/api/builds", "a" * 43)["body"]["requests"]}
        self.assertEqual(set(listed), set(expected))
        for rid in expected:
            self.assertEqual(listed[rid], self.request("/api/builds/" + rid, "a" * 43)["body"])

    def test_cross_user_and_absent_are_indistinguishable(self):
        other = self.request("/api/builds/other-1", "a" * 43)
        absent = self.request("/api/builds/never-existed", "a" * 43)
        self.assertEqual(other["status"], 404)
        self.assertEqual(other, absent)
        self.assertNotIn("50800000002", str(other["body"]))
        self.assertNotIn("submitted", str(other["body"]))
        # The owner can still read it.
        self.assertEqual(self.request("/api/builds/other-1", "b" * 43)["status"], 200)
        listed = self.request("/api/builds", "a" * 43)["body"]
        self.assertNotIn("other-1", str(listed))

    def test_anonymous_rejected_and_bad_ids(self):
        self.assertEqual(self.request("/api/builds/sub-1")["status"], 401)
        self.assertEqual(self.request("/api/builds")["status"], 401)
        for path in ("/api/builds/", "/api/builds/a/b", "/api/builds/%2e%2e",
                     "/api/builds/" + "x" * 129):
            with self.subTest(path=path):
                self.assertEqual(self.request(path, "a" * 43)["status"], 400)
        self.assertEqual(
            self.request("/api/builds/sub-1", "a" * 43, query="principal=github:456")["status"], 400)


if __name__ == "__main__":
    unittest.main()
