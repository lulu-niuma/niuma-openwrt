"""Offline admission prototype. No authentication, dispatch or public endpoint.
Call only with a server-verified principal and trusted artifact-cache result.
"""
import sqlite3
from datetime import datetime
from zoneinfo import ZoneInfo
from contextlib import closing

class Admission:
    def __init__(self, path, policy):
        self.path = path
        self.access = policy["access"]
        with closing(sqlite3.connect(path, timeout=10)) as db:
            db.execute("""CREATE TABLE IF NOT EXISTS requests (
                principal TEXT NOT NULL, request_id TEXT NOT NULL,
                day TEXT NOT NULL, fingerprint TEXT NOT NULL,
                PRIMARY KEY(principal, request_id))""")
            db.commit()

    def reserve(self, principal, role, request_id, fingerprint, now, *,
                verified_cache=False):
        # These arguments must come from trusted server code, not browser claims.
        if not principal or not request_id or not fingerprint or now.utcoffset() is None:
            raise ValueError("Missing trusted admission inputs")
        roles = self.access["planned_roles"]
        if role not in roles:
            return "denied"
        if role != "admin" and not self.access["public_submission_enabled"]:
            return "denied"
        if role == "vip" and not (roles["vip"]["enabled"]
                                  and self.access["commercial_build_service_enabled"]):
            return "denied"
        limit = roles[role]["daily_new_build_requests"]
        day = now.astimezone(ZoneInfo(self.access["proposed_quota_day_timezone"])).date().isoformat()
        with closing(sqlite3.connect(self.path, timeout=10, isolation_level=None)) as db:
            db.execute("BEGIN IMMEDIATE")
            old = db.execute("SELECT fingerprint FROM requests WHERE principal=? AND request_id=?",
                             (principal, request_id)).fetchone()
            if old:
                db.rollback()
                return "duplicate" if old[0] == fingerprint else "conflict"
            if verified_cache:
                db.rollback()
                return "cache"
            used = db.execute("SELECT COUNT(*) FROM requests WHERE principal=? AND day=?",
                              (principal, day)).fetchone()[0]
            if limit is not None and used >= limit:
                db.rollback()
                return "quota-exceeded"
            db.execute("INSERT INTO requests VALUES (?,?,?,?)",
                       (principal, request_id, day, fingerprint))
            db.commit()
            return "reserved"
