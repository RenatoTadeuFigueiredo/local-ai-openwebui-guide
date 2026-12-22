# Muse-Glimmer-1.5-30B on M3 Max — an isolated Splash profile

> **English** · [Português](../../pt-br/examples/muse-glimmer-15-30b-splash/README.md)

**Reference date:** December 23, 2026
**Measured hardware:** MacBook Pro with Apple M3 Max, 40-core GPU and 128 GB of unified memory
**System/runtime:** macOS 27.3, Splash `1.9.1`
**Local model:** `muse-glimmer-15-30b` (wire ID; loaded model `local/muse-glimmer-15-30b`)
**API:** `http://127.0.0.1:8088/v1`

This bundle runs the same pinned `Muse-Glimmer-1.5-30B-oQ4e` checkpoint as the oMLX profile, but
under **Splash `1.9.1`** — a model-specific inference engine for Apple silicon with DFlash2
speculative decoding, Metal kernels per architecture and a Neural Engine FFN split during prefill.
It is the optimization path for Muse Glimmer: the oMLX `0.8.7` profile remains in
`examples/muse-glimmer-15-30b-omlx/` as the baseline and fallback. Both serve the same model ID on
port `8088`; only one profile should run at a time.

```text
mlx-community/Muse-Glimmer-1.5-30B-oQ4e
@ a1db109ecb5c61a0d95db69aa093311d5c7a0165
```

```text
meta-models/Muse-Glimmer-1.5-30B-INT4-assistant
@ 1966a87abdb368b106ae19d1382667ecf6d0b928
```

The target is the community `oQ4e` mixed 4/5/6-bit quantisation used by the previous bundle. The
draft is Meta's own packed `fractional_q4` INT4 DFlash2 assistant (`quant_method: fractional_q4`,
4-bit codes, group 256, 5 layers), not a re-quantised community conversion.

---

## 1. Why Splash

oMLX `0.8.7` carries a `qwen35_q4_mlp` prefill patch for Muse Glimmer, but its ANE prefill path is
gated to other model families; on M3 Max the dense 30B model prefilled at 158 tok/s (`30k`) and
decoded at 15 tok/s at long context. Splash is built around Muse Glimmer's shapes:

- **Neural Engine FFN split**: the FFN of prefill chunks is split between the GPU and the Apple
  Neural Engine. Calibration on this M3 Max measured 36.9 ms per 1024-row FFN layer with the split
  against 63.2 ms on the GPU alone (~1.7× on that part); share 0.51 for 512-row chunks and 0.62 in
  two steps from 1024 rows.
- **Sliding-window attention and NoPE global layers** are handled by dedicated kernels; the 39
  local layers do not build full masks.
- **DFlash2** multi-row drafting (up to 8 draft rows/cycle) with measured 3.4–7.6 tokens/cycle.
- **INT8 KV cache** by default (`--kv-format int8`); `--activations bf16` on M3 Max (the INT8
  activation prefill tile is an M5+ path).
- Up to **4 concurrent request lanes** by default (previously the oMLX profile capped at 2).

