"""Exercise the exact workflow shell blocks; no real resources or credentials."""
import os
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

WORKFLOW=(Path(__file__).resolve().parents[1]/".github/workflows/repack-tyfza1.yml").read_text()
KEY="0123456789abcdef"*4
PLAIN="tyfza1-imagebuilder.zip"
CIPHER=PLAIN+".gpg"

def step(name):
    block=WORKFLOW.split("      - name: "+name+"\n",1)[1]
    block=block.split("\n      - ",1)[0]
    code=block.split("        run: |\n",1)[1]
    return "\n".join(line[10:] for line in code.splitlines())

class EncryptedTransferTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        self.payload=b"synthetic resource; not firmware\x00"*1024
        (self.root/PLAIN).write_bytes(self.payload)

    def run_step(self,name,key=KEY):
        env=dict(os.environ)
        env.pop("TRANSFER_KEY",None)
        if key is not None:
            env["TRANSFER_KEY"]=key
        return subprocess.run(["bash","-c",step(name)],cwd=self.root,env=env,
                              capture_output=True,timeout=30)

    def encrypt(self):
        result=self.run_step("Encrypt resource for transfer")
        self.assertEqual(result.returncode,0,result.stderr.decode())
        self.assertFalse((self.root/PLAIN).exists())
        self.assertTrue((self.root/CIPHER).is_file())
        self.assertNotIn(self.payload,(self.root/CIPHER).read_bytes())
        self.assertNotIn(KEY.encode(),result.stdout+result.stderr)

    def test_roundtrip_actual_workflow(self):
        self.assertEqual(self.run_step("Require owner-provisioned transfer key").returncode,0)
        self.encrypt()
        result=self.run_step("Decrypt resource for verification")
        self.assertEqual(result.returncode,0,result.stderr.decode())
        self.assertEqual((self.root/PLAIN).read_bytes(),self.payload)
        self.assertFalse((self.root/CIPHER).exists())
        self.assertNotIn(KEY.encode(),result.stdout+result.stderr)

    def test_missing_or_malformed_key_fails(self):
        for key in (None,"","short","g"*64):
            self.assertNotEqual(self.run_step("Require owner-provisioned transfer key",key).returncode,0)
            self.assertNotEqual(self.run_step("Encrypt resource for transfer",key).returncode,0)
            self.assertFalse((self.root/CIPHER).exists())

    def test_wrong_key_rejected(self):
        self.encrypt()
        self.assertNotEqual(self.run_step("Decrypt resource for verification","f"*64).returncode,0)
        self.assertFalse((self.root/PLAIN).exists())

    def test_tampered_ciphertext_rejected(self):
        self.encrypt()
        path=self.root/CIPHER
        raw=bytearray(path.read_bytes())
        raw[-10]^=1
        path.write_bytes(raw)
        self.assertNotEqual(self.run_step("Decrypt resource for verification").returncode,0)
        self.assertFalse((self.root/PLAIN).exists())

    def test_environment_and_locked_ref_required(self):
        self.assertEqual(WORKFLOW.count("environment: tyfza1-owner-build"),2)
        self.assertIn("required: true",WORKFLOW.split("      expected_workflow_commit:",1)[1].split("      variant:",1)[0])
        code=step("Fetch exact private draft asset by numeric ID").split('repo=lulu-niuma/niuma-openwrt',1)[0]
        env=dict(os.environ,SOURCE_RUN="50834093692",
                 SOURCE_COMMIT="e5c239339401db0de052757d65fccc63f0744dc7",GITHUB_SHA="a"*40)
        for ref,expected,ok in (("refs/heads/main","a"*40,False),
                ("refs/tags/niuma-build-fixture","",False),
                ("refs/tags/niuma-build-fixture","b"*40,False),
                ("refs/tags/niuma-build-fixture","a"*40,True)):
            result=subprocess.run(["bash","-c",code],env=dict(env,GITHUB_REF=ref,
                                  EXPECTED_WORKFLOW_COMMIT=expected),capture_output=True,timeout=5)
            self.assertEqual(result.returncode==0,ok)

    def test_only_ciphertext_uploaded_and_hash_checked(self):
        self.assertNotRegex(WORKFLOW,r"(?m)^\s*path:\s*tyfza1-imagebuilder\.zip\s*$")
        self.assertIn("name: locked-resource-transfer-encrypted",WORKFLOW)
        self.assertIn("path: tyfza1-imagebuilder.zip.gpg",WORKFLOW)
        self.assertIn("--name locked-resource-transfer-encrypted",WORKFLOW)
        self.assertIn("sha256sum -c -",step("Verify decrypted bytes from long-term Release"))
        self.assertIn("sha256sum -c SHA256SUMS",step("Verify decrypted bytes from long-term Release"))
        self.assertLess(WORKFLOW.index("Require owner-provisioned transfer key"),WORKFLOW.index("Fetch exact private draft asset by numeric ID"))

if __name__=="__main__":
    unittest.main()
