# W6800 DSpark

**DeepSeek V4.1 Flash 1214 · Maya-M · AMD HIP · MIT**

[配置选择 / Presets](#presets) · [安装 / Setup](#setup) · [基准复现 / Benchmarks](BENCHMARK.md) · [其他显卡 / AMD GPUs](AMD.md) · [MIT](LICENSE)

用一张 32 GiB Radeon PRO W6800 和双路 CPU 运行 DeepSeek V4.1 Flash。GPU 负责高频专家，CPU 在主存中计算其余专家。小说和代码交替使用时，选 `dynamic --mixed`，切换任务无需重新加载模型。长时间只跑一种任务时，选 `novel` 或 `code` 静态专精。

Run DeepSeek V4.1 Flash on one 32 GiB Radeon PRO W6800 and two CPU sockets. The GPU handles frequent experts and the CPUs run the remaining experts in system RAM. Choose `dynamic --mixed` to switch between fiction and code without reloading the model. For a dedicated workload, choose the `novel` or `code` static preset.

## 解码速度 · Decode throughput

| 任务 / Workload | 原版 Maya / Stock | 动态通用 / Mixed | 静态专精 / Static |
|---|---:|---:|---:|
| 小说 / Fiction | 24.83 | **28.21** (+13.62%) | **30.91** (+24.49%) |
| 代码 / Code | 31.69 | **37.11** (+17.09%) | **41.47** (+30.87%) |

单位为 **tok/s**，所有增幅均相对同一任务的原版 [Project Maya 1.2.35](https://github.com/mw00/project-maya/tree/51748ca0ee993e970e7dd15f06bbac624531e102)。基线从固定提交直接编译，使用上游初始专家表、自动线程与动态缓存。原版和三套预设均启用 DSpark XS2，使用同一台主机、模型、输入、采样参数、种子和 ROCm 兼容设置。

Rates are in **tok/s**. Each gain is relative to unmodified [Project Maya 1.2.35](https://github.com/mw00/project-maya/tree/51748ca0ee993e970e7dd15f06bbac624531e102) on the same task. Stock uses the shipped expert profile, automatic thread count and dynamic cache. All runs use native DSpark XS2 and share the host, model, prompts, sampling settings, seeds and ROCm compatibility settings.

每类 7 题，每题 2 个种子。总生成量除以总解码时间，排除加载、预热和提示处理。动态版先跑小说再跑代码，保留专家缓存。原版和静态版按任务单独加载。测试使用短提示，生成文本可能不同，长上下文速度和回答质量需单独评估。

Each workload has seven prompts with two seeds each. Rates use total output tokens divided by total decode time, excluding loading, warm-up and prompt processing. The mixed run carries the cache from fiction into code. Stock and static runs load separately per workload. These short prompts can yield different text. Long-context speed and answer quality need separate evaluation.

[速度图 / Chart](docs/throughput.svg) · [含提示处理的结果 / With prompt processing](BENCHMARK.md#wall) · [动态小说 / Mixed fiction](results/dynamic/novel.csv) · [动态代码 / Mixed code](results/dynamic/code.csv) · [静态小说 / Static fiction](results/novel.csv) · [静态代码 / Static code](results/code.csv)

<a id="presets"></a>

## 选择配置 · Choose a preset

| 适用场景 / Workload | 构建目标 / Build | 配置命令参数 / Configure arguments | 草稿专家槽 / Draft slots | 单步和累计阈值 / Step and cumulative |
|---|---|---|---|---|
| 日常混合 / Mixed | `dynamic` | `dynamic --mixed --reserve 2304` | 102 / 84 / 40 | 自适应 / Adaptive |
| 小说、对白 / Fiction and dialogue | `service` | `novel` | 68 / 44 / 40 | 0.42 / 0.36 |
| 编程、SQL / Code and SQL | `service` | `code` | 102 / 84 / 40 | 0.56 / 0.51 |

**三套配置共用的优化**包括 [HIP 与 CPU 计算内核](patches/service.patch)、DSpark 草稿选择与联合验证、AVX2 量化和双路 NUMA 专家调度。动态版和代码专精还会在条件满足时合并输出投影。

**Shared optimizations** include [HIP and CPU kernels](patches/service.patch), DSpark draft selection and joint verification, AVX2 quantization and dual-socket NUMA scheduling. Mixed and code presets also batch eligible output projections.

**专家驻留策略**决定哪些专家留在显存。动态版根据实际专家调用调整[缓存和验证阈值](patches/dynamic.patch)，不需要用户标记任务类型。静态版使用只读的[小说表](profiles/novel.csv)或[代码表](profiles/code.csv)，关闭动态换入。

**Expert placement** determines which experts stay in VRAM. The mixed preset adjusts [cache placement and thresholds](patches/dynamic.patch) from observed routing without task labels. Static presets keep a fixed set of experts using the read-only [fiction](profiles/novel.csv) or [code](profiles/code.csv) profile.

<a id="setup"></a>

## 安装与运行 · Setup

| 实测平台 / Reference host | 配置 / Configuration |
|---|---|
| GPU | AMD Radeon PRO W6800, 32 GiB, `gfx1030`, HIP device 0 |
| CPU / RAM | 2 × Xeon E5-2698B v3, 32 cores / 64 threads, 2 NUMA nodes, 247 GiB RAM |
| OS / Tools | Ubuntu 26.04.1, Linux 7.0.0-48, ROCm/HIP 7.1, Clang 21, CMake, Ninja, Python 3.12 |
| Model | [DeepSeek V4.1 Flash 1214 Maya-M](https://huggingface.co/peasantsmith/DeepSeek-V4.1-Flash-1214-Maya-GGUF) · 6 GGUF shards (~333.25 GB) + DSpark XS2 (~4.25 GB) |
| Source | [Project Maya](MAYA_REV) · [ggml](GGML_REV) |

完整模型仅在 W6800 上实测。W7800、MI50 32 GB、7900 XTX 等设备请先看[架构、依赖与调参](AMD.md)。  
Full-model measurements cover the W6800. For W7800, MI50 32 GB, 7900 XTX and other cards, start with the [AMD guide](AMD.md).

### 1. 核对发布包 · Check the package

解压后进入 `w6800-dspark/`，以该目录为项目根目录。校验文件和复算数据只需 Python 3.10+ 和 `sha256sum`。运行推理另需完整的 Maya 环境、模型权重、CPU 内存和 HIP 工具链。  
After extracting the archive, use `w6800-dspark/` as your project root. Verify the files and recompute the published results with Python 3.10+ and `sha256sum`. Running inference additionally requires the Maya environment, model weights, host memory and HIP toolchain.

```bash
sha256sum -c SHA256SUMS
python3 -B tools/summary.py --dynamic
python3 -B tools/summary.py
python3 -B tests/test_benchmark.py
```

### 2. 环境与模型 · Prepare the model

在项目根目录运行。已有匹配的 Maya 源码和模型时，保留 `PROJECT="$PWD"`，将 `MAYA_SRC` 和 `MAYA_PACK` 指向现有路径，跳过克隆和安装。新安装需要为权重和编译文件预留磁盘空间。  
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

`MAYA_PACK` 指向含 `ds4.txt`、`tensors.txt`、`engram.bin` 和 `tokenizer/` 的目录。若 ggml 位于其他位置，将 `GGML_SRC` 指向对应 [llama.cpp 提交](GGML_REV) 的源码根目录。  
`MAYA_PACK` must contain `ds4.txt`, `tensors.txt`, `engram.bin` and `tokenizer/`. If ggml lives elsewhere, point `GGML_SRC` to the [pinned llama.cpp checkout](GGML_REV).

```bash
export PATH="$MAYA_SRC/.venv/bin:$PATH"
export GGML_SRC="$MAYA_SRC/third_party/llama.cpp"
python3 -B tools/benchmark.py mixed
```

上面的 `mixed` 命令核对两个题集的分词结果，不加载推理引擎。W6800 默认使用 Linux 系统工具链和 Clang 21。使用 `/opt/rocm` 时，先按 [AMD 指南](AMD.md#toolchain) 配置工具链路径。  
This `mixed` command checks tokenization for both schedules without loading the engine. W6800 builds default to the system toolchain and Clang 21 on Linux. For `/opt/rocm` installations, set [toolchain paths](AMD.md#toolchain) before building.

### 3. 编译与配置 · Build and configure

编译脚本将固定提交导出到空目录，只修改导出副本。默认编译目标为 `gfx1030`。本地配置写入 `.local/config/`。  
The build script exports the pinned commit to an empty directory and patches only the exported copy. It targets `gfx1030` by default. Local configs go in `.local/config/`.

按使用场景选择下面的构建目标。动态版只需构建一次，小说和代码共用同一配置。实测预留 2,304 MiB，另留 384 MiB 给后续分配。若已有配置，请用 `--out` 指向新目录并同步修改启动路径。

Choose the build for your workload. One dynamic build and one config cover both tasks. The measured setup reserved 2,304 MiB plus 384 MiB for late allocations. If an existing config differs, use a fresh `--out` directory and update the launch path.

**动态通用 / Dynamic**

```bash
bash tools/build.sh dynamic
python3 tools/configure.py dynamic --mixed --reserve 2304
```

混合预设使用单卡 GGUF 推理，CPU 专家需复制到主存。保留配置旁的 `priors-*.bin` 与 `mixed-*.bin`。后者会保存学习得到的专家计数，模型目录中的原始画像保持不变。省略 `--mixed` 会改用 Maya 的原生专家画像，无法复现本页动态配置。  
The mixed preset needs single-GPU GGUF inference with host expert copies in RAM. Keep `priors-*.bin` and `mixed-*.bin` beside the config. The latter stores learned expert counts separately from the pack profile. Omitting `--mixed` selects Maya’s native profile and changes the configuration measured here.

**静态专精 / Static**

```bash
bash tools/build.sh service
python3 tools/configure.py novel
python3 tools/configure.py code
```

**原版对照 / Stock reference**

```bash
bash tools/build.sh stock
```

只在复测时需要构建原版。运行步骤和测试参数见[基准说明](BENCHMARK.md#reproduce)。  
The stock build is optional for serving. See the [benchmark instructions](BENCHMARK.md#reproduce) to run a comparison.

### 4. 本地启动 · Serve locally

确认显卡和 8041 端口空闲。将 `MODE` 设为 `novel`、`code` 或 `dynamic`。切换前按 Ctrl+C 停服，等待显存释放后再重新加载模型。  
Use an idle GPU and port 8041. Set `MODE` to `novel`, `code` or `dynamic`. Stop with Ctrl+C and wait for VRAM to clear before loading a different preset.

```bash
export MODE=dynamic
(cd "$MAYA_SRC" && python3 -m serve.server --engine maya \
  --config "$PROJECT/.local/config/$MODE.json" --host 127.0.0.1 --port 8041)
```

模型加载完成后，在另一个终端验证服务。  
After the model loads, test the endpoint in another terminal.

```bash
curl --fail --silent --show-error http://127.0.0.1:8041/v1/models
curl --fail --silent --show-error http://127.0.0.1:8041/v1/chat/completions \
  -H 'Content-Type: application/json' \
  -d '{"model":"deepseek-v4.1-flash-1214","messages":[{"role":"user","content":"Write a Python iterator that yields adjacent pairs."}],"max_tokens":128,"temperature":0.2,"top_p":0.95,"chat_template_kwargs":{"enable_thinking":false}}'
```

### 5. 故障排查 · Troubleshooting

- **显存不足 / VRAM.** 新建配置目录，先将 `--context` 缩至 `32768`，再按需增加 `--reserve`。Use a fresh `--out` directory, lower the context to 32K and increase the reserve if necessary.
- **配置冲突 / Existing config.** 工具拒绝覆盖内容不同的配置。用新的 `--out` 路径，并同步调整 `--config`。Use matching `--out` and `--config` paths to keep an existing setup intact.
- **设备不兼容 / Device mismatch.** 先核对 `GPU_ARCH`、HIP 设备编号和 rocBLAS 支持，再按[其他显卡指南](AMD.md)重建。Check the HIP ordinal, target architecture and rocBLAS support before rebuilding for another GPU.

## 许可与致谢 · License and credits

本项目新增代码、脚本与文档使用 [MIT 许可证](LICENSE)。感谢 Project Maya、Strata 及其贡献者。上游许可见 [Maya MIT](LICENSES/Project-Maya-MIT.txt)。模型、分词器和外部依赖遵循各自条款，详见[第三方声明](THIRD_PARTY_NOTICES.md)。

Original contributions are under the [MIT License](LICENSE). Thanks to Project Maya, Strata and their contributors. See the [upstream MIT notice](LICENSES/Project-Maya-MIT.txt) and [third-party notices](THIRD_PARTY_NOTICES.md) for dependencies, weights and tokenizers.
