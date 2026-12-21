"""Explicit WSGI factory for an HTTPS login-only pilot.

No server is started on import. Build dispatch is deliberately disabled until
immutable workflow/package locks and separate dispatch credentials are verified.
"""
import json
import os
import stat
from pathlib import Path
from admission import Admission
from build_service import BuildService
from github_login import GithubLogin, github_json
from http_api import Application

POLICY = Path(__file__).resolve().parents[1] / "catalog" / "build-policy.json"

def create_app(environ=None, *, transport=github_json):
    env = os.environ if environ is None else environ
    required = ("NIUMA_ORIGIN", "NIUMA_OAUTH_CLIENT_ID", "NIUMA_OAUTH_CLIENT_SECRET",
                "NIUMA_ADMIN_IDS", "NIUMA_STATE_DIR")
    if any(not env.get(key) for key in required):
        raise ValueError("Missing explicit pilot configuration")
    if env.get("NIUMA_ENABLE_BUILDS", "0") != "0":
        raise ValueError("Build submission is not supported by the login-only pilot")
    raw_ids = env["NIUMA_ADMIN_IDS"].split(",")
    if any(not value.isascii() or not value.isdecimal() or len(value) > 19
           for value in raw_ids):
        raise ValueError("Invalid administrator IDs")
    ids = tuple(int(value) for value in raw_ids)
    if any(value <= 0 or value > 2**63-1 for value in ids):
        raise ValueError("Invalid administrator IDs")
    root = Path(env["NIUMA_STATE_DIR"])
    if not root.is_absolute() or root.is_symlink() or not root.is_dir():
        raise ValueError("Pre-create an absolute private state directory")
    info = root.stat()
    if info.st_uid != os.geteuid() or stat.S_IMODE(info.st_mode) != 0o700:
        raise ValueError("State directory must be owned by service user with mode 0700")
    db = root / "pilot.sqlite3"
    if db.is_symlink():
        raise ValueError("State database must not be a symlink")
    if db.exists():
        info = db.stat()
        if not stat.S_ISREG(info.st_mode) or info.st_uid != os.geteuid() or stat.S_IMODE(info.st_mode) != 0o600:
            raise ValueError("Existing state database must be private")
    policy = json.loads(POLICY.read_text(encoding="utf-8"))
    access = policy["access"]
    if (access["current_mode"] != "owner-only" or access["anonymous_builds"]
            or access["public_submission_enabled"] or access["commercial_build_service_enabled"]):
        raise ValueError("Pilot requires owner-only policy")
    origin = env["NIUMA_ORIGIN"]
    # Create the DB without a window of permissive file permissions.
    if not db.exists():
        fd = os.open(db, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        os.close(fd)
    login = GithubLogin(db, env["NIUMA_OAUTH_CLIENT_ID"], env["NIUMA_OAUTH_CLIENT_SECRET"],
                        origin + "/api/login/callback", admin_ids=ids, transport=transport)
    admission = Admission(db, policy)
    service = BuildService(login, admission, {}, enabled=False)
    return Application(login, service, origin)
