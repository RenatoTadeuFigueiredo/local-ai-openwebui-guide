# Nemotron Cascade 3 30B-A3B on M3 Max — an isolated oMLX profile

> **English** · [Português](../../pt-br/examples/nemotron-cascade-3-omlx/README.md)

**Reference date:** December 22, 2026
**Measured hardware:** MacBook Pro with Apple M3 Max, 40-core GPU and 128 GB of unified memory
**System/runtime:** macOS 15 or later, Python 3.12, oMLX `0.8.7`
**Local model:** `nemotron-cascade-3-30b`
**API:** `http://127.0.0.1:8089/v1`

This bundle installs `Nemotron-Labs-Cascade-3-30B-A3B` — NVIDIA's hybrid Mamba-2 + 128-expert MoE +
sparse GQA model with ~3B active parameters, 1M-token context and an agentic-coding post-training
recipe — together with a community depth-3 Multi-Token Prediction head, in its own directory, port
and verifier. Nothing in the existing profiles changes, including `qwen4-35b-omlx` on port 8087 and
`muse-glimmer-15-30b` on port 8088.

```text
MrKingLollipop/Nemotron-Labs-Cascade-3-30B-A3B-oQ4e-MTP
@ 4f6692d7dc506b2a839419c6937febe0c1b03c59
```

The checkpoint is a community `oQ4e` quantisation of `nvidia/Nemotron-Labs-Cascade-3-30B-A3B`
built by `dsif2012`, with a grafted and on-policy KL-distilled `mtp.*` head donated by
`NVIDIA-Nemotron-3.5-Lightning-30B-A3B`. Only the chosen revision and its files are authenticated
here; tensor-to-tensor equivalence with the official BF16 base is not proven.

---

## 1. Checkpoint and runtime

The trunk is a mixed 4/8-bit `oQ4e` build: 4-bit affine group-64 base for the routed experts, with
118 lifted 8-bit group-64 tensors (embeddings, all 23 Mamba mixers, all 6 attention layers, all 23
shared experts and `lm_head`), 763 indexed tensors across 5 shards, 18.87 GiB of weights. The fifth
shard (`model-00005`) carries 34 `mtp.*` tensors (0.70 GiB): an EAGLE-style fusion block plus a
128-expert ReLU² MoE block. The quantisation is imatrix-calibrated.

Architecture (`nemotron_h`): 52 layers in the pattern
`MEMEM*EMEMEM*EMEMEM*EMEMEM*EMEMEM*EMEMEMEM*EMEMEMEME` — 23 Mamba-2 layers, 23 MoE layers
(128 routed experts, 6 selected per token, 1 shared expert, ReLU², `routed_scaling_factor=2.5`) and
6 GQA attention layers (32 heads, 2 KV heads, `head_dim=128`). Hidden size 2688, vocab 131072,
`rope_theta=10000`, native context `1048576`, `eos_token_id=[2, 11]`. Only the 6 attention layers
hold a growing KV cache; the Mamba layers keep constant-size state, so long contexts stay cheap.

The runtime is oMLX `0.8.7` (released December 18, 2026), the same pinned wheel as the Muse profile.
It ships native `nemotron_h` MTP support (`omlx/patches/mlx_lm_mtp/nemotron_h_model.py` and
`nemotron_h_chain.py`) for depth-k drafting with theme rollback, and `mlx-lm 0.32.3.dev8` includes
the `nemotron_h` implementation. `trust_remote_code` stays `false`; the checkpoint's
`configuration_nemotron_h.py`/`modeling_nemotron_h.py` are for Transformers users, not executed by
the MLX path.

License: the upstream model card declares OpenMDW-1.1. The `oQ4e` repo metadata also says
`openmdw-1.1`, while the `oQ4e-MTP` derivative card metadata says NVIDIA Open Model License — check
both before redistribution. The derived weights are not published by NVIDIA.

---

## 2. Expected result

