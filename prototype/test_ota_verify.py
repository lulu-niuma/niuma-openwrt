import copy
import hashlib
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from ota_verify import verified_release, verify_image

class OtaTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        self.key=self.root/"private.pem"
        self.pub=self.root/"public.pem"
        self.manifest=self.root/"manifest.json"
        self.sig=self.root/"manifest.sig"
        self.image=self.root/"sysupgrade.bin"
        self.image.write_bytes(b"synthetic test image, never flash")
        self.run_openssl("genpkey","-algorithm","ED25519","-out",self.key)
        self.run_openssl("pkey","-in",self.key,"-pubout","-out",self.pub)
        self.release={"board":"tyfza1-2p5g","profile":"passwall1-xray","sequence":2,
                      "hardware_accepted":True,"approved":True,"size":self.image.stat().st_size,
                      "sha256":hashlib.sha256(self.image.read_bytes()).hexdigest(),
                      "url":"https://github.com/lulu-niuma/niuma-ponwrt/releases/download/test-fixture/sysupgrade.bin",
                      "format":"sysupgrade"}
        self.data={"schema":1,"channel":"stable","status":"enabled","releases":[self.release]}
    def run_openssl(self,*args):
        subprocess.run(["openssl",*map(str,args)],check=True,capture_output=True)
    def sign(self):
        self.manifest.write_text(json.dumps(self.data))
        self.run_openssl("pkeyutl","-sign","-inkey",self.key,"-rawin","-in",self.manifest,"-out",self.sig)
    def select(self,board="tyfza1-2p5g",profile="passwall1-xray",seq=1):
        return verified_release(self.manifest,self.sig,self.pub,board,profile,seq)
    def test_valid(self):
        self.sign()
        self.assertEqual(verify_image(self.image,self.select()),"integrity-passed-device-preflight-required")
    def test_tampered_manifest(self):
        self.sign()
        self.manifest.write_bytes(self.manifest.read_bytes()+b" ")
        with self.assertRaises(ValueError): self.select()
    def test_wrong_key(self):
        self.sign()
        self.run_openssl("genpkey","-algorithm","ED25519","-out",self.key)
        self.run_openssl("pkey","-in",self.key,"-pubout","-out",self.pub)
        with self.assertRaises(ValueError): self.select()
    def test_board_and_profile(self):
        self.sign()
        self.assertIsNone(self.select(board="x86-64-generic"))
        self.assertIsNone(self.select(profile="baseline"))
    def test_downgrade(self):
        self.sign()
        with self.assertRaises(ValueError): self.select(seq=2)
        with self.assertRaises(ValueError): self.select(seq=3)
    def test_unaccepted(self):
        self.release["hardware_accepted"]=False
        self.sign()
        with self.assertRaises(ValueError): self.select()
    def test_wrong_origin(self):
        self.release["url"]="https://example.org/sysupgrade.bin"
        self.sign()
        with self.assertRaises(ValueError): self.select()
    def test_disabled(self):
        self.data["status"]="not-enabled"
        self.sign()
        with self.assertRaises(ValueError): self.select()
    def test_modified_image(self):
        self.sign()
        r=self.select()
        b=self.image.read_bytes()
        self.image.write_bytes(b"x"+b[1:])
        with self.assertRaises(ValueError): verify_image(self.image,r)
        self.image.write_bytes(b+b"x")
        with self.assertRaises(ValueError): verify_image(self.image,r)
    def test_ambiguous(self):
        self.data["releases"].append(copy.deepcopy(self.release))
        self.sign()
        with self.assertRaises(ValueError): self.select()
    def test_catalog_disabled(self):
        p=Path(__file__).resolve().parents[1]/"catalog/ota-stable.json"
        self.data=json.loads(p.read_text())
        self.assertEqual(self.data["releases"],[])
        self.sign()
        with self.assertRaises(ValueError): self.select()

if __name__=="__main__":
    unittest.main()
