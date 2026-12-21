"""Join verified login and build admission. Internal adapter, not an HTTP route.

The server supplies session, timestamp and locked build inputs; the browser
cannot supply a role, principal, verified cache flag or dispatch result.
No real workflow dispatch is performed by this adapter.
"""
from datetime import datetime, timezone
from build_request import reserve_request

class AuthenticatedAdmission:
    def __init__(self, login, admission, *, workflow_commit, package_lock_sha256):
        self.login = login
        self.admission = admission
        self.workflow_commit = workflow_commit
        self.package_lock_sha256 = package_lock_sha256

    def submit(self, session, request_id, payload, *, now=None):
        if now is None:
            now = datetime.now(timezone.utc)
        if now.utcoffset() is None:
            raise ValueError("Server time must be timezone aware")
        identity = self.login.identity(session, int(now.timestamp()))
        if identity is None:
            return {"state": "unauthenticated"}
        principal, role = identity
        return reserve_request(self.admission, principal, role, request_id, payload,
                               now, workflow_commit=self.workflow_commit,
                               package_lock_sha256=self.package_lock_sha256)