- pinned 18.87 GiB `oQ4e-MTP` checkpoint (`4f6692d`) with 34 embedded MTP tensors;
- isolated Python 3.12 venv with oMLX `0.8.7` and its exact dependency snapshot;
- an operating context of `262144` tokens (the checkpoint declares `1048576`), output capped at
  `8192`, `prompt + output <= context` enforced by the facade;
- native MTP enabled with adaptive maximum depth 3 (`mtp_enabled: true`,
  `mtp_adaptive_max_depth: 3`), no DFlash draft;
- concurrency of up to two requests with chunked prefill, 40 GB SSD prefix cache, private `HOME`,
  `HOME`-relative state;
- six inference/state routes behind Bearer, no admin/MCP/download routes;
- the listener binds `0.0.0.0:8089` so other machines on the LAN can use the API;
- outbound network denied by `sandbox-exec`.

### What is not included

- vision or audio: the checkpoint is text-only;
- the full 1M context: `262144` is the operating window, and `32768` remains the rollback profile;
- an external DFlash draft: the official `leventct/Nemotron-Labs-Cascade-3-30B-A3B-DFlash2` BF16
  drafter is packaged for ExLlamaV3/SGLang, not MLX; this bundle uses the embedded distilled MTP head;
- a grammar reasoning parser: `reasoning_parser` is null; reasoning is parsed from the template's
  `<think>...</think>` blocks by oMLX's generic parser;
- quality benchmarks, long-run stability, thermal behaviour.

### MTP and the position guard

The secure facade keeps the same speculative position/output guard used by the Qwen4 and Muse
profiles. The guard bounds adaptive draft depth by remaining output and context positions, checks
the MTP head cache offset, and disables the boundary-materialisation shortcut when it would append
an unadmitted token. The Nemotron `nemotron_h_chain` patch uses the same BatchGenerator chain
contract as Qwen3.5, so the guard applies unchanged. Sampling follows upstream guidance:
`temperature=1.0`, `top_p=0.95`, `top_k` disabled, `force_sampling=true` (so a client `temperature=0`
still samples), `preserve_thinking=true`, `cache_reasoning_output=true`.

---

## 3. Measured results

Recorded December 22, 2026 on the reference hardware with Qwen4 and Muse stopped (both were stopped
on user request before the install). These are single measurements from one machine, not a benchmark
campaign; the host also runs VMware Fusion VMs, which moved the balanced memory-guard ceiling between
39 and 46 GB during the session.

| Measurement | Result |
|---|---|
| Model discovery | 19.19 GB estimate; 18.92 GB actual loaded with MTP, 18.17 GB with MTP off |
| Process memory | 13.9 GiB resident at idle; balanced guard ceiling 39.3–45.8 GB dynamic |
| Smoke (`Diga OK`, `chat-fast`, 1 token) | `OK`, 16.9 tok/s reported (single short token) |
| Reasoning sanity (capital of Brazil, thinking on) | `A capital do Brasil é Brasília.`; 82 reasoning tokens at 68.1 tok/s; `reasoning_content` separated |
| Tool calling (`get_weather`, Recife) | `tool_calls` `get_weather{"city":"Recife"}`, `finish_reason=tool_calls`, via `qwen3_coder` |
| MTP acceptance, 128-token sampled (temp 1.0, seed 42, thinking off) | 35.9% accepted at depth 1, 1.38 tok/cycle; reasoning prompt reached 44.6%; adaptive controller stayed at `d1` on this prose |
| Decode, 1 request, MTP on (adaptive max 3) | 81.8 tok/s server; 74.4 tok/s effective wall (repeat 81.0 / 73.3) |
| Decode, 1 request, MTP off | 95.8 tok/s server; 85.1 tok/s effective wall (repeat 94.9 / 84.9) |
| Decode, 2 concurrent, MTP on | 73.2 tok/s per request server; 61.6 tok/s per request effective; 122.6 tok/s aggregate |
| Decode, 3 concurrent, MTP on | 73.2 tok/s per request server; 57.7 effective; 99.6 tok/s aggregate |
| Decode, 5 concurrent, MTP on | 73.2 tok/s per request server; 30.9 effective; 109.3 tok/s aggregate |
| Decode, 2 concurrent, MTP off | 73.2 tok/s per request server; 62.1 effective; 123.7 tok/s aggregate |
| Warm TTFT, 366-token prompt with 360 cached tokens | 0.10 s |
| Cold prefill, 366-token prompt | 1.5 s (~244 tok/s) |
| Memory guard at load | 19.19 GB of 39.3–45.8 GB dynamic balanced limit |