`oMLX 0.8.8` (released December 21) adds a sliding-window mask optimization (~2.5–4.6%) and INT8
activation prefill + faster DFlash verify on **M5** Macs; it has no Muse Neural Engine split. On
M3 Max, Splash is the meaningful gain. `muse-inference` (Meta's ExecuTorch engine) exists but was
not benchmarked here; Splash 1.9.1 was chosen for its published M3 Max numbers and active Muse
support.

---

## 2. Expected result

- pinned 19.15 GiB `oQ4e` checkpoint (`a1db109`) and pinned 1.75 GB Meta packed INT4 DFlash2
  assistant (`1966a87`);
- pinned Splash `1.9.1` release (`commit 4250b8664936`), extracted into the profile's private
  `runtime/splash/` with SHA-256 verified;
- an operating context of `262144` tokens (checkpoint declares `1048576`), enforced by Splash's
  `--max-context`;
- DFlash2 enabled against the local `assistant/` directory with `--verify-rows all` (fixed 8-row
  verification instead of adaptive sizing); vision skipped with `--language-only`;
- 4 concurrent request lanes, 40 GB persistent SSD prefix cache in `state/cache/`;
- text-only facade via Splash `--no-webui --language-only --offline`; `/v1/chat/completions`,
  `/v1/messages` (Anthropic Messages), `/v1/responses`, `/v1/models`, `/status`, `/health`;
- Bearer/x-api-key auth from a private file (`SPLASH_API_KEY`, never on the command line);
- private `HOME`, `TMPDIR`, `SPLASH_DATA_DIR`, `HF_HOME` under `state/`; owner-only state;
- listener binds `0.0.0.0:8088` for LAN, with `Host`/CORS allow-lists for the LAN IP;
- outbound network denied by `sandbox-exec`.

### What is not included

- vision/image/video: `--language-only` is set; the oQ4e vision tower is present on disk but not
  loaded;
- the full 1M context: `262144` is the operating window;
- a Think-block grammar parser: Muse Glimmer uses its channel protocol; Splash separates
  `reasoning_content` natively; `reasoning_effort` (`low`, `medium`, `high`, `xhigh`) reaches the
  template, default `xhigh`;
- an oMLX runtime: this profile is Splash-only; the oMLX bundle is the separate fallback.

### Reasoning effort matters more than decode speed

Meta's own tuning and the community release benchmarks show `low` effort produces nearly the same
task score as `xhigh` with about one fifth of the output tokens (Shiftedx Bench release:
124–125/134 at low vs 120 at xhigh, 11K vs 63K quality tokens). For interactive/agent work that
matters more in wall time than raw tok/s. This bundle leaves the template default at `xhigh` (same
as the old profile and router), and exposes `chat-fast` (`low`) for quick work. Use `high`/`xhigh`
for long agent runs.

---

## 3. Measured results

Recorded December 23, 2026 on the reference M3 Max (40-core GPU, 128 GB), single request except
where noted, oQ4e target + Meta packed INT4 assistant, Splash 1.9.1, 262144-token context, default
INT8 KV, BF16 activations, ANE split on. The long-context probe is identical to the one used for
the oMLX comparison (`max_tokens=256`, thinking default `xhigh`, same prompts, ~256 tokens output).

### Short decode (128 tokens, low effort, greedy, fresh cache salt)

| Task | Server decode tok/s | Effective wall tok/s |
|---|---:|---:|
| Prose paragraph | 33.6–36.1 | 33.6–36.1 |
| Python code | 59.4–66.3 | 59.4–66.3 |
| JSON object | 133–149 | 133–149 |

Production uses `--verify-rows all` — the Splash equivalent of oMLX `dflash_verify_mode: "dflash"`
(non-adaptive): every row of the draft block is verified, greedy output repeats on an isolated
server. With the former default `--verify-rows auto` the same prompts measured 29–37 prose, ~42.6
code and ~132 JSON; fixed verification raised code ~40–55% and JSON ~5–15%, prose unchanged.
DFlash acceptance is 3.9–7.6 tokens/cycle. A 30k probe after the switch measured 87.4 s prefill
(345 tok/s uncached), 43.9 tok/s decode and 93.2 s wall; the earlier auto run at 30k was 80.3 s /
374 tok/s / 46.3 / 85.8 s — verify rows only change decode verification, so the prefill delta is
run/calibration variance (ANE calibration cache vs fresh calibration).
Short prose is not faster than the old oMLX server figure (38.8 tok/s greedy); structured output is
much faster. The larger gains are prefill and long context.

### Long context, Splash vs oMLX 0.8.7 on the same checkpoint

| Prompt target | Engine | Prompt tok | Reused KV tok | Prefill s | Prefill tok/s | Decode tok/s | Wall s | Needle |
|---:|---|---:|---:|---:|---:|---:|---:|---|
| 30k | Splash 1.9.1 | 30,133 | 128 | 80.3 | 373.8 | 46.3 | 85.8 | reasoning |
| 30k | oMLX 0.8.7 | 30,133 | 128 | 189.9 | 158.7 | 15.3 | 204.8 | reasoning |
| 120k | Splash 1.9.1 | 120,136 | 14,976 | 558.7 | 188.2 | 33.8 | 566.3 | reasoning |
| 120k | oMLX 0.8.7 | 120,136 | 14,336 | 812.2 | 130.3 | 15.9 | 828.4 | reasoning |
| 260k | Splash 1.9.1 | 260,147 | 44,992 | 1586.9 | 135.7 | 19.9 | 1599.9 | reasoning |
| 260k | oMLX 0.8.7 | 260,147 | 59,392 | 2122.1 | 94.6 | 13.5 | 2141.3 | content+reasoning |

Field legend: **Prompt tok** — `usage.prompt_tokens`, includes reused tokens; **Reused KV tok** —
KV matched from the prefix cache (`reuse_end_tokens` for Splash, `cached_tokens` for oMLX); **Prefill
s** — time to first token minus decode (`own prefill` for Splash; oMLX prefill timer); **Prefill
tok/s** — `(prompt - reused KV) / prefill s`; **Decode tok/s** — server/effective decode over the
generated answer (256 tokens, first delta excluded); **Wall s** — client wall clock for the full
request; **Needle** — where the retrieval needle appeared (thinking block only vs visible content).

Splash is **2.36× faster to first token at 30k**, **1.45× at 120k** and **1.34× at 260k**; decode is
**3.0× / 2.1× / 1.5×** faster at those lengths. The gain shrinks at very long context because dense
30B compute plus 13 global attention layers is near the M3 Max roofline; the framework can only
remove overhead, not create FLOPs. At 30k the ANE split removes the FFN bottleneck and Splash's
sliding-window kernels avoid full masks.

### Three concurrent requests (~24k tokens each, cold)

| Engine | TTFT 1 / 2 / 3 | All finished | Single cold estimate | Factor |
|---|---:|---:|---:|---:|
| Splash 1.9.1 (4 lanes) | 69.9 / 153.9 / 248.0 s | 249.3 s | ~70 s | 3.6× |
| oMLX 0.8.7 (2 lanes) | 297.3 / 297.3 / 459.4 s | 462.8 s | ~156 s | 3.0× |

prompt token counts: Splash 23,688 each, oMLX 24,752 each (same template padding; nonces differ so
prefixes are distinct). Splash's scheduler still runs one prefill at a time for throughput, so
requests queue in ~80 s steps; decoding overlaps with later prefills. Total wall is **1.86× faster**
at this length. Projected all-three at 120k: Splash ~3 × 9.3 min ≈ 28 min vs oMLX ~46 min; at 260k:
Splash ~3 × 26.5 min ≈ 79 min vs oMLX ~2 h 18 min. The projections assume the same single-prefill
serialization; decode overlap reduces the tail slightly.

### Cross-model context comparison (updated with Splash)

| Context target | Model (engine) | Prompt tok | Prefill tok/s | Decode tok/s | Wall s |
|---:|---|---:|---:|---:|---:|
| 30k | Qwen4-35B-A3B oMLX (MTP off) | 30,015 | 1373.8 | 81.2 | 23.3 |
| 30k | Nemotron Cascade 3 oMLX (MTP-3) | 30,003 | 934.1 | 69.1 | 35.9 |
| 30k | Muse Glimmer 1.5 (Splash) | 30,133 | 373.8 | 46.3 | 85.8 |
| 30k | *Muse Glimmer 1.5 (oMLX, old)* | 30,133 | 158.7 | 15.3 | 204.8 |
| 120k | Qwen4-35B-A3B oMLX | 120,015 | 1256.2 | 71.8 | 87.4 |
| 120k | Nemotron Cascade 3 oMLX | 120,006 | 554.6 | 44.1 | 196.4 |
| 120k | Muse Glimmer 1.5 (Splash) | 120,136 | 188.2 | 33.8 | 566.3 |
| 120k | *Muse Glimmer 1.5 (oMLX, old)* | 120,136 | 130.3 | 15.9 | 828.4 |
| 260k | Qwen4-35B-A3B oMLX | 260,019 | 938.4 | 44.7 | 218.9 |
| 260k | Nemotron Cascade 3 oMLX | 259,998 | 303.8 | 32.7 | 665.9 |
| 260k | Muse Glimmer 1.5 (Splash) | 260,147 | 135.7 | 19.9 | 1599.9 |
| 260k | *Muse Glimmer 1.5 (oMLX, old)* | 260,147 | 94.6 | 13.5 | 2141.3 |

Qwen4 and Nemotron are MoE models with ~3B active parameters; Muse Glimmer is dense 29.6B, so it
reads every weight per token and cannot match MoE decode. Splash changes Muse's position at short
context from 9× slower than Qwen4 to 3.7× slower in prefill and 5.4× slower in wall time; the dense
architecture remains the limit at 260k.

**Quantisation caveat:** all three checkpoints belong to the `oQ4e` family (4-bit affine group-64
base with lifted higher-bit tensors), but they are not at identical effective precision: Qwen4
4.96 bits/weight (753 lifted tensors at 4/32, 6/64, 8/64, 8/128), Nemotron Cascade 3 ~5.13
bits/weight (118 tensors lifted to 8/64, imatrix-calibrated community build), Muse Glimmer 5.52
bits/weight (103 tensors lifted: 98 at 5/64, 5 at 6/64, community `mlx-community` build, plus an
unloaded BF16 vision tower and a separate INT4 DFlash2 draft). The throughput gap is dominated by
dense versus MoE active parameters, not by the bit differences.

### Memory and startup

| Measurement | Result |
|---|---|
| Splash actual memory, loaded | 19.9 GB (peak 20.1 GB) |
| Guard budget | 113.1 GB automatic Metal ceiling; host reserve honored |
| Startup, cold | load ~4 s + warmup/calibration ~62 s + 18 warm steps ≈ 80–90 s |
| Startup, calibrated cache | ~20–30 s |
| ANE split | 0.51 share (512+ rows) / 0.62 two-step (1024+ rows); 36.9 vs 63.2 ms per 1024-row FFN layer on calibration |
| Routing | `/v1/models` advertises `muse-glimmer-15-30b` alias and `local/muse-glimmer-15-30b`; `max_model_len 262144` |

---

## 4. Capacity and disk

The profile needs about 21 GiB model + 1.7 GiB assistant + 0.5 GiB Splash runtime + up to 40 GB SSD
cache. Installer gate: 75 GiB free. State is owner-only: `state/api-key`, `state/auth-header`,
`state/data` (Splash `thinking.key` and prepared model links), `state/cache` (persistent prefix
cache), `state/home`, `state/tmp`, `state/hf`, `state/logs`.

---

## 5. Prerequisites

Use the normal user that will run Metal/ANE, never `sudo`.

```bash
sw_vers
system_profiler SPHardwareDataType SPDisplaysDataType | head -20
df -h "$HOME"
lsof -nP -iTCP:8088 -sTCP:LISTEN    # must be empty
```

Splash 1.9.1 requires macOS 26.4 or newer on Apple silicon and 32 GB RAM minimum (the measured case
is 128 GB). The installer refuses older macOS, non-arm64, low memory, an occupied port, a loaded
LaunchAgent, or less than 75 GiB free.

---

## 6. Install

```bash
cd examples/muse-glimmer-15-30b-splash
./install.sh                                     # default target: ~/models/muse-glimmer-15-30b-splash
./install.sh --target /Volumes/fast/models/muse-glimmer-15-30b-splash
./install.sh --skip-download                     # model/ and assistant/ already populated
```

The installer verifies the platform, downloads and SHA-256-verifies the pinned Splash release
archive, extracts it to `runtime/splash/`, downloads the pinned checkpoint and Meta INT4 assistant
via the bundled Python, writes owner-only state, links `~/bin/muse-glimmer-15-30b` and runs the
full cryptographic verifier.

If migrating from the oMLX profile on the same machine, you can avoid a second 19 GiB download:
clone `~/models/muse-glimmer-15-30b/model` with `cp -cR` (APFS clone; no extra blocks) into the new
target's `model/`, copy the four pinned assistant files into `assistant/`, then run
`./install.sh --target ... --skip-download`. Copy `state/api-key` and regenerate `state/auth-header`
after install to preserve existing client keys. The old profile stays intact for rollback.

Expected tail:

```text
experiment valid (full cryptographic); model=a1db109; assistant=1966a87; splash=1.9.1; outbound=denied
```

---

## 7. Verification

```bash
PROFILE="$HOME/models/muse-glimmer-15-30b-splash"
"$PROFILE/muse-glimmer-15-30b" verify            # full cryptographic (~20 GB read)
"$PROFILE/muse-glimmer-15-30b" verify --quick    # structural, used on every start
```

`--quick` checks Splash release metadata/engine hashes (size/metadata only), exact model file set,
assistant identities, private state, sandbox, launch contract and Open WebUI wiring. Full mode
re-hashes the five shards, model metadata (git blob SHA-1 for non-LFS), assistant files and Splash
engine binaries.

---

## 8. First start and smoke

```bash
muse-glimmer-15-30b start
muse-glimmer-15-30b status
muse-glimmer-15-30b chat-fast "Responda somente com a palavra OK."
```

`status` prints the loaded model, active/queued requests, actual/guard memory, prefill rate, ANE
split state and thermal/memory state. Confirm bind and model identity:

```bash
PROFILE="$HOME/models/muse-glimmer-15-30b-splash"
lsof -nP -iTCP:8088 -sTCP:LISTEN
curl --fail --silent --show-error -H "@$PROFILE/state/auth-header" \
  http://127.0.0.1:8088/v1/models | python3 -m json.tool
```

Require listener `*:8088`, first model ID `muse-glimmer-15-30b` with `max_model_len: 262144`,
loaded ID `local/muse-glimmer-15-30b`, `reasoning.efforts = low/medium/high/xhigh`.

Authentication fails closed:

```bash
curl --silent --output /dev/null --write-out '%{http_code}\n' \
  -H 'Content-Type: application/json' http://127.0.0.1:8088/v1/chat/completions \
  --data '{"model":"muse-glimmer-15-30b","messages":[{"role":"user","content":"teste"}],"max_tokens":1}'
# expected 401
```

### Access from another machine

The listener binds all interfaces on the trusted LAN. From another host:

```bash
KEY="$(cat ~/models/muse-glimmer-15-30b-splash/state/api-key)"
curl -H "Authorization: Bearer $KEY" http://192.168.2.148:8088/v1/models
```

Plain HTTP; the Bearer key travels in clear on the LAN. There is no TLS, no rate limit; concurrency
is 4 lanes. For untrusted networks, use loopback plus an SSH tunnel: change `HOST="127.0.0.1"` in
`serve.sh`, remove LAN `--allowed-host`/`--allowed-origin` entries, update the verifier literals and
restart.

### DFlash and ANE evidence

```bash
tail -30 "$HOME/models/muse-glimmer-15-30b-splash/state/launcher.log"
```

Startup must show `Neural Engine FFN split at share ...`, `DFlash drafter loaded ... kind=dflash2`,
`Runtime precision ... KV cache int8 ... activations bf16; the Neural Engine FFN split multiplies
its share in int8`, and `Ready ... context 256K ...`. Per-request lines show `tok/cycle` (DFlash
acceptance).

### Long-context canary

```bash
"$PROFILE/runtime/splash/python/bin/python3" -s "$PROFILE/context-canary.py"
```

Sends 5k/30k/60k-word prompts with a needle, accepts retrieval in `content` or `reasoning_content`,
and writes `context-canary-results.json`. Do not run it with another request in flight.

---

## 9. Daily operation

```bash
muse-glimmer-15-30b start | stop | restart | status | logs | launcher-logs
muse-glimmer-15-30b chat "prompt"           # reasoning_effort xhigh (default)
muse-glimmer-15-30b chat-medium "prompt"    # reasoning_effort medium
muse-glimmer-15-30b chat-fast "prompt"      # reasoning_effort low
```

Launcher sampling: `temperature 1.0`, `top_p 0.95`, `top_k 64`, matching the model card. Splash
returns `<think>`-protocol reasoning as `reasoning_content` and visible text as `content`; Anthropic
Messages clients get `thinking` blocks plus `text`/`tool_use` blocks (router `18787` translates).

For long agent work, `xhigh`/`high` is recommended; for quick questions `chat-fast` uses `low`,
which is roughly five times fewer output tokens at near-equal scores.

---

## 10. Open WebUI and OpenCode

```text
URL:       http://127.0.0.1:8088/v1
API Key:   contents of ~/models/muse-glimmer-15-30b-splash/state/api-key
Model ID:  muse-glimmer-15-30b
```

`wire-open-webui.py` (run with Open WebUI stopped) adds or refreshes the connection, model row
(`muse-glimmer.muse-glimmer-15-30b`, display `Muse Glimmer 1.5 30B oQ4e (Splash)`), key and wildcard
grant. Existing clients that already hold the old key continue working if the key was preserved
during migration.

Compaction (same 16384-token margin):

```dotenv
ENABLE_CONTEXT_COMPACTION=true
CONTEXT_COMPACTION_MODEL='muse-glimmer.muse-glimmer-15-30b'
CONTEXT_COMPACTION_TOKEN_THRESHOLD=245760
CONTEXT_COMPACTION_TOKEN_CAP=245760
CONTEXT_COMPACTION_RETENTION_PERCENTAGE=40
```

OpenCode: provider with `"apiKey": "{file:~/models/muse-glimmer-15-30b-splash/state/api-key}"`,
`"context": 262144`, `"output": 8192`, `"reserved": 16384`.

---

## 11. Autostart

```bash
muse-glimmer-15-30b stop
PROFILE="$HOME/models/muse-glimmer-15-30b-splash"
PLIST="$HOME/Library/LaunchAgents/com.local.muse-glimmer-15-30b-splash.plist"
mkdir -p "$HOME/Library/LaunchAgents"
sed "s#__PROFILE_ROOT__#$PROFILE#" \
  "$PROFILE/com.local.muse-glimmer-15-30b-splash.plist.template" > "$PLIST"
plutil -lint "$PLIST"
launchctl bootstrap "gui/$(id -u)" "$PLIST"
```

No `KeepAlive`: a crash does not restart the heavy model. Remove with `launchctl bootout` and
removal of the plist. The old oMLX profile uses a different label
(`com.local.muse-glimmer-15-30b`), so both can be loaded, but only one can bind port `8088`.

---

## 12. Rollback to 32K / oMLX

- **32K**: stop and replace `--max-context 262144` with `--max-context 32768` in `serve.sh`, update
  the verifier literal and adjust clients (`context: 32768`, `reserved: 8192`; WebUI
  threshold/cap 24000); restart. To go back, restore `262144`.
- **oMLX fallback**: stop this profile, start the existing
  `~/models/muse-glimmer-15-30b/muse-glimmer-15-30b start` (same port, same model alias, same key
  if preserved); point the router key path back if different. The old profile's artifacts are
  untouched.

---

## 13. Update and removal

The bundle is a frozen profile: to update Splash or the checkpoint, install into another target,
verify, smoke, then promote. Keep `state/api-key`, `state/auth-header`, `MODEL_REVISION`,
`ASSISTANT_REVISION`, `SOURCE_MANIFEST.sha256`; weights, runtime and cache are rebuildable.

Removal: stop or `launchctl bootout` the agent, drop the `~/bin/muse-glimmer-15-30b` symlink,
remove client connections, then delete the profile directory.

---

## 14. Acceptance checklist

- [ ] full and quick verifier modes pass;
- [ ] listener is `*:8088`, LAN IP answers 200, unauthenticated request returns 401;
- [ ] `/v1/models` lists `muse-glimmer-15-30b` with `max_model_len: 262144` and four efforts;
- [ ] smoke returns `content`/`reasoning_content` separated; DFlash cycles (`tok/cycle`) and ANE
      split appear in `launcher.log`;
- [ ] tool call returns `get_weather` with `city: Recife` directly and through router `18787`;
- [ ] `chat-fast`, `chat-medium` and `chat` map to `low`, `medium`, `xhigh`;
- [ ] 30k/120k/260k probe numbers reproduced or improved (use a fresh cache salt for pure prefill);
- [ ] WebUI row refreshed; router key path points at the Splash profile.

---

## 15. References

- Official base: <https://huggingface.co/meta-models/Muse-Glimmer-1.5-30B>
- Pinned checkpoint: <https://huggingface.co/mlx-community/Muse-Glimmer-1.5-30B-oQ4e/tree/a1db109ecb5c61a0d95db69aa093311d5c7a0165>
- Pinned Meta INT4 assistant: <https://huggingface.co/meta-models/Muse-Glimmer-1.5-30B-INT4-assistant/tree/1966a87abdb368b106ae19d1382667ecf6d0b928>
- Splash `1.9.1`: <https://github.com/incoai/splash/releases/tag/1.9.1>
- Splash docs: <https://github.com/incoai/splash/tree/main/docs>
- Community DFlash2/engine comparison (M4 Max): <https://huggingface.co/Shiftedx/Muse-Glimmer-1.5-30B-QAD-INT4-Vision-MLX>
- Old oMLX profile: [examples/muse-glimmer-15-30b-omlx/](../muse-glimmer-15-30b-omlx/README.md)
