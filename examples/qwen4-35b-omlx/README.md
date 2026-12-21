# Qwen4-35B-A3B on M3 Max — an isolated oMLX profile

> **English** · [Português](../../pt-br/examples/qwen4-35b-omlx/README.md)

**Reference date:** December 10, 2026
**Measured hardware:** MacBook Pro with Apple M3 Max, 40-core GPU and 128 GB of unified memory
**System/runtime:** macOS 15 or later, Python 3.12, oMLX `0.8.6rc1`
**Local model:** `qwen4-35b-omlx`
**API:** `http://127.0.0.1:8087/v1`

This bundle installs `Qwen/Qwen4-35B-A3B` — a mixture-of-experts vision-language model, 35B total
parameters and 3B activated, with a 20B n-gram embedding and a 2B MTP head — in its own directory,
port and verifier. Nothing in the existing profiles changes.

```text
mlx-community/Qwen4-35B-A3B-oQ4e-mtp
@ b2ba2a33a33b9885ec2795ad418bcf54735499d1
```

The `mlx-community` checkpoint is a third-party `oQ` quantisation that declares `Qwen/Qwen4-35B-A3B`
as its base. Only the chosen revision and its files are authenticated here; tensor-to-tensor
equivalence with the official BF16 is not proven.

---

## 1. Why oQ4e and not FP8

FP8 is not a drop-in on this stack. `Qwen/Qwen4-35B-A3B-FP8` exists and is official, but it is a
vLLM block-wise checkpoint (128×128 blocks, `quant_method: fp8`). MLX does not load it directly:
reaching MLX means a local `oQ --bits 8` conversion pass over ~63 GB, which lands at roughly the
same size as the already-published `oQ8e` — so FP8 buys work, not bytes.

| Bundle | Payload | Resident with SSD n-gram offload | Effective bits/weight |
|---|---:|---:|---:|
| `mlx-community/…-oQ4e-mtp` (used here) | 35.2 GB | 20.9 GB | 4.96 |
| `mlx-community/…-oQ8e-mtp` | 62.1 GB | 36.3 GB | 8.74 |
| `Qwen/Qwen4-35B-A3B-FP8` | ~63 GB | n/a (needs conversion) | 8.0 |

With 3B activated parameters, decode is bound by the active expert subset and the n-gram rows each
token touches — not by total weight. Eight bits therefore cost roughly twice the memory traffic for a
small quality delta on a MoE, and eat the room the 262144-token window needs for KV.

Pick `oQ8e` instead only if quality on your own evals clearly demands it and you accept 62 GB
resident. For a true FP8 run, convert `Qwen/Qwen4-35B-A3B-FP8` with `oQ --bits 8` into a separate
profile; nothing here is FP8-specific.

---

## 2. Expected result

- an oQ4e mixed-precision checkpoint (4-bit affine g64 base, 753 tensors lifted to 4/32, 6/64,
  8/64 and 8/128) with 76 embedded MTP tensors, ~35.2 GB of payload;
- isolated Python 3.12 venv with oMLX `0.8.6rc1`;
- Lightning MTP disabled (`mtp_enabled: false`) for two concurrent coding sessions; the depth-3
  draft setting stays configured for single-session rollback;
- an operating context of `262144` tokens (the checkpoint itself declares 1048576), output capped at
  `8192`, `prompt + output <= context` enforced by the facade;
- concurrency of up to two requests with chunked prefill, 40 GB SSD prefix cache, private `HOME`,
  `HOME`-relative state;
- six inference/state routes behind Bearer, no admin/MCP/download routes;
- the listener binds `0.0.0.0:8087` so other machines on the LAN can use the API;
- outbound network denied by `sandbox-exec`.

### What is not included

- re-quantisation of the BF16 or of the FP8 checkpoint;
- vision. The checkpoint carries a vision tower and processor files, but the profile is served
  text-only through the facade;
- YaRN / 1M. `262144` is the operating window; the native 1048576 is not attempted;
- quality benchmarks, long-run stability, thermal behaviour.

### Trust Remote Code

This checkpoint ships its tokenizer and chat rendering as Python (`tokenization_qwen4.py`,
`processing_qwen4.py`, `qwen4_detector.py`). The profile therefore sets `trust_remote_code: true`,
unlike the Qwen3.8 and Ornith profiles. Those files execute inside the sandbox and after the pinned
revision is authenticated.

---

## 3. Measured results

Recorded on December 10, 2026 on the reference hardware, with the oQ4e checkpoint. The single-request
decode rows were taken with MTP enabled; the concurrency table below covers both settings. These are
single measurements from one machine, not a benchmark campaign.

