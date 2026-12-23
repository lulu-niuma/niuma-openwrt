"""Same-origin WSGI boundary for the owner-only pilot. No deployment by itself."""
import base64
import hashlib
import json
import time
import re
from pathlib import Path
from urllib.parse import urlsplit, parse_qs
from datetime import datetime, timezone

SESSION="__Host-niuma_session"
STATE="__Host-niuma_login"

def cookie_value(environ,name):
    values=[]
    for item in environ.get("HTTP_COOKIE","").split(";"):
        key,sep,value=item.strip().partition("=")
        if sep and key==name:
            values.append(value)
    if len(values)==1 and re.fullmatch(r"[A-Za-z0-9_-]{43}",values[0]):
        return values[0]
    return None

def cookie(name,value,max_age):
    return ("Set-Cookie",f"{name}={value}; Path=/; Max-Age={max_age}; Secure; HttpOnly; SameSite=Lax")

def unique_json(pairs):
    obj={}
    for key,value in pairs:
        if key in obj:
            raise ValueError("Duplicate JSON key")
        obj[key]=value
    return obj

class Application:
    def __init__(self,login,build_service,origin,*,clock=time.time,app_html=None):
        # Custom-build page is served only after login (GET /api/app) so its
        # content never appears in the public homepage source.
        if app_html is None:
            candidate=Path(__file__).resolve().with_name("app.html")
            app_html=candidate.read_bytes() if candidate.is_file() else None
        self.app_html=app_html
        hashes=[]
        if app_html:
            for script in re.findall(rb"<script>(.*?)</script>",app_html,re.S):
                digest=base64.b64encode(hashlib.sha256(script).digest()).decode()
                hashes.append("'sha256-"+digest+"'")
        self.app_csp=("default-src 'self'; script-src 'self' "+" ".join(hashes)+
                      "; style-src 'self' 'unsafe-inline'; img-src 'self' data:; "
                      "connect-src 'self' https://api.github.com; font-src 'self'; "
                      "object-src 'none'; base-uri 'self'; frame-ancestors 'none'; form-action 'self'")
        u=urlsplit(origin)
        if u.scheme!="https" or not u.hostname or u.username or u.password or u.path or u.query or u.fragment:
            raise ValueError("Exact HTTPS origin required")
        if login.callback!=origin+"/api/login/callback":
            raise ValueError("Callback must match the service origin")
        self.login=login
        self.service=build_service
        self.origin=origin
        self.clock=clock

    def __call__(self,env,start_response):
        def reply(status,data=None,extra=()):
            headers=[("Cache-Control","no-store"),("Referrer-Policy","no-referrer"),
                     ("X-Content-Type-Options","nosniff"),("Content-Security-Policy","default-src 'none'; frame-ancestors 'none'")]
            body=b"" if data is None else json.dumps(data,separators=(",",":")).encode()
            headers.extend([("Content-Type","application/json; charset=utf-8"),("Content-Length",str(len(body)))])
            headers.extend(extra)
            start_response(status,headers)
            return [body]
        def reply_html(body):
            headers=[("Cache-Control","no-store"),("Referrer-Policy","no-referrer"),
                     ("X-Content-Type-Options","nosniff"),("Content-Security-Policy",self.app_csp),
                     ("Content-Type","text/html; charset=utf-8"),("Content-Length",str(len(body)))]
            start_response("200 OK",headers)
            return [body]
        method,path=env.get("REQUEST_METHOD"),env.get("PATH_INFO")
        # The reverse proxy must terminate TLS and enforce the configured Host.
        # Never derive origin or redirect URL from forwarded request headers.
        if env.get("HTTP_HOST")!=urlsplit(self.origin).netloc:
            return reply("400 Bad Request",{"error":"invalid-host"})
        now=int(self.clock())
        session=cookie_value(env,SESSION)
        try:
            if method=="GET" and path=="/api/health":
                if env.get("QUERY_STRING"):
                    return reply("400 Bad Request",{"error":"invalid-request"})
                return reply("200 OK",{"status":"ok"})
            if method=="GET" and path=="/api/login":
                result=self.login.start(now)
                return reply("303 See Other",extra=[("Location",result["url"]),cookie(STATE,result["browser_cookie"],600)])
            if method=="GET" and path=="/api/login/callback":
                qs=parse_qs(env.get("QUERY_STRING",""),keep_blank_values=True,max_num_fields=10)
                if any(len(qs.get(k,[]))!=1 for k in ("state","code")):
                    raise ValueError("Invalid callback")
                new=self.login.finish(qs["state"][0],cookie_value(env,STATE),qs["code"][0],now)
                self.login.logout(session)
                return reply("303 See Other",extra=[("Location","/"),cookie(STATE,"",0),cookie(SESSION,new,28800)])
            if method=="GET" and path=="/api/me":
                identity=self.login.identity(session,now)
                return reply("200 OK",{"authenticated":bool(identity),"role":identity[1] if identity else None})
            if method=="GET" and path=="/api/app":
                if env.get("QUERY_STRING"):
                    return reply("400 Bad Request",{"error":"invalid-request"})
                if not self.login.identity(session,now):
                    return reply("401 Unauthorized",{"state":"unauthenticated"})
                if not self.app_html:
                    return reply("404 Not Found",{"error":"not-found"})
                return reply_html(self.app_html)
            if method=="GET" and path=="/api/quota":
                result=self.service.quota(session,now=datetime.fromtimestamp(now,timezone.utc))
                if result is None:
                    return reply("401 Unauthorized",{"state":"unauthenticated"})
                return reply("200 OK",result)
            if method=="GET" and path in ("/api/admin-trial","/api/admin-trial/result"):
                if env.get("QUERY_STRING"):
                    return reply("400 Bad Request",{"error":"invalid-request"})
                if not self.login.identity(session,now):
                    return reply("401 Unauthorized",{"state":"unauthenticated"})
                offer=getattr(self.service,"trial_result" if path.endswith("/result") else "trial_offer",None)
                result=offer(session,now=datetime.fromtimestamp(now,timezone.utc)) if callable(offer) else None
                if result is None:
                    return reply("404 Not Found",{"error":"not-found"})
                return reply("200 OK",result)
            if method=="GET" and path=="/api/builds":
                if env.get("QUERY_STRING"):
                    return reply("400 Bad Request",{"error":"invalid-request"})
                result=self.service.recent_requests(session,now=datetime.fromtimestamp(now,timezone.utc))
                if result is None:
                    return reply("401 Unauthorized",{"state":"unauthenticated"})
                return reply("200 OK",result)
            if method=="GET" and isinstance(path,str) and path.startswith("/api/builds/"):
                request_id=path[len("/api/builds/"):]
                if env.get("QUERY_STRING") or not re.fullmatch(r"[A-Za-z0-9_-]{1,128}",request_id):
                    return reply("400 Bad Request",{"error":"invalid-request"})
                outcome,detail=self.service.request_detail(
                    session,request_id,now=datetime.fromtimestamp(now,timezone.utc))
                if outcome=="unauthenticated":
                    return reply("401 Unauthorized",{"state":"unauthenticated"})
                if outcome!="ok":
                    # Absent and other-user ids are indistinguishable.
                    return reply("404 Not Found",{"error":"not-found"})
                return reply("200 OK",detail)
            if method=="POST" and path in ("/api/logout","/api/builds"):
                if env.get("HTTP_ORIGIN")!=self.origin or env.get("HTTP_SEC_FETCH_SITE") not in (None,"same-origin"):
                    return reply("403 Forbidden",{"error":"invalid-origin"})
                if not self.login.identity(session,now):
                    return reply("401 Unauthorized",{"state":"unauthenticated"})
                if path=="/api/logout":
                    self.login.logout(session)
                    return reply("200 OK",{"authenticated":False},[cookie(SESSION,"",0)])
                if env.get("CONTENT_TYPE","").split(";")[0].strip()!="application/json":
                    return reply("415 Unsupported Media Type",{"error":"json-required"})
                length=int(env.get("CONTENT_LENGTH") or "0")
                if length<1 or length>8192:
                    return reply("413 Payload Too Large",{"error":"invalid-size"})
                raw=env["wsgi.input"].read(length)
                if len(raw)!=length:
                    raise ValueError("Incomplete body")
                data=json.loads(raw,object_pairs_hook=unique_json)
                if not isinstance(data,dict) or set(data)!={"request_id","payload"}:
                    raise ValueError("Invalid body")
                result=self.service.submit(session,data["request_id"],data["payload"],now=datetime.fromtimestamp(now,timezone.utc))
                state=result["state"]
                status={"submitted":"202 Accepted","duplicate":"200 OK","conflict":"409 Conflict",
                        "quota-exceeded":"429 Too Many Requests","denied":"403 Forbidden",
                        "unauthenticated":"401 Unauthorized","disabled":"503 Service Unavailable",
                        "device-disabled":"503 Service Unavailable","uncertain":"202 Accepted",
                        "not-claimed":"202 Accepted","rejected":"503 Service Unavailable",
                        "cache":"200 OK"}.get(state,"409 Conflict")
                return reply(status,result)
            return reply("404 Not Found",{"error":"not-found"})
        except (ValueError,TypeError,KeyError):
            return reply("400 Bad Request",{"error":"invalid-request"})
        except Exception:
            # Never echo provider responses, OAuth code, or credentials.
            return reply("503 Service Unavailable",{"error":"service-unavailable"})
