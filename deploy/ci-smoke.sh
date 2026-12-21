#!/usr/bin/env bash
# Runs ONLY on an ephemeral GitHub-hosted Linux test runner.
set -euo pipefail
test "$GITHUB_ACTIONS" = true
test "$RUNNER_OS" = Linux
if ! command -v nginx >/dev/null; then
    sudo apt-get update -qq
    sudo apt-get install -y --no-install-recommends nginx
fi
tmp=$(mktemp -d)
chmod 0755 "$tmp"
cleanup() {
    if test -s "$tmp/nginx.pid"; then sudo nginx -c "$tmp/nginx.conf" -s quit || true; fi
    if sudo test -f "$tmp/run/gunicorn.pid"; then sudo kill "$(sudo cat "$tmp/run/gunicorn.pid")" || true; fi
    sudo rm -rf -- "$tmp"
}
diagnose() {
    code=$?
    if test "$code" -ne 0; then
        echo "Fixture smoke failed (exit $code); bounded diagnostics:"
        sudo ls -ld "$tmp" "$tmp/run" "$tmp/state" "$tmp/run/pilot.sock" 2>/dev/null || true
        for log in gunicorn.log nginx-global.log error.log access.log curl-error.log; do
            if sudo test -f "$tmp/$log"; then
                echo "--- $log ---"
                sudo tail -n 15 "$tmp/$log" | sed -e 's/ci-secret-state-marker/[redacted]/g' -e 's/ci-secret-code-marker/[redacted]/g' -e 's/ci-fixture-secret-never-real/[redacted]/g' || true
            fi
        done
    fi
    cleanup
    exit "$code"
}
trap diagnose EXIT
sudo groupadd --system niuma-pilot-proxy
sudo useradd --system --gid niuma-pilot-proxy --no-create-home niuma-pilot
sudo install -d -o niuma-pilot -g niuma-pilot-proxy -m 0750 "$tmp/run"
sudo install -d -o niuma-pilot -g niuma-pilot-proxy -m 0700 "$tmp/state"
mkdir "$tmp/app"
cp -a prototype catalog deploy "$tmp/app/"
cp index.html "$tmp/app/"
python3 deploy/stage_public.py "$tmp/www"
python3 -m venv "$tmp/venv"
"$tmp/venv/bin/pip" install --disable-pip-version-check -r deploy/requirements.txt
openssl req -x509 -newkey rsa:2048 -nodes -days 1 -subj /CN=pilot.example.invalid \
    -addext subjectAltName=DNS:pilot.example.invalid -keyout "$tmp/key.pem" -out "$tmp/cert.pem" 2>/dev/null
# Test the actual template with fixture paths and a nonprivileged port.
{
    printf 'user www-data niuma-pilot-proxy;\npid %s/nginx.pid;\nerror_log %s/nginx-global.log crit;\nevents {}\nhttp {\ninclude /etc/nginx/mime.types;\n' "$tmp" "$tmp"
    sed -e 's/listen 443 ssl;/listen 127.0.0.1:18443 ssl;/' \
        -e "s|/etc/letsencrypt/live/pilot.example.invalid/fullchain.pem|$tmp/cert.pem|" \
        -e "s|/etc/letsencrypt/live/pilot.example.invalid/privkey.pem|$tmp/key.pem|" \
        -e "s|/srv/niuma-pilot/www|$tmp/www|" \
        -e "s|/run/niuma-pilot/pilot.sock|$tmp/run/pilot.sock|" \
        -e "s|/var/log/nginx/niuma-pilot.access.log|$tmp/access.log|" \
        -e "s|/var/log/nginx/niuma-pilot.error.log|$tmp/error.log|" deploy/nginx-pilot.conf.example
    printf '}\n'
} > "$tmp/nginx.conf"
sudo nginx -t -c "$tmp/nginx.conf"
origin=https://pilot.example.invalid:18443
sudo -n runuser -u niuma-pilot -g niuma-pilot-proxy -- env \
    NIUMA_ORIGIN="$origin" NIUMA_OAUTH_CLIENT_ID=fixture-id \
    NIUMA_OAUTH_CLIENT_SECRET=ci-fixture-secret-never-real \
    NIUMA_ADMIN_IDS=123 NIUMA_STATE_DIR="$tmp/state" NIUMA_ENABLE_BUILDS=0 \
    "$tmp/venv/bin/python" "$tmp/app/prototype/deploy_preflight.py"
