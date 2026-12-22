#!/bin/zsh
# Start the Splash profile as launchd's foreground child while preserving controller PID ownership.
set -euo pipefail
umask 077

SELF="${0:A}"
ROOT="${SELF:h}"
STATE="$ROOT/state"
PIDFILE="$STATE/server.pid"
PORT=8088

mkdir -p "$STATE"
if [[ -f "$PIDFILE" ]]; then
  old_pid="$(<"$PIDFILE")"
  if [[ "$old_pid" =~ ^[0-9]+$ ]] && kill -0 "$old_pid" 2>/dev/null; then
    command="$(ps -ww -o command= -p "$old_pid" 2>/dev/null || true)"
    if [[ "$command" == *"$ROOT/runtime/splash/"* ||
          "$command" == *"$ROOT/serve.sh"* ||
          "$command" == *"$ROOT/launchd-start.sh"* ]]; then
      echo "muse-glimmer-15-30b-splash already runs as pid $old_pid; refusing a second supervisor" >&2
    else
      echo "PID file belongs to an unrelated live process: $old_pid" >&2
    fi
    exit 1
  fi
  rm -f "$PIDFILE"
fi

if lsof -tiTCP:"$PORT" -sTCP:LISTEN >/dev/null 2>&1; then
  echo "port $PORT is already in use" >&2
  exit 1
fi

# serve.sh ultimately execs the Splash launcher, preserving this PID. The regular
# controller can therefore inspect, stop, and restart a launchd-owned process.
echo "$$" > "$PIDFILE"
exec "$ROOT/serve.sh"
