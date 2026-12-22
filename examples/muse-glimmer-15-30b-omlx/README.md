# Muse-Glimmer-1.5-30B on M3 Max — an isolated oMLX profile

> **English** · [Português](../../pt-br/examples/muse-glimmer-15-30b-omlx/README.md)

> **Superseded for performance by the [Splash profile](../muse-glimmer-15-30b-splash/README.md).**
> Splash 1.9.1 with the Meta INT4 DFlash2 assistant runs the same checkpoint 2.36× faster in prefill
> at 30k (373.8 vs 158.7 tok/s), 3.0× faster decode at 30k and 1.86× faster for three concurrent
> requests. This oMLX bundle remains as the baseline and fallback; run only one profile on port 8088.

**Reference date:** December 21, 2026
**Measured hardware:** MacBook Pro with Apple M3 Max, 40-core GPU and 128 GB of unified memory
**System/runtime:** macOS 15 or later, Python 3.12, oMLX `0.8.7`
**Local model:** `muse-glimmer-15-30b`
**API:** `http://127.0.0.1:8088/v1`

This bundle installs `Muse-Glimmer-1.5-30B` — a dense 29.6B causal language model with a 1.8B
perception encoder, 39 sliding-window (2048) plus 13 global attention layers, 1M-token context and
text/image/video input — in its own directory, port and verifier. Nothing in the existing profiles
changes, including `qwen4-35b-omlx` on port 8087.

```text
mlx-community/Muse-Glimmer-1.5-30B-oQ4e
@ a1db109ecb5c61a0d95db69aa093311d5c7a0165
```

The `mlx-community` checkpoint is a community `oQ` quantisation that declares
`meta-models/Muse-Glimmer-1.5-30B` as its base. Only the chosen revision and its files are
authenticated here; tensor-to-tensor equivalence with the official BF16 is not proven.

A pinned DFlash-2 draft is installed alongside it:

```text
kaisers/Muse-Glimmer-1.5-30B-DFlash2-MLX-4bit
@ 5cff2e6493d8983b9d8510efc8163f3bd4696238
```

That draft is an independent community conversion of Meta's BF16 assistant; it is not published by
Meta or by the target checkpoint's author.

---

## 1. Checkpoint and runtime

The target is a mixed-precision `oQ4e` build: 4-bit affine group-64 base with 103 lifted overrides
(98 tensors at 5-bit, 5 at 6-bit), 2272 indexed tensors across 5 shards, effective 5.52 bits/weight.
The language model is 15.6 GiB and the vision tower stays BF16 at 3.6 GiB, 19.15 GiB total payload.

The runtime is oMLX `0.8.7` (released December 18, 2026), the release that quantised the checkpoint
and carries the `muse_glimmer` compatibility patch, channel-protocol output parser, and DFlash-2
block-drafter path. The previous Qwen4 profile stays on `0.8.6rc1`.

| Bundle | Payload | Effective bits/weight |
|---|---:|---:|
| `mlx-community/Muse-Glimmer-1.5-30B-oQ4e` (used here) | 19.15 GiB | 5.52 |
| `mlx-community/Muse-Glimmer-1.5-30B-MLX-4bit` | 18.18 GiB | 4.00 |
| `meta-models/Muse-Glimmer-1.5-30B` (BF16) | 59.6 GB | 16.0 |

Eights bits are not used here: the dense 30B reads every weight each token, so doubling weight bits
roughly halves decode speed. The `oQ4e` build keeps 5/6-bit lifts only on the sensitive projections.

---

## 2. Expected result

- pinned 19.15 GiB `oQ4e` checkpoint (`a1db109`) and pinned 1.71 GB DFlash-2 4-bit draft (`5cff2e6`);
- isolated Python 3.12 venv with oMLX `0.8.7` and its exact dependency snapshot;
- an operating context of `262144` tokens (the checkpoint declares `1048576`), output capped at
  `8192`, `prompt + output <= context` enforced by the facade;
- DFlash-2 enabled against the local draft directory (`dflash_block_size: 8`, adaptive, draft
  re-quantisation disabled because the file is already 4-bit);