MTP was **slower** than the plain path for open prose on this machine (74–82 vs 85–96 tok/s at one
request): acceptance hovered at 35–45%, so the adaptive controller kept depth 1 and the verify
overhead outweighed the occasional bonus token. The creator's M5 Max card reports 121.1 tok/s with
MTP versus 112.6 without on coding prompts with 68% acceptance; the depth-3 head should pay off more
on predictable code than on free-form reasoning. MTP off is a supported configuration through the
`mtp_enabled` setting, but the verifier in this bundle expects the documented on state.

The 5-concurrent wall time includes cold-ish scheduling and EOS variance; per-request server decode
stayed flat at 73.2 tok/s while effective wall throughput dropped.

### Comparison with Qwen4-35B-A3B and Muse-Glimmer-1.5-30B on the same Mac

Qwen4 is a 35B MoE with 3B active parameters; Cascade 3 is a 31.6B hybrid Mamba-2/MoE with ~3B
active; Muse Glimmer is dense 29.6B. Qwen4's MTP bundle remains the fastest single-request profile
in open prose/code, Cascade 3 sits close to Qwen4 at concurrency 2 while using a much smaller
payload and staying text-only, and Muse Glimmer now runs under Splash 1.9.1 (the old oMLX 0.8.7
baseline is kept in the [oMLX bundle](../muse-glimmer-15-30b-omlx/README.md) and in the note below).

| Measurement | Nemotron Cascade 3 | Qwen4-35B-A3B | Muse Glimmer 1.5 (Splash) |
|---|---:|---:|---:|
| 1 request, decode | 81.8 tok/s server (MTP on) / 95.8 (off) | 111.3 tok/s server (MTP on) / 98.2 (off) | 29–43 tok/s effective prose/code; 114–132 JSON (low effort) |
| 2 concurrent, per request | 73.2 tok/s | 65.3 tok/s (MTP off) | 36.8 tok/s effective (serialized; ~29 tok/s wall aggregate) |
| 5 concurrent, per request | 73.2 tok/s | 38.3 tok/s (MTP off) | 35.9 tok/s effective avg (serialized; ~28 tok/s wall aggregate) |
| Aggregate, 2 concurrent | 122.6 tok/s | 129.9 tok/s | ~29 tok/s wall |
| Aggregate, 5 concurrent | 109.3 tok/s | 185.8 tok/s | ~28 tok/s wall |
| Payload | 18.87 GiB | 32.8 GiB | 19.15 GiB total (15.6 GiB text loaded; vision skipped) + 1.7 GB INT4 draft |
| Context KV at 262144 | ~0.4 GB at 66K (6 attention layers, 2 KV heads) | 20B n-gram table dominates | ~1.8 GB INT8 (13 global layers, 2 KV heads; sliding layers BF16) |
| Context | 1M native, 262144 operational | 262144 | 1M native, 262144 operational |

**Quantisation is not identical.** All three use the `oQ4e` family — a 4-bit affine group-64 base
with selected tensors lifted to higher bits — but the lift mixes and effective precision differ:
Qwen4 4.96 bits/weight (753 lifted tensors: 4/32, 6/64, 8/64, 8/128), Nemotron Cascade 3
~5.13 bits/weight (118 tensors lifted to 8/64, imatrix-calibrated community quant), Muse Glimmer
5.52 bits/weight (103 tensors lifted: 98 at 5/64, 5 at 6/64, community `mlx-community` oQ4e).
Muse also keeps an unloaded BF16 vision tower on disk and a separate INT4 DFlash2 draft. The
decode gap is driven mainly by architecture (dense 29.6B reads every weight per token versus
~3B active for the two MoEs), not by the bit differences.

