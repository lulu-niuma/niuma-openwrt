#!/bin/sh
# Offline device-side OTA preflight, prototype. No downloader and no flash command.
# Invoke with sh. Root-owned identity files and public key must be provisioned by
# the accepted firmware; do not import them from update metadata.
set -eu
fail() { printf '%s\n' "$*" >&2; exit 1; }
[ "$#" -eq 3 ] || fail "Usage: niuma-ota-preflight MANIFEST SIGNATURE IMAGE"
manifest=$1
signature=$2
image=$3
identity=/etc/niuma-ota
for tool in openssl jsonfilter sha256sum sysupgrade; do
    command -v "$tool" >/dev/null 2>&1 || fail "Missing dependency: $tool"
done
for path in "$manifest" "$signature" "$image" "$identity/public.pem" "$identity/profile" "$identity/sequence"; do
    [ -f "$path" ] && [ -s "$path" ] || fail "Missing input or local identity: $path"
done
[ "$(wc -c < "$manifest")" -le 1048576 ] || fail "Manifest too large"
[ "$(wc -c < "$signature")" -eq 64 ] || fail "Invalid signature size"
board=$(cat /tmp/sysinfo/board_name)
[ "$board" = tianyi,tyfza1-2p5g ] || fail "Unsupported local board"
profile=$(cat "$identity/profile")
current=$(cat "$identity/sequence")
case "$profile" in baseline|passwall1-xray) ;; *) fail "Unknown local profile";; esac
number() {
    case "$1" in ''|*[!0-9]*) return 1;; esac
    [ "${#1}" -le 9 ]
}
number "$current" || fail "Invalid local sequence"
openssl pkeyutl -verify -pubin -inkey "$identity/public.pem" -rawin \
    -in "$manifest" -sigfile "$signature" >/dev/null || fail "Invalid manifest signature"
field() { jsonfilter -i "$manifest" -e "$1"; }
[ "$(field '@.schema')" = 1 ] && [ "$(field '@.channel')" = stable ] &&
    [ "$(field '@.status')" = enabled ] || fail "Stable OTA disabled or unsupported"
# Only one signed entry for this exact device and installed profile.
list=$(field '@.releases[*]') || fail "Missing releases"
[ -n "$list" ] || fail "No releases"
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
printf '%s\n' "$list" > "$tmp/releases"
matches=0
while IFS= read -r entry; do
    [ -n "$entry" ] || continue
    get() { jsonfilter -s "$entry" -e "$1"; }
    [ "$(get '@.board')" = tyfza1-2p5g ] || continue
    [ "$(get '@.profile')" = "$profile" ] || continue
    matches=$((matches + 1))
    [ "$matches" -eq 1 ] || fail "Ambiguous matching release"
    [ "$(get '@.hardware_accepted')" = true ] &&
        [ "$(get '@.approved')" = true ] &&
        [ "$(get '@.format')" = sysupgrade ] || fail "Release not accepted"
    sequence=$(get '@.sequence')
    size=$(get '@.size')
    digest=$(get '@.sha256')
    url=$(get '@.url')
    number "$sequence" && [ "$sequence" -gt "$current" ] || fail "No newer release or downgrade"
    number "$size" && [ "$size" -gt 0 ] || fail "Invalid image size"
    case "$digest" in ''|*[!a-f0-9]*) fail "Invalid digest";; esac
    [ "${#digest}" -eq 64 ] || fail "Invalid digest length"
    case "$url" in https://github.com/lulu-niuma/niuma-ponwrt/releases/download/*) ;; *) fail "Unexpected release origin";; esac
    suffix=${url#https://github.com/lulu-niuma/niuma-ponwrt/releases/download/}
    tag=${suffix%%/*}
    asset=${suffix#*/}
    [ "$tag" != "$suffix" ] || fail "Missing release asset"
    for name in "$tag" "$asset"; do
        case "$name" in ''|.|..|*[!A-Za-z0-9._-]*) fail "Invalid release asset path";; esac
    done
done < "$tmp/releases"
[ "$matches" -eq 1 ] || fail "No matching board and profile"
[ "$(wc -c < "$image")" -eq "$size" ] || fail "Image size mismatch"
actual=$(sha256sum < "$image")
[ "${actual%% *}" = "$digest" ] || fail "Image checksum mismatch"
# The only sysupgrade invocation permitted here is non-flashing test mode.
sysupgrade -T "$image" || fail "Device compatibility or storage test failed"
printf '%s\n' 'OTA preflight passed; no flash performed. Backup and explicit user confirmation still required.'
