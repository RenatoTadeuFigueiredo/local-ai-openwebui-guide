#!/usr/bin/env python3
"""Validate the pinned Muse-Glimmer-1.5-30B Splash profile without loading weights."""
from __future__ import annotations

import argparse
import hashlib
import json
import stat
import sys
from collections import Counter
from pathlib import Path
from typing import NoReturn

ROOT = Path(__file__).resolve().parent
MODEL = ROOT / "model"
ASSISTANT = ROOT / "assistant"
STATE = ROOT / "state"
RUNTIME = ROOT / "runtime" / "splash"
EXPECTED_MODEL_REVISION = "a1db109ecb5c61a0d95db69aa093311d5c7a0165"
EXPECTED_ASSISTANT_REVISION = "1966a87abdb368b106ae19d1382667ecf6d0b928"
EXPECTED_SPLASH_VERSION = "1.9.1"
EXPECTED_SPLASH_COMMIT = "4250b8664936b2cfb21d556bea517c9dfe1961a8"
EXPECTED_SPLASH_TARBALL = (
    "splash-1.9.1-arm64-macos26.tar.gz",
    126_209_372,
    "67166819ab453bf2ffa222d77ff50bfbe1e08e7b7c54a100a3606fe1c158df94",
)
EXPECTED_ENGINE = {
    "engine/splash": "4b01b9e259726f3ba317e744fc5011b0c7e75bf283c9505ca11a1adfe7a2a8a0",
    "engine/splash.metallib": "770855e76036797dc2e8ddb29481d75571899ebd9bdd557b3958115b6e46d89f",
    "engine/host-step.metallib": "8e177c753e2051cd8a31c79bf031b3fae8daf04f5564ced9fc37db064bdfe51a",
    "release.json": "7f7738f549fdff599232ee3aae8c74f1ae2bc94ca3dc51b3887e351f6b5cfc24",
}
EXPECTED_MODEL_FILES = {
    ".gitattributes": 1570,
    "README.md": 970,
    "chat_template.jinja": 17034,
    "config.json": 31499,
    "generation_config.json": 178,
    "model-00001-of-00005.safetensors": 5042969500,
    "model-00002-of-00005.safetensors": 5036525038,
    "model-00003-of-00005.safetensors": 5062196408,
    "model-00004-of-00005.safetensors": 5012883878,
    "model-00005-of-00005.safetensors": 404172117,
    "model.safetensors.index.json": 208655,
    "oq_imatrix_report.json": 27237,
    "processor_config.json": 1119,
    "tokenizer.json": 28129897,
    "tokenizer_config.json": 79967,
}
EXPECTED_SHARDS = {
    "model-00001-of-00005.safetensors": "26f6c3a2634ee511c8d46f0fd97f0c3dc6db193703900d7a21c7d98be203c880",
    "model-00002-of-00005.safetensors": "d0319a1405c91f5b950baeda319a98d793038b11a59302ec1b9939a40336a377",
    "model-00003-of-00005.safetensors": "d9515493e27ed28a7e56205fa21f000b2037a9689def9f25d6b017f37a3b0f4d",
    "model-00004-of-00005.safetensors": "b5dc36eec9d3235c0989aeffd475e6162dd4d280fa5e2425e22ee457b2359d2f",
    "model-00005-of-00005.safetensors": "9f750d065db1521f3141afd01f51368542bb76035735e1e2e5a228e7811be5c5",
}
# Git blob SHA-1 for ordinary Hub files; SHA-256 for LFS objects.
EXPECTED_METADATA_IDS = {
    ".gitattributes": ("git", "52373fe24473b1aa44333d318f578ae6bf04b49b"),
    "README.md": ("git", "bd67ec5e2d96cc241e163401695db3e1a60e1cb8"),
    "chat_template.jinja": ("git", "57cf3bfd886ecc129d2a8e529c76fb7c83942915"),
    "config.json": ("git", "a071a87c0636abb10cb72538e401cc23bad4ac4f"),
    "generation_config.json": ("git", "6ab3d6ecf5717aa6b54ba392fdbf2b3cba78ea3f"),
    "model-00001-of-00005.safetensors": ("sha256", "26f6c3a2634ee511c8d46f0fd97f0c3dc6db193703900d7a21c7d98be203c880"),
    "model-00002-of-00005.safetensors": ("sha256", "d0319a1405c91f5b950baeda319a98d793038b11a59302ec1b9939a40336a377"),
    "model-00003-of-00005.safetensors": ("sha256", "d9515493e27ed28a7e56205fa21f000b2037a9689def9f25d6b017f37a3b0f4d"),
    "model-00004-of-00005.safetensors": ("sha256", "b5dc36eec9d3235c0989aeffd475e6162dd4d280fa5e2425e22ee457b2359d2f"),
    "model-00005-of-00005.safetensors": ("sha256", "9f750d065db1521f3141afd01f51368542bb76035735e1e2e5a228e7811be5c5"),
    "model.safetensors.index.json": ("git", "86a39c0435ab375c4bdb9c5b389e5f62a0ade7e7"),
    "oq_imatrix_report.json": ("git", "eb9384917c1990c549f69b408147b30c7066ec12"),
    "processor_config.json": ("git", "07d1d8f85c3e7c4539bf8b4ac2f410a68aeaf48c"),
    "tokenizer.json": ("sha256", "c9dbee66967b58f31a7c27f723c3760da3526ccd0427578e8905b0abb0031c4d"),
    "tokenizer_config.json": ("git", "1423a32f774322ffa8d7158c45783a7f3c2bc66a"),
}
EXPECTED_TENSOR_COUNT = 2272
EXPECTED_OVERRIDE_COUNT = 103
EXPECTED_OVERRIDE_MIX = Counter({("affine", 5, 64): 98, ("affine", 6, 64): 5})

