"""Offline readiness + public-opening double-gate matrix. Simulated only."""
import copy
import json
import unittest
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory

from admission import Admission
from build_request import DEVICE
from build_service import BuildService
from dispatcher import Dispatcher, REPO
from offline_readiness import audit, valid_package_lock, valid_workflow_commit

ROOT = Path(__file__).resolve().parents[1]


class LoginFixture:
    def identity(self, session, now):
        return {"admin-session": ("github:1", "admin"),
                "normal-session": ("github:2", "normal")}.get(session)


class OfflineReadinessTests(unittest.TestCase):
    def setUp(self):
        self.policy = json.loads((ROOT / "catalog/build-policy.json").read_text())
        self.ota = json.loads((ROOT / "catalog/ota-stable.json").read_text())

    def test_repo_gates_closed_but_not_launch_ready(self):
        report = audit(self.policy, self.ota)
        self.assertEqual(report["gate_violations"], [])
        self.assertFalse(report["launch_ready"])
        self.assertIn("real-oauth-login-acceptance", report["real_world_blockers"])
        self.assertIn("hardware-acceptance-tyfza1-and-x86", report["real_world_blockers"])

    def test_opened_gates_are_flagged(self):
        for mutate, expected in [
            (lambda p: p["access"].update(public_submission_enabled=True),
             "public-submission-not-closed"),
            (lambda p: p["access"].update(anonymous_builds=True),
             "anonymous-builds-not-closed"),
            (lambda p: p["access"]["planned_roles"]["vip"].update(enabled=True),
             "vip-not-closed"),
            (lambda p: p["access"]["planned_roles"]["normal"].update(
                daily_new_build_requests=3), "normal-daily-limit-not-2"),
            (lambda p: p["build_execution"].update(paid_runners=True),
             "runner-not-free-standard"),
        ]:
            policy = copy.deepcopy(self.policy)
            mutate(policy)
            self.assertIn(expected, audit(policy, self.ota)["gate_violations"])
        ota = dict(self.ota, status="enabled", releases=[{"board": "x"}])
        self.assertIn("stable-ota-not-empty-or-disabled",
                      audit(self.policy, ota)["gate_violations"])

    def test_lock_format_is_not_a_verified_lock(self):
        self.assertTrue(valid_package_lock("b" * 64))
        self.assertTrue(valid_workflow_commit("a" * 40))
        for bad in ("", "main", "B" * 64, "b" * 63, None, 123):
            self.assertFalse(valid_package_lock(bad))
        for bad in ("", "main", "a" * 39, None):
            self.assertFalse(valid_workflow_commit(bad))


class PublicGateMatrixTests(unittest.TestCase):
    """Normal users need every gate open; any one closed denies submission."""

    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.now = datetime(2026, 12, 22, 4, tzinfo=timezone.utc)
        self.payload = dict(device=DEVICE, profile="custom", extra_packages=["curl"])
        self.calls = []

    def service(self, *, public, enabled, admin_only, ready=True):
        policy = json.loads((ROOT / "catalog/build-policy.json").read_text())
        policy["access"]["public_submission_enabled"] = public
        admission = Admission(Path(self.tmp.name) / "requests.db", policy)

        def transport(ref, inputs, token):
            self.calls.append(ref)
            rid = 200 + len(self.calls)
            return dict(workflow_run_id=rid,
                        run_url=f"https://api.github.com/repos/{REPO}/actions/runs/{rid}",
                        html_url=f"https://github.com/{REPO}/actions/runs/{rid}")

        dispatcher = Dispatcher(
            admission, device=DEVICE,
            ref="refs/tags/niuma-build-fixture" if ready else "main",
            workflow_commit="a" * 40, package_lock_sha256="b" * 64,
            token="fixture", enabled=True, transport=transport, lock_verifier=lambda *args: True)
        return BuildService(LoginFixture(), admission, {DEVICE: dispatcher},
                            enabled=enabled, admin_only=admin_only)

    def test_each_closed_gate_denies_normal_user(self):
        cases = [
            dict(public=False, enabled=True, admin_only=False),
            dict(public=True, enabled=False, admin_only=False),
            dict(public=True, enabled=True, admin_only=True),
            dict(public=True, enabled=True, admin_only=False, ready=False),
        ]
        for kw in cases:
            with self.subTest(**kw):
                svc = self.service(**kw)
                state = svc.submit("normal-session", "r1", self.payload,
                                   now=self.now)["state"]
                self.assertIn(state, ("denied", "disabled", "device-disabled"))
                quota = svc.quota("normal-session", now=self.now)
                self.assertFalse(quota["submission_enabled"])
        self.assertEqual(self.calls, [])

    def test_all_gates_open_simulated_normal_quota_two(self):
        svc = self.service(public=True, enabled=True, admin_only=False)
        self.assertTrue(svc.quota("normal-session", now=self.now)["submission_enabled"])
        for rid in ("r1", "r2"):
            self.assertEqual(svc.submit("normal-session", rid, self.payload,
                                        now=self.now)["state"], "submitted")
        self.assertEqual(svc.submit("normal-session", "r3", self.payload,
                                    now=self.now)["state"], "quota-exceeded")
        # Duplicate of an accepted request replays without new dispatch/quota.
        replay = svc.submit("normal-session", "r1", self.payload, now=self.now)
        self.assertEqual(replay["state"], "duplicate")
        self.assertEqual(len(self.calls), 2)
        self.assertEqual(svc.quota("normal-session", now=self.now)["remaining"], 0)


if __name__ == "__main__":
    unittest.main()
