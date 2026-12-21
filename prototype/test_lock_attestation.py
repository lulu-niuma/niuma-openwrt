import json
import os
import tempfile
import unittest
from pathlib import Path
from datetime import datetime, timezone
from build_request import TYFZA1_DEVICE, TYFZA1_ARTIFACT_SHA256, DEVICE
from lock_attestation import record, matches, OperatorAttestation, trusted_directory, MAX_AGE
from admin_pilot import create_admin_app
from pilot_app import create_app
from dispatcher import REPO

REF = "refs/tags/niuma-build-fixture"
COMMIT = "a"*40
ARGS = (TYFZA1_DEVICE, REF, COMMIT, TYFZA1_ARTIFACT_SHA256, 7)

class AttestationTests(unittest.TestCase):
    def test_exact_binding_and_expiry(self):
        data = record(*ARGS, 1000)
        self.assertTrue(matches(data,*ARGS,1000))
        self.assertTrue(matches(data,*ARGS,1000+MAX_AGE-1))
        for now in (999,1000+MAX_AGE,1000+MAX_AGE+1):
            self.assertFalse(matches(data,*ARGS,now))
        for key,val in (("commit","b"*40),("ruleset_id",8),("schema",True),
                        ("expires_at",99999),("repository","other/repo"),
                        ("device",DEVICE),("package_lock","b"*64)):
            self.assertFalse(matches(dict(data,**{key:val}),*ARGS,1000))
        self.assertFalse(matches(dict(data,unexpected=True),*ARGS,1000))

    def test_untrusted_path_and_missing_evidence_fail_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            # /tmp is writable; even a 0700 child is not a trusted root path.
            with self.assertRaises((ValueError,OSError)):
                with trusted_directory(tmp):
                    self.fail("untrusted path accepted")
            self.assertFalse(OperatorAttestation(7,directory=tmp)(*ARGS[:4]))
        self.assertFalse(OperatorAttestation(7,directory="/nonexistent-niuma-attestation")(*ARGS[:4]))

class AdminTrialTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.env=dict(NIUMA_ORIGIN="https://pilot.example.invalid",
            NIUMA_OAUTH_CLIENT_ID="fixture-id",NIUMA_OAUTH_CLIENT_SECRET="oauth-fixture",
            NIUMA_ADMIN_IDS="123,456",NIUMA_STATE_DIR=self.tmp.name,
            NIUMA_ENABLE_BUILDS="1",NIUMA_ADMIN_TRIAL="1",
            NIUMA_DISPATCH_TOKEN="dispatch-fixture",NIUMA_BUILD_REF=REF,
            NIUMA_BUILD_COMMIT=COMMIT,NIUMA_BUILD_RULESET_ID="7",
            NIUMA_TRIAL_ADMIN_ID="123",NIUMA_TRIAL_REQUEST_ID="trial-once",
            NIUMA_TRIAL_VARIANT="original")
        self.now=datetime(2026,12,22,tzinfo=timezone.utc)
        self.current=True
        self.calls=[]

    def factory(self, ruleset_id):
        self.assertEqual(ruleset_id,7)
        return lambda *args: self.current and args==ARGS[:4]

    def transport(self,ref,inputs,token):
        self.calls.append((ref,inputs,token))
        return dict(workflow_run_id=123,
            run_url=f"https://api.github.com/repos/{REPO}/actions/runs/123",
            html_url=f"https://github.com/{REPO}/actions/runs/123")

    def app(self, env=None):
        app=create_admin_app(self.env if env is None else env,
            dispatch_transport=self.transport,verifier_factory=self.factory)
        app.login.identity=lambda session, now: {
            "owner":("github:123","admin"),"other-admin":("github:456","admin"),
            "normal":("github:789","normal")}.get(session)
        return app

    def test_login_only_factory_remains_closed(self):
        with self.assertRaises(ValueError):
            create_app(self.env)
        for changes in ({"NIUMA_ADMIN_TRIAL":"0"},{"NIUMA_DISPATCH_TOKEN":"oauth-fixture"},
                        {"NIUMA_LOCK_METADATA_TOKEN":"privileged"},
                        {"NIUMA_TRIAL_ADMIN_ID":"789"}):
            with self.assertRaises(ValueError):
                self.app(dict(self.env,**changes))
        self.current=False
        with self.assertRaises(ValueError):
            self.app()

    def test_only_approved_identity_request_variant_and_one_dispatch(self):
        svc=self.app().service
        payload=dict(device=TYFZA1_DEVICE,profile="original",extra_packages=[])
        for user,rid,body in (("other-admin","trial-once",payload),
            ("normal","trial-once",payload),("owner","different",payload),
            ("owner","trial-once",dict(payload,profile="without-tcpdump")),
            ("owner","trial-once",dict(payload,device=DEVICE))):
            self.assertEqual(svc.submit(user,rid,body,now=self.now)["state"],"denied")
        self.assertFalse(svc.quota("other-admin",now=self.now)["submission_enabled"])
        self.assertEqual(self.calls,[])
        self.current=False
        self.assertEqual(svc.submit("owner","trial-once",payload,now=self.now)["state"],"device-disabled")
        self.current=True
        self.assertEqual(svc.submit("owner","trial-once",payload,now=self.now)["state"],"submitted")
        self.assertEqual(svc.submit("owner","trial-once",payload,now=self.now)["state"],"duplicate")
        self.assertEqual(len(self.calls),1)
        self.assertEqual(self.calls[0][1]["expected_workflow_commit"],COMMIT)
        self.assertEqual(self.calls[0][2],"dispatch-fixture")

if __name__=="__main__":
    unittest.main()