| Measurement | Result |
|---|---|
| Model load | 21.5 GiB resident after first request |
| Decode, 300-token generation | 117.9 tok/s |
| Decode median, 128-token prose (3 reps, temp 0) | 123.7 tok/s |
| Decode median, 128-token code (3 reps, temp 0) | 146.1 tok/s |
| Decode median, 128-token Portuguese (3 reps, temp 0) | 118.7 tok/s |
| Time to first token, median | 0.22 s |
| Determinism, identical prompt at temp 0 | byte-equal across 3 reps |
| Cold prefill, 111813-token prompt | 1191 tok/s, 94.2 s |
| MTP acceptance, short prompt (MTP-enabled run) | 66.7 % (8/12), depth d1=4/7, d2=3/3, d3=1/2 |
| Prompt prefill, 31-token prompt | 60.6 tok/s |
| Tool call through `/v1/chat/completions` | `tool_calls` returned, arguments well formed |
| Thinking separation | `reasoning_content` populated, `content` clean |
| Arithmetic sanity (`17*23`) | `391` |
| Needle retrieval, 18216-token prompt | found, 1108 tok/s prefill, 16.4 s |
| Needle retrieval, 109196-token prompt | found, 1171 tok/s prefill, 93.2 s |
| Needle retrieval, 218069-token prompt | found, 945 tok/s prefill, 230.7 s |
| 308881-token prompt | correctly rejected, `context_length_exceeded` |

Prefill figures are cold (fresh process, no prefix cache). Re-running the same prompts against a warm
cache exceeds 100000 tok/s, so do not read those as steady-state numbers. The canary asks for 400
output tokens because on this checkpoint a tight budget is spent entirely on reasoning.

### Concurrency (measured December 20, 2026)

Per-request decode is bounded by memory bandwidth. Batched decode shares weight reads across rows, so
aggregate throughput rises with concurrency while per-request throughput falls. MTP, which wins on a
single request, loses at two or more rows because the batched verify cycle costs more than the drafts
save; the profile therefore ships with MTP disabled and two concurrent requests.

| Measurement (128-token prompts, temp 0) | MTP on | MTP off |
|---|---|---|
| 1 request, server decode | 111.3 tok/s | 98.2 tok/s |
| 2 concurrent, aggregate | 80.2 tok/s | **129.9 tok/s** |
| 2 concurrent, per request | 40.3 tok/s | **65.3 tok/s** |
| 2 concurrent, TTFT median | 0.89 s | **0.35 s** |
| 3 concurrent, aggregate / per request (MTP off) | — | 155.1 / 51.7 tok/s |
| 5 concurrent, aggregate / per request | 114.8 / 23.1 tok/s | 185.8 / 38.3 tok/s |
| 5 concurrent ~6400-token prompts, TTFT / aggregate | 21.4 s / 20.5 tok/s | 19.8 s / 24.4 tok/s |

Memory during five concurrent requests stayed at 34.4 GB of a 77.1 GB limit. Prefill aggregate is
shared at ~1500 tok/s, so long cold prompts scale with the number of simultaneous sessions; the SSD
prefix cache makes follow-up turns cheap.

Not measured: quality benchmarks, long-run stability, thermal behaviour, comparison against the 27B
or 9B profiles.

## 4. Capacity and disk

Qwen4 is 35B total with 3B activated: weights dominate, not KV. The 40 GB SSD cache and the
`262144` window are sized for **128 GB**; the `safe` memory guard rejects before the system swaps.

The 20B n-gram table is the single biggest cost (12.8 GB at 4 bits). It stays resident here. Setting
`qwen4_ple_ssd_offload: true` in `state/model_settings.json` moves it to SSD and drops resident
weights to 20.9 GB, at the price of a read per touched row — worth it on smaller Macs, not needed at
128 GB.

The installer requires **85 GiB free**: checkpoint ~33 GiB, runtime ~1.5 GiB, cache up to 40 GB and
operating margin.

---

## 5. Prerequisites

Use the normal user that will run MLX/Metal. Do not use `sudo`.

```bash
sw_vers
system_profiler SPHardwareDataType SPDisplaysDataType | head -20
df -h "$HOME"
lsof -nP -iTCP:8087 -sTCP:LISTEN    # must be empty
brew install python@3.12            # if python3.12 is absent
```

The installer re-runs the gate (Apple Silicon, 32 GB or more, macOS 15+, `python3.12`, free port,
unloaded LaunchAgent, free disk) and fails closed.

---

## 6. Install

```bash
cd examples/qwen4-35b-omlx
./install.sh                                     # default target: ~/models/qwen4-35b-omlx
./install.sh --target /Volumes/fast/models/qwen4-35b-omlx
./install.sh --skip-download                     # restore over an existing model/
```

