# Third-party notices

[![简体中文](docs/tabs/zh.svg)](THIRD_PARTY_NOTICES.md) [![English](docs/tabs/en-current.svg)](THIRD_PARTY_NOTICES.en.md)

[**Online docs · Switch languages in place ↗**](https://shackles259.github.io/DeepSeek-V4.1-Flash-AMD/#en/notices) · [Overview](README.en.md) · [Benchmarks](BENCHMARK.en.md) · [AMD GPUs](AMD.en.md) · [Release notes](RELEASE.en.md)

New work in this repository is distributed under the [MIT License](LICENSE). The following list distinguishes included material from external dependencies. This is an independent project.

## Included material

[Project Maya](https://github.com/mw00/project-maya) 1.2.35 · Git `51748ca0ee993e970e7dd15f06bbac624531e102`

Both patches include context and modifications from the upstream DS4 and shared sampler sources. The static profiles are derived from routing calibration and partially informed by Maya’s initial expert counts.

- Files modified under `src/ds4/` include `ds4_main.cpp`, `ds4_model.cu`, `ds4_model.hpp`, `ds4_kernels.cu`, `ds4_gguf_cpu.hpp` and `ds4_iq_cpu.cpp`.
- New files under `src/ds4/` are `wv1030.h`, `ds4_hsw_duo.hpp` and `ds4_hsw_q8.hpp`.
- The shared sampler changes are in `src/kernels/cuda/sampler.cu`.

The [original MIT notice](LICENSES/Project-Maya-MIT.txt) is included verbatim.

Copyright (c) 2026 Peasant Smith and the Project Maya contributors<br>
Copyright (c) 2026 Niko1221 and the Strata contributors

## External dependencies

| Component | Scope |
|---|---|
| [Maya licensing map](https://github.com/mw00/project-maya/blob/51748ca0ee993e970e7dd15f06bbac624531e102/LICENSES.md) | The scope here is DS4 and the shared sampler. Other Maya engines have their own terms. |
| [ggml from llama.cpp](https://github.com/ggml-org/llama.cpp) | Build dependency at the [pinned revision](GGML_REV). Inference runs through Maya’s DS4 engine. |
| [DeepSeek V4.1 Flash 1214 Maya-M](https://huggingface.co/peasantsmith/DeepSeek-V4.1-Flash-1214-Maya-GGUF) and DSpark XS2 | Obtain weights, tokenizer and model files separately under their respective terms. |
| [ROCm](https://github.com/ROCm/ROCm), LLVM, CMake, Ninja, Python and Maya runtime packages | Build and runtime dependencies are external. |

This source archive contains no upstream source tree, executable engine or model weights. The repository license applies only to material licensed here. If you distribute binaries, review the licenses and notices for the files you actually link and ship.
