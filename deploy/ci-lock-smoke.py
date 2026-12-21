"""Ephemeral hosted-runner check of the real attestation filesystem boundary.

Uses only fixture GitHub metadata; makes no network calls or dispatches.
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "prototype"))
from build_lock import PREFIX, REPOSITORY
from build_request import TYFZA1_DEVICE, TYFZA1_ARTIFACT_SHA256
from lock_attestation import OperatorAttestation, trusted_directory, NAME
from refresh_build_lock import refresh

REF = "refs/tags/niuma-build-fixture"
COMMIT = "a" * 40
LOCK = TYFZA1_ARTIFACT_SHA256
RULE = 7
ARGS = (TYFZA1_DEVICE, REF, COMMIT, LOCK)
DATA = {
    PREFIX+"git/ref/tags/niuma-build-fixture": {"ref": REF, "object":{"type":"commit","sha":COMMIT}},
    PREFIX+"rulesets/7": {"id":RULE,"source_type":"Repository","source":REPOSITORY,
        "target":"tag","enforcement":"active","bypass_actors":[],
        "conditions":{"ref_name":{"include":[REF],"exclude":[]}},
        "rules":[{"type":"update"},{"type":"deletion"}]},
    PREFIX+"environments/tyfza1-owner-build": {"name":"tyfza1-owner-build",
                "deployment_branch_policy":{"protected_branches":False,"custom_branch_policies":True},
                "protection_rules":[{"type":"required_reviewers","reviewers":[
                    {"type":"User","reviewer":{"login":"lulu2020"}}]}]},
            PREFIX+"environments/tyfza1-owner-build/deployment-branch-policies?per_page=100": {
                "total_count":1,"branch_policies":[{"name":REF.removeprefix("refs/tags/"),"type":"tag"}]},
            PREFIX+"contents/.github/workflows/repack-tyfza1.yml?ref="+COMMIT: {
        "type":"file","path":".github/workflows/repack-tyfza1.yml","sha":"c"*40},
    PREFIX+"releases/491634095": {"id":491634095,"tag_name":"resources-tyfza1-79bc56c-e5c2393",
        "draft":True,"prerelease":True,"assets":[{"id":917208335,"name":"tyfza1-imagebuilder.zip",
            "size":125444383,"state":"uploaded","digest":"sha256:"+LOCK}]}
}

def check_as_service(directory, expected):
    assert os.geteuid() != 0
    v = OperatorAttestation(RULE, directory=directory, clock=lambda:1001)
    assert v(*ARGS) is expected
    if expected:
        for target, flags in ((Path(directory)/NAME, os.O_WRONLY|os.O_NOFOLLOW),
                              (Path(directory)/"cannot-create", os.O_WRONLY|os.O_CREAT|os.O_EXCL)):
            try:
                fd = os.open(target, flags, 0o600)
            except PermissionError:
                continue
            os.close(fd)
            raise AssertionError("Unprivileged service can modify trusted evidence")

def main():
    if len(sys.argv) == 3:
        check_as_service(sys.argv[1],sys.argv[2]=="valid")
        return
    assert os.geteuid()==0
    assert os.environ.get("GITHUB_ACTIONS")=="true"
    with tempfile.TemporaryDirectory(prefix="niuma-lock-ci-",dir="/var/lib") as directory:
        os.chmod(directory,0o755)
        def check(expected):
            subprocess.run(["runuser","-u","niuma-pilot","-g","niuma-pilot-proxy","--",
                            sys.executable,__file__,directory,expected],check=True)
        with trusted_directory(directory) as fd:
            assert refresh(fd,DATA.__getitem__,REF,COMMIT,RULE,clock=lambda:1000)==()
            check("valid")
            assert not OperatorAttestation(RULE,directory=directory,clock=lambda:1120)(*ARGS)
            path=Path(directory)/NAME
            path.chmod(0o666)
            check("invalid")
            path.chmod(0o644)
            check("valid")
            path.rename(Path(directory)/"old.json")
            path.symlink_to("old.json")
            check("invalid")
            assert refresh(fd,DATA.__getitem__,REF,COMMIT,RULE,clock=lambda:1000)==()
            check("valid")
            bad=dict(DATA)
            del bad[PREFIX+"rulesets/7"]
            assert refresh(fd,bad.__getitem__,REF,COMMIT,RULE,clock=lambda:1000)
            assert not path.exists()
            check("invalid")
    print("PASS: root-owned short-lived attestation, service read-only access, symlink/expiry/failure revocation")

if __name__=="__main__":
    main()
