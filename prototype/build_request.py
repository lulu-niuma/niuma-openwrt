"""Server-side build request normalization. Offline; no dispatch or cache lookup.

Only the existing x86 allowlist and two verified TYFZA1 variants are admitted.
An identity is not proof that an artifact still exists. Public dispatch stays disabled.
"""
import hashlib
import json
import re

DEVICE = "x86-64-generic"
TYFZA1_DEVICE = "tyfza1-2p5g"
TYFZA1_SOURCE_RUN = 50834093692
TYFZA1_SOURCE_COMMIT = "e5c239339401db0de052757d65fccc63f0744dc7"
TYFZA1_ARTIFACT_ID = 17463915612
TYFZA1_ARTIFACT_SHA256 = "51b16c4620c673339e110e45cf00173974c8b941f58e9ce4d51966c8ca2896ac"
TYFZA1_RELEASE_ID = 491634095
TYFZA1_RELEASE_ASSET_ID = 917208335
TYFZA1_RELEASE_TAG = "resources-tyfza1-79bc56c-e5c2393"
BUILDER_SHA256 = "a792e29bd2233cda67a0823030bfb53c0b61fbb3836b2063e88adf89730d563b"
REQUIRED = frozenset(("luci", "luci-i18n-base-zh-cn"))
OPTIONAL = frozenset(("htop", "iperf3", "curl", "tcpdump", "luci-app-ddns"))

def normalize(device, profile, extra_packages, *, workflow_commit, package_lock_sha256):
    # Both revision arguments come from server-controlled immutable build inputs,
    # not the browser. Mutable remote feed URLs alone are not a package lock.
    if device == TYFZA1_DEVICE:
        if profile not in ("original", "without-tcpdump") or extra_packages != []:
            raise ValueError("Only the two verified TYFZA1 variants are accepted")
        if not isinstance(workflow_commit, str) or not re.fullmatch("[a-f0-9]{40}", workflow_commit):
            raise ValueError("Missing immutable workflow revision")
        if package_lock_sha256 != TYFZA1_ARTIFACT_SHA256:
            raise ValueError("TYFZA1 source artifact lock mismatch")
        identity = dict(schema=1, device=device, version="r0-79bc56c",
                        target_profile="tianyi_tyfza1", workflow_commit=workflow_commit,
                        source_run=TYFZA1_SOURCE_RUN, source_commit=TYFZA1_SOURCE_COMMIT,
                        source_artifact_id=TYFZA1_ARTIFACT_ID, artifact_sha256=TYFZA1_ARTIFACT_SHA256,
                        release_id=TYFZA1_RELEASE_ID, release_asset_id=TYFZA1_RELEASE_ASSET_ID,
                        release_tag=TYFZA1_RELEASE_TAG,
                        variant=profile)
        key = hashlib.sha256(json.dumps(identity, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
        return {"fingerprint":key, "identity":identity,
                "workflow_inputs":{"source_run":str(TYFZA1_SOURCE_RUN),
                                   "source_commit":TYFZA1_SOURCE_COMMIT,"variant":profile}}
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
    # Long-term Release bytes are verified again by the isolated fetch job.
    # The original Artifact expiry no longer determines request eligibility.
    if now.utcoffset() is None:
        raise ValueError("Invalid server time")
    state = admission.reserve(principal, role, request_id,
                              normalized["fingerprint"], now, verified_cache=False)
    return {"state":state, **({"build":normalized} if state == "reserved" else {})}