Vendor benchmarks from the NVIDIA model card (self-reported, not reproduced here): SWE Verified
75.7, Terminal-Bench 2.1 85.3, DeepSWE v1.1 55.4, NL2Repo 55.6, AIME26 93.8, LiveCodeBench v6 84.2,
GPQA-Diamond 84.8, HLE (no tool) 15.4. Against Qwen4 in the same table, Cascade 3 trails DeepSWE
(55.4 vs 61.8) and Terminal-Bench 4.1 (18.5 vs 21.2), leads NL2Repo (55.6 vs 51.7), and is 0.4 behind on
Terminal-Bench 2.1 (85.3 vs 85.7). Against Muse, AIME26 is 93.8 vs 94.7.

Not measured: long-context canaries, 1M context, quality evals, thermal behaviour, multi-turn
prefix-cache exactness. Tool calling, reasoning separation, router Anthropic API (non-stream,
stream, `tool_use`, `thinking`) and LAN access were verified live.

### Context-size scaling (December 22, 2026)

Same profile, MTP on, `enable_thinking=true`, needle placed at ~50% of a repeated filler prompt.
The prompt was sent through the normal chat route; `cached` is the SSD/prefix-cache reuse from the
previous size run (the filler prefix was shared). All requests returned HTTP 200.

| Prompt size | Prompt tokens | Cached | Prefill (uncached) | Prefill rate | Decode | Needle |
|---|---:|---:|---:|---:|---:|---|
| Small ~30k (cold) | 30,004 | 0 | 36.9 s | 812 tok/s | 44.5 tok/s (10-token run) | missed with thinking off; with thinking on at 27–30k found in `reasoning_content` |
| Small ~30k (warm cache) | 30,003 | 29,998 | 0.08 s | 60.6 tok/s prompt-reported | 83.6 tok/s (256 tokens) | found in `reasoning_content`; output hit `max_tokens` before visible answer |
| Medium ~120k | 120,006 | 26,624 (22%) | 197.7 s | 472 tok/s | 39.0 tok/s (256 tokens) | found in `reasoning_content`; output hit `max_tokens` before visible answer |
| Large ~260k | 259,998 | 59,392 (23%) | 648.6 s (10.8 min) | 309 tok/s | 33.5 tok/s (180 tokens) | found in both `reasoning_content` and `content` (`NEMOTRON_CASCADE-4417-SIGMA`) |

Prefill slows as the un-cached token count grows (812 → 472 → 309 tok/s, roughly 2.6x from 30k to
260k) and decode at long context falls from ~82 tok/s at 30k to 39 tok/s at 120k and 33.5 tok/s at
260k while the Mamba state stays constant and only the 6 attention layers grow their KV cache. A
fully cold 120k/260k request at these rates would take roughly 4.2 min / 14 min; the measured
times above reused a 22–23% prefix from earlier runs. Memory: 19.19 GB model memory reported by
oMLX, `phys_footprint_peak` 25 GB, balanced guard ceiling 72.7–75.5 GB; the SSD prefix cache grew
to 11 GB (19 files). A 256-token output cap spent entirely in thinking prevented the final visible
answer at 30k warm and 120k; at 260k the answer finished in 180 tokens. Needle retrieval at 30k with
thinking disabled and a 10-token cap failed ("Não há códigos secretos em sua mensagem."), so thinking
improved retrieval in this probe.


### Cross-model context scaling (December 22, 2026; Muse re-measured December 23, 2026)

Same probe script, prompt construction, needle placement, `temperature=1.0`, `top_p=0.95`,
`max_tokens=256`, thinking enabled, one request at a time, each profile's SSD cache cleared before
its run. Each model tokenized the prompt with its own tokenizer to the same nominal target. The
120k and 260k runs reused a shared filler prefix from the preceding size (10–23% cached) for all
three models; prefill rates are reported over un-cached tokens. Muse rows now use Splash 1.9.1 on
the same `oQ4e` checkpoint with Meta's packed INT4 DFlash2 assistant; the former oMLX 0.8.7 Muse
baseline is in the footnote below.

