"""Server-side build request normalization. Offline; no dispatch or cache lookup.

Only the existing x86 allowlist is admitted. TYFZA1 stays closed until its
ImageBuilder passes acceptance. An identity is not proof that an artifact exists.
"""
import hashlib
import json
import re

DEVICE = "x86-64-generic"
BUILDER_SHA256 = "a792e29bd2233cda67a0823030bfb53c0b61fbb3836b2063e88adf89730d563b"
REQUIRED = frozenset(("luci", "luci-i18n-base-zh-cn"))
OPTIONAL = frozenset(("htop", "iperf3", "curl", "tcpdump", "luci-app-ddns"))

def normalize(device, profile, extra_packages, *, workflow_commit, package_lock_sha256):
    # Both revision arguments come from server-controlled immutable build inputs,
    # not the browser. Mutable remote feed URLs alone are not a package lock.
    if device != DEVICE:
        raise ValueError("Device not open for custom requests")
    if not isinstance(extra_packages, list) or len(extra_packages) > 32:
        raise ValueError("Invalid package list")
    if any(not isinstance(p, str) or p not in OPTIONAL for p in extra_packages):
        raise ValueError("Package not allowlisted for this device")
    if profile not in ("base", "diagnostics", "custom"):
        raise ValueError("Unknown profile")
    if profile != "custom" and extra_packages:
        raise ValueError("Extra packages require custom profile")
    if not isinstance(workflow_commit, str) or not re.fullmatch("[a-f0-9]{40}", workflow_commit):
        raise ValueError("Missing immutable workflow revision")
    if not isinstance(package_lock_sha256, str) or not re.fullmatch("[a-f0-9]{64}", package_lock_sha256):
        raise ValueError("Missing immutable package lock")
    extras = {"htop", "iperf3"} if profile == "diagnostics" else set(extra_packages)
    # Canonical profile: semantically identical selections share one identity.
    identity = dict(schema=1, device=DEVICE, version="25.12.6", target_profile="generic",
                    builder_sha256=BUILDER_SHA256, workflow_commit=workflow_commit,
                    package_lock_sha256=package_lock_sha256, packages=sorted(REQUIRED | extras))
    key = hashlib.sha256(json.dumps(identity, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    return {"fingerprint":key, "identity":identity,
            "workflow_inputs":{"profile":"custom","extra_packages":" ".join(sorted(extras))}}

# The current x86 workflow has no immutable feed lock yet. Do not enable
# verified_cache or public dispatch based on this prototype alone.

def reserve_request(admission, principal, role, request_id, payload, now, *,
                    workflow_commit, package_lock_sha256):
    """Trusted internal adapter: validate before consuming quota.

    No public route, dispatch, or cache exemption. Only reserved requests
    expose the normalized workflow inputs to a future trusted dispatcher.
    """
    if not isinstance(payload, dict) or set(payload) != {"device","profile","extra_packages"}:
        raise ValueError("Unexpected request fields")
    if not isinstance(request_id, str) or not re.fullmatch("[A-Za-z0-9_-]{1,128}", request_id):
        raise ValueError("Invalid request ID")
    normalized = normalize(**payload, workflow_commit=workflow_commit,
                           package_lock_sha256=package_lock_sha256)
    state = admission.reserve(principal, role, request_id,
                              normalized["fingerprint"], now, verified_cache=False)
    return {"state":state, **({"build":normalized} if state == "reserved" else {})}