- concurrency of up to two requests with chunked prefill, 40 GB SSD prefix cache, private `HOME`,
  `HOME`-relative state;
- six inference/state routes behind Bearer, no admin/MCP/download routes;
- the listener binds `0.0.0.0:8088` so other machines on the LAN can use the API;
- outbound network denied by `sandbox-exec`.

### What is not included

- vision. The checkpoint carries the perception encoder, but the facade serves text only;
- YaRN / 1M. `262144` is the operating window;
- a grammar reasoning parser. Muse Glimmer uses its channel protocol (`to=self` / `to=user`);
  `reasoning_parser` is null and `reasoning_effort` (`low`, `medium`, `high`, `xhigh`) is passed
  through the chat template;
- quality benchmarks, long-run stability, thermal behaviour.

### DFlash and the MTP position guard

The Qwen4 bundle's position guard predates block drafters. A DFlash state keeps an empty
`mtp_cache`, and its verify block may be larger than the remaining output because the engine clips
emitted tokens to `max_tokens`. The guard in this bundle therefore:

- skips head-cache position checks when `state.mtp_cache` is an empty list (block drafter);
- skips the `draft_count + 1 > remaining_output` rejection for that state, while keeping target and
  context-position checks and the `max_tokens` check (`remaining_output > 0`);
- keeps the strict MTP behaviour and all guard tests for non-empty head caches.

The Qwen4 bundle is unchanged.

---

## 3. Measured results

Recorded December 21, 2026 on the reference hardware with `qwen4-35b-omlx` also loaded on port 8087.
These are single measurements from one machine, not a benchmark campaign.

| Measurement | Result |
|---|---|
| Model load | 20.10 GB reported by discovery (16.48 GB text-only), 20.5 GiB resident process |
| Smoke (`Diga OK`, 32 tokens, temp 0) | returns content; `reasoning_content` separated |
| Reasoning sanity (capital of Brazil, effort low) | `A capital do Brasil é Brasília.` |
| DFlash acceptance, 128-token greedy | 85–96% accepted, 4.0–4.3 tokens/cycle, `kind=dflash2` |
| Decode, 128-token greedy, 1 request, DFlash | 38.8 tok/s server; 29.5 tok/s effective wall |
| Decode, 128-token greedy, 1 request, no DFlash | 20.9 tok/s server; 17.8 tok/s effective wall |
| Decode, 2 concurrent, DFlash | 19.9 tok/s per request server; 30.1 tok/s aggregate effective |
| Decode, 3 concurrent, DFlash | 16.6 tok/s per request server; 29.3 tok/s aggregate effective |
| Decode, 5 concurrent, DFlash | 15.6 tok/s per request server; 22.9 tok/s aggregate effective |
| Warm TTFT, 155-token prompt with cache hit | 0.17 s |
| Cold prefill, 155-token prompt | 1.3 s (~120 tok/s) |
| Memory with Qwen4 also resident | 22.1 GB of 29.1 GB dynamic guard limit |

The guard limit rose and fell while both models were loaded (27–30 GB); with the model alone the
limit is expected to match the higher Qwen4 figures. `generation_tokens_per_second` varies with
prompt and temperature because DFlash acceptance varies; sampled prose at temperature 0.7 measured
21 tok/s on a 68-token answer.

### Comparison with Qwen4-35B-A3B on the same Mac

Qwen4 is a 35B MoE with 3B active parameters, so it reads far fewer weights per token; Muse Glimmer
is dense and reads ~16–19 GB per token. That is why Qwen4 decodes roughly 2.5–3x faster.

| Measurement | Muse Glimmer 1.5 DFlash | Qwen4-35B-A3B |
|---|---:|---:|
| 1 request, server decode | 38.8 tok/s | 111.3 tok/s (MTP on) / 98.2 (MTP off) |
| 2 concurrent, per request | 19.9 tok/s | 65.3 tok/s (MTP off) |
| 5 concurrent, per request | 15.6 tok/s | 38.3 tok/s (MTP off) |
| Payload | 19.15 GiB + 1.7 GB draft | 32.8 GiB |
| Context KV at 262144 | ~3.5 GB (13 global layers, 2 KV heads) | 20B n-gram table dominates |

