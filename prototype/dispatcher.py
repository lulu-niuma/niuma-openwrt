"""One-shot device-specific workflow dispatcher, not deployed or enabled.

A real service must provision a protected immutable workflow ref and verify the
package lock before enabling this adapter. User login tokens are not accepted
as build credentials. All network uncertainty is retained for reconciliation.
"""
import json
import re
import urllib.request
from build_request import normalize, DEVICE, TYFZA1_DEVICE
from github_login import NoRedirect

REPO = "lulu-niuma/niuma-openwrt"
WORKFLOWS = {DEVICE:"build-x86.yml", TYFZA1_DEVICE:"repack-tyfza1.yml"}

def github_dispatch(ref, inputs, token, *, device=DEVICE):
    endpoint = "https://api.github.com/repos/"+REPO+"/actions/workflows/"+WORKFLOWS[device]+"/dispatches"
    body = json.dumps({"ref":ref,"inputs":inputs,"return_run_details":True}).encode("utf-8")
    req = urllib.request.Request(endpoint,data=body,method="POST",headers={
        "Authorization":"Bearer "+token,"Accept":"application/vnd.github+json",
        "Content-Type":"application/json","X-GitHub-Api-Version":"2026-03-10",
        "User-Agent":"niuma-openwrt-dispatch"})
    with urllib.request.build_opener(NoRedirect()).open(req,timeout=20) as response:
        if response.status != 200:
            raise ValueError("Unconfirmed workflow dispatch")
        raw=response.read(65537)
    if len(raw)>65536:
        raise ValueError("Oversized workflow response")
    return json.loads(raw)

class Dispatcher:
    def __init__(self, admission, *, ref, workflow_commit, package_lock_sha256,
                 token, enabled=False, transport=None, device=DEVICE, lock_verifier=None):
        self.admission=admission
        self.ref=ref
        self.workflow_commit=workflow_commit
        self.package_lock_sha256=package_lock_sha256
        self.token=token
        self.enabled=enabled
        self.lock_verifier=lock_verifier
        self.simulated_transport=transport is not None
        if device not in WORKFLOWS:
            raise ValueError("Unsupported dispatch device")
        self.device=device
        self.transport=transport or (lambda ref, inputs, token: github_dispatch(ref, inputs, token, device=device))

    def ready(self):
        """Check trusted live lock evidence, not merely a tag name/hash shape."""
        if not (self.enabled and self.token and isinstance(self.ref,str)
                and re.fullmatch(r"refs/tags/niuma-build-[A-Za-z0-9._-]+",self.ref)
                and isinstance(self.workflow_commit,str)
                and re.fullmatch(r"[a-f0-9]{40}",self.workflow_commit)
                and isinstance(self.package_lock_sha256,str)
                and re.fullmatch(r"[a-f0-9]{64}",self.package_lock_sha256)
                and callable(self.lock_verifier)):
            return False
        # x86 remote feeds are still mutable. Only injected test transports
        # can exercise that route until an immutable package source exists.
        if not self.simulated_transport and self.device != TYFZA1_DEVICE:
            return False
        try:
            return self.lock_verifier(self.device,self.ref,self.workflow_commit,
                                      self.package_lock_sha256) is True
        except Exception:
            return False

    def dispatch(self, principal, request_id, payload):
        if not self.ready():
            return {"state":"disabled"}
        if not isinstance(payload,dict) or set(payload)!={"device","profile","extra_packages"} or payload.get("device") != self.device:
            raise ValueError("Request does not match server-owned device workflow binding")
        build=normalize(**payload,workflow_commit=self.workflow_commit,
                        package_lock_sha256=self.package_lock_sha256)
        if not self.admission.claim_dispatch(principal,request_id,build["fingerprint"]):
            return {"state":"not-claimed"}
        # No automatic retry, including 4xx, 5xx, timeout or malformed responses.
        # A trusted operator must reconcile uncertainty independently.
        try:
            inputs=dict(build["workflow_inputs"])
            if self.device==TYFZA1_DEVICE:
                inputs["expected_workflow_commit"]=self.workflow_commit
            response=self.transport(self.ref,inputs,self.token)
            run_id=response["workflow_run_id"]
            if type(run_id) is not int or run_id<=0 or run_id>2**63-1:
                return {"state":"uncertain"}
            if response.get("run_url")!="https://api.github.com/repos/"+REPO+"/actions/runs/"+str(run_id):
                return {"state":"uncertain"}
            if response.get("html_url")!="https://github.com/"+REPO+"/actions/runs/"+str(run_id):
                return {"state":"uncertain"}
            result=self.admission.record_dispatch(principal,request_id,"submitted",run_id)
            if result!="submitted":
                return {"state":"uncertain"}
            return {"state":"submitted","run_id":run_id}
        except Exception:
            return {"state":"uncertain"}
