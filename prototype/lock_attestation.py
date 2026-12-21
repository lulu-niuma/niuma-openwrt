"""Short-lived operator attestation for the first TYFZA1 dispatch pilot.

The web process can read this root-owned file but cannot create or modify it.
No administrator GitHub credential or private signing key enters the web app.
A local privileged administrator is the trust boundary; this is not a
cryptographic guarantee against root or a GitHub ruleset administrator.
"""
import json
import os
import stat
import time
from contextlib import contextmanager

from build_lock import TAG, SHA, REPOSITORY
from build_request import TYFZA1_DEVICE, TYFZA1_ARTIFACT_SHA256

DIRECTORY = "/var/lib/niuma-build-lock"
NAME = "tyfza1.json"
MAX_AGE = 120
MAX_BYTES = 4096

@contextmanager
def trusted_directory(path=DIRECTORY):
    # Walk from / using directory descriptors, refusing symlinks and any
    # directory writable by a non-root identity. No pathname re-resolution.
    if not isinstance(path, str) or not path.startswith("/") or path == "/":
        raise ValueError("Invalid attestation directory")
    parts = path.split("/")[1:]
    if any(p in ("", ".", "..") for p in parts):
        raise ValueError("Invalid attestation directory")
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC
    fd = os.open("/", flags)
    try:
        for part in parts:
            nxt = os.open(part, flags, dir_fd=fd)
            os.close(fd)
            fd = nxt
            s = os.fstat(fd)
            if s.st_uid != 0 or stat.S_IMODE(s.st_mode) & 0o022:
                raise ValueError("Untrusted attestation directory")
        yield fd
    finally:
        os.close(fd)

def record(device, ref, commit, package_lock, ruleset_id, checked_at):
    if (device != TYFZA1_DEVICE or package_lock != TYFZA1_ARTIFACT_SHA256
            or not isinstance(ref, str) or not TAG.fullmatch(ref)
            or not isinstance(commit, str) or not SHA.fullmatch(commit)
            or type(ruleset_id) is not int or ruleset_id <= 0
            or type(checked_at) is not int or checked_at <= 0):
        raise ValueError("Invalid attestation binding")
    return dict(schema=1, repository=REPOSITORY, device=device, ref=ref,
                commit=commit, package_lock=package_lock, ruleset_id=ruleset_id,
                checked_at=checked_at, expires_at=checked_at + MAX_AGE)

def read_record(fd):
    flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC
    file_fd = os.open(NAME, flags, dir_fd=fd)
    with os.fdopen(file_fd, "rb") as stream:
        s = os.fstat(stream.fileno())
        if (s.st_uid != 0 or not stat.S_ISREG(s.st_mode)
                or stat.S_IMODE(s.st_mode) != 0o644 or s.st_nlink != 1
                or not 0 < s.st_size <= MAX_BYTES):
            raise ValueError("Untrusted attestation file")
        raw = stream.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise ValueError("Oversized attestation")
    def unique(pairs):
        result = {}
        for k, v in pairs:
            if k in result:
                raise ValueError("Duplicate attestation field")
            result[k] = v
        return result
    return json.loads(raw, object_pairs_hook=unique)

def matches(data, device, ref, commit, package_lock, ruleset_id, now):
    try:
        expected = record(device, ref, commit, package_lock, ruleset_id,
                          data["checked_at"])
        return (type(now) is int and type(data["schema"]) is int
                and type(data["ruleset_id"]) is int
                and type(data["expires_at"]) is int
                and data == expected
                and expected["checked_at"] <= now < expected["expires_at"])
    except (KeyError, TypeError, ValueError):
        return False

class OperatorAttestation:
    def __init__(self, ruleset_id, *, directory=DIRECTORY, clock=time.time):
        self.ruleset_id = ruleset_id
        self.directory = directory
        self.clock = clock

    def __call__(self, device, ref, commit, package_lock):
        try:
            with trusted_directory(self.directory) as fd:
                data = read_record(fd)
            return matches(data, device, ref, commit, package_lock,
                           self.ruleset_id, int(self.clock()))
        except Exception:
            return False
