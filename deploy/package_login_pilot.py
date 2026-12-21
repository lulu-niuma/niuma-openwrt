"""Package only the approved login-only runtime. No secrets, builds or install."""
import argparse
import hashlib
import json
import stat
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path
from stage_public import PUBLIC

APPROVED = "575590023d21847c655e66a968377fd39eb274bb"
FILES = tuple(sorted(set(PUBLIC) | {
    "prototype/admission.py", "prototype/build_request.py", "prototype/build_service.py",
    "prototype/github_login.py", "prototype/http_api.py", "prototype/pilot_app.py",
    "prototype/deploy_preflight.py", "deploy/requirements.txt", "deploy/stage_public.py",
    "deploy/niuma-pilot.service", "deploy/nginx-pilot.conf.example", "deploy/pilot.env.example",
    "deploy/README.md", "docs/OWNER_PILOT_DEPLOYMENT.md", "docs/OFFLINE_READINESS.md",
}))
def git(source, *args):
    return subprocess.check_output(["git","-C",str(source),*args])
def digest(data):
    return hashlib.sha256(data).hexdigest()
def package(source, output):
    # Read committed blobs, never the source working tree or its credentials.
    if git(source,"rev-parse","HEAD").decode().strip() != APPROVED:
        raise ValueError("Source must be the approved merged commit")
    blobs = {name:git(source,"show",APPROVED+":"+name) for name in FILES}
    policy=json.loads(blobs["catalog/build-policy.json"])["access"]
    assert policy["current_mode"]=="owner-only"
    assert not any(policy[k] for k in ("public_submission_enabled","anonymous_builds",
                                      "commercial_build_service_enabled"))
    assert b"NIUMA_ENABLE_BUILDS=0" in blobs["deploy/pilot.env.example"]
    assert b"pilot_app:create_app()" in blobs["deploy/niuma-pilot.service"]
    assert b"admin_pilot:" not in blobs["deploy/niuma-pilot.service"]
    manifest={"source_commit":APPROVED,"mode":"login-only",
              "files":{n:digest(b) for n,b in blobs.items()}}
    blobs["PACKAGE_MANIFEST.json"]=json.dumps(manifest,indent=2,sort_keys=True).encode()+b"\n"
    output.parent.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(output,"x",compression=zipfile.ZIP_DEFLATED) as z:
        for name,data in sorted(blobs.items()):
            item=zipfile.ZipInfo(name,date_time=(2026,12,22,0,0,0))
            item.create_system=3
            item.external_attr=(stat.S_IFREG|0o644)<<16
            item.compress_type=zipfile.ZIP_DEFLATED
            z.writestr(item,data)
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp)
        with zipfile.ZipFile(output) as z:
            assert len(z.namelist())==len(blobs)
            assert set(z.namelist())==set(blobs)
            assert z.testzip() is None
            for name,sha in manifest["files"].items():
                assert digest(z.read(name))==sha
            z.extractall(root)
        # Check the exact packaged Python modules and staged static allowlist.
        subprocess.run([sys.executable,"-B","-c", "from pilot_app import create_app; import deploy_preflight; assert callable(create_app)"],
                       cwd=root/"prototype",check=True)
        staged=root/"public-check"
        subprocess.run([sys.executable,"-B",str(root/"deploy/stage_public.py"),str(staged)],check=True)
        assert {str(p.relative_to(staged)) for p in staged.rglob("*") if p.is_file()}==set(PUBLIC)
    checksum=output.with_name(output.name+".sha256")
    checksum.write_text(digest(output.read_bytes())+"  "+output.name+"\n",encoding="ascii")
    print("PASS: approved login-only deployment package; "+str(len(FILES))+" source files; SHA256 manifest and imports verified")
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    package(a.source,a.output)
