"""Operator-only read-only GitHub verification and atomic local attestation.

Run on the authorized pilot host as root with a temporary, repository-scoped
metadata credential. Never store this credential in the WSGI environment.
No GitHub mutations, release downloads, or workflow dispatches.
"""
import argparse
import json
import os
import secrets
import sys
import time
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "prototype"))
from build_lock import check_tyfza1_lock, PREFIX
from build_request import TYFZA1_DEVICE, TYFZA1_ARTIFACT_SHA256
from github_login import NoRedirect
from lock_attestation import trusted_directory, record, NAME, MAX_AGE

def github_reader(token):
    def read(path):
        if not path.startswith(PREFIX) or "\\r" in path or "\\n" in path:
            raise ValueError("Unexpected repository")
        req = urllib.request.Request("https://api.github.com/" + path, headers={
            "Authorization": "Bearer " + token, "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2026-03-10", "User-Agent": "niuma-build-lock"})
        with urllib.request.build_opener(NoRedirect()).open(req, timeout=10) as res:
            raw = res.read(1048577)
        if len(raw) > 1048576:
            raise ValueError("Oversized metadata")
        return json.loads(raw)
    return read

def refresh(fd, read, ref, commit, ruleset_id, clock=time.time):
    # Remove the old approval before any attempt; failed refresh leaves closed.
    try:
        os.unlink(NAME, dir_fd=fd)
    except FileNotFoundError:
        pass
    started = int(clock())
    data = record(TYFZA1_DEVICE, ref, commit, TYFZA1_ARTIFACT_SHA256,
                  ruleset_id, started)
    errors = check_tyfza1_lock(read, ruleset_id, TYFZA1_DEVICE, ref, commit,
                              TYFZA1_ARTIFACT_SHA256)
    if errors:
        return errors
    now = int(clock())
    if not started <= now < started + MAX_AGE:
        return ("verification-expired",)
    temp = ".attestation-" + secrets.token_hex(16)
    try:
        file_fd = os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                          0o600, dir_fd=fd)
        with os.fdopen(file_fd, "wb") as stream:
            stream.write(json.dumps(data, sort_keys=True, separators=(",", ":")).encode())
            stream.flush()
            os.fchmod(stream.fileno(), 0o644)
            os.fsync(stream.fileno())
        os.replace(temp, NAME, src_dir_fd=fd, dst_dir_fd=fd)
        os.fsync(fd)
    finally:
        try:
            os.unlink(temp, dir_fd=fd)
        except FileNotFoundError:
            pass
    return ()

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ref", required=True)
    parser.add_argument("--commit", required=True)
    parser.add_argument("--ruleset-id", type=int, required=True)
    args = parser.parse_args()
    try:
        if os.geteuid() != 0:
            raise ValueError("root required")
        with trusted_directory() as fd:
            # Serialize concurrent operators without exposing credentials.
            import fcntl
            fcntl.flock(fd, fcntl.LOCK_EX)
            token = os.environ.pop("NIUMA_LOCK_METADATA_TOKEN", "")
            if not token:
                try:
                    os.unlink(NAME, dir_fd=fd)
                except FileNotFoundError:
                    pass
                errors = ("metadata-credential-missing",)
            else:
                errors = refresh(fd, github_reader(token), args.ref,
                                 args.commit, args.ruleset_id)
        if errors:
            for error in errors:
                print("lock-error:", error)
            return 1
        print("lock-verified: valid for at most 120 seconds from verification start")
        return 0
    except Exception:
        print("lock-error: operator-preflight-failed")
        return 1

if __name__ == "__main__":
    sys.exit(main())
