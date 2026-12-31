# 第三方声明 · Third-party notices

本仓库的新增内容使用 [MIT 许可证](LICENSE)。下表列出随附内容的来源和需要另行取得的依赖。项目与下列维护者没有隶属关系。

New work in this repository is distributed under the [MIT License](LICENSE). The following list distinguishes included material from external dependencies. This is an independent project.

## 随附内容 · Included material

[Project Maya](https://github.com/mw00/project-maya) 1.2.35 · Git `51748ca0ee993e970e7dd15f06bbac624531e102`

- 随附的两份补丁包含上游源码的上下文及改动。所涉及的路径是 `src/ds4/ds4_main.cpp`、`ds4_model.cu`、`ds4_model.hpp`、`ds4_kernels.cu`、`ds4_gguf_cpu.hpp`、`ds4_iq_cpu.cpp` 和 `src/kernels/cuda/sampler.cu`，在 `src/ds4/` 新增了 `wv1030.h`、`ds4_hsw_duo.hpp` 和 `ds4_hsw_q8.hpp`。静态专家表源于本次路由校准，其中部分计数使用了 Maya 的初始画像。
- The patches include context from the Maya files above and introduce `wv1030.h`, `ds4_hsw_duo.hpp` and `ds4_hsw_q8.hpp` under `src/ds4/`. Static profiles are derived from calibration runs, with some counts informed by the initial Maya profile.
- 原始声明原样保留在 [Project-Maya-MIT.txt](LICENSES/Project-Maya-MIT.txt)。The original [MIT notice](LICENSES/Project-Maya-MIT.txt) is included verbatim.

Copyright (c) 2026 Peasant Smith and the Project Maya contributors  
Copyright (c) 2026 Niko1221 and the Strata contributors

## 外部依赖 · External dependencies

| 项目 · Component | 范围 · Scope |
|---|---|
| [Maya licensing map](https://github.com/mw00/project-maya/blob/51748ca0ee993e970e7dd15f06bbac624531e102/LICENSES.md) | 本包仅涉及上面列出的 DS4 和共享采样路径。Maya 其他引擎有单独条款。The scope here is DS4 and the shared sampler. Other Maya engines have their own terms. |
| [ggml from llama.cpp](https://github.com/ggml-org/llama.cpp) | 构建输入，版本见 [GGML_REV](GGML_REV)。Build input at the pinned revision. The llama.cpp application is not the inference backend. |
| [DeepSeek V4.1 Flash 1214 Maya-M](https://huggingface.co/peasantsmith/DeepSeek-V4.1-Flash-1214-Maya-GGUF) and DSpark XS2 | 权重、分词器和模型文件由使用者按各自条款取得。Obtain weights, tokenizer and model files separately under their respective terms. |
| [ROCm](https://github.com/ROCm/ROCm), LLVM, CMake, Ninja, Python and Maya runtime packages | 构建或运行时依赖。Build and runtime dependencies are external. |

源代码压缩包不含任何上游完整源码树、可执行文件或模型权重。本仓库的许可证仅适用于有权按该许可提供的内容。自行分发构建产物时，请根据实际链接和随附的文件复核相应许可及声明。

This source archive contains no upstream source tree, executable engine or model weights. The repository license applies only to material licensed here. If you distribute binaries, review the licenses and notices for the files you actually link and ship.
