<a id="top"></a>

<div align="center">

[![简体中文](docs/tabs/zh.svg)](README.md) [![English](docs/tabs/en-current.svg)](README.en.md)

# DeepSeek V4.1 Flash · Faster AMD GPU Inference

Run DeepSeek V4.1 Flash 1214 locally on AMD GPUs with [Project Maya](https://github.com/mw00/project-maya) and **DSpark XS2**.<br>Keep frequent experts in VRAM and run the rest on the CPU. Choose mixed, fiction or code workloads.

[![Download v1.0.0](docs/readme/download-en.svg)](https://github.com/Shackles259/DeepSeek-V4.1-Flash-AMD/releases/download/v1.0.0/DeepSeek-V4.1-Flash-AMD-MIT.zip) &nbsp; [![Online docs](docs/readme/docs-en.svg)](https://shackles259.github.io/DeepSeek-V4.1-Flash-AMD/#en/overview)

[Presets](#presets) &nbsp;·&nbsp; [Setup](#setup) &nbsp;·&nbsp; [Benchmarks](BENCHMARK.en.md) &nbsp;·&nbsp; [AMD GPUs](AMD.en.md) &nbsp;·&nbsp; [Release notes](RELEASE.en.md) &nbsp;·&nbsp; [MIT](LICENSE)

</div>

<picture>
  <source media="(max-width: 700px)" srcset="docs/readme/speed-en-mobile.svg">
  <img width="100%" src="docs/readme/speed-en.svg" alt="W6800 decode rates in tok/s for stock Maya, mixed and static. Fiction 24.83, 28.21, 30.91. Code 31.69, 37.11, 41.47.">
</picture>

**Scope** · Seven short prompts per workload, two seeds each. Some prompts informed tuning. The mixed run only switched from fiction to code. [Tuning, variability and quality checks](BENCHMARK.en.md#quality) · [Switch trace](BENCHMARK.en.md#switching)

<details>
<summary><strong>Performance table, test conditions and raw data</strong></summary>

| Workload | Stock Maya | Mixed | Static |
|---|---:|---:|---:|
| Fiction | 24.83 | **28.21** (+13.62%) | **30.91** (+24.49%) |
| Code | 31.69 | **37.11** (+17.09%) | **41.47** (+30.87%) |

Measurements used a single 32 GiB Radeon PRO W6800 and two Xeon CPUs. W7800 and MI50 32 GB passed cross-build and configuration checks. Full-model testing on those cards is pending. See the [AMD GPU guide](AMD.en.md).

Rates are in **tok/s**. Each gain is relative to unmodified [Project Maya 1.2.35](https://github.com/mw00/project-maya/tree/51748ca0ee993e970e7dd15f06bbac624531e102) on the same task. Stock uses the shipped expert profile, automatic thread count and dynamic cache. All runs use native DSpark XS2 and share the host, model, prompts, sampling settings, seeds and ROCm compatibility settings.

Rates use total output tokens divided by total decode time, excluding loading, warm-up and prompt processing. The mixed run carries the cache from fiction into code. Stock and static runs load separately per workload. These short prompts can yield different text. Long-context speed and answer quality need separate evaluation.

[Chart](docs/throughput.svg) · [Throughput with prompt processing](BENCHMARK.en.md#wall) · [Mixed fiction](results/dynamic/novel.csv) · [Mixed code](results/dynamic/code.csv) · [Static fiction](results/novel.csv) · [Static code](results/code.csv)

</details>

**Runtime metrics on the same requests**

| Task | Preset | Decode tok/s | With input tok/s | Drafts accepted | Min free MiB |
|---|---|---:|---:|---:|---:|
| Fiction | Stock | 24.83 | 21.40 | 65.39% | 1341.1 |
| Fiction | Mixed | 28.21 | 24.03 | 62.47% | 865.7 |
| Fiction | Static | 30.91 | 26.55 | 57.68% | 472.6 |
| Code | Stock | 31.69 | 25.44 | 83.26% | 1106.4 |
| Code | Mixed | 37.11 | 28.78 | 85.37% | 868.8 |
| Code | Static | 41.47 | 31.73 | 85.45% | 644.0 |

“With input” divides output tokens by local time including prompt processing. Draft acceptance does not measure answer quality. Free VRAM is sampled across the device. [Prompt timing, cache hits and formulas](BENCHMARK.en.md#wall)

<a id="presets"></a>

## Choose a preset

| Workload | Preset | Expert cache |
|---|---|---|
| Alternate between fiction and code | `dynamic --mixed` | Adapts to routing without a reload |
| Fiction and dialogue | `novel` | Fixed set for fiction |
| Programming and SQL | `code` | Fixed set for code |

<details>
<summary><strong>Build options, draft slots and kernel optimizations</strong></summary>

| Workload | Build | Configure arguments | Draft slots | Step and cumulative |
|---|---|---|---|---|
| Mixed | `dynamic` | `dynamic --mixed --reserve 2304` | 102 / 84 / 40 | Adaptive |
| Fiction and dialogue | `service` | `novel` | 68 / 44 / 40 | 0.42 / 0.36 |
| Code and SQL | `service` | `code` | 102 / 84 / 40 | 0.56 / 0.51 |

**Draft slots** cap the number of VRAM-resident experts in DSpark blocks 0, 1 and 2, respectively. Each block has 128 routed experts. The CPU handles the rest.

**Higher thresholds shorten drafts more readily.** The normal filter checks both the current confidence and the running product against their respective floors. If the first two scores are 0.80 and 0.60, the product is 0.48. Fiction keeps step two. Code stops before it because 0.48 falls below 0.51. The main model still verifies the retained prefix.

**Shared optimizations** include [HIP and CPU kernels](patches/service.patch), DSpark draft selection and joint verification, AVX2 quantization and dual-socket NUMA scheduling. Mixed and code presets also batch eligible output projections.

**Expert placement** determines which experts stay in VRAM. The mixed preset adjusts [cache placement and thresholds](patches/dynamic.patch) from observed routing without task labels. Static presets keep a fixed set of experts using the read-only [fiction](profiles/novel.csv) or [code](profiles/code.csv) profile.

</details>

<a id="setup"></a>

## Setup

Stop after step 1 to verify the package and recompute the results. Running the full model also requires HIP, weights and enough system RAM. For W7800, MI50 or RX 7900 XTX, start with the [AMD GPU guide](AMD.en.md).

**Storage and memory** · The seven weight files total 337.50 GB (314.32 GiB). Maya reads the 150.21 GiB of Engram tables from disk on demand and caches rows, so the entire pack need not fit in RAM. [Memory breakdown, NVMe and context limits](BENCHMARK.en.md#memory)

<details>
<summary><strong>Reference hardware, toolchain and quantization</strong></summary>

| Reference host | Configuration |
|---|---|
| GPU | AMD Radeon PRO W6800, 32 GiB, `gfx1030`, HIP device 0 |
| CPU / RAM | 2 × Xeon E5-2698B v3, 32 cores / 64 threads, 2 NUMA nodes, 247 GiB RAM |
| OS / Tools | Ubuntu 26.04.1, Linux 7.0.0-48, ROCm/HIP 7.1, Clang 21, CMake, Ninja, Python 3.12 |
| Model | [DeepSeek V4.1 Flash 1214 Maya-M](https://huggingface.co/peasantsmith/DeepSeek-V4.1-Flash-1214-Maya-GGUF) · 6 GGUF shards (~333.25 GB) + DSpark XS2 (~4.25 GB) |
| Source | [Project Maya](MAYA_REV) · [ggml](GGML_REV) |

The benchmark uses `Maya-M-IQ3_XXS`. Routed experts use `IQ3_XXS` for W2 and `IQ2_XXS` for W1 and W3. Dense weights use `Q8_0` and Engram tables use `Q6_K`.

</details>

<details open>
<summary><strong>1. Check the package</strong></summary>

Download the [release ZIP](https://github.com/Shackles259/DeepSeek-V4.1-Flash-AMD/releases/download/v1.0.0/DeepSeek-V4.1-Flash-AMD-MIT.zip) and its [SHA-256 manifest](https://github.com/Shackles259/DeepSeek-V4.1-Flash-AMD/releases/download/v1.0.0/SHA256SUMS), or clone the repository. After cloning or extracting the archive, open the project root containing `MAYA_REV` and `tools/`. Verify the files and recompute the published results with Python 3.10+ and `sha256sum`.

```bash
sha256sum -c SHA256SUMS
python3 -B tools/summary.py --dynamic
python3 -B tools/summary.py
python3 -B tests/test_benchmark.py
```

</details>

<details>
<summary><strong>2. Prepare the model</strong></summary>

Run from the project root. For an existing installation, keep `PROJECT="$PWD"`, set `MAYA_SRC` and `MAYA_PACK` to your existing paths and skip cloning and setup. Allow room for model weights and builds on a fresh installation.

```bash
export PROJECT="$PWD"
export MAYA_SRC="$PROJECT/.local/maya"
export MAYA_PACK="$PROJECT/.local/models/DeepSeek-V4.1-Flash-1214-Maya-GGUF/Maya-M/maya-ds4"
mkdir -p "$PROJECT/.local"
git clone https://github.com/mw00/project-maya.git "$MAYA_SRC"
git -C "$MAYA_SRC" checkout --detach "$(cat MAYA_REV)"
(cd "$MAYA_SRC" && ./maya.sh --setup --no-start --backend hip \
  --model deepseek-1214-maya-m --models-dir "$PROJECT/.local/models" --gpu 0 --context 262144)
```

`MAYA_PACK` must contain `ds4.txt`, `tensors.txt`, `engram.bin` and `tokenizer/`. If ggml lives elsewhere, point `GGML_SRC` to the [pinned llama.cpp checkout](GGML_REV).

```bash
export PATH="$MAYA_SRC/.venv/bin:$PATH"
export GGML_SRC="$MAYA_SRC/third_party/llama.cpp"
python3 -B tools/benchmark.py mixed
```

This `mixed` command checks tokenization for both schedules without loading the engine. W6800 builds default to the system toolchain and Clang 21 on Linux. For `/opt/rocm` installations, set [toolchain paths](AMD.en.md#toolchain) before building.

</details>

<details>
<summary><strong>3. Build and configure</strong></summary>

The build script exports the pinned commit to an empty directory and patches only the exported copy. It targets `gfx1030` by default. Local configs go in `.local/config/`.

Choose the build for your workload. One dynamic build and one config cover both tasks. The measured setup reserved 2,304 MiB plus 384 MiB for late allocations. If an existing config differs, use a fresh `--out` directory and update the launch path.

**Mixed workloads**

```bash
bash tools/build.sh dynamic
python3 tools/configure.py dynamic --mixed --reserve 2304
```

The mixed preset needs single-GPU GGUF inference with host expert copies in RAM. Keep `priors-*.bin` and `mixed-*.bin` beside the config. The latter stores learned expert counts separately from the pack profile. Omitting `--mixed` selects Maya’s native profile and changes the configuration measured here.

**Static presets**

```bash
bash tools/build.sh service
python3 tools/configure.py novel
python3 tools/configure.py code
```

**Stock reference**

```bash
bash tools/build.sh stock
```

The stock build is optional for serving. See the [benchmark instructions](BENCHMARK.en.md#reproduce) to run a comparison.

</details>

<details>
<summary><strong>4. Serve locally</strong></summary>

Use an idle GPU and port 8041. Set `MODE` to `novel`, `code` or `dynamic`. Stop with Ctrl+C and wait for VRAM to clear before loading a different preset.

```bash
export MODE=dynamic
(cd "$MAYA_SRC" && python3 -m serve.server --engine maya \
  --config "$PROJECT/.local/config/$MODE.json" --host 127.0.0.1 --port 8041)
```

After the model loads, test the endpoint in another terminal.

```bash
curl --fail --silent --show-error http://127.0.0.1:8041/v1/models
curl --fail --silent --show-error http://127.0.0.1:8041/v1/chat/completions \
  -H 'Content-Type: application/json' \
  -d '{"model":"deepseek-v4.1-flash-1214","messages":[{"role":"user","content":"Write a Python iterator that yields adjacent pairs."}],"max_tokens":128,"temperature":0.2,"top_p":0.95,"chat_template_kwargs":{"enable_thinking":false}}'
```

</details>

<details>
<summary><strong>5. Troubleshooting</strong></summary>

- **Low VRAM** — use a fresh `--out` directory, lower `--context` to `32768` and increase `--reserve` if necessary.
- **Existing config** — the tool preserves different settings. Use matching `--out` and `--config` paths for the new configuration.
- **Device mismatch** — check the HIP ordinal, `GPU_ARCH` and rocBLAS support before [rebuilding for another GPU](AMD.en.md).

</details>

## License and credits

Original contributions are under the [MIT License](LICENSE). Thanks to Project Maya, Strata and their contributors. See the [upstream MIT notice](LICENSES/Project-Maya-MIT.txt) and [third-party notices](THIRD_PARTY_NOTICES.en.md) for dependencies, weights and tokenizers.

---

<div align="center">

[Back to top ↑](#top) · [SHA-256 checksums](https://github.com/Shackles259/DeepSeek-V4.1-Flash-AMD/releases/download/v1.0.0/SHA256SUMS) · [Third-party notices](THIRD_PARTY_NOTICES.en.md)

</div>
