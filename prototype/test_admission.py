import unittest, json, tempfile
from pathlib import Path
from datetime import datetime, timezone, timedelta
from concurrent.futures import ThreadPoolExecutor
from admission import Admission

class AdmissionTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.policy = json.loads((Path(__file__).resolve().parents[1] / "catalog/build-policy.json").read_text())
        self.path = Path(self.tmp.name) / "db.sqlite"
        self.now = datetime(2026, 12, 21, 15, 59, tzinfo=timezone.utc)
    def instance(self, opened=False):
        self.policy["access"]["public_submission_enabled"] = opened
        return Admission(self.path, self.policy)
    def reserve(self, svc, i, role="normal", principal="u1", now=None, **kw):
        return svc.reserve(principal, role, str(i), "f"+str(i), now or self.now, **kw)
    def test_current_owner_only(self):
        s = self.instance()
        self.assertEqual(self.reserve(s, 0), "denied")
        self.assertEqual(self.reserve(s, 0, role="vip"), "denied")
        self.assertEqual(self.reserve(s, 0, role="admin"), "reserved")
    def test_three_and_reset(self):
        s = self.instance(True)
        for i in range(3):
            self.assertEqual(self.reserve(s, i), "reserved")
        self.assertEqual(self.reserve(s, 3), "quota-exceeded")
        self.assertEqual(self.reserve(s, 3, now=self.now+timedelta(minutes=1)), "reserved")
    def test_cache_no_charge(self):
        s = self.instance(True)
        for i in range(6):
            self.assertEqual(self.reserve(s, i, verified_cache=True), "cache")
        for i in range(3):
            self.assertEqual(self.reserve(s, i), "reserved")
        self.assertEqual(self.reserve(s, 7, verified_cache=True), "cache")
    def test_idempotency(self):
        s = self.instance(True)
        self.assertEqual(self.reserve(s, 0), "reserved")
        self.assertEqual(self.reserve(s, 0), "duplicate")
        self.assertEqual(s.reserve("u1","normal","0","different",self.now), "conflict")
    def test_concurrent(self):
        s = self.instance(True)
        with ThreadPoolExecutor(max_workers=12) as pool:
            result = list(pool.map(lambda i: self.reserve(s,i), range(12)))
        self.assertEqual(result.count("reserved"), 3)
        self.assertEqual(result.count("quota-exceeded"), 9)
    def test_separate_accounts(self):
        s = self.instance(True)
        for u in ("u1","u2"):
            for i in range(3):
                self.assertEqual(self.reserve(s, i, principal=u), "reserved")
            self.assertEqual(self.reserve(s,3,principal=u), "quota-exceeded")
    def test_vip_disabled_even_if_public(self):
        s = self.instance(True)
        self.assertEqual(self.reserve(s, 0, role="vip"), "denied")
    def test_admin_unlimited(self):
        s = self.instance()
        for i in range(6):
            self.assertEqual(self.reserve(s, i, role="admin"), "reserved")

    def test_rejected_dispatch_refunds(self):
        s = self.instance(True)
        for i in range(3):
            self.assertEqual(self.reserve(s,i), "reserved")
        self.assertEqual(s.record_dispatch("u1","0","rejected"), "rejected")
        self.assertEqual(self.reserve(s,0), "rejected")
        self.assertEqual(self.reserve(s,3), "reserved")
        self.assertEqual(self.reserve(s,4), "quota-exceeded")
    def test_unknown_dispatch_keeps_quota(self):
        s = self.instance(True)
        for i in range(3):
            self.assertEqual(self.reserve(s,i), "reserved")
        self.assertEqual(s.record_dispatch("u1","0","uncertain"), "uncertain")
        self.assertEqual(self.reserve(s,0), "duplicate")
        self.assertEqual(self.reserve(s,3), "quota-exceeded")
        self.assertEqual(s.record_dispatch("u1","0","submitted",123), "submitted")
        self.assertEqual(s.record_dispatch("u1","0","rejected"), "conflict")
    def test_unique_github_run(self):
        s = self.instance(True)
        for i in range(2):
            self.assertEqual(self.reserve(s,i), "reserved")
        self.assertEqual(s.record_dispatch("u1","0","submitted",123), "submitted")
        self.assertEqual(s.record_dispatch("u1","0","submitted",123), "duplicate")
        self.assertEqual(s.record_dispatch("u1","1","submitted",123), "run-conflict")
    def test_rejected_reservation_cannot_be_resubmitted(self):
        s = self.instance(True)
        self.assertEqual(self.reserve(s,0), "reserved")
        self.assertEqual(s.record_dispatch("u1","0","rejected"), "rejected")
        self.assertEqual(s.record_dispatch("u1","0","submitted",123), "conflict")

if __name__ == "__main__":
    unittest.main(verbosity=2)