Vendor benchmarks from Meta's model card (self-reported, not reproduced here) favor Muse Glimmer on
agentic coding and reasoning while Qwen4 leads factual knowledge:

| Benchmark | Muse Glimmer 1.5 | Qwen4-35B-A3B |
|---|---:|---:|
| AA Intelligence Index | 34 | 25 |
| DeepSWE v1.1 | 74.1 | 63.0 |
| Terminal-Bench 4.1 | 34.9 | 21.2 |
| Agent's Last Exam | 39.7 | 28.9 |
| Output tokens per task (AA) | 66.2K | 205.1K |
| AA-Omniscience | -5.9 | 2.0 |

Fewer output tokens per task can offset part of the lower decode rate in wall-clock terms.

Not measured: long-context canaries, tool calls, vision, quality evals, comparison against the 27B
or 9B profiles.

---

## 4. Capacity and disk

The safe memory guard rejects before the system swaps. The language weights are 15.6 GiB, the draft
1.6 GiB and the BF16 vision tower 3.6 GiB; at `262144` tokens the KV cache is about 3.5 GB because
only 13 of 52 layers are global and GQA has 2 KV heads.

The installer requires **75 GiB free**: checkpoint ~21 GiB, draft ~1.7 GiB, runtime ~1.5 GiB, cache
up to 40 GB and operating margin.

---

## 5. Prerequisites

Use the normal user that will run MLX/Metal. Do not use `sudo`.

```bash
sw_vers
system_profiler SPHardwareDataType SPDisplaysDataType | head -20
df -h "$HOME"
lsof -nP -iTCP:8088 -sTCP:LISTEN    # must be empty
brew install python@3.12            # if python3.12 is absent
```

The installer re-runs the gate (Apple Silicon, 32 GB or more, macOS 15+, `python3.12`, free port,
unloaded LaunchAgent, free disk) and fails closed.

---

## 6. Install

```bash
cd examples/muse-glimmer-15-30b-omlx
./install.sh                                     # default target: ~/models/muse-glimmer-15-30b
./install.sh --target /Volumes/fast/models/muse-glimmer-15-30b
./install.sh --skip-download                     # restore over existing model/ and dflash-draft/
```

The script downloads the pinned wheel, verifies its SHA-256, builds the venv from
`requirements-runtime.txt`, installs the wheel with `--no-deps`, downloads the pinned checkpoint and
draft, renders owner-only state files, links the model alias and runs the full verifier.

Expected tail:

```text
Install validated.
Profile: .../models/muse-glimmer-15-30b
Model:   muse-glimmer-15-30b
API:     http://127.0.0.1:8088/v1
```

Full verification re-reads and hashes ~21 GB; expect about half a minute on the reference machine.

---

## 7. Verification

```bash
PROFILE="$HOME/models/muse-glimmer-15-30b"
"$PROFILE/muse-glimmer-15-30b" verify            # full cryptographic
"$PROFILE/muse-glimmer-15-30b" verify --quick    # structural, used on every start
"$PROFILE/runtime/venv/bin/python" -m pip check
```

`--quick` checks versions, structure, sizes, configuration, isolation, routes, draft presence and
guard regressions without re-reading the shards.

---

## 8. First start and smoke

```bash
muse-glimmer-15-30b start
muse-glimmer-15-30b status
muse-glimmer-15-30b chat-fast "Responda somente com a palavra OK."
```

Confirm the bind and the advertised model:

```bash
PROFILE="$HOME/models/muse-glimmer-15-30b"
lsof -nP -iTCP:8088 -sTCP:LISTEN
curl --fail --silent --show-error -H @"$PROFILE/state/auth-header" \
  http://127.0.0.1:8088/v1/models | python3 -m json.tool
```

Require a listener on `*:8088`, Model ID `muse-glimmer-15-30b`, `max_model_len: 262144` and
`max_tokens: 8192`.

Authentication must fail closed:

