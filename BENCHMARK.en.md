# Benchmark

[![简体中文](docs/tabs/zh.svg)](BENCHMARK.md) [![English](docs/tabs/en-current.svg)](BENCHMARK.en.md)

[**Online docs · Switch languages in place ↗**](https://shackles259.github.io/DeepSeek-V4.1-Flash-AMD/#en/benchmarks) · [Overview](README.en.md) · [AMD GPUs](AMD.en.md) · [Release notes](RELEASE.en.md) · [Third-party notices](THIRD_PARTY_NOTICES.en.md)

## Reference settings

All builds use the [same Project Maya 1.2.35 commit](https://github.com/mw00/project-maya/tree/51748ca0ee993e970e7dd15f06bbac624531e102), HIP Release options and [ggml dependency](GGML_REV). Stock retains upstream acceleration. The gains measure complete configurations. They do not isolate the contribution of an individual kernel.

| Setting | Stock | Dynamic | Static |
|---|---|---|---|
| Build | `stock` | `dynamic` | `service` |
| Patches | None | [Kernels](patches/service.patch) + [Cache](patches/dynamic.patch) | [Kernels](patches/service.patch) |
| Profile | Shipped seed | [Mixed calibration](tools/mixed.py) | [Fiction](profiles/novel.csv) or [code](profiles/code.csv) |
| Cache swaps | On | On | Off |
| CPU workers | Auto (32) | Auto (32) | 32 |
| Reserve (MiB) | 3,072 | 2,304 + 384 | 2,048 + 384 |
| Step and cumulative | 0.50 / 0.50 | Adaptive | [Presets](profiles/index.json) |

**Shared settings** One W6800, Maya-M, DSpark XS2 on, 262,144-token ceiling and one request at a time. Each run uses an isolated pack with no personal profile, VRAM history or PCIe timing file. All use the same chat template with thinking disabled. Inputs range from 46 to 107 tokens. Maya’s `cold=1` reads each prompt from the start. The installer’s speed calibration is skipped.

Stock timed out in the HC startup check with driver defaults on this host. All measured runs use the same queue limit and SDMA settings from the [Maya AMD guide](https://github.com/mw00/project-maya/blob/51748ca0ee993e970e7dd15f06bbac624531e102/docs/AMD_MAYA.md). Use `--driver-defaults` to omit the overrides on both engines.

Fiction uses temperature 0.7, top-p 0.8, top-k 20 and presence penalty 1.5. Code uses 0.2, 0.95, 40 and 0 respectively.

## Adaptive cache and kernels

The `--mixed` configuration stays loaded across 15 fiction requests followed by 15 code requests. The second group inherits the expert cache. Stock starts from its shipped seed in a separate run per task. Each group excludes one warm-up, including the first request after switching. Request order affects cache hits.

1. [Initialization](tools/mixed.py) converts per-layer ranks into comparable weights. Both calibration tables contribute equally. The draft blocks have 102, 84 and 40 slots.
2. [Runtime](patches/dynamic.patch) examines main-model routing after roughly 6 generated tokens and again at 32 if inconclusive. No task label is passed. Clear fiction and code patterns select 0.42 / 0.36 and 0.56 / 0.51 respectively. Ambiguous requests keep 0.50 / 0.50. Explicit request thresholds take precedence.
3. Two background workers bring experts into VRAM. Fiction limits outstanding transfers to 10 and considers replacements every window, giving hot experts priority for 80 windows after switching. Code allows 32 transfers, accelerates promotions for 48 windows after switching and then considers replacements every fourth window. Unclassified requests retain per-window nominations. Each pass rotates the starting layer. Heat updates and completed copies are processed every window.

These totals span one dynamic process, including two warm-ups, 28 scored requests and 8 follow-up checks. The router selected fiction 18 times and code 20 times with 4 changes. Only the 14 scored requests per workload contribute to speed.

| Scope | Markov | Verify | Joint head | NUMA batches | Swaps |
|---|---:|---:|---:|---:|---:|
| Full process | 6,472 | 2,079 | 1,146 | 99,777 | 9,652 |

Joint projection runs only for eligible draft lengths, confidence and output formats. The dual-socket path needs compatible thread pools and 1–12 CPU experts per batch. Other batches use Maya’s scheduler.

Static profiles contain 40 × 384 main counters plus three draft rows with 128 active columns each. `configure.py` validates the shape and SHA-256 before writing little-endian uint32 values. Both static presets use read-only profiles. The static code preset also enables `--repeatable` and `MAYA_DS4_LAST_WINDOW=1`.

## Data and calculation

Each workload uses one measured stock reference. The published dynamic comparisons reuse the stock rows from the static benchmark. The summary checks the original CSV hash, stock executable hash, settings and every stock row. Local reproduction runs both stock and the selected preset afresh.

| Task | Preset | Stock tokens / decode s | Preset tokens / decode s | Identical outputs | Files |
|---|---|---:|---:|---:|---|
| Fiction | `dynamic` | 1,856 / 74.7486 | 1,856 / 65.7856 | 0 / 14 | [CSV](results/dynamic/novel.csv) · [JSON](results/dynamic/novel.json) |
| Fiction | `novel` | 1,856 / 74.7486 | 1,856 / 60.0436 | 0 / 14 | [CSV](results/novel.csv) · [JSON](results/novel.json) |
| Code | `dynamic` | 2,368 / 74.7247 | 2,368 / 63.8166 | 1 / 14 | [CSV](results/dynamic/code.csv) · [JSON](results/dynamic/code.json) |
| Code | `code` | 2,368 / 74.7247 | 2,368 / 57.0984 | 0 / 14 | [CSV](results/code.csv) · [JSON](results/code.json) |

[Fiction prompts](benchmarks/novel.json) · [Code prompts](benchmarks/code.json)

The first `warm` request per engine is excluded. All seven prompts and two seeds per prompt count. Decode throughput is `1000 × Σtokens / Σdecode_ms`. Gain is `100 × (preset rate / stock rate − 1)%` using unrounded values. Local throughput with prompt processing is `Σtokens / Σwall_s` and excludes model loading, gaps and network latency.

Token hashes use SHA-256 of little-endian int32 IDs. Output sequences can differ with matching seeds. Short-prompt speed does not measure long-context performance or answer quality. HIP logged a `SharedSignalPool` warning when each stock process shut down after timing. Both exited with status 0 and released VRAM.

The `patch_sha256` and `dynamic_patch_sha256` fields identify the distributed patches. The corresponding `measured_*` fields identify the patches used for the measured binaries. Only patch titles and diagnostic text changed. The binary hashes and per-request timings come from the original runs.

<a id="wall"></a>

## Throughput including prompt processing

The same 14 scored requests per workload are measured in tok/s using local elapsed time including prompt processing and decode. Model loading, gaps and network time are excluded.

| Task | Stock | Mixed | Static |
|---|---:|---:|---:|
| Fiction | 21.40 | 24.03 | 26.55 |
| Code | 25.44 | 28.78 | 31.73 |

A fixed output limit can cut off a response. Output ID matches report token sequence identity. Evaluate complete responses separately on the target task.

**Prompt processing and routing** · These figures exclude warm-up. Inputs were only 46–107 tokens. Input throughput uses `1000 × Σinput tokens / Σprompt_ms` and includes fixed overhead on short prompts. The benchmark did not separately record time to first token (TTFT) at the client. Prompt time alone cannot supply TTFT.

| Task | Preset | Mean prompt ms | Input tok/s | Drafts accepted | Expert VRAM hits | Min free MiB |
|---|---|---:|---:|---:|---:|---:|
| Fiction | Stock | 854.3 | 64.4 | 65.39% | 76.18% | 1,341.1 |
| Fiction | Mixed | 818.0 | 67.2 | 62.47% | 81.86% | 865.7 |
| Fiction | Static | 704.6 | 78.1 | 57.68% | 81.27% | 472.6 |
| Code | Stock | 1,311.6 | 51.5 | 83.26% | 60.43% | 1,106.4 |
| Code | Mixed | 1,317.5 | 51.3 | 85.37% | 65.39% | 868.8 |
| Code | Static | 1,252.4 | 54.0 | 85.45% | 65.08% | 644.0 |

Draft acceptance is `Σkept / Σoffered`. Expert VRAM hit rate is `Σhits / Σlookups`. Presets can change the number and content of proposed drafts. On fiction, static acceptance fell from 65.39% to 57.68% while decode speed rose from 24.83 to 30.91 tok/s. Acceptance alone cannot explain the speedup or establish answer quality. Free VRAM is the lowest device-wide reading over 14 requests. Sampling every 140 ms can miss brief peaks.

<a id="quality"></a>

## Tuning, quality and attribution

**Some test prompts informed tuning.** Each workload has seven distinct test prompts with two seeds each. For the base profiles we used eight separate calibration prompts per workload, generating 240 tokens each. We normalized counts per layer and compared 66 settings by leave-one-out coverage. The power mean exponent and prior weight were 0.55 and 20% for fiction, 0.85 and 10% for code. Code reranking retained the top 1,493 trunk experts and blended 88% prior with 12% new code data. Draft slot targets were ≥ 99.8% mean coverage and ≥ 99.2% in the worst calibration fold. These targets apply only to calibration.

Threshold screening began on calibration prompts. Some published test prompts also informed final selection. Mixed uses both profiles as priors. The final comparison has no independent holdout. A fixed expert set could slow down on Go, Rust or long narrative prose without dialogue. Compare with stock on fresh examples of your own workload before choosing a preset.

**Sensitivity to individual prompts** · Pool both seeds for each prompt and divide total output tokens by total decode time for each arm. Then omit one prompt with both seeds from both arms and recompute the overall gain across the six remaining prompts. The last column shows the extremes of seven recalculations. This describes sensitivity in the existing trace. It neither replays cache state nor estimates a confidence interval.

| Task | Preset | Prompts faster than stock | Individual gains | Overall gain with one prompt omitted |
|---|---|---:|---:|---:|
| Fiction | Mixed | 7/7 | +2.44% to +21.16% | +11.46% to +15.40% |
| Fiction | Static | 7/7 | +14.84% to +46.27% | +21.62% to +26.77% |
| Code | Mixed | 7/7 | +2.44% to +38.96% | +14.39% to +21.41% |
| Code | Static | 7/7 | +14.18% to +50.18% | +28.39% to +34.99% |

The static preset did not win every prompt. On the stalled elevator story, stock, mixed and static reached 24.59, 29.74 and 29.00 tok/s respectively. On code, the overall +17.09% mixed gain hides a spread from +2.44% on Python LRU to +38.96% on the TypeScript task pool.

**Full-answer spot checks** · The speed runs cap output length. A separate check started fresh processes with the same measured stock and mixed binaries. Both received 16 requests in the same order with matched input, seed, sampling settings and output limit. The table covers 15 pairs. One additional ferry story received qualitative review only. The raw answers and check harness are outside the public bundle.

| Check | Stock Maya | Mixed |
|---|---:|---:|
| Functional code tests, one generation per task | 5/5 | 5/5 |
| Watch repair story, exact standalone final sentence across five seeds | 2/5 | 2/5 |
| Ticket story, clear evidence of next-day issuance across five seeds | 2/5 | 4/5 |

Code tasks covered Python interval merging, SQLite aggregation, C++20 topological sorting, a Python LRU with expiry and Python pagination. LRU checks adapted to two APIs and included zero capacity. They excluded zero TTL, which the prompt left unspecified and the two implementations handled differently. Fiction checks cover specific constraints only. Standard pass@1, perplexity, output distribution tests and comparable static quality checks are missing. Quality preservation remains unproven.

**Attribution** · The +17.09% mixed code gain is for the entire configuration relative to stock. Existing runs cannot isolate AVX2, NUMA scheduling, expert placement, joint verification, batched projection or thresholds. Dispatch counts do not measure time saved. A controlled ablation would change one factor per run while holding weights, reserve, prompt order, seeds and starting cache fixed. Alternate control and experimental runs and check both complete answers and throughput. Components may interact.

<a id="switching"></a>

## Switching and cache history

The [mixed code trace](results/dynamic/code.csv) starts with these four requests after fiction. The headline rate of 37.11 tok/s excludes the first warm-up.

| Request after switch | Expert VRAM hits | Decode tok/s |
|---|---:|---:|
| 1 · Warm-up | 20.3% | 22.89 |
| 2 | 58.7% | 28.24 |
| 3 | 70.6% | 41.47 |
| 4 | 69.9% | 45.34 |

Inputs differ across these requests, so they cannot establish a convergence time. `cold=1` disables prompt prefix reuse only. The running process retains expert heat. Reusing the same `--out` with the [service configuration](tools/mixed.py) also preserves writable `mixed-*.bin` counts. The benchmark initializes an isolated profile and does not measure long-term drift.

**Open tests** · Compare both stock and mixed on fiction → code, code → fiction, repeated alternation and a return after a prolonged single workload. For each order, compare a fresh process and empty `--out`, a warm process, and a restart with the saved profile. Run identical probes after each switch, keep the first request, and log per-request TTFT, decode throughput, hit rate and swaps.

<a id="memory"></a>

## Storage, memory and context length

| Files or tensors | Size | Placement during the run |
|---|---:|---|
| Six Maya-M shards + DSpark XS2 | 333.25 + 4.25 GB ≈ 314.32 GiB | Total of seven files |
| Of which, two Engram tables | 150.21 GiB | `Q6_K` tensors in shards 5 and 6, read and cached by row |
| Remaining file contents | 164.11 GiB | Other weights and metadata. Process memory usage differs. |

The `.engram.embed.weight` tensors in layers 1 and 14 (zero-based) total 161,284,798,500 bytes and remain in the GGUF files. [Maya's row cache and reader](https://github.com/mw00/project-maya/blob/51748ca0ee993e970e7dd15f06bbac624531e102/src/ds4/ds4_model.cu#L2373) let the model run with 247 GiB of host RAM.

The mixed startup log reports 13,928 CPU experts (147.4 GB) copied into RAM across two NUMA nodes. The GPU held 1,816 experts (19.37 GB) and 9.18 GB of other weights. Context, buffers and the driver need additional memory. The `2,304 + 384 MiB` reserve applies during placement. Free VRAM changes during inference.

The measured host stored the weights on an ONDA-M2N-1000GT NVMe drive with ext4. We have no minimum disk bandwidth measurement or cross-drive latency comparison. The 262,144-token setting is a context ceiling. Long-context performance remains unmeasured. At 32K, 128K and near 262K total tokens, leave space for output and report cold and warm prompt throughput, TTFT, decode speed, minimum free VRAM and disk reads separately. Short prompts cannot predict these results.

**Toolchain and upstream changes** · We measured Ubuntu's ROCm 7.1 packages with Clang 21. The [alternate paths](AMD.en.md#toolchain) for `/opt/rocm` have no equivalent full-model comparison yet. Source revisions are pinned by [MAYA_REV](MAYA_REV) and [GGML_REV](GGML_REV). Before upgrading, check for equivalent upstream changes, confirm that patches apply in a clean tree, rebuild stock and both patched targets, then repeat CPU, GPU and full-model comparisons. Published numbers cover the pinned revisions only.

<a id="reproduce"></a>

## Reproduce

On `main`, run `python3 -B tools/evidence.py` to [recompute](tools/evidence.py) prompt timing, draft acceptance, expert hits, free VRAM, per-prompt gains and the switch trace from the published CSVs and prompts. Add `--json` for structured output. With a local Maya-M pack, add `--pack "$MAYA_PACK"` to check the seven file sizes and two Engram tensors without loading the weights. The v1.0.0 archive includes the original summary tools below.

Python 3.10 or later is enough for offline verification.

```bash
sha256sum -c SHA256SUMS
python3 -B tools/summary.py --dynamic
python3 -B tools/summary.py
python3 -B tests/test_benchmark.py
```

Prepare the [environment](README.en.md#setup) and build `stock` plus your chosen target. Free the GPU before running the commands below. The benchmark leaves services and GPU clocks untouched.

**Mixed workloads**

```bash
bash tests/cpu.sh .local/build/dynamic
.local/build/dynamic/build-wave1030/maya-ds4 --wave-test
python3 tools/benchmark.py mixed --reserve 2304 --run
```

`mixed` loads stock twice and the dynamic engine once. The script runs the timed protocol. The individual `novel --dynamic` and `code --dynamic` commands use separate starts with the upstream profile. Use `mixed` above to reproduce the published dynamic setup.

**Static presets**

```bash
bash tests/cpu.sh
.local/build/service/build-wave1030/maya-ds4 --wave-test
python3 tools/benchmark.py novel --run
python3 tools/benchmark.py code --run
```

On W6800 devices with `gpu_metrics` v1.3, append `--w6800-metrics /sys/class/drm/cardN` with the actual card number. The reference runs sampled every 140 ms and recorded a median busy memory clock of 1,000 MHz. A single PPT0 event allows one retry after recovery. Repeated warnings, thermal issues, low clocks or low VRAM stop the run. Minimum sampled headroom was 866 MiB for dynamic fiction and 869 MiB for dynamic code. The static runs recorded 473 and 644 MiB respectively. No retries were needed.

Runs are saved under `.local/runs/`. Use `python3 tools/summary.py novel --dynamic --dir PATH` to check a specific dynamic run. Keep `.local/` private.
