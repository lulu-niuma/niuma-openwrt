"""Host integration fixture: real OpenWrt jsonfilter + OpenSSL, fake sysupgrade."""
import hashlib, json, os, pathlib, subprocess, tempfile

def run():
    with tempfile.TemporaryDirectory() as td:
        root=pathlib.Path(td)
        identity=root/"identity"
        identity.mkdir()
        (identity/"profile").write_text("passwall1-xray\n")
        (identity/"sequence").write_text("1\n")
        board=root/"board"
        board.write_text("tianyi,tyfza1-2p5g\n")
        key=root/"private.pem"
        sig=root/"manifest.sig"
        manifest=root/"manifest.json"
        image=root/"sysupgrade.bin"
        image.write_bytes(b"fixture, not flashable")
        subprocess.run(["openssl","genpkey","-algorithm","ED25519","-out",key],check=True)
        subprocess.run(["openssl","pkey","-in",key,"-pubout","-out",identity/"public.pem"],check=True)
        source=pathlib.Path("prototype/device/niuma-ota-preflight.sh").read_text()
        script=root/"preflight.sh"
        script.write_text(source.replace("identity=/etc/niuma-ota",f"identity={identity}").replace("/tmp/sysinfo/board_name",str(board)))
        fake=root/"sysupgrade"
        fake.write_text('#!/bin/sh\n[ "$#" -eq 2 ] && [ "$1" = "-T" ] || exit 99\nprintf "%s\\n" "$*" >> "$CHECK_LOG"\nexit "${CHECK_EXIT:-0}"\n')
        fake.chmod(0o755)
        log=root/"check.log"
        env=dict(os.environ,PATH=str(root)+":"+os.environ["PATH"],CHECK_LOG=str(log))
        entry=dict(board="tyfza1-2p5g",profile="passwall1-xray",sequence=2,
                   hardware_accepted=True,approved=True,format="sysupgrade",
                   size=image.stat().st_size,sha256=hashlib.sha256(image.read_bytes()).hexdigest(),
                   url="https://github.com/lulu-niuma/niuma-ponwrt/releases/download/test/sysupgrade.bin")
        def check(name, entries, expected, *, status="enabled", tamper=False, storage=False):
            log.unlink(missing_ok=True)
            manifest.write_text(json.dumps(dict(schema=1,channel="stable",status=status,releases=entries)))
            subprocess.run(["openssl","pkeyutl","-sign","-inkey",key,"-rawin","-in",manifest,"-out",sig],check=True)
            if tamper: manifest.write_bytes(manifest.read_bytes()+b" ")
            result=subprocess.run(["sh",script,manifest,sig,image],env=dict(env,CHECK_EXIT="1" if storage else "0"),capture_output=True,text=True)
            assert (result.returncode==0)==expected, (name,result.stdout,result.stderr)
            assert log.exists()==(expected or storage), (name,"unexpected device check")
            if log.exists(): assert log.read_text()=="-T "+str(image)+"\n"
            print("PASS",name)
        check("valid", [entry], True)
        check("signature tampered",[entry],False,tamper=True)
        check("wrong board",[dict(entry,board="x86-64-generic")],False)
        check("wrong profile",[dict(entry,profile="baseline")],False)
        check("downgrade",[dict(entry,sequence=1)],False)
        check("not approved",[dict(entry,approved=False)],False)
        check("duplicate release",[entry,entry],False)
        check("disabled",[entry],False,status="not-enabled")
        check("wrong image digest",[dict(entry,sha256="0"*64)],False)
        check("wrong release origin",[dict(entry,url="https://example.org/a")],False)
        check("device capacity failure",[entry],False,storage=True)
        print("11 host integration checks; no actual device or flash")

if __name__=="__main__":
    run()