The script downloads the pinned wheel, verifies its SHA-256, builds the venv from
`requirements-runtime.txt`, installs the wheel with `--no-deps`, downloads the pinned revision, renders
owner-only state files, links the model alias and runs the full verifier.

Expected tail:

```text
Install validated.
Profile: .../models/qwen4-35b-omlx
Model:   qwen4-35b-omlx
API:     http://127.0.0.1:8087/v1
```

Full verification re-reads and hashes ~33 GB; expect several minutes.

---

## 7. Verification

```bash
PROFILE="$HOME/models/qwen4-35b-omlx"
"$PROFILE/qwen4-35b-omlx" verify            # full cryptographic
"$PROFILE/qwen4-35b-omlx" verify --quick    # structural, used on every start
"$PROFILE/runtime/venv/bin/python" -m pip check
```

`--quick` checks versions, structure, sizes, configuration, isolation, routes and guard regressions
without re-reading the shards.

---

## 8. First start and smoke

```bash
qwen4-35b-omlx start
qwen4-35b-omlx status
qwen4-35b-omlx chat "Responda somente com a palavra OK."
```

Confirm the bind and the advertised model:

```bash
PROFILE="$HOME/models/qwen4-35b-omlx"
lsof -nP -iTCP:8087 -sTCP:LISTEN
curl --fail --silent --show-error -H @"$PROFILE/state/auth-header" \
  http://127.0.0.1:8087/v1/models | python3 -m json.tool
```

Require a listener on `*:8087`, Model ID `qwen4-35b-omlx`, `max_model_len: 262144` and
`max_tokens: 8192`.

Authentication must fail closed:

```bash
curl --silent --output /dev/null --write-out '%{http_code}\n' \
  -H 'Content-Type: application/json' http://127.0.0.1:8087/v1/chat/completions \
  --data '{"model":"qwen4-35b-omlx","messages":[{"role":"user","content":"teste"}],"max_tokens":1}'
```

Expected `401` or `403`.

### Access from another machine

The profile binds all interfaces because the machine is on a trusted LAN. From the other host:

```bash
KEY='<contents of the api-key file>'
curl -H "Authorization: Bearer $KEY" http://192.168.2.233:8087/v1/models
```

macOS's application firewall already permits inbound connections for the pinned interpreter
(`/usr/libexec/ApplicationFirewall/socketfilterfw --getappblocked <python>`); if it is ever blocked,
`sudo /usr/libexec/ApplicationFirewall/socketfilterfw --add <python>` re-opens it.

**Exposure:** the transport is plain HTTP. The Bearer key travels in clear text on the LAN, so anyone
who can sniff the segment and holds the key gets full inference access. There is no TLS, no rate
limit and concurrency is two. For untrusted networks, keep loopback and tunnel over SSH instead — set
`BIND_HOST = "127.0.0.1"` in `secure_server.py`, `"host": "127.0.0.1"` in `state/settings.json` and
the two verifier expectations, then restart.

### Per-guest sub keys

oMLX accepts extra Bearer keys from `auth.sub_keys` in `state/settings.json`, alongside the main key
in `state/api-key`. No extra route is exposed, so add or remove them by editing the file and
restarting. Keep the file mode `600`; keys are stored in clear there.

```bash
qwen4-35b-omlx stop
python3 -I - <<'PY'
import json, secrets, datetime, pathlib
p = pathlib.Path.home() / "models/qwen4-35b-omlx/state/settings.json"
d = json.load(open(p))
k = "sk-qwen4-" + secrets.token_hex(24)
d["auth"].setdefault("sub_keys", []).append(
    {"key": k, "name": "guest", "created_at": datetime.datetime.now(datetime.timezone.utc).isoformat()}
)
json.dump(d, open(p, "w"), indent=2)
print(k)
PY
qwen4-35b-omlx start
```

The main key keeps working; a wrong or missing key returns `401`. To revoke a guest, remove their
entry from `auth.sub_keys` and restart. The guest uses the same `/v1` endpoints as the owner.

### MTP evidence

```bash
grep -E 'MTP|mtp' "$PROFILE/state/logs/server.log" | tail -20
```

Require an activation line naming this model and at least one request summary. `mtp_enabled=true`
alone does not prove the path ran. The default two-session profile has MTP disabled, so these lines
only appear after setting `mtp_enabled: true` in `state/model_settings.json` and restarting.

### Long-context canary

```bash
"$PROFILE/runtime/venv/bin/python" "$PROFILE/context-canary.py"
```

