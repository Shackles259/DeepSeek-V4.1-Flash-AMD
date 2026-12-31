# 基准测试

[![简体中文](docs/tabs/zh-current.svg)](BENCHMARK.md) [![English](docs/tabs/en.svg)](BENCHMARK.en.md)

[**在线文档 · 同页切换语言 ↗**](https://shackles259.github.io/DeepSeek-V4.1-Flash-AMD/#zh/benchmarks) · [项目首页](README.md) · [显卡适配](AMD.md) · [发布说明](RELEASE.md) · [第三方声明](THIRD_PARTY_NOTICES.md)

## 对照设置

所有程序由 [Project Maya 1.2.35 的同一提交](https://github.com/mw00/project-maya/tree/51748ca0ee993e970e7dd15f06bbac624531e102) 独立编译，使用相同的 HIP Release 选项和 [ggml 依赖](GGML_REV)。原版保留上游内置加速。测试比较整套配置的生成速度，无法单独量化某个内核的贡献。

| 参数 | 原版 | 动态 | 静态 |
|---|---|---|---|
| 构建 | `stock` | `dynamic` | `service` |
| 补丁 | 无 | [内核](patches/service.patch) + [动态缓存](patches/dynamic.patch) | [内核](patches/service.patch) |
| 专家表 | 上游初始表 | [校准混合表](tools/mixed.py) | [小说](profiles/novel.csv) 或 [代码](profiles/code.csv) |
| 专家动态换入 | 开 | 开 | 关 |
| CPU 线程 | 自动（32） | 自动（32） | 32 |
| 显存预留（MiB） | 3,072 | 2,304 + 384 | 2,048 + 384 |
| DSpark 单步和累计阈值 | 0.50 / 0.50 | 自适应 | [按任务设置](profiles/index.json) |

**共同条件**　单卡 W6800、Maya-M、DSpark XS2 开启、上下文上限 262,144、单并发。每组从独立模型目录开始，不读取日常画像、历史显存占用或 PCIe 校准文件。使用相同聊天模板并关闭思考。输入是 46–107 个 token，`cold=1` 使每条请求都从第一个输入 token 读起。DSpark 在各组均显式启用，跳过安装器的速度校准。

本机使用驱动默认设置时，原版在启动阶段的 HC 自检超时。所有实测均使用 `GPU_MAX_HW_QUEUES=3` 和 `HSA_ENABLE_SDMA=0`，参见 [Maya AMD 指南](https://github.com/mw00/project-maya/blob/51748ca0ee993e970e7dd15f06bbac624531e102/docs/AMD_MAYA.md)。`--driver-defaults` 会同时去掉两边的兼容设置。

小说题采样参数为温度 0.7、top-p 0.8、top-k 20、出现惩罚 1.5。代码题分别为 0.2、0.95、40 和 0。

## 动态缓存和专用内核

动态版的 `--mixed` 配置只装载一次，依次执行小说和代码各 15 条请求，保留前一组的缓存。原版分别从上游初始表启动。每组包括一条预热，切换时的预热不计速。这个次序会影响命中率，随机交替和长期运行的结果可能不同。

1. [初始化](tools/mixed.py)按层将两份校准表的专家排名转换为可比的权重，每个任务贡献相同的总权重。三层 DSpark 分别预留 102、84、40 个槽位。
2. [运行时](patches/dynamic.patch)在生成约 6 个 token 后检查最近的主模型专家调用，证据不足时在约 32 个 token 后再查一次。引擎不读取任务标签。路由足够集中时，小说使用 0.42 / 0.36，代码使用 0.56 / 0.51，否则沿用 0.50 / 0.50。显式请求阈值优先。
3. 两条后台线程负责专家换入。识别为小说后，同时在途上限为 10，切换后的 80 个窗口优先补入高频专家，持续逐窗口挑选。代码上限为 32，切换后的 48 个窗口更积极地换入，稳定后每四个窗口挑选一次。尚未识别时逐窗口挑选。每次挑选轮换优先提交的层，每个窗口仍更新热度并处理完成的拷贝。

下表为一次动态引擎运行的总计，包括两条预热、28 条正式请求及 8 条计时后的独立检查。共 18 次命中小说策略、20 次命中代码策略，切换 4 次。计时只包含各任务的 14 条正式请求。

| 统计范围 | Markov | 联合验证 | 合并投影 | 双路批次 | 专家换入 |
|---|---:|---:|---:|---:|---:|
| 整个进程 | 6,472 | 2,079 | 1,146 | 99,777 | 9,652 |

合并投影只在草稿长度、首步置信度和输出层格式符合条件时触发。双路快速调度针对兼容的两节点线程池与 1–12 个 CPU 专家，其他批次沿用 Maya 的调度。

静态画像为 40 × 384 个主专家计数及 3 行草稿计数，每行前 128 列有效。`configure.py` 校验形状和 SHA-256 后按小端 uint32 写入。两套静态配置使用只读画像。代码专精还启用 `--repeatable` 和 `MAYA_DS4_LAST_WINDOW=1`。

## 数据与计算

每个任务使用同一份原版 Maya 实测记录。动态组复用了静态组测量时采集的原版行，未再次计时原版。汇总脚本核对原始 CSV 指纹、原版程序指纹、运行条件和每一行原版数据。用户本地复测会重新运行原版及所选配置。

| 任务 | 配置 | 原版 token 数 / 解码秒数 | 本项目 token 数 / 解码秒数 | 输出完全相同 | 数据文件 |
|---|---|---:|---:|---:|---|
| 小说 | `dynamic` | 1,856 / 74.7486 | 1,856 / 65.7856 | 0 / 14 | [CSV](results/dynamic/novel.csv) · [JSON](results/dynamic/novel.json) |
| 小说 | `novel` | 1,856 / 74.7486 | 1,856 / 60.0436 | 0 / 14 | [CSV](results/novel.csv) · [JSON](results/novel.json) |
| 代码 | `dynamic` | 2,368 / 74.7247 | 2,368 / 63.8166 | 1 / 14 | [CSV](results/dynamic/code.csv) · [JSON](results/dynamic/code.json) |
| 代码 | `code` | 2,368 / 74.7247 | 2,368 / 57.0984 | 0 / 14 | [CSV](results/code.csv) · [JSON](results/code.json) |

[小说题集](benchmarks/novel.json) · [代码题集](benchmarks/code.json)

每个引擎排除首条 `warm` 预热，计入 7 题 × 2 个种子的全部正式请求。解码速度为 `1000 × Σtokens / Σdecode_ms`，增幅为 `100 × (实测速度 / 原版速度 − 1)%`，按未舍入数据计算。包含提示处理的本地吞吐为 `Σtokens / Σwall_s`，不含模型装载、请求间隔或网络耗时。

输入和输出摘要使用小端 int32 token 序列的 SHA-256。相同种子仍可能产生不同文本。短提示的生成速度不能代表长上下文表现或输出质量。原版在两组计时结束后退出时报告了 HIP `SharedSignalPool` 警告，两次退出码均为 0，显存已释放。

`patch_sha256` 和 `dynamic_patch_sha256` 对应发布包内的补丁。带 `measured_` 前缀的对应字段记录实测时使用的补丁哈希。补丁仅改了标题和诊断文字，二进制哈希与逐题计时均来自原始实测。

<a id="wall"></a>

## 含提示处理的吞吐

按相同的 14 条计分请求计算，每行单位为 tok/s。这里只计本地请求用时，包括读取提示和解码，排除模型加载、请求间隔和网络传输。

| 任务 | 原版 Maya | 动态通用 | 静态专精 |
|---|---:|---:|---:|
| 小说 | 21.40 | 24.03 | 26.55 |
| 代码 | 25.44 | 28.78 | 31.73 |

测速使用固定输出上限，可能在回答结束前停止。输出 ID 匹配数仅用于说明两端是否产生相同的 token 序列。完整回答仍需结合具体任务验证。

<a id="reproduce"></a>

## 复现

离线核对随包结果只需 Python 3.10 或更高版本。

```bash
sha256sum -c SHA256SUMS
python3 -B tools/summary.py --dynamic
python3 -B tools/summary.py
python3 -B tests/test_benchmark.py
```

按 [README](README.md#setup) 准备环境并编译 `stock` 和需要的目标。释放显卡后运行相应命令。基准脚本不管理系统服务或显卡时钟。

**动态通用**

```bash
bash tests/cpu.sh .local/build/dynamic
.local/build/dynamic/build-wave1030/maya-ds4 --wave-test
python3 tools/benchmark.py mixed --reserve 2304 --run
```

`mixed` 会依次加载两次原版和一次动态版。复现脚本只跑速度测试。`benchmark.py novel --dynamic` 和 `benchmark.py code --dynamic` 分别使用独立的原生初始画像，适合单项诊断。复现首页动态版数据请使用上方的 `mixed` 命令。

**静态专精**

```bash
bash tests/cpu.sh
.local/build/service/build-wave1030/maya-ds4 --wave-test
python3 tools/benchmark.py novel --run
python3 tools/benchmark.py code --run
```

在支持 `gpu_metrics` v1.3 的 W6800 上，可加 `--w6800-metrics /sys/class/drm/cardN` 并替换为真实卡号。实测每 140 ms 采样，忙时显存频率中位数为 1,000 MHz。单次 PPT0 标记允许等待恢复后重测一次，连续告警、温度异常、卡频或余量不足会终止测试。动态版最低采样显存余量为小说 866 MiB、代码 869 MiB，静态版对应为 473 和 644 MiB。所有正式请求均一次完成。

运行数据和日志保存在 `.local/runs/` 下。使用 `python3 tools/summary.py novel --dynamic --dir 路径` 检查指定的动态结果。请勿发布 `.local/`。
