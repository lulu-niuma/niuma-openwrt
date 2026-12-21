"""P1 admin-only submission gate: offline, simulated dispatch only."""
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from datetime import datetime, timezone
from admission import Admission
from build_request import DEVICE
from dispatcher import Dispatcher, REPO
from build_service import BuildService


class LoginFixture:
    def identity(self, session, now):
        return {"admin-session": ("github:1", "admin"),
                "normal-session": ("github:2", "normal")}.get(session)


class AdminGateTests(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        policy = json.loads((Path(__file__).resolve().parents[1]
                             / "catalog/build-policy.json").read_text())
        # Even a (future) public policy must not open the P1 admin gate.
        policy["access"]["public_submission_enabled"] = True
        self.admission = Admission(Path(self.tmp.name) / "requests.db", policy)
        self.now = datetime(2026, 12, 22, 4, tzinfo=timezone.utc)
        self.calls = []
        self.fail = False

        def transport(ref, inputs, token):
            self.calls.append((ref, inputs))
            if self.fail:
                raise TimeoutError()
            rid = 100 + len(self.calls)
            return dict(workflow_run_id=rid,
                        run_url=f"https://api.github.com/repos/{REPO}/actions/runs/{rid}",
                        html_url=f"https://github.com/{REPO}/actions/runs/{rid}")

        self.dispatcher = Dispatcher(
            self.admission, device=DEVICE, ref="refs/tags/niuma-build-fixture",
            workflow_commit="a" * 40, package_lock_sha256="b" * 64,
            token="fixture", enabled=True, transport=transport, lock_verifier=lambda *args: True)
        self.routes = {DEVICE: self.dispatcher}
        self.payload = dict(device=DEVICE, profile="custom",
                            extra_packages=["curl"])

    def service(self, **kw):
        return BuildService(LoginFixture(), self.admission, self.routes, **kw)

    def test_master_switch_off_rejects_everyone(self):
        svc = self.service(enabled=False)
        for session in ("admin-session", "normal-session", "bad"):
            self.assertEqual(
                svc.submit(session, "a", self.payload, now=self.now)["state"],
                "disabled")
        self.assertEqual(self.calls, [])

    def test_admin_only_gate_when_enabled(self):
        svc = self.service(enabled=True)  # admin_only defaults to True
        self.assertEqual(svc.submit("bad", "a", self.payload,
                                    now=self.now)["state"], "unauthenticated")
        self.assertEqual(svc.submit("normal-session", "a", self.payload,
                                    now=self.now)["state"], "denied")
        self.assertEqual(self.calls, [])
        # Denied attempts must not burn the idempotency key or quota.
        self.assertEqual(svc.submit("admin-session", "a", self.payload,
                                    now=self.now)["state"], "submitted")
        self.assertEqual(len(self.calls), 1)

    def test_duplicate_replay_reports_outcome_without_redispatch(self):
        svc = self.service(enabled=True)
        first = svc.submit("admin-session", "a", self.payload, now=self.now)
        replay = svc.submit("admin-session", "a", self.payload, now=self.now)
        self.assertEqual(replay["state"], "duplicate")
        self.assertEqual(replay["request_state"], "submitted")
        self.assertEqual(replay["run_id"], first["run_id"])
        self.assertEqual(len(self.calls), 1)

    def test_uncertain_replay_stays_uncertain_without_retry(self):
        svc = self.service(enabled=True)
        self.fail = True
        self.assertEqual(svc.submit("admin-session", "a", self.payload,
                                    now=self.now)["state"], "uncertain")
        replay = svc.submit("admin-session", "a", self.payload, now=self.now)
        self.assertEqual(replay["state"], "duplicate")
        self.assertEqual(replay["request_state"], "uncertain")
        self.assertIsNone(replay["run_id"])
        self.assertEqual(len(self.calls), 1)  # no automatic retry

    def test_unready_dispatcher_does_not_consume_key_or_quota(self):
        self.dispatcher.ref = "main"  # not a protected tag
        svc = self.service(enabled=True)
        self.assertEqual(svc.submit("admin-session", "a", self.payload,
                                    now=self.now)["state"], "device-disabled")
        self.assertEqual(self.calls, [])
        self.dispatcher.ref = "refs/tags/niuma-build-fixture"
        self.assertEqual(svc.submit("admin-session", "a", self.payload,
                                    now=self.now)["state"], "submitted")
        self.assertEqual(len(self.calls), 1)


if __name__ == "__main__":
    unittest.main()