| Size | Model | Prompt tokens | Cached/reused | Prefill | Prefill tok/s | Decode tok/s | Wall | Needle |
|---|---|---:|---:|---:|---:|---:|---:|---|
| 30k | Qwen4-35B-A3B | 30,015 | 0 | 21.9 s | 1,374 | 81.2 | 23.3 s | content + reasoning |
| 30k | Nemotron Cascade 3 | 30,003 | 0 | 32.1 s | 934 | 69.1 | 35.9 s | reasoning (thinking cap) |
| 30k | Muse Glimmer 1.5 (Splash) | 30,133 | 128 (0%) | 80.3 s | 374 | 46.3 | 85.8 s | reasoning (thinking cap) |
| 120k | Qwen4-35B-A3B | 120,015 | 12,288 (10%) | 85.8 s | 1,256 | 71.8 | 87.4 s | content + reasoning |
| 120k | Nemotron Cascade 3 | 120,006 | 14,336 (12%) | 190.5 s | 555 | 44.1 | 196.4 s | reasoning (thinking cap) |
| 120k | Muse Glimmer 1.5 (Splash) | 120,136 | 14,976 (12%) | 558.7 s | 188 | 33.8 | 566.3 s | reasoning (thinking cap) |
| 260k | Qwen4-35B-A3B | 260,019 | 57,344 (22%) | 216.0 s | 938 | 44.7 | 218.9 s | content + reasoning |
| 260k | Nemotron Cascade 3 | 259,998 | 59,392 (23%) | 660.2 s | 304 | 32.7 | 665.9 s | content + reasoning |
| 260k | Muse Glimmer 1.5 (Splash) | 260,147 | 44,992 (17%) | 1,586.9 s | 136 | 19.9 | 1,599.9 s | reasoning (thinking cap) |

Legend:

- **Size** — nominal prompt size bucket (30k, 120k or 260k tokens); each model tokenized the same
  filler text with its own tokenizer.
- **Model** — local profile measured; Qwen4 with MTP off, Nemotron with embedded MTP on, Muse with
  Splash 1.9.1 + DFlash2 INT4 + ANE FFN split.
- **Prompt tokens** — actual prompt token count reported by the server for that request.
- **Cached/reused** — prefix-cache tokens reused from an earlier request; percentage is of prompt
  tokens. For Muse Splash this is KV matched (`reuse_end_tokens`); its state-level
  `cached_tokens` was 128 at 30k and 15,104 at 120k/260k, while KV dedup reused 14,976/44,992.
- **Prefill** — time from request start to first generated token (Splash `own prefill`; oMLX
  `prompt_eval_duration`), over un-cached tokens.
- **Prefill tok/s** — uncached prompt tokens evaluated per second of prefill time
  (`(prompt - reused) / prefill`).
- **Decode tok/s** — generated tokens per second during decode, over the 102–256 tokens produced.
- **Wall** — total request wall time, including prefill, decode and stream overhead.
- **Needle** — whether the secret code placed near the middle of the prompt appeared in the model's
  visible `content`, in `reasoning_content`, or both; "thinking cap" means the 256-token output limit
  ended inside reasoning before a visible answer was emitted.

*Former oMLX 0.8.7 Muse baseline:* 30k 189.9 s prefill / 159 tok/s / 15.3 decode / 204.8 s wall;
120k 812.2 s / 130 / 15.9 / 828.4 s; 260k 2,122.1 s / 95 / 13.5 / 2,141.3 s (KV reused 128 /
14,336 / 59,392). Splash improves Muse 2.36×/1.45×/1.34× in prefill and 3.0×/2.1×/1.5× in decode
at 30k/120k/260k.