```bash
curl --silent --output /dev/null --write-out '%{http_code}\n' \
  -H 'Content-Type: application/json' http://127.0.0.1:8088/v1/chat/completions \
  --data '{"model":"muse-glimmer-15-30b","messages":[{"role":"user","content":"teste"}],"max_tokens":1}'
```

Expected `401` or `403`.

### Access from another machine

The profile binds all interfaces because the machine is on a trusted LAN. From the other host:

```bash
KEY='<contents of the api-key file>'
curl -H "Authorization: Bearer $KEY" http://192.168.2.148:8088/v1/models
```

macOS's application firewall already permits inbound connections for the pinned interpreter
(`/usr/libexec/ApplicationFirewall/socketfilterfw --getappblocked <python>`); if it is ever blocked,
`sudo /usr/libexec/ApplicationFirewall/socketfilterfw --add <python>` re-opens it.

**Exposure:** the transport is plain HTTP. The Bearer key travels in clear text on the LAN, so anyone
who can sniff the segment and holds the key gets full inference access. There is no TLS, no rate
limit and concurrency is two. For untrusted networks, keep loopback and tunnel over SSH instead — set
`BIND_HOST = "127.0.0.1"` in `secure_server.py`, `"host": "127.0.0.1"` in `state/settings.json` and
the verifier expectations, then restart.

### Per-guest sub keys

oMLX accepts extra Bearer keys from `auth.sub_keys` in `state/settings.json`, alongside the main key
in `state/api-key`. No extra route is exposed, so add or remove them by editing the file and
restarting. Keep the file mode `600`; keys are stored in clear there.

```bash
muse-glimmer-15-30b stop
python3 -I - <<'PY'
import json, secrets, datetime, pathlib
p = pathlib.Path.home() / "models/muse-glimmer-15-30b/state/settings.json"
d = json.load(open(p))
k = "sk-muse-" + secrets.token_hex(24)
d["auth"].setdefault("sub_keys", []).append(
    {"key": k, "name": "guest", "created_at": datetime.datetime.now(datetime.timezone.utc).isoformat()}
)
json.dump(d, open(p, "w"), indent=2)
print(k)
PY
muse-glimmer-15-30b start
```

The main key keeps working; a wrong or missing key returns `401`. To revoke a guest, remove their
entry from `auth.sub_keys` and restart.

### DFlash evidence

```bash
grep -E 'DFlash|dflash|MTP\[' "$PROFILE/state/logs/server.log" | tail -20
```

Require `DFlash enabled ... as a batched drafter`, `DFlash drafter loaded ... kind=dflash2`, and
per-request `MTP[...]` summaries with `accept=...` counts. The log labels DFlash cycles as `MTP`
because both paths share the same batch generator.

### Long-context canary

```bash
"$PROFILE/runtime/venv/bin/python" "$PROFILE/context-canary.py"
```

Sends 5k/30k/60k-word prompts (18k/109k/218k tokens) with a needle and writes
`context-canary-results.json`. Run it with no other request in flight.

---

## 9. Daily operation

```bash
muse-glimmer-15-30b start | stop | restart | status | logs | launcher-logs
muse-glimmer-15-30b chat "prompt"           # reasoning_effort xhigh
muse-glimmer-15-30b chat-medium "prompt"    # reasoning_effort medium
muse-glimmer-15-30b chat-fast "prompt"      # reasoning_effort low
```

The launcher sends sampling `temperature 1.0`, `top_p 0.95`, `top_k 64`, matching the model card.

---

## 10. Open WebUI and OpenCode

Both consume the same loopback endpoint. Injection of the key from file:

```text
URL:       http://127.0.0.1:8088/v1
API Key:   contents of ~/models/muse-glimmer-15-30b/state/api-key
Model ID:  muse-glimmer-15-30b
```

Open WebUI, on the same Mac: `Admin Settings → Connections → OpenAI`, prefix ID `muse-glimmer`,
filter `muse-glimmer-15-30b`, resulting ID `muse-glimmer.muse-glimmer-15-30b`. In Docker, use
`host.docker.internal` instead of `127.0.0.1`.

