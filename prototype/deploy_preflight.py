"""Secret-free deployment preflight for the login-only pilot.

Checks configuration shape and private-storage permissions without printing
any configured value, creating the database, or contacting a provider.
Run as the service user before starting the WSGI service:

    python3 deploy_preflight.py

Exit code 0 means the shape is acceptable; it does not prove that the
domain, TLS certificate, OAuth application, or reverse proxy works.
"""
import json
import os
import stat
import sys
from pathlib import Path
from urllib.parse import urlsplit

REQUIRED = ("NIUMA_ORIGIN", "NIUMA_OAUTH_CLIENT_ID",
            "NIUMA_OAUTH_CLIENT_SECRET", "NIUMA_ADMIN_IDS",
            "NIUMA_STATE_DIR")
POLICY = Path(__file__).resolve().parents[1] / "catalog" / "build-policy.json"


def check(env):
    """Return a list of error codes; never include configured values."""
    errors = []
    for key in REQUIRED:
        if not env.get(key):
            errors.append("missing:" + key)
    if errors:
        return errors
    if env.get("NIUMA_ENABLE_BUILDS", "0") != "0":
        errors.append("builds-must-stay-disabled")
    origin = urlsplit(env["NIUMA_ORIGIN"])
    if (origin.scheme != "https" or not origin.hostname or origin.username
            or origin.password or origin.path or origin.query
            or origin.fragment):
        errors.append("origin-must-be-exact-https")
    ids = env["NIUMA_ADMIN_IDS"].split(",")
    if any(not v.isascii() or not v.isdecimal() or len(v) > 19
           or int(v) <= 0 or int(v) > 2**63 - 1 for v in ids):
        errors.append("invalid-admin-ids")
    root = Path(env["NIUMA_STATE_DIR"])
    if not root.is_absolute() or root.is_symlink() or not root.is_dir():
        errors.append("state-dir-must-be-precreated-absolute")
    else:
        info = root.stat()
        if info.st_uid != os.geteuid() or stat.S_IMODE(info.st_mode) != 0o700:
            errors.append("state-dir-must-be-owned-0700")
        db = root / "pilot.sqlite3"
        if db.is_symlink():
            errors.append("state-db-must-not-be-symlink")
        elif db.exists():
            info = db.stat()
            if (not stat.S_ISREG(info.st_mode)
                    or info.st_uid != os.geteuid()
                    or stat.S_IMODE(info.st_mode) != 0o600):
                errors.append("state-db-must-be-private-0600")
    try:
        access = json.loads(POLICY.read_text(encoding="utf-8"))["access"]
    except Exception:
        errors.append("policy-unreadable")
    else:
        if (access.get("current_mode") != "owner-only"
                or access.get("anonymous_builds")
                or access.get("public_submission_enabled")
                or access.get("commercial_build_service_enabled")):
            errors.append("policy-must-stay-owner-only")
    return errors


def main():
    errors = check(os.environ)
    if errors:
        for error in errors:
            print("preflight-error:", error)
        return 1
    print("preflight-ok")
    return 0


if __name__ == "__main__":
    sys.exit(main())
