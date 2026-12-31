# 第三方声明

[![简体中文](docs/tabs/zh-current.svg)](THIRD_PARTY_NOTICES.md) [![English](docs/tabs/en.svg)](THIRD_PARTY_NOTICES.en.md)

[**在线文档 · 同页切换语言 ↗**](https://shackles259.github.io/DeepSeek-V4.1-Flash-AMD/#zh/notices) · [项目首页](README.md) · [基准测试](BENCHMARK.md) · [显卡适配](AMD.md) · [发布说明](RELEASE.md)

本仓库的新增内容使用 [MIT 许可证](LICENSE)。下表列出随附内容的来源和需要另行取得的依赖。项目与下列维护者没有隶属关系。

## 随附内容

[Project Maya](https://github.com/mw00/project-maya) 1.2.35 · Git `51748ca0ee993e970e7dd15f06bbac624531e102`

两份补丁包含上游 DS4 和共享采样器的源码上下文及改动。静态专家表来自路由校准，其中部分计数参考了 Maya 的初始画像。

- 在 `src/ds4/` 中修改了 `ds4_main.cpp`、`ds4_model.cu`、`ds4_model.hpp`、`ds4_kernels.cu`、`ds4_gguf_cpu.hpp`、`ds4_iq_cpu.cpp`。
- 在 `src/ds4/` 中新增了 `wv1030.h`、`ds4_hsw_duo.hpp`、`ds4_hsw_q8.hpp`。
- 共享采样器的改动位于 `src/kernels/cuda/sampler.cu`。

上游的署名与许可原文保存在 [Project-Maya-MIT.txt](LICENSES/Project-Maya-MIT.txt)。

Copyright (c) 2026 Peasant Smith and the Project Maya contributors<br>
Copyright (c) 2026 Niko1221 and the Strata contributors

## 外部依赖

| 项目 | 范围 |
|---|---|
| [Maya 许可说明](https://github.com/mw00/project-maya/blob/51748ca0ee993e970e7dd15f06bbac624531e102/LICENSES.md) | 本项目使用 DS4 和共享采样器。Maya 的其他引擎有各自的条款。 |
| [llama.cpp 中的 ggml](https://github.com/ggml-org/llama.cpp) | 构建所需的依赖，版本见 [GGML_REV](GGML_REV)。推理由 Maya 的 DS4 引擎执行。 |
| [DeepSeek V4.1 Flash 1214 Maya-M](https://huggingface.co/peasantsmith/DeepSeek-V4.1-Flash-1214-Maya-GGUF) 和 DSpark XS2 | 权重、分词器和模型文件由使用者按各自条款取得。 |
| [ROCm](https://github.com/ROCm/ROCm), LLVM, CMake, Ninja, Python 和 Maya 运行时软件包 | 构建和运行时依赖由使用者另行安装。 |

源代码压缩包不含任何上游完整源码树、可执行文件或模型权重。本仓库的许可证仅适用于有权按该许可提供的内容。自行分发构建产物时，请根据实际链接和随附的文件复核相应许可及声明。
