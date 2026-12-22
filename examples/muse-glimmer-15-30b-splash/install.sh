#!/usr/bin/env bash
# Clean-room install of the muse-glimmer-15-30b Splash profile: pinned checkpoint,
# pinned Meta DFlash2 assistant, isolated Splash runtime, verifier, no re-quantisation.
set -euo pipefail

MODEL_REPO="mlx-community/Muse-Glimmer-1.5-30B-oQ4e"
MODEL_REVISION="a1db109ecb5c61a0d95db69aa093311d5c7a0165"
ASSISTANT_REPO="meta-models/Muse-Glimmer-1.5-30B-INT4-assistant"
ASSISTANT_REVISION="1966a87abdb368b106ae19d1382667ecf6d0b928"
SPLASH_VERSION="1.9.1"
SPLASH_TARBALL="splash-1.9.1-arm64-macos26.tar.gz"
SPLASH_SHA256="67166819ab453bf2ffa222d77ff50bfbe1e08e7b7c54a100a3606fe1c158df94"
SPLASH_URL="https://github.com/incoai/splash/releases/download/$SPLASH_VERSION/$SPLASH_TARBALL"
TARGET="${MUSE_GLIMMER_SPLASH_PROFILE_ROOT:-$HOME/models/muse-glimmer-15-30b-splash}"
SOURCE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SKIP_HARDWARE=0
SKIP_DOWNLOAD=0
PORT=8088

usage() {
  cat <<EOF
usage: ./install.sh [--target PATH] [--skip-hardware-check] [--skip-download]

Installs the pinned Splash profile at: $TARGET
--skip-download exists for tests/restore with model/ and assistant/ already populated.
Existing targets are refused; advanced repair needs MUSE_GLIMMER_SPLASH_ALLOW_IN_PLACE_REPAIR=1.
EOF
}
while [[ $# -gt 0 ]]; do
  case "$1" in
    --target) [[ $# -ge 2 ]] || { usage >&2; exit 2; }; TARGET="$2"; shift 2 ;;
    --skip-hardware-check) SKIP_HARDWARE=1; shift ;;
    --skip-download) SKIP_DOWNLOAD=1; shift ;;
    -h|--help) usage; exit 0 ;;
    *) echo "unknown argument: $1" >&2; usage >&2; exit 2 ;;
  esac
done
TARGET="$(python3 -c 'import os,sys; print(os.path.abspath(os.path.expanduser(sys.argv[1])))' "$TARGET")"

if [[ "$SKIP_HARDWARE" -eq 0 ]]; then
  system_profiler -json SPHardwareDataType | python3 -c '
import json,re,sys
h=(json.load(sys.stdin).get("SPHardwareDataType") or [{}])[0]
chip=str(h.get("chip_type"))
ram=re.search(r"\d+", str(h.get("physical_memory") or ""))
ram_gb=int(ram.group()) if ram else 0
if "Apple M" not in chip or ram_gb < 32:
    raise SystemExit(f"hardware not validated: chip={chip!r}, memory={ram_gb} GB; expected Apple Silicon with 32 GB or more")
print(f"hardware: {chip}, {ram_gb} GB")
'
else
  echo "WARNING: hardware gate skipped; the measured case is an M3 Max with 128 GB."
fi

[[ "$(uname -m)" == "arm64" ]] || { echo "Splash requires Apple Silicon (arm64)" >&2; exit 1; }
MACOS_VERSION="$(sw_vers -productVersion)"
python3 - "$MACOS_VERSION" <<'PY'
import sys
parts = tuple(int(x) for x in sys.argv[1].split(".")[:3])
if parts < (26, 4, 0):
    raise SystemExit(f"Splash requires macOS 26.4 or newer; found {sys.argv[1]}")
print(f"macOS {sys.argv[1]} OK")
PY
command -v curl >/dev/null 2>&1 || { echo "curl not found" >&2; exit 1; }
command -v tar >/dev/null 2>&1 || { echo "tar not found" >&2; exit 1; }
if lsof -tiTCP:"$PORT" -sTCP:LISTEN >/dev/null 2>&1; then
  echo "port $PORT is already in use; stop the other profile first" >&2
  exit 1
fi
if launchctl print "gui/$(id -u)/com.local.muse-glimmer-15-30b-splash" >/dev/null 2>&1; then
  echo "LaunchAgent com.local.muse-glimmer-15-30b-splash is already loaded; boot it out first" >&2
  exit 1
fi

DISK_PROBE="$TARGET"
while [[ ! -e "$DISK_PROBE" ]]; do
  PARENT="$(dirname "$DISK_PROBE")"
  [[ "$PARENT" != "$DISK_PROBE" ]] || break
  DISK_PROBE="$PARENT"