Profiles as configured during the run: Qwen4 two-session profile with MTP off (34.44 GB reported,
guard ceiling 51–58 GB), Nemotron Cascade 3 with embedded MTP on (19.19 GB, guard 68–69 GB), Muse
Glimmer under Splash 1.9.1 with DFlash2 INT4, INT8 KV, BF16 activations and ANE FFN split (19.9 GB
actual, 20.1 GB peak, 113.1 GB automatic Metal ceiling; 4 request lanes). Wall times include the
102–256 generated tokens; Qwen4 finished visible answers in 102–119 tokens, Nemotron used 180–256
mostly reasoning tokens, Muse 226–256 mostly reasoning tokens. Time to first token is the prefill
column.

At 260k a real request waits ~3.6 min on Qwen4, ~11 min on Nemotron and ~26.5 min on Muse (Splash;
was ~35 min under oMLX); Qwen4 is 2.2–3.1× faster to first token than Nemotron and 3.7–7.3× faster
than Muse (Splash), while Nemotron is 2.4–2.9× faster than Muse (Splash). Qwen4 and Nemotron decode
at 33–81 tok/s at long context; Muse is dense and decodes at 46/34/20 tok/s at 30k/120k/260k under
Splash (was 13–16 tok/s). All three retrieved the needle at 260k; only Qwen4 and Nemotron also
finished the visible answer within 256 tokens.


### Three concurrent requests (December 22, 2026; Muse re-measured December 23, 2026)

Qwen4 and Nemotron configure `max_concurrent_requests: 2`, so a third simultaneous request waits in
the scheduler queue. Muse Splash allows 4 request lanes, but its scheduler still prefills one
request at a time for throughput, so requests queue in prefill steps as well. Measured with three
cold prompts (~24k–27k tokens each, distinct nonces, thinking enabled, `max_tokens=64`) submitted
at once:

| Model | Prompt tokens each | TTFT req 1 / 2 / 3 | All 3 finished | Single cold TTFT at same size | Total scaling |
|---|---:|---:|---:|---:|---:|
| Qwen4-35B-A3B | 25,795 | 39.5 s / 39.6 s / 59.5 s | 60.3 s | ~18.8 s | 3.2× |
| Nemotron Cascade 3 | 27,180 | 43.7 s / 46.5 s / 71.4 s | 72.2 s | ~29.1 s | 2.5× |
| Muse Glimmer 1.5 (Splash) | 23,688 | 69.9 s / 153.9 s / 248.0 s | 249.3 s | ~70 s | 3.6× |
| *Muse Glimmer 1.5 (oMLX, old)* | *24,752* | *297.3 s / 297.3 s / 459.4 s* | *462.8 s* | *~156 s* | *3.0×* |

For Qwen4 and Nemotron the first two requests share the GPU and finish at roughly 2× the
single-request prefill time; the third waits for a slot and finishes at roughly 3×. Splash serializes
Muse prefill in ~70–82 s per request, with decode overlapping the next prefill; all three finish in
249.3 s, 1.86× faster than the old oMLX Muse total. Decode speed also drops while two requests share
the decode batches on Qwen4/Nemotron (server decode during the pair was 26.6–64.9 tok/s on Qwen4
and 16.9 tok/s on Nemotron, rising back once the third ran alone); the three Splash Muse requests
finished at 51.3 / 33.5 / 50.4 tok/s, well above the old oMLX Muse pair rate of 6.4–6.7 tok/s.

Projected all-three-finish time at 120k and 260k, using the measured scaling factors and full-cold
single-request prefill at the measured uncached rates (no shared-prefix cache between the three):

| Model | 30k | 120k | 260k |
|---|---:|---:|---:|
| Qwen4-35B-A3B | ~70 s | ~5.1 min | ~14.8 min |
| Nemotron Cascade 3 | ~80 s | ~9.0 min | ~35.7 min |
| Muse Glimmer 1.5 (Splash) | ~5.2 min | ~28 min | ~80 min |
| *Muse Glimmer 1.5 (oMLX, old)* | *~9.5 min* | *~46 min* | *~2 h 18 min* |

Raising `max_concurrent_requests` to 3 on Qwen4/Nemotron would start all three together, but each
of the first two would then wait ~3× single instead of ~2×; total wall time is roughly unchanged
because the GPU prefill work is the same. The 2-slot policy keeps two requests at better latency
and queues the third. Splash already has 4 lanes and still serializes Muse prefill for throughput;
its gain comes from faster prefill, not parallel long prefills.


