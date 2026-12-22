#!/usr/bin/env bash
# Isolated Splash launcher for Muse-Glimmer-1.5-30B (local model and draft only).
set -euo pipefail

SELF="${BASH_SOURCE[0]}"
while [[ -L "$SELF" ]]; do
  TARGET="$(readlink "$SELF")"
  [[ "$TARGET" == /* ]] && SELF="$TARGET" || SELF="$(dirname "$SELF")/$TARGET"
done
ROOT="$(cd "$(dirname "$SELF")" && pwd)"
STATE="$ROOT/state"
RUNTIME="$ROOT/runtime/splash"
PORT=8088
HOST="0.0.0.0"
LAN_IP="$(ipconfig getifaddr en0 2>/dev/null || ipconfig getifaddr en1 2>/dev/null || echo 192.168.2.148)"
SANDBOX="$ROOT/sandbox.sb"

[[ -x "$RUNTIME/python/bin/python3" ]] || { echo "private Splash runtime missing: $RUNTIME/python/bin/python3" >&2; exit 1; }
[[ -r "$RUNTIME/install/launcher.py" ]] || { echo "Splash launcher missing: $RUNTIME/install/launcher.py" >&2; exit 1; }
[[ -x "$RUNTIME/engine/splash" ]] || { echo "Splash engine missing: $RUNTIME/engine/splash" >&2; exit 1; }
[[ -x /usr/bin/sandbox-exec ]] || { echo "macOS sandbox-exec is required" >&2; exit 1; }
[[ -r "$SANDBOX" ]] || { echo "network sandbox missing: $SANDBOX" >&2; exit 1; }
[[ -s "$STATE/api-key" ]] || { echo "API key missing: $STATE/api-key" >&2; exit 1; }
[[ -d "$ROOT/model" ]] || { echo "local model directory missing: $ROOT/model" >&2; exit 1; }
[[ -d "$ROOT/assistant" ]] || { echo "local DFlash assistant missing: $ROOT/assistant" >&2; exit 1; }
"$RUNTIME/python/bin/python3" -s "$ROOT/verify-model.py" --quick >/dev/null

umask 077
mkdir -p "$STATE/data" "$STATE/home" "$STATE/tmp" "$STATE/cache" "$STATE/hf" "$STATE/logs"
chmod 700 "$STATE" "$STATE/data" "$STATE/home" "$STATE/tmp" "$STATE/cache" "$STATE/hf" "$STATE/logs"
export HOME="$STATE/home"
export SPLASH_DATA_DIR="$STATE/data"
export TMPDIR="$STATE/tmp"
export HF_HOME="$STATE/hf"
export HF_HUB_CACHE="$STATE/hf/hub"
export HF_HUB_OFFLINE=1
export TRANSFORMERS_OFFLINE=1
export SPLASH_API_KEY="$(cat "$STATE/api-key")"
export NO_PROXY="127.0.0.1,localhost,$LAN_IP,192.168.2.148"
export no_proxy="$NO_PROXY"
unset HTTP_PROXY HTTPS_PROXY ALL_PROXY http_proxy https_proxy all_proxy

printf 'profile : muse-glimmer-15-30b-splash text-only\n'
printf 'backend : Splash 1.9.1 / DFlash2 + Neural Engine FFN split\n'
printf 'model   : Muse-Glimmer-1.5-30B-oQ4e @ a1db109\n'
printf 'draft   : local Meta DFlash2 assistant\n'
printf 'ctx cap : 262144 total; 4 request lanes\n'
printf 'network : outbound denied; LAN ingress on %s\n' "$LAN_IP"
printf 'url     : http://%s:%s (loopback and LAN)\n\n' "$LAN_IP" "$PORT"

exec /usr/bin/sandbox-exec -f "$SANDBOX" \
  "$RUNTIME/python/bin/python3" -s -u "$RUNTIME/install/launcher.py" serve \
  --model local/muse-glimmer-15-30b \
  --model-dir "$ROOT/model" \
  --draft-model "$ROOT/assistant" \
  --language-only --offline \
  --host "$HOST" --allowed-host "$LAN_IP" --allowed-host 192.168.2.148 \
  --allowed-origin "http://127.0.0.1:$PORT" \
  --allowed-origin "http://localhost:$PORT" \
  --allowed-origin "http://$LAN_IP:$PORT" \
  --allowed-origin "http://192.168.2.148:$PORT" \
  --port "$PORT" --no-webui \
  --served-model-name muse-glimmer-15-30b --announce-served-name \
  --max-context 262144 --max-concurrent-requests 4 \
  --max-cache-disk 40G --persistent-cache --cache-dir "$STATE/cache" \
  --idle-release off --verify-rows all