done
FREE_KIB="$(df -Pk "$DISK_PROBE" | awk 'END{print $4}')"
if [[ ! -e "$TARGET" ]]; then
  MIN_KIB=$((75 * 1024 * 1024))
  if (( FREE_KIB < MIN_KIB )); then
    echo "not enough free space on the target volume: at least 75 GiB required" >&2
    echo "(model ~21 GiB, assistant ~1.7 GiB, runtime ~0.5 GiB, SSD cache up to 40 GB, margin)" >&2
    exit 1
  fi
fi

umask 077
EXPECTED_MARKER="splash:$SPLASH_VERSION;model:$MODEL_REPO@$MODEL_REVISION;assistant:$ASSISTANT_REPO@$ASSISTANT_REVISION"
if [[ -e "$TARGET" ]]; then
  if [[ "${MUSE_GLIMMER_SPLASH_ALLOW_IN_PLACE_REPAIR:-0}" != "1" ]]; then
    echo "refusing in-place install/repair: use another --target for a transactional install" >&2
    echo "advanced operators may authorise same-revision repair with MUSE_GLIMMER_SPLASH_ALLOW_IN_PLACE_REPAIR=1" >&2
    exit 1
  fi
  echo "WARNING: in-place repair authorised; a network failure may leave the profile down" >&2
  if [[ -f "$TARGET/state/server.pid" ]]; then
    OLD_PID="$(<"$TARGET/state/server.pid")"
    if [[ "$OLD_PID" =~ ^[0-9]+$ ]] && kill -0 "$OLD_PID" 2>/dev/null; then
      echo "refusing to update the bundle: live PID recorded in state/server.pid" >&2
      exit 1
    fi
    rm -f "$TARGET/state/server.pid"
  fi
  if [[ ! -f "$TARGET/.muse-glimmer-15-30b-splash-profile" ]]; then
    echo "refusing existing directory without a profile marker: $TARGET" >&2
    exit 1
  fi
  if [[ "$(<"$TARGET/.muse-glimmer-15-30b-splash-profile")" != "$EXPECTED_MARKER" ]]; then
    echo "refusing marker from another checkpoint/runtime in: $TARGET" >&2
    exit 1
  fi
fi
mkdir -p "$TARGET" "$TARGET/runtime" "$TARGET/state" "$TARGET/state/data" "$TARGET/state/home" \
  "$TARGET/state/tmp" "$TARGET/state/cache" "$TARGET/state/hf" "$TARGET/state/logs"
chmod 700 "$TARGET/state" "$TARGET/state/data" "$TARGET/state/home" "$TARGET/state/tmp" \
  "$TARGET/state/cache" "$TARGET/state/hf" "$TARGET/state/logs"
printf '%s\n' "$EXPECTED_MARKER" > "$TARGET/.muse-glimmer-15-30b-splash-profile"

BUNDLE_FILES=(
  README.md install.sh verify-model.py context-canary.py sandbox.sb serve.sh
  launchd-start.sh muse-glimmer-15-30b wire-open-webui.py
  com.local.muse-glimmer-15-30b-splash.plist.template
)
for name in "${BUNDLE_FILES[@]}"; do
  install -m 600 "$SOURCE/$name" "$TARGET/$name"
done
chmod 700 "$TARGET/serve.sh" "$TARGET/launchd-start.sh" "$TARGET/muse-glimmer-15-30b" "$TARGET/context-canary.py" "$TARGET/verify-model.py"
SOURCE_MANIFEST="$TARGET/SOURCE_MANIFEST.sha256"
: > "$SOURCE_MANIFEST"
for name in "${BUNDLE_FILES[@]}"; do
  HASH="$(shasum -a 256 "$TARGET/$name" | awk '{print $1}')"
  printf '%s  %s\n' "$HASH" "$name" >> "$SOURCE_MANIFEST"
done
chmod 600 "$SOURCE_MANIFEST"

ARCHIVE="$TARGET/runtime/$SPLASH_TARBALL"
if [[ ! -f "$ARCHIVE" ]] || ! printf '%s  %s\n' "$SPLASH_SHA256" "$ARCHIVE" | shasum -a 256 -c - >/dev/null 2>&1; then
  rm -f "$ARCHIVE" "$ARCHIVE.partial"
  echo "downloading Splash $SPLASH_VERSION"
  curl --fail --location --proto '=https' --tlsv1.2 --retry 3 --output "$ARCHIVE.partial" "$SPLASH_URL"
  printf '%s  %s\n' "$SPLASH_SHA256" "$ARCHIVE.partial" | shasum -a 256 -c -
  mv "$ARCHIVE.partial" "$ARCHIVE"
