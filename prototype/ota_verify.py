"""Offline OTA acceptance prototype, not an updater. Never flashes or downloads.
Caller must obtain trusted local device identity, current sequence and pinned public key.
"""
import hashlib
import json
import re
import subprocess
from pathlib import Path
from urllib.parse import urlsplit

BOARDS = {"tyfza1-2p5g": "niuma-ponwrt", "x86-64-generic": "niuma-openwrt"}

def require(ok, message):
    if not ok:
        raise ValueError(message)

def unique_pairs(pairs):
    out = {}
    for key, value in pairs:
        require(key not in out, "Duplicate JSON key")
        out[key] = value
    return out

def verified_release(manifest, signature, pinned_key, board, profile, current_sequence):
    """Verify exact signed bytes, then select only a newer, matching stable release."""
    manifest, signature, pinned_key = map(Path, (manifest, signature, pinned_key))
    require(manifest.stat().st_size <= 1024*1024, "Manifest too large")
    require(board in BOARDS and type(current_sequence) is int and current_sequence >= 0,
            "Unknown board or current sequence")
    # Ed25519 key is provisioned separately, never read from downloaded metadata.
    result = subprocess.run(["openssl", "pkeyutl", "-verify", "-pubin",
                             "-inkey", str(pinned_key), "-rawin", "-in", str(manifest),
                             "-sigfile", str(signature)], capture_output=True)
    require(result.returncode == 0, "Invalid detached manifest signature")
    data = json.loads(manifest.read_text(), object_pairs_hook=unique_pairs)
    require(data.get("schema") == 1 and data.get("channel") == "stable", "Unsupported manifest")
    require(data.get("status") == "enabled", "Stable OTA not enabled")
    require(isinstance(data.get("releases"), list), "Invalid release list")
    matches = [r for r in data["releases"] if r.get("board") == board
               and r.get("profile") == profile]
    require(len(matches) <= 1, "Ambiguous release")
    if not matches:
        return None
    r = matches[0]
    require(r.get("hardware_accepted") is True and r.get("approved") is True,
            "Release not accepted")
    require(type(r.get("sequence")) is int and r["sequence"] > current_sequence,
            "No newer release or downgrade")
    require(type(r.get("size")) is int and 0 < r["size"] <= 1024*1024*1024,
            "Invalid image size")
    require(isinstance(r.get("sha256"), str) and re.fullmatch("[a-f0-9]{64}", r["sha256"]),
            "Invalid image digest")
    url = urlsplit(r["url"])
    require(url.scheme == "https" and url.netloc == "github.com" and not url.query
            and not url.fragment, "Unexpected asset origin")
    prefix = "/lulu-niuma/" + BOARDS[board] + "/releases/download/"
    require(url.path.startswith(prefix) and
            re.fullmatch(r"[A-Za-z0-9._-]+/[A-Za-z0-9._-]+", url.path[len(prefix):]) and
            all(x not in (".","..") for x in url.path[len(prefix):].split("/")),
            "Not an approved repository release asset")
    require(r.get("format") == ("sysupgrade" if board == "tyfza1-2p5g" else "sysupgrade-x86"),
            "Wrong image format")
    return r

def verify_image(path, release):
    path = Path(path)
    require(path.stat().st_size == release["size"], "Size mismatch")
    digest = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda:f.read(1024*1024), b""):
            digest.update(block)
    require(digest.hexdigest() == release["sha256"], "Digest mismatch")
    # Must additionally run local board/storage sysupgrade -T, backup and user approval.
    # This helper cannot declare a device safe to flash.
    return "integrity-passed-device-preflight-required"
