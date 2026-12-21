"""Offline readiness audit. Pure checks only: no network, no dispatch.

Reports which safety gates are verifiably closed in repo configuration and
which real-world steps remain blockers. A clean report never means the
platform is deployed, open to the public, or hardware-accepted.
"""
import re

# Steps that cannot be completed or verified offline. Always reported so a
# green offline audit is never mistaken for launch readiness.
REAL_WORLD_BLOCKERS = (
    "real-https-domain-and-hosting",
    "real-oauth-login-acceptance",
    "independent-least-privilege-dispatch-credential",
    "protected-immutable-workflow-ref-verification",
    "real-package-source-lock",
    "real-run-status-and-artifact-expiry-check",
    "hardware-acceptance-tyfza1-and-x86",
    "ota-signing-key-provisioning-and-release-approval",
)


def valid_package_lock(value):
    """Format check only; a well-formed hash is not a verified lock."""
    return isinstance(value, str) and re.fullmatch(r"[a-f0-9]{64}", value) is not None


def valid_workflow_commit(value):
    return isinstance(value, str) and re.fullmatch(r"[a-f0-9]{40}", value) is not None


def audit(policy, ota_manifest):
    """Return closed-gate violations; empty list means gates are as expected."""
    problems = []
    access = policy.get("access", {})
    if access.get("current_mode") != "owner-only":
        problems.append("access-mode-not-owner-only")
    if access.get("anonymous_builds") is not False:
        problems.append("anonymous-builds-not-closed")
    if access.get("public_submission_enabled") is not False:
        problems.append("public-submission-not-closed")
    if access.get("commercial_build_service_enabled") is not False:
        problems.append("commercial-service-not-closed")
    roles = access.get("planned_roles", {})
    if roles.get("normal", {}).get("daily_new_build_requests") != 2:
        problems.append("normal-daily-limit-not-2")
    if roles.get("vip", {}).get("enabled") is not False:
        problems.append("vip-not-closed")
    if access.get("proposed_quota_day_timezone") != "Asia/Shanghai":
        problems.append("quota-timezone-not-beijing")
    build = policy.get("build_execution", {})
    if build.get("runner") != "ubuntu-24.04" or build.get("paid_runners") is not False \
            or build.get("self_hosted_runners") is not False:
        problems.append("runner-not-free-standard")
    if ota_manifest.get("status") == "enabled" or ota_manifest.get("releases"):
        problems.append("stable-ota-not-empty-or-disabled")
    return {"gate_violations": problems, "real_world_blockers": list(REAL_WORLD_BLOCKERS),
            "launch_ready": False}
