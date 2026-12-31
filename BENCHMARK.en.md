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

<a id="reproduce"></a>

## Reproduce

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