### Router and Claude Code

The local Claude Code router recognizes `nemotron*` and forwards to `http://127.0.0.1:8089` with
model `nemotron-cascade-3-30b` and the key from `~/models/nemotron-cascade-3/state/api-key`; no
`reasoning_effort` is sent (the template uses `enable_thinking`). The Claude Code model picker has
the entry "Nemotron Cascade 3 30B (local)" in `~/.claude-pessoal/settings.json`. Restart Claude Code
to load the new picker option.`

---

## 4. Capacity and disk

The balanced memory guard rejects before the system swaps (the safe tier dynamic ceiling drops below the 19.19 GB model while other apps hold memory). Weights are 18.87 GiB. At `262144`
tokens only 6 of 52 layers have KV attention with 2 KV heads; a 66K-token KV cache was reported at
about 0.38 GB on M5 Max. The exceed path is the Mamba state (constant per sequence) and the SSD
prefix cache.

The installer requires **75 GiB free**: checkpoint ~21 GiB, runtime ~1.5 GiB, cache up to 40 GB and
operating margin.

---

## 5. Prerequisites

Use the normal user that will run MLX/Metal. Do not use `sudo`.

```bash
sw_vers
system_profiler SPHardwareDataType SPDisplaysDataType | head -20
df -h "$HOME"
lsof -nP -iTCP:8089 -sTCP:LISTEN    # must be empty
brew install python@3.12            # if python3.12 is absent
```

The installer re-runs the gate (Apple Silicon, 32 GB or more, macOS 15+, `python3.12`, free port,
unloaded LaunchAgent, free disk) and fails closed.

---

## 6. Install

```bash
cd examples/nemotron-cascade-3-omlx
./install.sh                                     # default target: ~/models/nemotron-cascade-3
./install.sh --target /Volumes/fast/models/nemotron-cascade-3
./install.sh --skip-download                     # restore over existing model/
```

The script downloads the pinned wheel, verifies its SHA-256, builds the venv from
`requirements-runtime.txt`, installs the wheel with `--no-deps`, downloads the pinned checkpoint,
renders owner-only state files, links the model alias and runs the full verifier.

Expected tail:

```text
Install validated.
Profile: .../models/nemotron-cascade-3
Model:   nemotron-cascade-3-30b
API:     http://127.0.0.1:8089/v1
```

Full verification re-reads and hashes ~19 GB; expect about half a minute on the reference machine.

---

## 7. Verification

```bash
PROFILE="$HOME/models/nemotron-cascade-3"
"$PROFILE/nemotron-cascade-3-30b" verify            # full cryptographic
"$PROFILE/nemotron-cascade-3-30b" verify --quick    # structural, used on every start
"$PROFILE/runtime/venv/bin/python" -m pip check
```

`--quick` checks versions, structure, sizes, configuration, isolation, routes and guard regressions
without re-reading the shards.

---

## 8. First start and smoke

```bash
nemotron-cascade-3-30b start
nemotron-cascade-3-30b status
nemotron-cascade-3-30b chat "Responda somente com a palavra OK."
nemotron-cascade-3-30b chat-fast "Responda somente com a palavra OK."
```

Confirm the bind and the advertised model:

```bash
curl -s http://127.0.0.1:8089/v1/models \
  -H "@$HOME/models/nemotron-cascade-3/state/auth-header" | python3 -m json.tool