# Gunicorn validates its initial CWD before processing --chdir. The
# service UID cannot traverse the runner's private checkout, by design.
(
cd "$tmp/app/prototype"
sudo -n runuser -u niuma-pilot -g niuma-pilot-proxy -- env \
    NIUMA_ORIGIN="$origin" NIUMA_OAUTH_CLIENT_ID=fixture-id \
    NIUMA_OAUTH_CLIENT_SECRET=ci-fixture-secret-never-real \
    NIUMA_ADMIN_IDS=123 NIUMA_STATE_DIR="$tmp/state" NIUMA_ENABLE_BUILDS=0 \
    "$tmp/venv/bin/gunicorn" --chdir "$tmp/app/prototype" --workers 1 \
    --bind "unix:$tmp/run/pilot.sock" --umask 0007 --timeout 30 \
    --no-control-socket --error-logfile - --log-level error --pid "$tmp/run/gunicorn.pid" \
    'pilot_app:create_app()'
) >"$tmp/gunicorn.log" 2>&1 &
# Isolate WSGI/socket startup before starting the HTTPS proxy.
# Runner sudo grants root, not arbitrary run-as identities. Root runuser
# drops to the exact proxy identity without changing any sudoers policy.
for i in $(seq 1 30); do
    if sudo -n runuser -u www-data -g niuma-pilot-proxy -- test -S "$tmp/run/pilot.sock" && sudo -n runuser -u www-data -g niuma-pilot-proxy --         curl --noproxy '*' --connect-timeout 2 --max-time 3 --fail --silent --show-error         --unix-socket "$tmp/run/pilot.sock" -H "Host: pilot.example.invalid:18443"         http://localhost/api/health >"$tmp/socket-health.json" 2>"$tmp/curl-error.log"; then break; fi
    sleep 1
done
python3 -c 'import json,sys; assert json.load(open(sys.argv[1])) == {"status":"ok"}' "$tmp/socket-health.json"
echo 'PASS: WSGI and proxy-user Unix socket health'
sudo nginx -c "$tmp/nginx.conf"
request() {
    curl --silent --show-error --connect-timeout 2 --max-time 5 --noproxy '*' --cacert "$tmp/cert.pem" \
        --resolve pilot.example.invalid:18443:127.0.0.1 "$@"
}
for i in $(seq 1 30); do
    if request --fail "$origin/api/health" >"$tmp/health.json" 2>"$tmp/curl-error.log"; then break; fi
    sleep 1
done
python3 -c 'import json,sys; assert json.load(open(sys.argv[1])) == {"status":"ok"}' "$tmp/health.json"
status() { request -o /dev/null -w '%{http_code}' "$@"; }
test "$(status "$origin/")" = 200
test "$(status "$origin/prototype/pilot-ui.js")" = 200
for name in devices plugins builds build-policy tyfza1-baseline-packages; do
    test "$(status "$origin/catalog/$name.json")" = 200
done
for path in /.git/config /deploy/pilot.env.example /prototype/pilot_app.py /.venv/bin/gunicorn /catalog/not-public.json; do
    test "$(status "$origin$path")" = 404
done
test "$(status -H 'Host: wrong.invalid' "$origin/api/health")" = 400
test "$(status "$origin/api/builds")" = 401
test "$(status -H "Origin: $origin" -H 'Content-Type: application/json' -d '{}' "$origin/api/builds")" = 401
test "$(status "$origin/api/login")" = 303
test "$(status "$origin/api/login/callback?state=ci-secret-state-marker&code=ci-secret-code-marker")" = 400
test "$(sudo stat -c '%a' "$tmp/state/pilot.sqlite3")" = 600
# Proxy worker group can reach the socket but cannot traverse private state.
sudo -n runuser -u www-data -g niuma-pilot-proxy -- test -w "$tmp/run/pilot.sock"
if sudo -n runuser -u www-data -g niuma-pilot-proxy -- test -x "$tmp/state"; then exit 1; fi
for log in access.log error.log gunicorn.log nginx-global.log; do
    sudo test -f "$tmp/$log"
done
if sudo grep -F -e ci-secret-state-marker -e ci-secret-code-marker \
    -e ci-fixture-secret-never-real "$tmp/access.log" "$tmp/error.log" "$tmp/gunicorn.log" "$tmp/nginx-global.log"; then
    echo "Unexpected credential-shaped fixture in request logs"; exit 1
fi
echo 'PASS: real TLS, static allowlist, proxy socket, health, auth boundaries, callback log redaction'

# Verify actual privilege boundary for the independent lock verifier using
# fixture metadata only; no GitHub token, no dispatch, no production directory.
sudo -n env GITHUB_ACTIONS=true "$tmp/venv/bin/python" "$tmp/app/deploy/ci-lock-smoke.py"
