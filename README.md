<a id="top"></a>

<div align="center">

[![简体中文](docs/tabs/zh-current.svg)](README.md) [![English](docs/tabs/en.svg)](README.en.md)

# DeepSeek V4.1 Flash · AMD GPU 推理加速

基于 [Project Maya](https://github.com/mw00/project-maya) 和 **DSpark XS2**，在 AMD GPU 与 CPU 上协同运行 DeepSeek V4.1 Flash 1214。<br>高频专家驻留显存，其余专家交给 CPU。可选动态缓存、小说专精或代码专精。

[![下载 v1.0.0](docs/readme/download-zh.svg)](https://github.com/Shackles259/DeepSeek-V4.1-Flash-AMD/releases/download/v1.0.0/DeepSeek-V4.1-Flash-AMD-MIT.zip) &nbsp; [![在线文档](docs/readme/docs-zh.svg)](https://shackles259.github.io/DeepSeek-V4.1-Flash-AMD/#zh/overview)

[选择配置](#presets)　·　[安装与运行](#setup)　·　[基准测试](BENCHMARK.md)　·　[显卡适配](AMD.md)　·　[发布说明](RELEASE.md)　·　[MIT](LICENSE)

</div>

<picture>
  <source media="(max-width: 700px)" srcset="docs/readme/speed-zh-mobile.svg">
  <img width="100%" src="docs/readme/speed-zh.svg" alt="W6800 实测解码速度（tok/s），原版 Maya、动态通用、静态专精。小说 24.83、28.21、30.91，代码 31.69、37.11、41.47。">
</picture>

**如何看这张图**　每类只有 7 道短题，每题 2 个种子。部分题用于选参，结果只代表这组负载。动态版仅测了小说 → 代码。[选参、逐题波动与质量抽查](BENCHMARK.md#quality) · [切换记录](BENCHMARK.md#switching)

<details>
<summary><strong>测速数据、测试条件与原始记录</strong></summary>

| 任务 | 原版 Maya | 动态通用 | 静态专精 |
|---|---:|---:|---:|
| 小说 | 24.83 | **28.21** (+13.62%) | **30.91** (+24.49%) |
| 代码 | 31.69 | **37.11** (+17.09%) | **41.47** (+30.87%) |

解码速度实测于单张 Radeon PRO W6800 32 GiB 和双路 Xeon。W7800 和 MI50 32 GB 已通过交叉编译及配置检查，尚未实测完整模型。详见[显卡适配](AMD.md)。

单位为 **tok/s**，所有增幅均相对同一任务的原版 [Project Maya 1.2.35](https://github.com/mw00/project-maya/tree/51748ca0ee993e970e7dd15f06bbac624531e102)。基线从固定提交直接编译，使用上游初始专家表、自动线程与动态缓存。原版和三套预设均启用 DSpark XS2，使用同一台主机、模型、输入、采样参数、种子和 ROCm 兼容设置。

解码速度用总生成量除以总解码时间，排除加载、预热和提示处理。动态版先跑小说再跑代码，保留专家缓存。原版和静态版按任务单独加载。测试使用短提示，生成文本可能不同，长上下文速度和回答质量需单独评估。

[性能图](docs/throughput.svg) · [含提示处理的吞吐](BENCHMARK.md#wall) · [动态小说](results/dynamic/novel.csv) · [动态代码](results/dynamic/code.csv) · [静态小说](results/novel.csv) · [静态代码](results/code.csv)

</details>

**同一批请求的运行指标**

| 任务 | 配置 | 解码 tok/s | 含输入 tok/s | 草稿接受率 | 最低空闲显存 MiB |
|---|---|---:|---:|---:|---:|
| 小说 | 原版 | 24.83 | 21.40 | 65.39% | 1341.1 |
| 小说 | 动态 | 28.21 | 24.03 | 62.47% | 865.7 |
| 小说 | 静态 | 30.91 | 26.55 | 57.68% | 472.6 |
| 代码 | 原版 | 31.69 | 25.44 | 83.26% | 1106.4 |
| 代码 | 动态 | 37.11 | 28.78 | 85.37% | 868.8 |
| 代码 | 静态 | 41.47 | 31.73 | 85.45% | 644.0 |

“含输入”用生成量除以本地请求总用时，包含提示处理。草稿接受率只反映投机解码，不能推断答案对错。显存为整卡采样值。[输入耗时、命中率与计算方法](BENCHMARK.md#wall)

<a id="presets"></a>

## 选择配置

| 用途 | 预设 | 专家缓存 |
|---|---|---|
| 小说和代码交替使用 | `dynamic --mixed` | 根据实际路由调整，切换任务无需重载 |
| 小说、对白 | `novel` | 固定小说常用专家 |
| 编程、SQL | `code` | 固定代码常用专家 |

<details>
<summary><strong>构建参数、专家槽位与内核优化</strong></summary>

| 适用场景 | 构建目标 | 配置命令参数 | 草稿专家槽 | 单步和累计阈值 |
|---|---|---|---|---|
| 日常混合 | `dynamic` | `dynamic --mixed --reserve 2304` | 102 / 84 / 40 | 自适应 |
| 小说、对白 | `service` | `novel` | 68 / 44 / 40 | 0.42 / 0.36 |
| 编程、SQL | `service` | `code` | 102 / 84 / 40 | 0.56 / 0.51 |

**草稿专家槽**依次对应 DSpark 第 0、1、2 个块。每块有 128 个路由专家，三个数字分别限制该块常驻显存的专家数。其余专家由 CPU 计算。

**阈值越高，草稿越容易提前截断。** 常规筛选要求当前步置信度和截至该步的置信度连乘积都达到对应下限。例如前两步为 0.80 和 0.60，连乘为 0.48。小说预设保留第二步，代码预设因低于 0.51 而截断。保留的草稿仍需主模型验证。

**三套配置共用的优化**包括 [HIP 与 CPU 计算内核](patches/service.patch)、DSpark 草稿选择与联合验证、AVX2 量化和双路 NUMA 专家调度。动态版和代码专精还会在条件满足时合并输出投影。

**专家驻留策略**决定哪些专家留在显存。动态版根据实际专家调用调整[缓存和草稿筛选阈值](patches/dynamic.patch)，不需要用户标记任务类型。静态版使用只读的[小说表](profiles/novel.csv)或[代码表](profiles/code.csv)，关闭动态换入。

</details>

<a id="setup"></a>

## 安装与运行

仅核对文件和复算成绩时，完成第 1 步即可。运行完整模型还需要 HIP 环境、模型权重和足够的主存。使用 W7800、MI50 或 RX 7900 XTX 时，先看[显卡适配指南](AMD.md)。

**磁盘与内存**　7 个权重文件共 337.50 GB（314.32 GiB），其中 150.21 GiB 的 Engram 表按行从磁盘读取并缓存。主机无需将文件全部常驻内存。[容量明细、NVMe 与上下文限制](BENCHMARK.md#memory)

<details>
<summary><strong>实测硬件、工具链与模型量化</strong></summary>

| 实测平台 | 配置 |
|---|---|
| GPU | AMD Radeon PRO W6800，32 GiB，`gfx1030`，HIP 设备 0 |
| CPU 与主存 | 两颗 Xeon E5-2698B v3，合计 32 核 64 线程，2 个 NUMA 节点，247 GiB 内存 |
| 系统与工具 | Ubuntu 26.04.1、Linux 7.0.0-48、ROCm/HIP 7.1、Clang 21、CMake、Ninja、Python 3.12 |
| 模型 | [DeepSeek V4.1 Flash 1214 Maya-M](https://huggingface.co/peasantsmith/DeepSeek-V4.1-Flash-1214-Maya-GGUF) · 6 个 GGUF 分片（约 333.25 GB） + DSpark XS2（约 4.25 GB） |
| 源码版本 | [Project Maya](MAYA_REV) · [ggml](GGML_REV) |

实测版本为 `Maya-M-IQ3_XXS`。路由专家的 W2 使用 `IQ3_XXS`，W1 和 W3 使用 `IQ2_XXS`。稠密权重使用 `Q8_0`，Engram 表使用 `Q6_K`。

</details>

<details open>
<summary><strong>1. 核对发布包</strong></summary>

下载[发布包](https://github.com/Shackles259/DeepSeek-V4.1-Flash-AMD/releases/download/v1.0.0/DeepSeek-V4.1-Flash-AMD-MIT.zip)和 [SHA-256 校验清单](https://github.com/Shackles259/DeepSeek-V4.1-Flash-AMD/releases/download/v1.0.0/SHA256SUMS)，也可直接克隆仓库。解压或克隆后进入包含 `MAYA_REV` 和 `tools/` 的项目根目录。这一步只需 Python 3.10+ 和 `sha256sum`。

```bash
sha256sum -c SHA256SUMS
python3 -B tools/summary.py --dynamic
python3 -B tools/summary.py
python3 -B tests/test_benchmark.py
```

</details>

<details>
<summary><strong>2. 环境与模型</strong></summary>

在项目根目录运行。已有匹配的 Maya 源码和模型时，保留 `PROJECT="$PWD"`，将 `MAYA_SRC` 和 `MAYA_PACK` 指向现有路径，跳过克隆和安装。新安装需要为权重和编译文件预留磁盘空间。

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

```bash
export PATH="$MAYA_SRC/.venv/bin:$PATH"
export GGML_SRC="$MAYA_SRC/third_party/llama.cpp"
python3 -B tools/benchmark.py mixed
```

上面的 `mixed` 命令核对两个题集的分词结果，不加载推理引擎。W6800 默认使用 Linux 系统工具链和 Clang 21。使用 `/opt/rocm` 时，先按 [AMD 指南](AMD.md#toolchain) 配置工具链路径。

</details>

<details>
<summary><strong>3. 编译与配置</strong></summary>

编译脚本将固定提交导出到空目录，只修改导出副本。默认编译目标为 `gfx1030`。本地配置写入 `.local/config/`。

按使用场景选择下面的构建目标。动态版只需构建一次，小说和代码共用同一配置。实测预留 2,304 MiB，另留 384 MiB 给后续分配。若已有配置，请用 `--out` 指向新目录并同步修改启动路径。

**动态通用**

```bash
bash tools/build.sh dynamic
python3 tools/configure.py dynamic --mixed --reserve 2304
```

混合预设使用单卡 GGUF 推理，CPU 专家需复制到主存。保留配置旁的 `priors-*.bin` 与 `mixed-*.bin`。后者会保存学习得到的专家计数，模型目录中的原始画像保持不变。省略 `--mixed` 会改用 Maya 的原生专家画像，无法复现本页动态配置。

**静态专精**

```bash
bash tools/build.sh service
python3 tools/configure.py novel
python3 tools/configure.py code
```

**原版对照**

```bash
bash tools/build.sh stock
```

只在复测时需要构建原版。运行步骤和测试参数见[基准说明](BENCHMARK.md#reproduce)。

</details>

<details>
<summary><strong>4. 本地启动</strong></summary>

确认显卡和 8041 端口空闲。将 `MODE` 设为 `novel`、`code` 或 `dynamic`。切换前按 Ctrl+C 停服，等待显存释放后再重新加载模型。

```bash
export MODE=dynamic
(cd "$MAYA_SRC" && python3 -m serve.server --engine maya \
  --config "$PROJECT/.local/config/$MODE.json" --host 127.0.0.1 --port 8041)
```

模型加载完成后，在另一个终端验证服务。

```bash
curl --fail --silent --show-error http://127.0.0.1:8041/v1/models
curl --fail --silent --show-error http://127.0.0.1:8041/v1/chat/completions \
  -H 'Content-Type: application/json' \
  -d '{"model":"deepseek-v4.1-flash-1214","messages":[{"role":"user","content":"Write a Python iterator that yields adjacent pairs."}],"max_tokens":128,"temperature":0.2,"top_p":0.95,"chat_template_kwargs":{"enable_thinking":false}}'
```

</details>

<details>
<summary><strong>5. 故障排查</strong></summary>

- **显存不足**时，用新的 `--out` 目录将 `--context` 缩至 `32768`，再按需增加 `--reserve`。
- **配置冲突**时，工具会保留旧配置。用新的 `--out` 路径，并同步调整启动命令的 `--config`。
- **设备不兼容**时，先核对 `GPU_ARCH`、HIP 设备编号和 rocBLAS 支持，再按[显卡适配指南](AMD.md)重建。

</details>

## 许可与致谢

本项目新增代码、脚本与文档使用 [MIT 许可证](LICENSE)。感谢 Project Maya、Strata 及其贡献者。上游许可见 [Maya MIT](LICENSES/Project-Maya-MIT.txt)。模型、分词器和外部依赖遵循各自条款，详见[第三方声明](THIRD_PARTY_NOTICES.md)。

---

<div align="center">

[返回顶部 ↑](#top) · [发布包校验值](https://github.com/Shackles259/DeepSeek-V4.1-Flash-AMD/releases/download/v1.0.0/SHA256SUMS) · [第三方声明](THIRD_PARTY_NOTICES.md)

</div>
