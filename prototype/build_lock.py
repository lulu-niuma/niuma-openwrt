"""Fail-closed read-only verification for the first managed TYFZA1 route.

The metadata reader is supplied by a trusted operator boundary, not the user
or the dispatch credential. Never give the web process a repository admin
token just to obtain hidden ruleset metadata. No writes or dispatch here.
"""
import re
from build_request import (TYFZA1_DEVICE, TYFZA1_ARTIFACT_SHA256,
    TYFZA1_RELEASE_ID, TYFZA1_RELEASE_ASSET_ID, TYFZA1_RELEASE_TAG)

REPOSITORY = "lulu-niuma/niuma-openwrt"
PREFIX = "repos/" + REPOSITORY + "/"
TAG = re.compile(r"refs/tags/niuma-build-[A-Za-z0-9._-]+")
SHA = re.compile(r"[a-f0-9]{40}")

def check_tyfza1_lock(read, ruleset_id, device, ref, commit, package_lock):
    """Return a tuple of safe error codes, empty only for verified metadata.

    Deliberately accepts only a repository-local, active exact-tag ruleset
    with explicit empty bypass list and update/deletion restrictions. The
    GitHub API can omit bypass_actors for readers without write access to
    rulesets; absence is not proof of protection. Only lightweight tags
    pointing at the approved commit are accepted in this first pilot.
    Archive bytes are independently checked by the existing fetch job.
    """
    if (device != TYFZA1_DEVICE or package_lock != TYFZA1_ARTIFACT_SHA256
            or not isinstance(ref, str) or not TAG.fullmatch(ref)
            or not isinstance(commit, str) or not SHA.fullmatch(commit)
            or type(ruleset_id) is not int or ruleset_id <= 0):
        return ("unsupported-or-unapproved-lock",)
    errors = []
    try:
        tag = read(PREFIX + "git/ref/" + ref.removeprefix("refs/"))
        obj = tag.get("object", {})
        if tag.get("ref") != ref or obj.get("type") != "commit" or obj.get("sha") != commit:
            errors.append("tag-commit-mismatch")
        rules = read(PREFIX + "rulesets/" + str(ruleset_id))
        if (rules.get("id") != ruleset_id or rules.get("source_type") != "Repository"
                or rules.get("source") != REPOSITORY or rules.get("target") != "tag"
                or rules.get("enforcement") != "active" or rules.get("bypass_actors") != []
                or rules.get("conditions") != {"ref_name": {"include": [ref], "exclude": []}}
                or not {"update", "deletion"} <= {rule.get("type") for rule in rules.get("rules", [])}):
            errors.append("tag-protection-not-proven")
        workflow = read(PREFIX + "contents/.github/workflows/repack-tyfza1.yml?ref=" + commit)
        if (workflow.get("type") != "file" or workflow.get("path") != ".github/workflows/repack-tyfza1.yml"
                or not isinstance(workflow.get("sha"), str) or not SHA.fullmatch(workflow["sha"])):
            errors.append("workflow-not-proven")
        release = read(PREFIX + "releases/" + str(TYFZA1_RELEASE_ID))
        assets = [a for a in release.get("assets", []) if a.get("id") == TYFZA1_RELEASE_ASSET_ID]
        if (release.get("id") != TYFZA1_RELEASE_ID or release.get("tag_name") != TYFZA1_RELEASE_TAG
                or release.get("draft") is not True or release.get("prerelease") is not True
                or len(assets) != 1 or assets[0].get("name") != "tyfza1-imagebuilder.zip"
                or assets[0].get("size") != 125444383 or assets[0].get("state") != "uploaded"
                or assets[0].get("digest") != "sha256:" + TYFZA1_ARTIFACT_SHA256):
            errors.append("resource-metadata-mismatch")
    except Exception:
        # Do not expose provider errors, credentials, or untrusted responses.
        return ("metadata-unavailable",)
    return tuple(errors)

class Tyfza1LockVerifier:
    def __init__(self, read_metadata, ruleset_id):
        self.read_metadata = read_metadata
        self.ruleset_id = ruleset_id

    def __call__(self, device, ref, commit, package_lock):
        return check_tyfza1_lock(self.read_metadata, self.ruleset_id,
                                 device, ref, commit, package_lock) == ()
