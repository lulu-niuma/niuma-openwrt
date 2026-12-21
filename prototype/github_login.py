"""Server-side GitHub login adapter. Not a deployed service.
No repository access requested. User OAuth tokens never become build credentials.
"""
import base64
import hashlib
import json
import secrets
import sqlite3
import urllib.parse
import urllib.request
from contextlib import closing

def digest(value):
    return hashlib.sha256(value.encode("ascii")).hexdigest()

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

def github_json(url, *, form=None, token=None):
    headers={"Accept":"application/json","User-Agent":"niuma-openwrt-login"}
    if token:
        headers["Authorization"]="Bearer "+token
        headers["Accept"]="application/vnd.github+json"
    data=None if form is None else urllib.parse.urlencode(form).encode("ascii")
    req=urllib.request.Request(url,data=data,headers=headers)
    with urllib.request.build_opener(NoRedirect()).open(req,timeout=15) as res:
        raw=res.read(65537)
    if len(raw)>65536:
        raise ValueError("Oversized provider response")
    return json.loads(raw)

class GithubLogin:
    def __init__(self,path,client_id,client_secret,callback,*,admin_ids=(),transport=github_json):
        u=urllib.parse.urlsplit(callback)
        if not client_id or not client_secret or u.scheme!="https" or not u.hostname or u.username or u.password or u.query or u.fragment:
            raise ValueError("Explicit HTTPS callback and credentials required")
        self.path,self.client_id,self.client_secret,self.callback=path,client_id,client_secret,callback
        self.admin_ids=frozenset(admin_ids)
        if any(type(i) is not int or i<=0 for i in self.admin_ids):
            raise ValueError("Admin IDs must be verified numeric account IDs")
        self.transport=transport
        with closing(sqlite3.connect(path)) as db:
            db.executescript("""CREATE TABLE IF NOT EXISTS oauth_pending (
                state_hash TEXT PRIMARY KEY, browser_hash TEXT NOT NULL,
                verifier TEXT NOT NULL, expires INTEGER NOT NULL);
                CREATE TABLE IF NOT EXISTS login_sessions (
                token_hash TEXT PRIMARY KEY, github_id INTEGER NOT NULL,
                expires INTEGER NOT NULL);""")
    def start(self,now):
        state,browser,verifier=(secrets.token_urlsafe(32) for _ in range(3))
        challenge=base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
        with closing(sqlite3.connect(self.path)) as db:
            db.execute("DELETE FROM oauth_pending WHERE expires<=?",(now,))
            db.execute("INSERT INTO oauth_pending VALUES (?,?,?,?)",
                       (digest(state),digest(browser),verifier,now+600))
            db.commit()
        query=urllib.parse.urlencode(dict(client_id=self.client_id,redirect_uri=self.callback,
                                        state=state,scope="",code_challenge=challenge,
                                        code_challenge_method="S256"))
        return {"url":"https://github.com/login/oauth/authorize?"+query,"browser_cookie":browser}
    def finish(self,state,browser_cookie,code,now):
        if not all(isinstance(x,str) and 0<len(x)<=512 and x.isascii()
                   for x in (state,browser_cookie,code)):
            raise ValueError("Missing callback inputs")
        with closing(sqlite3.connect(self.path,isolation_level=None)) as db:
            db.execute("BEGIN IMMEDIATE")
            row=db.execute("SELECT browser_hash,verifier,expires FROM oauth_pending WHERE state_hash=?",
                           (digest(state),)).fetchone()
            if not row or row[2]<=now or not secrets.compare_digest(row[0],digest(browser_cookie)):
                db.rollback()
                raise ValueError("Invalid or expired login state")
            db.execute("DELETE FROM oauth_pending WHERE state_hash=?",(digest(state),))
            db.commit()
        token_response=self.transport("https://github.com/login/oauth/access_token",form={
            "client_id":self.client_id,"client_secret":self.client_secret,"code":code,
            "redirect_uri":self.callback,"code_verifier":row[1]})
        token=token_response.get("access_token")
        if not isinstance(token,str) or not token or token_response.get("error"):
            raise ValueError("Provider refused login")
        # Always revalidate identity from the provider, never trust browser user fields.
        account=self.transport("https://api.github.com/user",token=token)
        github_id=account.get("id")
        if type(github_id) is not int or github_id<=0 or github_id>2**63-1 or account.get("type")!="User":
            raise ValueError("Invalid provider account")
        session=secrets.token_urlsafe(32)
        with closing(sqlite3.connect(self.path)) as db:
            db.execute("DELETE FROM login_sessions WHERE expires<=?",(now,))
            db.execute("INSERT INTO login_sessions VALUES (?,?,?)",(digest(session),github_id,now+28800))
            db.commit()
        return session
    def identity(self,session,now):
        if not isinstance(session,str) or len(session)!=43 or not session.isascii():
            return None
        with closing(sqlite3.connect(self.path)) as db:
            row=db.execute("SELECT github_id FROM login_sessions WHERE token_hash=? AND expires>?",
                           (digest(session),now)).fetchone()
        if not row:
            return None
        return ("github:"+str(row[0]),"admin" if row[0] in self.admin_ids else "normal")
    def logout(self,session):
        if isinstance(session,str) and len(session)==43 and session.isascii():
            with closing(sqlite3.connect(self.path)) as db:
                db.execute("DELETE FROM login_sessions WHERE token_hash=?",(digest(session),))
                db.commit()