fi
if [[ ! -x "$TARGET/runtime/splash/engine/splash" ]]; then
  rm -rf "$TARGET/runtime/splash"
  mkdir -p "$TARGET/runtime/splash"
  tar -xzf "$ARCHIVE" -C "$TARGET/runtime/splash" --strip-components 1
fi
"$TARGET/runtime/splash/python/bin/python3" -s - "$TARGET/runtime/splash/release.json" <<'PY'
import json, sys
release = json.load(open(sys.argv[1], encoding="utf-8"))
assert release.get("version") == "1.9.1", release
assert release.get("commit") == "4250b8664936b2cfb21d556bea517c9dfe1961a8", release
assert release.get("clean") is True, release
print(f"Splash runtime {release['version']} ({release['commit'][:12]}) extracted")
PY

MODEL="$TARGET/model"
ASSISTANT="$TARGET/assistant"
if [[ "$SKIP_DOWNLOAD" -eq 0 ]]; then
  echo "downloading $MODEL_REPO@$MODEL_REVISION (~19.2 GiB) and $ASSISTANT_REPO@$ASSISTANT_REVISION (~1.7 GB)"
  HF_HUB_DISABLE_TELEMETRY=1 HF_HUB_DISABLE_XET=1 "$TARGET/runtime/splash/python/bin/python3" -s - "$MODEL" "$ASSISTANT" <<'PY'
import sys
from huggingface_hub import snapshot_download
model_dir, assistant_dir = sys.argv[1:3]
snapshot_download(
    repo_id="mlx-community/Muse-Glimmer-1.5-30B-oQ4e",
    revision="a1db109ecb5c61a0d95db69aa093311d5c7a0165",
    local_dir=model_dir,
    allow_patterns=[
        ".gitattributes", "README.md", "chat_template.jinja", "config.json",
        "generation_config.json", "model-00001-of-00005.safetensors",
        "model-00002-of-00005.safetensors", "model-00003-of-00005.safetensors",
        "model-00004-of-00005.safetensors", "model-00005-of-00005.safetensors",
        "model.safetensors.index.json", "oq_imatrix_report.json",
        "processor_config.json", "tokenizer.json", "tokenizer_config.json",
    ],
    max_workers=7,
)
snapshot_download(
    repo_id="meta-models/Muse-Glimmer-1.5-30B-INT4-assistant",
    revision="1966a87abdb368b106ae19d1382667ecf6d0b928",
    local_dir=assistant_dir,
    allow_patterns=[
        "config.json", "model.safetensors", "model.safetensors.index.json",
        "packed_quant_config.json",
    ],
    max_workers=4,
)
PY
else
  [[ -d "$MODEL" ]] || { echo "--skip-download requires $MODEL to be populated" >&2; exit 1; }
  [[ -d "$ASSISTANT" ]] || { echo "--skip-download requires $ASSISTANT to be populated" >&2; exit 1; }
fi
rm -rf "$MODEL/.cache" "$ASSISTANT/.cache"
printf '%s\n' "$MODEL_REVISION" > "$TARGET/MODEL_REVISION"
printf '%s\n' "$ASSISTANT_REVISION" > "$TARGET/ASSISTANT_REVISION"

python3 - "$TARGET" <<'PY'
import secrets, sys
from pathlib import Path
state = Path(sys.argv[1]) / "state"
api = state / "api-key"
if not api.exists():
    api.write_text(secrets.token_hex(32) + "\n")
key = api.read_text().strip()
(state / "auth-header").write_text("Authorization: Bearer " + key + "\n")
for path in (api, state / "auth-header"):
    path.chmod(0o600)
PY

"$TARGET/runtime/splash/python/bin/python3" -s "$TARGET/verify-model.py"

mkdir -p "$HOME/bin"
if [[ -e "$HOME/bin/muse-glimmer-15-30b" && ! -L "$HOME/bin/muse-glimmer-15-30b" ]]; then
  echo "did not replace $HOME/bin/muse-glimmer-15-30b because it is not a symlink" >&2
else
  ln -sfn "$TARGET/muse-glimmer-15-30b" "$HOME/bin/muse-glimmer-15-30b"
fi

cat <<EOF

Install validated.
Profile: $TARGET
Model:   muse-glimmer-15-30b (local/muse-glimmer-15-30b)
API:     http://127.0.0.1:$PORT/v1
Start:   $TARGET/muse-glimmer-15-30b start

Add $HOME/bin to PATH to use: muse-glimmer-15-30b start
EOF
