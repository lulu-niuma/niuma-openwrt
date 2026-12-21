"""Separate, not deployed administrator-only TYFZA1 application factory.

The existing login-only service continues to use pilot_app:create_app().
This factory requires a fresh operator attestation and a distinct dispatch
credential, and accepts only one approved request ID/variant in this trial.
No x86/public dispatch, no automatic retry. Do not switch the production unit
to this factory until the owner approves the real login and one-run trial.
"""
import os
import re
from build_request import TYFZA1_DEVICE, TYFZA1_ARTIFACT_SHA256, normalize
from run_result import github_reader, inspect_run
from dispatcher import Dispatcher
from lock_attestation import OperatorAttestation
from pilot_app import create_app
from github_login import github_json

class TrialService:
    """Narrow the existing service without changing its identity/ledger."""
    def __init__(self, service, request_id, variant, admin_principal, result_reader):
        self.service = service
        self.request_id = request_id
        self.payload = dict(device=TYFZA1_DEVICE, profile=variant, extra_packages=[])
        self.admin_principal = admin_principal
        self.result_reader = result_reader

    def __getattr__(self, name):
        return getattr(self.service, name)

    def submit(self, session, request_id, payload, *, now=None):
        from datetime import datetime, timezone
        now = datetime.now(timezone.utc) if now is None else now
        identity = self.service.login.identity(session, int(now.timestamp()))
        if identity is None:
            return {"state":"unauthenticated"}
        if (identity != (self.admin_principal, "admin")
                or request_id != self.request_id or payload != self.payload):
            return {"state":"denied"}
        return self.service.submit(session, request_id, payload, now=now)

    def trial_offer(self, session, *, now=None):
        from datetime import datetime, timezone
        now = datetime.now(timezone.utc) if now is None else now
        identity = self.service.login.identity(session, int(now.timestamp()))
        if identity != (self.admin_principal, "admin"):
            return None
        existing = self.service.admission.request_state(self.admin_principal, self.request_id)
        quota = self.service.quota(session, now=now)
        ready = bool(existing is None and quota and quota["submission_enabled"])
        return {"request_id": self.request_id, "device": TYFZA1_DEVICE,
                "variant": self.payload["profile"], "available": ready,
                "state": existing["state"] if existing else "unused"}

    def trial_result(self, session, *, now=None):
        from datetime import datetime, timezone
        now = datetime.now(timezone.utc) if now is None else now
        if self.service.login.identity(session,int(now.timestamp())) != (self.admin_principal,"admin"):
            return None
        dispatcher=self.service.routes[TYFZA1_DEVICE]
        fingerprint=normalize(**self.payload,workflow_commit=dispatcher.workflow_commit,
                              package_lock_sha256=dispatcher.package_lock_sha256)["fingerprint"]
        run_id=self.service.admission.confirmed_run(self.admin_principal,self.request_id,fingerprint)
        if run_id is None:
            return {"run_id":None,"state":"not-confirmed","artifact":None}
        # Still allow read-only result lookup after the submission lock expires.
        result=inspect_run(self.result_reader,run_id,dispatcher.workflow_commit,
                           dispatcher.ref.removeprefix("refs/tags/"),now)
        return {"run_id":str(run_id),**result}

    def quota(self, session, *, now=None):
        from datetime import datetime, timezone
        now = datetime.now(timezone.utc) if now is None else now
        result = self.service.quota(session, now=now)
        if result is not None:
            identity = self.service.login.identity(session, int(now.timestamp()))
            result["submission_enabled"] = bool(result["submission_enabled"]
                and identity == (self.admin_principal, "admin")
                and self.service.admission.request_state(self.admin_principal, self.request_id) is None)
        return result

def create_admin_app(environ=None, *, transport=github_json, dispatch_transport=None,
                     verifier_factory=OperatorAttestation, result_reader=None):
    env = dict(os.environ if environ is None else environ)
    if env.get("NIUMA_ENABLE_BUILDS") != "1" or env.get("NIUMA_ADMIN_TRIAL") != "1":
        raise ValueError("Explicit administrator trial required")
    token = env.get("NIUMA_DISPATCH_TOKEN")
    if (not token or token == env.get("NIUMA_OAUTH_CLIENT_SECRET")
            or env.get("NIUMA_LOCK_METADATA_TOKEN")):
        raise ValueError("Separate dispatch credential required")
    ref, commit = env.get("NIUMA_BUILD_REF"), env.get("NIUMA_BUILD_COMMIT")
    rid, variant = env.get("NIUMA_TRIAL_REQUEST_ID"), env.get("NIUMA_TRIAL_VARIANT")
    raw_rules = env.get("NIUMA_BUILD_RULESET_ID","")
    admin = env.get("NIUMA_TRIAL_ADMIN_ID","")
    if (not isinstance(rid,str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,128}",rid)
            or variant not in ("original","without-tcpdump")
            or not re.fullmatch(r"[1-9][0-9]{0,18}", raw_rules)
            or not re.fullmatch(r"[1-9][0-9]{0,18}",admin)
            or admin not in env.get("NIUMA_ADMIN_IDS","").split(",")):
        raise ValueError("Invalid one-run trial configuration")
    verifier = verifier_factory(int(raw_rules))
    if not verifier(TYFZA1_DEVICE, ref, commit, TYFZA1_ARTIFACT_SHA256):
        raise ValueError("No current operator attestation")
    env["NIUMA_ENABLE_BUILDS"] = "0"
    app = create_app(env, transport=transport)
    svc = app.service
    dispatcher = Dispatcher(svc.admission, device=TYFZA1_DEVICE, ref=ref,
                            workflow_commit=commit, package_lock_sha256=TYFZA1_ARTIFACT_SHA256,
                            token=token, enabled=True, transport=dispatch_transport,
                            lock_verifier=verifier)
    if not dispatcher.ready():
        raise ValueError("Unready trial dispatcher")
    svc.routes = {TYFZA1_DEVICE: dispatcher}
    svc.enabled = True
    status_token=env.get("NIUMA_STATUS_TOKEN")
    if status_token and status_token in (token,env.get("NIUMA_OAUTH_CLIENT_SECRET")):
        raise ValueError("Status credential must be independent")
    app.service = TrialService(svc, rid, variant, "github:" + admin,
                               result_reader or github_reader(status_token))
    return app
