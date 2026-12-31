# DeepSeek V4.1 Flash Inference on AMD GPUs · v1.0.0 Release Notes

[![简体中文](docs/tabs/zh.svg)](RELEASE.md) [![English](docs/tabs/en-current.svg)](RELEASE.en.md)

[**Online docs · Switch languages in place ↗**](https://shackles259.github.io/DeepSeek-V4.1-Flash-AMD/#en/release) · [Download ZIP](https://github.com/Shackles259/DeepSeek-V4.1-Flash-AMD/releases/download/v1.0.0/DeepSeek-V4.1-Flash-AMD-MIT.zip) · [SHA-256](https://github.com/Shackles259/DeepSeek-V4.1-Flash-AMD/releases/download/v1.0.0/SHA256SUMS) · [Release page](https://github.com/Shackles259/DeepSeek-V4.1-Flash-AMD/releases/tag/v1.0.0) · [Performance chart](docs/throughput.svg) · [MIT license](LICENSE)

This project accelerates DeepSeek V4.1 Flash inference on AMD GPUs with Project Maya and DSpark. We ran DeepSeek V4.1 Flash 1214 `Maya-M-IQ3_XXS` with DSpark XS2 on a single 32 GiB Radeon PRO W6800, two Xeon E5-2698B v3 CPUs and 247 GiB of system memory.

Use `dynamic --mixed` for a single service that adjusts the expert cache and draft verification thresholds from observed routing. It switches between fiction and code without reloading the model. The `novel` and `code` presets keep a fixed set of frequently used experts in VRAM for dedicated workloads.

| Decode throughput (tok/s) | Stock Maya 1.2.35 | Mixed | Static |
|---|---:|---:|---:|
| Fiction | 24.83 | **28.21** (+13.62%) | **30.91** (+24.49%) |
| Code | 31.69 | **37.11** (+17.09%) | **41.47** (+30.87%) |

All gains use unmodified upstream Maya with its native acceleration as the baseline. Each workload has seven prompts and two seeds per prompt. Rates use total generated tokens divided by total decode time, excluding loading, warm-up and prompt processing. The mixed run went from fiction to code without resetting its cache. Stock and static runs loaded separately per workload. These short-prompt results do not establish long-context speed or output quality.

Start with the [setup guide](README.en.md), [benchmark protocol](BENCHMARK.en.md) or [AMD GPU guide](AMD.en.md). Only the W6800 has full-model results. The `gfx1100` and `gfx906` builds for W7800 and MI50 passed cross-build and configuration checks.

Our contributions are MIT-licensed. Thanks to Project Maya, Strata and their contributors. The archive includes patches, expert profiles, tools, tests and per-request timings. Obtain the model weights and runtime separately.
