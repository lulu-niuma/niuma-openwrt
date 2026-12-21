"""Read-only, narrowly scoped TYFZA1 result lookup.

GitHub's artifact digest is ZIP metadata, not an independent firmware hash
verification. Download stays on GitHub with its own access checks; never
proxy archive bytes, credentials or the intermediate resource artifact.
"""
import json
import re
import urllib.request
from datetime import datetime, timezone
from github_login import NoRedirect
from dispatcher import REPO

REPO_ID = 1505718583
WORKFLOW_ID = 462662806
WORKFLOW_PATH = ".github/workflows/repack-tyfza1.yml"
ARTIFACT_NAME = "tyfza1-repacked-test-only"
API = "https://api.github.com/repos/" + REPO + "/actions/runs/"
WEB = "https://github.com/" + REPO + "/actions/runs/"

def valid_id(value):
    return type(value) is int and 0 < value <= 2**63-1

def utc(value):
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z", value):
        raise ValueError("Invalid timestamp")
    return datetime.fromisoformat(value.replace("Z","+00:00"))

def github_reader(token=None):
    def read(run_id, artifacts=False):
        if not valid_id(run_id):
            raise ValueError("Invalid run ID")
        url=API+str(run_id)
        if artifacts:
            url+="/artifacts?name="+ARTIFACT_NAME+"&per_page=100"
        headers={"Accept":"application/vnd.github+json",
            "X-GitHub-Api-Version":"2026-03-10","User-Agent":"niuma-openwrt-status"}
        if token:
            headers["Authorization"]="Bearer "+token
        req=urllib.request.Request(url, headers=headers, method="GET")
        with urllib.request.build_opener(NoRedirect()).open(req,timeout=8) as res:
            raw=res.read(1048577)
        if len(raw)>1048576:
            raise ValueError("Oversized metadata")
        return json.loads(raw)
    return read

def inspect_run(read, run_id, commit, branch, now):
    """Only accept the exact recorded run, workflow, repository and revision.

    Result is a snapshot; a GitHub account may still be required to download.
    Run attempt >1 is not the one approved dispatch and is not accepted.
    """
    result={"state":"unknown","artifact":None}
    if (not valid_id(run_id) or not isinstance(commit,str)
            or not re.fullmatch(r"[a-f0-9]{40}",commit)
            or not isinstance(branch,str) or not branch or now.utcoffset() is None):
        return result
    try:
        run=read(run_id)
        if (run.get("id")!=run_id or run.get("repository",{}).get("id")!=REPO_ID
                or run.get("head_repository",{}).get("id")!=REPO_ID
                or run.get("workflow_id")!=WORKFLOW_ID or run.get("path")!=WORKFLOW_PATH
                or run.get("event")!="workflow_dispatch" or run.get("head_sha")!=commit
                or run.get("head_branch")!=branch or run.get("run_attempt")!=1
                or run.get("html_url")!=WEB+str(run_id)):
            return result
        status,conclusion=run.get("status"),run.get("conclusion")
        if status in ("queued","requested","waiting","pending","in_progress") and conclusion is None:
            result["state"]="running" if status=="in_progress" else "queued"
            return result
        if status!="completed":
            return result
        if conclusion in ("failure","cancelled","timed_out","action_required","startup_failure",
                          "stale","skipped","neutral"):
            result["state"]="failed"
            return result
        if conclusion!="success":
            return result
        # A successful run without proven artifact metadata is not downloadable.
        result["state"]="success-no-artifact"
        page=read(run_id,artifacts=True)
        rows=page.get("artifacts")
        if not isinstance(rows,list) or type(page.get("total_count")) is not int or page["total_count"]!=len(rows):
            return result
        selected=[a for a in rows if a.get("name")==ARTIFACT_NAME]
        if len(selected)!=1:
            return result
        art=selected[0]
        source=art.get("workflow_run",{})
        if (not valid_id(art.get("id")) or not valid_id(art.get("size_in_bytes"))
                or source.get("id")!=run_id or source.get("repository_id")!=REPO_ID
                or source.get("head_repository_id")!=REPO_ID or source.get("head_sha")!=commit
                or source.get("head_branch")!=branch
                or not isinstance(art.get("digest"),str)
                or not re.fullmatch(r"sha256:[a-f0-9]{64}",art["digest"])):
            return result
        expires=utc(art.get("expires_at"))
        if art.get("expired") is True or expires<=now:
            result["state"]="expired"
            return result
        if art.get("expired") is not False:
            return result
        result["state"]="artifact-listed"
        result["artifact"]={"id":str(art["id"]),"name":ARTIFACT_NAME,
            "size_bytes":art["size_in_bytes"],"expires_at":art["expires_at"],
            "digest":art["digest"],"url":WEB+str(run_id)+"/artifacts/"+str(art["id"])}
        return result
    except Exception:
        # Do not leak provider errors, credentials, arbitrary URLs or metadata.
        return result