`wire-open-webui.py` does the same non-interactively: it adds the connection
(`http://127.0.0.1:8088/v1`, prefix `muse-glimmer`), a visible model row and a wildcard read grant.
Run it with the WebUI service stopped.

Compaction, using the same 16384-token margin as the other profiles:

```dotenv
ENABLE_CONTEXT_COMPACTION=true
CONTEXT_COMPACTION_MODEL='muse-glimmer.muse-glimmer-15-30b'
CONTEXT_COMPACTION_TOKEN_THRESHOLD=245760
CONTEXT_COMPACTION_TOKEN_CAP=245760
CONTEXT_COMPACTION_RETENTION_PERCENTAGE=40
```

OpenCode: provider block with `"apiKey": "{file:~/models/muse-glimmer-15-30b/state/api-key}"`,
`"context": 262144`, `"output": 8192` and `"reserved": 16384`.

---

## 11. Autostart

```bash
muse-glimmer-15-30b stop
PROFILE="$HOME/models/muse-glimmer-15-30b"
PLIST="$HOME/Library/LaunchAgents/com.local.muse-glimmer-15-30b.plist"
mkdir -p "$HOME/Library/LaunchAgents"
sed "s#__PROFILE_ROOT__#$PROFILE#" \
  "$PROFILE/com.local.muse-glimmer-15-30b.plist.template" > "$PLIST"
plutil -lint "$PLIST"
launchctl bootstrap "gui/$(id -u)" "$PLIST"
```

No `KeepAlive`: a crash does not restart the heavy model. Remove with `launchctl bootout` and
`rm`, which does not touch weights.

---

## 12. Rollback to 32K

Stop, set `sampling.max_context_window`, `sampling.max_context_window_policy` and the per-model
`max_context_window` to `32768` in `state/settings.json` and `state/model_settings.json`, run
`verify --quick`, then start. Adjust clients (`context: 32768`, `reserved: 8192`; WebUI
threshold/cap `24000`) before reopening use. Going back requires `262144` in all three fields and
the client values restored.

---

## 13. Update and removal

The bundle is a frozen profile: to update, install into another directory, verify, smoke, then
promote. Keep `state/settings.json`, `state/model_settings.json`, `state/api-key`,
`state/secret-key`, `state/auth-header`, `MODEL_REVISION`, `DRAFT_REVISION`, `SOURCE_MANIFEST.sha256`
and `dflash-draft/`. Weights, venv and cache are rebuildable.

Removal is deliberate: stop or bootout the agent, drop the `~/bin/muse-glimmer-15-30b` symlink,
remove client connections, then delete the profile directory.

---

## 14. Acceptance checklist

- [ ] `pip check` passes and both verifier modes pass;
- [ ] listener is `*:8088` and the LAN address answers;
- [ ] a request without Bearer is denied;
- [ ] `/v1/models` advertises `muse-glimmer-15-30b` with `max_model_len: 262144`;
- [ ] smoke returns content, `reasoning_content` is separated, and the log shows `kind=dflash2`
      with acceptance counts;
- [ ] the 5k/30k/60k canary retrieves the needle;
- [ ] clients use `prompt + output`, with compaction margin;
- [ ] the 32768 rollback was rehearsed before depending on 262144.

---

## 15. References

- Official base: <https://huggingface.co/meta-models/Muse-Glimmer-1.5-30B>
- Pinned checkpoint: <https://huggingface.co/mlx-community/Muse-Glimmer-1.5-30B-oQ4e/tree/a1db109ecb5c61a0d95db69aa093311d5c7a0165>
- Pinned DFlash-2 draft: <https://huggingface.co/kaisers/Muse-Glimmer-1.5-30B-DFlash2-MLX-4bit/tree/5cff2e6493d8983b9d8510efc8163f3bd4696238>
- oMLX `v0.8.7`: <https://github.com/jundot/omlx/releases/tag/v0.8.7>
- oMLX `v0.8.6rc1` (Qwen4 profile): <https://github.com/jundot/omlx/releases/tag/v0.8.6rc1>
