import io
import json
import tempfile
import unittest
from pathlib import Path

from deploy_preflight import check
from pilot_app import create_app

ROOT = Path(__file__).resolve().parents[1]
ORIGIN = "https://pilot.example.invalid"


class DeployPackageTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        Path(self.tmp.name).chmod(0o700)
        self.env = dict(
            NIUMA_ORIGIN=ORIGIN,
            NIUMA_OAUTH_CLIENT_ID="fixture-id",
            NIUMA_OAUTH_CLIENT_SECRET="fixture-secret",
            NIUMA_ADMIN_IDS="123",
            NIUMA_STATE_DIR=self.tmp.name,
        )

    def test_preflight_accepts_shape_without_creating_db(self):
        self.assertEqual(check(self.env), [])
        self.assertFalse((Path(self.tmp.name) / "pilot.sqlite3").exists())

    def test_preflight_rejects_unsafe_shape_without_echoing_values(self):
        bad = dict(self.env, NIUMA_ORIGIN="http://pilot.example.invalid/path",
                   NIUMA_ENABLE_BUILDS="1", NIUMA_ADMIN_IDS="0")
        errors = check(bad)
        self.assertIn("builds-must-stay-disabled", errors)
        self.assertIn("origin-must-be-exact-https", errors)
        self.assertIn("invalid-admin-ids", errors)
        self.assertNotIn("fixture-secret", " ".join(errors))
        self.assertIn("missing:NIUMA_ORIGIN", check({}))

    def test_preflight_rejects_permissive_state_dir(self):
        Path(self.tmp.name).chmod(0o755)
        self.assertIn("state-dir-must-be-owned-0700", check(self.env))

    def test_health_endpoint_is_minimal_and_host_checked(self):
        app = create_app(self.env, transport=lambda *a, **k: {})
        def request(path, host="pilot.example.invalid", query=""):
            env = dict(REQUEST_METHOD="GET", PATH_INFO=path,
                       QUERY_STRING=query, HTTP_HOST=host)
            env["wsgi.input"] = io.BytesIO(b"")
            result = {}
            body = b"".join(app(env, lambda s, h: result.update(status=s)))
            return result["status"], json.loads(body)
        self.assertEqual(request("/api/health"), ("200 OK", {"status": "ok"}))
        self.assertEqual(request("/api/health", host="evil.invalid")[0],
                         "400 Bad Request")
        self.assertEqual(request("/api/health", query="x=1")[0],
                         "400 Bad Request")

    def test_templates_are_secret_free_and_hardened(self):
        deploy = ROOT / "deploy"
        env_example = (deploy / "pilot.env.example").read_text()
        self.assertIn("REPLACE_WITH_OAUTH_CLIENT_SECRET", env_example)
        self.assertIn("NIUMA_ENABLE_BUILDS=0", env_example)
        unit = (deploy / "niuma-pilot.service").read_text()
        for needle in ("User=niuma-pilot", "NoNewPrivileges=true",
                       "ProtectSystem=strict", "--workers 1",
                       "unix:/run/niuma-pilot/pilot.sock",
                       "deploy_preflight.py"):
            self.assertIn(needle, unit)
        nginx = (deploy / "nginx-pilot.conf.example").read_text()
        self.assertIn("location /api/", nginx)
        self.assertIn("root /srv/niuma-pilot/www;", nginx)
        self.assertIn("location / { return 404; }", nginx)
        self.assertIn("proxy_set_header Host $http_host;", nginx)
        self.assertIn("Group=niuma-pilot-proxy", unit)
        self.assertNotIn("--access-logfile", unit)
        self.assertNotIn("root /opt/niuma-openwrt;", nginx)
        self.assertNotIn("$request_uri", nginx)
        self.assertNotIn("$args", nginx)
        requirements = (deploy / "requirements.txt").read_text()
        self.assertIn("gunicorn==27.0.1", requirements)


if __name__ == "__main__":
    unittest.main()