lsof -nP -iTCP:8089 -sTCP:LISTEN
```

The advertised context is `262144`; the logs should report the `nemotron_h` MTP chain patch when
the model loads. `chat` leaves thinking enabled; `chat-fast` disables it
(`chat_template_kwargs.enable_thinking=false`).

### Access from another machine

```bash
KEY="$(cat ~/models/nemotron-cascade-3/state/api-key)"
curl -s http://192.168.2.148:8089/v1/models -H "Authorization: Bearer $KEY"
```

The profile binds `0.0.0.0:8089`; the sandbox denies outbound sockets only.

### Per-guest sub keys

`state/settings.json` starts with `auth.sub_keys: []`. Add named sub keys (hash-only) for guests
and keep the owner key in `state/api-key`, as documented in the Qwen4 and Muse bundles.

### Long-context canary

```bash
"$PROFILE/runtime/venv/bin/python" "$PROFILE/context-canary.py"
```

Writes `context-canary-results.json` next to the script.

---

## 9. Daily operation

```bash
nemotron-cascade-3-30b start | stop | restart | status
nemotron-cascade-3-30b logs              # server log
nemotron-cascade-3-30b launcher-logs     # bootstrap/launcher log
nemotron-cascade-3-30b url               # http://127.0.0.1:8089/v1
```

---

## 10. Open WebUI and OpenCode

```bash
"$PROFILE/runtime/venv/bin/python" "$PROFILE/wire-open-webui.py"
```

This registers `http://127.0.0.1:8089/v1` as an OpenAI-compatible connection with prefix
`nemotron-cascade`, creates the model row `nemotron-cascade.nemotron-cascade-3-30b`, and adds the
wildcard read grant. Restart Open WebUI afterwards. For any OpenAI-compatible client use
`http://127.0.0.1:8089/v1` with model `nemotron-cascade-3-30b` and the key from `state/api-key`.

---

## 11. Autostart

```bash
sed "s|__PROFILE_ROOT__|$PROFILE|g" \
  "$PROFILE/com.local.nemotron-cascade-3.plist.template" \
  > "$HOME/Library/LaunchAgents/com.local.nemotron-cascade-3.plist"
launchctl bootstrap "gui/$(id -u)" "$HOME/Library/LaunchAgents/com.local.nemotron-cascade-3.plist"
```

Unload with `launchctl bootout "gui/$(id -u)/com.local.nemotron-cascade-3"`.

---

## 12. Rollback to 32K

Edit both `state/settings.json` (`sampling.max_context_window` and
`sampling.max_context_window_policy`) and `state/model_settings.json` (`max_context_window`) to
`32768`, keep the 40 GB or 20 GB SSD cache, restart, and run `verify --quick`. The verifier accepts
`32768` or `262144` and requires the 40 GB cache policy at `262144`.

---

## 13. Update and removal

To update, install into a new `--target` and switch the symlink after verification; never repair a
live bundle in place. To remove, stop the profile, boot out the LaunchAgent if installed, and delete
the target directory (and `~/bin/nemotron-cascade-3-30b`). No shared state is touched.

---

## 14. Acceptance checklist

- [ ] `verify` passes full cryptographic mode;
- [ ] `verify --quick` passes on start;
- [ ] `/health` returns 200 and `/v1/models` advertises `nemotron-cascade-3-30b` with `262144`;
- [ ] unauthenticated `/v1/chat/completions` returns 401;
- [ ] LAN `192.168.2.148:8089` returns 200 with the owner key;
- [ ] reasoning appears in `reasoning_content`, not in `content`;
- [ ] tool calling returns a `tool_use` block through an OpenAI/Anthropic wrapper;
- [ ] MTP acceptance and decode speed recorded in section 3;
- [ ] Qwen4 (`8087`) and Muse (`8088`) profiles still start unchanged.

---

## 15. References

- Model card: <https://huggingface.co/nvidia/Nemotron-Labs-Cascade-3-30B-A3B>
- oQ4e trunk: <https://huggingface.co/dsif2012/Nemotron-Labs-Cascade-3-30B-A3B-oQ4e>
- oQ4e-MTP checkpoint used here: <https://huggingface.co/MrKingLollipop/Nemotron-Labs-Cascade-3-30B-A3B-oQ4e-MTP>
- Official DFlash2 BF16 drafter (ExLlamaV3/SGLang): <https://huggingface.co/leventct/Nemotron-Labs-Cascade-3-30B-A3B-DFlash2>
- oMLX: <https://github.com/jundot/omlx>
