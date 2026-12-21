"""Offline admission prototype. No authentication, dispatch or public endpoint.
Call only with a server-verified principal and trusted artifact-cache result.
"""
import sqlite3
from datetime import datetime
from zoneinfo import ZoneInfo
from contextlib import closing

# Single source of truth for ledger-state wording. "submitted" only means
# GitHub accepted the run; it never claims the build succeeded.
STATE_LABELS = {
    "reserved": "已预留 · 尚未提交",
    "uncertain": "提交结果待核实",
    "rejected": "未提交",
    "submitted": "已提交 · 待查实际编译结果",
}
RUN_URL_PREFIX = "https://github.com/lulu-niuma/niuma-openwrt/actions/runs/"
DOWNLOAD_NOTE = "产物限期保存，过期或未生成时运行页面无下载；本平台不保证产物仍可用。"

class Admission:
    def __init__(self, path, policy):
        self.path = path
        self.access = policy["access"]
        with closing(sqlite3.connect(path, timeout=10)) as db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("""CREATE TABLE IF NOT EXISTS requests (
                principal TEXT NOT NULL, request_id TEXT NOT NULL,
                day TEXT NOT NULL, fingerprint TEXT NOT NULL,
                state TEXT NOT NULL DEFAULT 'reserved', run_id INTEGER,
                PRIMARY KEY(principal, request_id))""")
            columns = {row[1] for row in db.execute("PRAGMA table_info(requests)")}
            if "state" not in columns:
                db.execute("ALTER TABLE requests ADD COLUMN state TEXT NOT NULL DEFAULT 'reserved'")
            if "run_id" not in columns:
                db.execute("ALTER TABLE requests ADD COLUMN run_id INTEGER")
            db.execute("CREATE UNIQUE INDEX IF NOT EXISTS one_run ON requests(run_id) WHERE run_id IS NOT NULL")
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
            old = db.execute("SELECT fingerprint,state FROM requests WHERE principal=? AND request_id=?",
                             (principal, request_id)).fetchone()
            if old:
                db.rollback()
                return ("rejected" if old[1] == "rejected" else "duplicate") if old[0] == fingerprint else "conflict"
            if verified_cache:
                db.rollback()
                return "cache"
            used = db.execute("SELECT COUNT(*) FROM requests WHERE principal=? AND day=? AND state != 'rejected'",
                              (principal, day)).fetchone()[0]
            if limit is not None and used >= limit:
                db.rollback()
                return "quota-exceeded"
            db.execute("INSERT INTO requests(principal,request_id,day,fingerprint) VALUES (?,?,?,?)",
                       (principal, request_id, day, fingerprint))
            db.commit()
            return "reserved"

    def quota(self, principal, role, now):
        """Read the current Beijing-day quota without admitting a request."""
        if not principal or role not in self.access["planned_roles"] or now.utcoffset() is None:
            raise ValueError("Invalid trusted quota inputs")
        limit = self.access["planned_roles"][role]["daily_new_build_requests"]
        day = now.astimezone(ZoneInfo(self.access["proposed_quota_day_timezone"])).date().isoformat()
        with closing(sqlite3.connect(self.path, timeout=10)) as db:
            used = db.execute("SELECT COUNT(*) FROM requests WHERE principal=? AND day=? AND state != 'rejected'",
                              (principal, day)).fetchone()[0]
        return {"day": day, "timezone": self.access["proposed_quota_day_timezone"],
                "limit": limit, "used": used,
                "remaining": None if limit is None else max(0, limit-used)}

    @staticmethod
    def _ledger_row(rid, day, state, run_id):
        confirmed = state == "submitted" and type(run_id) is int and run_id > 0
        return {"request_id": rid, "day": day, "state": state,
                "state_label": STATE_LABELS.get(state, "状态待核实"),
                "run_id": str(run_id) if confirmed else None,
                "run_url": RUN_URL_PREFIX + str(run_id) if confirmed else None,
                # Offline ledger cannot prove an artifact still exists or
                # has not expired; only point at the run page to check.
                "download_state": "check-run-page" if confirmed else "unavailable",
                "download_note": DOWNLOAD_NOTE if confirmed else "暂无可下载产物。"}

    def recent_requests(self, principal):
        """Read only this principal's latest 50 ledger entries."""
        if not principal:
            raise ValueError("Missing trusted principal")
        with closing(sqlite3.connect(self.path, timeout=10)) as db:
            rows = db.execute(
                "SELECT request_id,day,state,run_id FROM requests WHERE principal=? ORDER BY rowid DESC LIMIT 50",
                (principal,)).fetchall()
        return [self._ledger_row(*row) for row in rows]

    def request_detail(self, principal, request_id):
        """Read one of this principal's entries; other users' ids look absent."""
        if not principal or not request_id:
            raise ValueError("Missing trusted principal or request id")
        with closing(sqlite3.connect(self.path, timeout=10)) as db:
            row = db.execute(
                "SELECT request_id,day,state,run_id FROM requests WHERE principal=? AND request_id=?",
                (principal, request_id)).fetchone()
        return None if row is None else self._ledger_row(*row)

    def request_state(self, principal, request_id):
        """Read one ledger entry's state for idempotent-replay reporting."""
        with closing(sqlite3.connect(self.path, timeout=10)) as db:
            row = db.execute("SELECT state,run_id FROM requests WHERE principal=? AND request_id=?",
                             (principal, request_id)).fetchone()
        if row is None:
            return None
        return {"state": row[0],
                "run_id": row[1] if row[0] == "submitted" and type(row[1]) is int and row[1] > 0 else None}

    def confirmed_run(self, principal, request_id, fingerprint):
        """Return only the run bound to this exact approved request fingerprint."""
        with closing(sqlite3.connect(self.path, timeout=10)) as db:
            row=db.execute("SELECT run_id FROM requests WHERE principal=? AND request_id=? AND fingerprint=? AND state='submitted'",
                           (principal, request_id, fingerprint)).fetchone()
        return row[0] if row and type(row[0]) is int and 0 < row[0] <= 2**63-1 else None

    def claim_dispatch(self, principal, request_id, fingerprint):
        """Atomically grant one dispatch attempt; unknown outcomes stay reserved.

        Persist uncertainty before network I/O so a crash or a second worker
        cannot silently trigger the same request again.
        """
        with closing(sqlite3.connect(self.path, timeout=10, isolation_level=None)) as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT fingerprint,state FROM requests WHERE principal=? AND request_id=?",
                             (principal, request_id)).fetchone()
            if row is None or row[0] != fingerprint or row[1] != "reserved":
                db.rollback()
                return False
            db.execute("UPDATE requests SET state='uncertain' WHERE principal=? AND request_id=?",
                       (principal, request_id))
            db.commit()
            return True

    def record_dispatch(self, principal, request_id, outcome, run_id=None):
        """Trusted dispatcher reconciliation, not a public API.
        rejected means proven not submitted, never a timeout or failed build.
        """
        if outcome not in ("submitted", "uncertain", "rejected"):
            raise ValueError("Invalid outcome")
        if outcome == "submitted":
            if type(run_id) is not int or run_id <= 0:
                raise ValueError("Missing confirmed GitHub run ID")
        elif run_id is not None:
            raise ValueError("Unconfirmed outcome cannot attach run ID")
        with closing(sqlite3.connect(self.path, timeout=10, isolation_level=None)) as db:
            db.execute("BEGIN IMMEDIATE")
            old = db.execute("SELECT state,run_id FROM requests WHERE principal=? AND request_id=?",
                             (principal, request_id)).fetchone()
            if not old:
                db.rollback()
                return "missing"
            if old == (outcome,run_id):
                db.rollback()
                return "duplicate"
            if old[0] not in ("reserved", "uncertain"):
                db.rollback()
                return "conflict"
            # Releasing an uncertain request requires definitive reconciliation.
            # The trusted caller must establish that no run was accepted.
            try:
                db.execute("UPDATE requests SET state=?,run_id=? WHERE principal=? AND request_id=?",
                           (outcome,run_id,principal,request_id))
                db.commit()
            except sqlite3.IntegrityError:
                db.rollback()
                return "run-conflict"
            return outcome