EXPECTED_ASSISTANT_FILES = {
    "config.json": 1356,
    "model.safetensors": 1750416504,
    "model.safetensors.index.json": 10047,
    "packed_quant_config.json": 1503,
}
EXPECTED_ASSISTANT_IDS = {
    "config.json": ("git", "2138641eac2082a5c7c18bb4a49d4df313ef273f"),
    "model.safetensors": ("sha256", "65247c973f2469b9766c89d3792a57f58977aef0231b0509dab86810ba5d962e"),
    "model.safetensors.index.json": ("git", "1e71677bce458d3b0ada570f098f186ce81e774a"),
    "packed_quant_config.json": ("git", "8fdd2621c52c1477578177edc10650b0e9c94a4b"),
}

OWNER_ONLY_FILES = ("api-key", "auth-header")
PRIVATE_DIRS = ("data", "home", "tmp", "cache", "hf", "logs")


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(8 * 1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def git_blob_sha1(path: Path) -> str:
    digest = hashlib.sha1()
    digest.update(f"blob {path.stat().st_size}\0".encode())
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(8 * 1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def fail(message: str) -> NoReturn:
    raise SystemExit(f"validation failed: {message}")


def load_json(path: Path) -> dict:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        fail(f"cannot parse {path}: {exc}")
    if not isinstance(value, dict):
        fail(f"{path} must contain a JSON object")
    return value


def require_owner_only(path: Path) -> None:
    if not path.is_file() or path.is_symlink():
        fail(f"required regular file missing: {path}")
    mode = stat.S_IMODE(path.stat().st_mode)
    if mode & 0o077:
        fail(f"{path} is not owner-only (mode {mode:04o})")


def validate_runtime(quick: bool) -> None:
    archive = ROOT / "runtime" / EXPECTED_SPLASH_TARBALL[0]
    if not archive.is_file() or archive.is_symlink() or archive.stat().st_size != EXPECTED_SPLASH_TARBALL[1]:
        fail("pinned Splash release archive missing or wrong size")
    if not quick and sha256(archive) != EXPECTED_SPLASH_TARBALL[2]:
        fail("Splash release archive SHA-256 mismatch")
    release = load_json(RUNTIME / "release.json")
    if release.get("version") != EXPECTED_SPLASH_VERSION or release.get("commit") != EXPECTED_SPLASH_COMMIT:
        fail("installed Splash release metadata mismatch")
    if release.get("clean") is not True:
        fail("Splash release is not marked as a clean build")
    for relative, digest in EXPECTED_ENGINE.items():
        path = RUNTIME / relative
        if not path.is_file() or path.is_symlink():
            fail(f"installed Splash file missing: {relative}")
        if not quick and sha256(path) != digest:
            fail(f"installed Splash file SHA-256 mismatch: {relative}")
    for relative in ("python/bin/python3", "install/launcher.py"):
        path = RUNTIME / relative
        if not path.exists():
            fail(f"installed Splash runtime file missing: {relative}")
    if not (RUNTIME / "engine" / "splash").stat().st_mode & stat.S_IXUSR:
        fail("Splash engine binary is not executable")
    print(f"Splash runtime: {EXPECTED_SPLASH_VERSION} commit {EXPECTED_SPLASH_COMMIT[:12]} OK")


def validate_checkpoint(quick: bool) -> None:
    revision_file = ROOT / "MODEL_REVISION"
    if not revision_file.is_file() or revision_file.read_text().strip() != EXPECTED_MODEL_REVISION:
        fail("pinned model revision mismatch")
    actual_files = {path.name for path in MODEL.iterdir() if path.name != ".cache"}
    expected_files = set(EXPECTED_MODEL_FILES)
    if actual_files != expected_files:
        fail(
            "unexpected checkpoint file set: "
            f"missing={sorted(expected_files - actual_files)}, "
            f"extra={sorted(actual_files - expected_files)}"
        )
    for name, expected_size in EXPECTED_MODEL_FILES.items():
        path = MODEL / name
        if path.is_symlink() or path.stat().st_size != expected_size:
            fail(f"{name}: expected a {expected_size}-byte regular payload")

    config = load_json(MODEL / "config.json")
    if config.get("model_type") != "muse_glimmer":
        fail(f"unexpected model_type={config.get('model_type')!r}")
    text_config = config.get("text_config") or {}
    if text_config.get("model_type") != "muse_glimmer_text":
        fail("unexpected text model type")
    if int(text_config.get("max_position_embeddings", 0)) != 1_048_576:
        fail("checkpoint no longer declares the native 1048576-token context")
    rope = text_config.get("rope_parameters") or {}
    if rope.get("rope_type") != "default" or float(rope.get("rope_theta", 0)) != 500_000.0:
        fail("checkpoint default RoPE type/theta changed")
    expected_shape = {
        "hidden_size": 6656,
        "intermediate_size": 19968,
        "num_hidden_layers": 52,
        "num_attention_heads": 32,
        "num_key_value_heads": 2,
        "head_dim": 128,
        "sliding_window": 2048,
        "vocab_size": 202048,
    }
    for key, expected in expected_shape.items():
        if int(text_config.get(key, 0)) != expected:
            fail(f"checkpoint text_config.{key} changed")
    if float(text_config.get("qk_scale_factor", 0.0)) != 3.87:
        fail("checkpoint qk_scale_factor changed")
    layer_types = text_config.get("layer_types") or []
    if Counter(layer_types) != Counter({"sliding_attention": 39, "full_attention": 13}):
        fail("checkpoint layer pattern changed")
    ropetheta = text_config.get("layer_rope_theta") or []
    if len(ropetheta) != 52 or sum(1 for value in ropetheta if float(value) == 0.0) != 13:
        fail("checkpoint NoPE global-layer pattern changed")

    index = load_json(MODEL / "model.safetensors.index.json")
    weight_map = index.get("weight_map") or {}
    if len(weight_map) != EXPECTED_TENSOR_COUNT:
        fail(f"expected {EXPECTED_TENSOR_COUNT} indexed tensors, found {len(weight_map)}")
    indexed_shards = set(weight_map.values())
    if indexed_shards != set(EXPECTED_SHARDS):
        fail(f"unexpected tensor-index shards: {sorted(indexed_shards)}")

    quantization = config.get("quantization") or {}
    overrides = []
    for name, entry in quantization.items():
        if isinstance(entry, dict) and "bits" in entry:
            overrides.append((entry.get("mode"), entry.get("bits"), entry.get("group_size")))
    distribution = Counter(overrides)
    if len(overrides) != EXPECTED_OVERRIDE_COUNT:
        fail(f"expected {EXPECTED_OVERRIDE_COUNT} lifted tensor overrides, found {len(overrides)}")
    if distribution != EXPECTED_OVERRIDE_MIX:
        fail(f"unexpected lifted tensor override mix: {dict(distribution)}")
    if (quantization.get("bits"), quantization.get("group_size"), quantization.get("mode")) != (4, 64, "affine"):
        fail("base quantization is not 4-bit affine group-64")
    processor_config = load_json(MODEL / "processor_config.json")
    if processor_config.get("processor_class") != "MuseGlimmerProcessor":
        fail("checkpoint processor class changed")

    for name, digest in EXPECTED_SHARDS.items():
        path = MODEL / name
        if not quick:
            if sha256(path) != digest:
                fail(f"{name}: SHA-256 mismatch")
            print(f"{name}: size and SHA-256 OK")
    if not quick:
        for name, (kind, expected) in EXPECTED_METADATA_IDS.items():
            path = MODEL / name
            actual = sha256(path) if kind == "sha256" else git_blob_sha1(path)
            if actual != expected:
                fail(f"{name}: pinned {kind} identity mismatch")
        print(f"checkpoint metadata: {len(EXPECTED_METADATA_IDS)} pinned identities OK")


def validate_assistant(quick: bool) -> None:
    revision_file = ROOT / "ASSISTANT_REVISION"
    if not revision_file.is_file() or revision_file.read_text().strip() != EXPECTED_ASSISTANT_REVISION:
        fail("pinned assistant revision mismatch")
    for name, expected_size in EXPECTED_ASSISTANT_FILES.items():
        path = ASSISTANT / name
        if not path.is_file() or path.is_symlink() or path.stat().st_size != expected_size:
            fail(f"assistant/{name}: missing or wrong size")
        if not quick:
            kind, expected = EXPECTED_ASSISTANT_IDS[name]
            actual = sha256(path) if kind == "sha256" else git_blob_sha1(path)
            if actual != expected:
                fail(f"assistant/{name}: pinned {kind} identity mismatch")
            print(f"assistant/{name}: size and {kind} identity OK")
    config = load_json(ASSISTANT / "config.json")
    if config.get("architectures") != ["DFlash2DraftModel"]:
        fail("assistant architecture changed")
    quant = config.get("quantization_config") or {}
    if quant.get("quant_method") != "fractional_q4" or quant.get("bits") != 4 or quant.get("group_size") != 256:
        fail("assistant is not the packed fractional_q4 INT4 draft")
    dflash = config.get("dflash_config") or {}
    if dflash.get("target_layer_ids") != [1, 13, 25, 37, 49] or dflash.get("mask_token_id") != 201818:
        fail("assistant target layers/mask token changed")
    if int(config.get("num_hidden_layers", 0)) != 5:
        fail("assistant layer count changed")
    print("assistant draft: packed INT4 DFlash2 identities OK")


def validate_isolation() -> None:
    state_mode = stat.S_IMODE(STATE.stat().st_mode) if STATE.is_dir() else -1
    if state_mode < 0 or state_mode & 0o077:
        fail(f"state directory is missing or not owner-only (mode {state_mode:04o})")
    for name in OWNER_ONLY_FILES:
        require_owner_only(STATE / name)
    for name in PRIVATE_DIRS:
        path = STATE / name
        if not path.is_dir() or path.is_symlink():
            fail(f"private runtime directory missing: {path}")
        if stat.S_IMODE(path.stat().st_mode) & 0o077:
            fail(f"private runtime directory is not owner-only: {path}")
    api_key = (STATE / "api-key").read_text().strip()
    auth_header = (STATE / "auth-header").read_text().strip()
    if not api_key:
        fail("API key is empty")
    if auth_header != "Authorization: Bearer " + api_key:
        fail("auth-header does not match api-key")

    sandbox_text = (ROOT / "sandbox.sb").read_text(encoding="utf-8") if (ROOT / "sandbox.sb").is_file() else ""
    if "(deny network-outbound)" not in sandbox_text or "(allow default)" not in sandbox_text:
        fail("outbound network sandbox is missing or malformed")

    serve_text = (ROOT / "serve.sh").read_text(encoding="utf-8") if (ROOT / "serve.sh").is_file() else ""
    required_serve = (
        "PORT=8088",
        'HOST="0.0.0.0"',
        'SPLASH_DATA_DIR="$STATE/data"',
        'HOME="$STATE/home"',
        'TMPDIR="$STATE/tmp"',
        'HF_HUB_OFFLINE=1',
        'export SPLASH_API_KEY="$(cat "$STATE/api-key")"',
        '--model local/muse-glimmer-15-30b',
        '--model-dir "$ROOT/model"',
        '--draft-model "$ROOT/assistant"',
        "--language-only --offline",
        '--host "$HOST"',
        '--allowed-host "$LAN_IP" --allowed-host 192.168.2.148',
        '--no-webui',
        '--served-model-name muse-glimmer-15-30b --announce-served-name',
        '--max-context 262144 --max-concurrent-requests 4',
        '--max-cache-disk 40G --persistent-cache --cache-dir "$STATE/cache"',
        '--idle-release off',
        '--verify-rows all',
        '/usr/bin/sandbox-exec -f "$SANDBOX"',
    )
    for literal in required_serve:
        if literal not in serve_text:
            fail(f"serve.sh is missing required launch contract: {literal}")
    for forbidden in ("--api-key ", "--disable-ane", "--max-memory", "--tempserver", "--revision "):
        if forbidden in serve_text:
            fail(f"serve.sh contains an unexpected option: {forbidden.strip()}")
    if "sandbox" not in serve_text or 'RUNTIME="$ROOT/runtime/splash"' not in serve_text:
        fail("serve.sh does not pin the private Splash runtime")

    launcher_text = (ROOT / "muse-glimmer-15-30b").read_text(encoding="utf-8") if (ROOT / "muse-glimmer-15-30b").is_file() else ""
    if 'MODEL="muse-glimmer-15-30b"' not in launcher_text or "PORT=8088" not in launcher_text:
        fail("controller launcher identity/port mismatch")
    if api_key in launcher_text or api_key in serve_text:
        fail("API key is stored inline instead of an owner-only state file")

    plist = (ROOT / "com.local.muse-glimmer-15-30b-splash.plist.template").read_text(encoding="utf-8")
    if "<string>com.local.muse-glimmer-15-30b-splash</string>" not in plist:
        fail("LaunchAgent template label mismatch")
    if "__PROFILE_ROOT__/launchd-start.sh" not in plist:
        fail("LaunchAgent template does not call launchd-start.sh")
    launchd_start = (ROOT / "launchd-start.sh").read_text(encoding="utf-8")
    if "ROOT/runtime/splash/" not in launchd_start or "PORT=8088" not in launchd_start:
        fail("launchd-start.sh supervision contract mismatch")

    wire = (ROOT / "wire-open-webui.py").read_text(encoding="utf-8")
    if 'URL = "http://127.0.0.1:8088/v1"' not in wire or "Splash 1.9.1" not in wire:
        fail("Open WebUI wiring does not target the Splash profile")
    print("isolation: private state, sandbox, launch contract and wiring OK")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--quick", action="store_true", help="skip full archive/shard/blob SHA-256 reads")
    args = parser.parse_args()

    validate_runtime(args.quick)
    validate_checkpoint(args.quick)
    validate_assistant(args.quick)
    validate_isolation()
    mode = "quick structural" if args.quick else "full cryptographic"
    print(
        f"experiment valid ({mode}); model={EXPECTED_MODEL_REVISION[:7]}; "
        f"assistant={EXPECTED_ASSISTANT_REVISION[:7]}; splash={EXPECTED_SPLASH_VERSION}; outbound=denied"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
