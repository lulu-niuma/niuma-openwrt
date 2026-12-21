"""Internal multi-device service boundary. No HTTP server or production credentials.

A route is configured by the operator, not the browser. The same admission
database is shared across devices. Submission remains disabled by default.
"""
from datetime import datetime, timezone
from build_request import reserve_request, DEVICE, TYFZA1_DEVICE

class BuildService:
    def __init__(self, login, admission, dispatchers, *, enabled=False, admin_only=True):
        self.login=login
        self.admission=admission
        self.routes=dict(dispatchers)
        self.enabled=enabled
        # P1 stage: even with the master switch on, only admins may submit.
        # Opening to normal users requires explicitly clearing this gate
        # in addition to the policy flag; neither alone is enough.
        self.admin_only=admin_only
        for device, dispatcher in self.routes.items():
            if device not in (DEVICE,TYFZA1_DEVICE) or dispatcher.device!=device or dispatcher.admission is not admission:
                raise ValueError("Invalid device routing or mismatched quota database")
    def quota(self, session, *, now=None):
        now = datetime.now(timezone.utc) if now is None else now
        if now.utcoffset() is None:
            raise ValueError("Invalid server time")
        identity = self.login.identity(session, int(now.timestamp()))
        if identity is None:
            return None
        principal, role = identity
        result = self.admission.quota(principal, role, now)
        access = self.admission.access
        permitted = role == "admin" or (not self.admin_only and role == "normal" and access["public_submission_enabled"])
        result["submission_enabled"] = bool(self.enabled and permitted and any(r.ready() for r in self.routes.values()))
        return result

    def recent_requests(self, session, *, now=None):
        now = datetime.now(timezone.utc) if now is None else now
        if now.utcoffset() is None:
            raise ValueError("Invalid server time")
        identity = self.login.identity(session, int(now.timestamp()))
        if identity is None:
            return None
        return {"requests": self.admission.recent_requests(identity[0]), "limit": 50}

    def request_detail(self, session, request_id, *, now=None):
        """One own ledger entry, or None for anonymous/absent/other-user ids.

        Callers must not distinguish absent from other-user: both are None
        so existence and state of another user's task never leak.
        """
        now = datetime.now(timezone.utc) if now is None else now
        if now.utcoffset() is None:
            raise ValueError("Invalid server time")
        identity = self.login.identity(session, int(now.timestamp()))
        if identity is None:
            return ("unauthenticated", None)
        detail = self.admission.request_detail(identity[0], request_id)
        return ("ok", detail) if detail is not None else ("not-found", None)

    def submit(self, session, request_id, payload, *, now=None):
        if not self.enabled:
            return {"state":"disabled"}
        now=datetime.now(timezone.utc) if now is None else now
        if now.utcoffset() is None:
            raise ValueError("Invalid server time")
        identity=self.login.identity(session,int(now.timestamp()))
        if identity is None:
            return {"state":"unauthenticated"}
        if self.admin_only and identity[1] != "admin":
            return {"state":"denied"}
        if not isinstance(payload,dict) or set(payload)!={"device","profile","extra_packages"} or not isinstance(payload["device"],str):
            raise ValueError("Unexpected request fields")
        dispatcher=self.routes.get(payload["device"])
        # Check dispatch readiness before reserving: a missing credential or
        # unprotected ref must not consume quota or burn the idempotency key.
        if dispatcher is None or not dispatcher.ready():
            return {"state":"device-disabled"}
        principal,role=identity
        reserved=reserve_request(self.admission,principal,role,request_id,payload,now,
                                  workflow_commit=dispatcher.workflow_commit,
                                  package_lock_sha256=dispatcher.package_lock_sha256)
        if reserved["state"]!="reserved":
            result={"state":reserved["state"]}
            if reserved["state"]=="duplicate":
                # Idempotent replay: report the original outcome (including
                # uncertain, awaiting reconciliation) without redispatching
                # or charging quota again.
                existing=self.admission.request_state(principal,request_id)
                if existing:
                    result["request_state"]=existing["state"]
                    result["run_id"]=existing["run_id"]
            return result
        # Dispatcher atomically claims before its one network request.
        # A crash here preserves reservation for operator reconciliation.
        return dispatcher.dispatch(principal,request_id,payload)