Sends 5k/30k/60k-word prompts (18k/109k/218k tokens) with a needle and writes
`context-canary-results.json`. Run it with no other request in flight.

---

## 9. Daily operation

```bash
qwen4-35b-omlx start | stop | restart | status | logs | launcher-logs
qwen4-35b-omlx chat "prompt"           # temperature 1.0
qwen4-35b-omlx chat-medium "prompt"
qwen4-35b-omlx chat-fast "prompt"
```

---

## 10. Open WebUI and OpenCode

Both consume the same loopback endpoint. Injection of the key from file:

```text
URL:       http://127.0.0.1:8087/v1
API Key:   contents of ~/models/qwen4-35b-omlx/state/api-key
Model ID:  qwen4-35b-omlx
```

Open WebUI, on the same Mac: `Admin Settings → Connections → OpenAI`, prefix ID `local`, filter
`qwen4-35b-omlx`, resulting ID `local.qwen4-35b-omlx`. In Docker, use `host.docker.internal` instead
of `127.0.0.1`.

`wire-open-webui.py` does the same non-interactively: it adds the connection
(`http://127.0.0.1:8087/v1`, prefix `qwen4`), a visible model row and a wildcard read grant. Run it
with the WebUI service stopped.

Compaction, using the same 16384-token margin as the other profiles:

```dotenv
ENABLE_CONTEXT_COMPACTION=true
CONTEXT_COMPACTION_MODEL='local.qwen4-35b-omlx'
CONTEXT_COMPACTION_TOKEN_THRESHOLD=245760
CONTEXT_COMPACTION_TOKEN_CAP=245760
CONTEXT_COMPACTION_RETENTION_PERCENTAGE=40
```

OpenCode: provider block with
`"apiKey": "{file:~/models/qwen4-35b-omlx/state/api-key}"`, `"context": 262144`,
`"output": 8192` and `"reserved": 16384`.

---

## 11. Autostart

```bash
qwen4-35b-omlx stop
PROFILE="$HOME/models/qwen4-35b-omlx"
PLIST="$HOME/Library/LaunchAgents/com.local.qwen4-35b-omlx.plist"
mkdir -p "$HOME/Library/LaunchAgents"
sed "s#__PROFILE_ROOT__#$PROFILE#" \
  "$PROFILE/com.local.qwen4-35b-omlx.plist.template" > "$PLIST"
plutil -lint "$PLIST"
launchctl bootstrap "gui/$(id -u)" "$PLIST"
```

No `KeepAlive`: a crash does not restart the heavy model. Remove with `launchctl bootout` and
`rm`, which does not touch weights.

---

## 12. Rollback to 32K

```bash
qwen4-35b-omlx stop
qwen4-35b-omlx context 32768
qwen4-35b-omlx start
```

`context` rewrites both JSONs transactionally and only completes if the quick verifier passes. Adjust
clients (`context: 32768`, `reserved: 8192`; WebUI threshold/cap `24000`) before reopening use.
Going back requires `context 262144` and the client values restored.

---

## 13. Update and removal

The bundle is a frozen profile: to update, install into another directory, verify, smoke, then
promote. Keep `state/settings.json`, `state/model_settings.json`, `state/api-key`,
`state/secret-key`, `state/auth-header`, `MODEL_REVISION` and `SOURCE_MANIFEST.sha256`. Weights, venv
and cache are rebuildable.

Removal is deliberate: stop or bootout the agent, drop the `~/bin/qwen4-35b-omlx` symlink, remove
client connections, then delete the profile directory.

---

## 14. Acceptance checklist

- [ ] `pip check` passes and both verifier modes pass;
- [ ] listener is `*:8087` and the LAN address answers;
- [ ] a request without Bearer is denied;
- [ ] `/v1/models` advertises `qwen4-35b-omlx` with `max_model_len: 262144`;
- [ ] smoke returns content; the log shows MTP only when `mtp_enabled: true`;
- [ ] the 5k/30k/60k canary retrieves the needle;
- [ ] clients use `prompt + output`, with compaction margin;
- [ ] the 32768 rollback was rehearsed before depending on 262144.

---

## 15. References

- Official base: <https://huggingface.co/Qwen/Qwen4-35B-A3B>
- Official FP8 (conversion source, not used here): <https://huggingface.co/Qwen/Qwen4-35B-A3B-FP8>
- Pinned checkpoint: <https://huggingface.co/mlx-community/Qwen4-35B-A3B-oQ4e-mtp/tree/b2ba2a33a33b9885ec2795ad418bcf54735499d1>
- oMLX `v0.8.6rc1`: <https://github.com/jundot/omlx/releases/tag/v0.8.6rc1>
