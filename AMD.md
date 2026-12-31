# 其他 AMD 显卡 · Other AMD GPUs

[项目首页 · Back to README](README.md)

同为 32 GB 的卡可以先复用专家排序，编译时需要指定本卡架构。目前只有 W6800 跑过完整模型，下面其他卡的参数都只是调试起点。  
Cards with 32 GB VRAM can start from the same expert rankings, though each target needs its own build. Only the W6800 has full-model numbers. The rows below are starting points.

| 显卡 / GPU | `GPU_ARCH` | 波前 / Wave | 起点建议 / Starting point | 验证状态 / Status |
|---|---|---|---|---|
| Radeon PRO W6800 32 GB | `gfx1030` | 32 | 使用默认配置 / Reference settings | 完整模型实测 / Full model |
| [Radeon PRO W7800 32 GB](https://www.amd.com/en/products/graphics/workstations/radeon-pro/w7800.html) | `gfx1100` | 32 | 32K 上下文，动态 2,304 MiB，静态 2,048 MiB / Start at 32K, reserve 2,304 MiB mixed or 2,048 MiB static | 仅交叉编译 / Cross-built only |
| [Instinct MI50 32 GB](https://www.amd.com/en/products/specifications/accelerators.html) | `gfx906` | 64 | 先验 BLAS，再跑原版 / Check BLAS, then stock | 实验性，仅交叉编译 / Cross-built only |
| RX 7900 XTX 24 GB | `gfx1100` | 32 | 先测 8K–32K，看专家驻留数 / Start at 8K–32K, check residency | 未实测 / Untested |
| 其他独显 / Other dGPUs | 探测为准 / Probe | 查询为准 / Query | 先核对上游目标列表 / Check upstream target lists | 未验证 / Unverified |

支持矩阵和波前说明见 AMD [ROCm 7.1.1 Linux 支持表](https://rocm.docs.amd.com/projects/install-on-linux/en/docs-7.1.1/reference/system-requirements.html)与 [HIP 波前文档](https://rocm.docs.amd.com/projects/HIP/en/docs-7.1.1/how-to/hip_cpp_language_extensions.html#warpsize)。  
See AMD's [ROCm 7.1.1 Linux matrix](https://rocm.docs.amd.com/projects/install-on-linux/en/docs-7.1.1/reference/system-requirements.html) and [HIP wave-size docs](https://rocm.docs.amd.com/projects/HIP/en/docs-7.1.1/how-to/hip_cpp_language_extensions.html#warpsize).

## A. 探测设备与 BLAS · Identify GPU and check BLAS

请在项目根目录运行命令。目标环境需要 HIP 和 hipBLAS 开发包。先核对 HIP 编号和 PCI 地址。  
Run these commands from the project root on a host with HIP and hipBLAS development packages. Verify the HIP ordinal and PCI address.

```bash
export PROJECT="$PWD"
mkdir -p .local
hipconfig --version
rocminfo | grep -E 'Name: +gfx|Marketing Name:|Wavefront Size:'
hipcc -std=c++17 tools/hip_probe.cpp -lhipblas -o .local/hip-probe
.local/hip-probe
```

按输出设置 `GPU_ID` 和 `GPU_ARCH`（若带 `:xnack-` 后缀只取冒号前），GPU 空闲时跑一下 `--gemm`（示例为 W7800，MI50 改成 `gfx906`）。  
Set `GPU_ID` and `GPU_ARCH` (strip suffixes like `:xnack-`), then run `--gemm` on an idle GPU.

```bash
export GPU_ID=0
export GPU_ARCH=gfx1100
export BUILD_ROOT="$PROJECT/.local/targets/$GPU_ARCH/build"
export CFG_DIR="$PROJECT/.local/targets/$GPU_ARCH/config"
.local/hip-probe --gemm "$GPU_ID"
```

若设置了 `GPU_ARCH`，探针会在矩阵计算前核对选中设备的实际架构，避免测错卡。可选的离线检查只读取指定目录的文件名，适合检查 MI50 的运行库。返回 0 表示两类文件都存在，1 表示某类文件缺少目标架构，2 表示无法判断或参数有误。仍需用实机跑 GEMM。

When `GPU_ARCH` is set, the probe checks it against the selected device before GEMM. The optional offline inventory below checks filenames in one specific library directory. Exit 0 means both file sets list the target, 1 means a per-target set lacks it, and 2 means inconclusive or invalid input. A real GEMM remains necessary.

```bash
# Example directory on this Linux host. Select the actual library directory on yours.
python3 tools/rocblas_check.py /usr/lib/x86_64-linux-gnu/rocblas/5.1.0/library --arch gfx906
```

正常会打印 `SGEMM 128x128 OK`。若失败先检查运行库和设备。  
Expect `SGEMM 128x128 OK`. Fix any runtime or device issues before downloading the model.

## B. 显卡特定依赖 · Card-specific notes

已交叉编译 `dynamic` 和 `service`，并核对架构、内核选择和配置。这里的交叉编译覆盖 `gfx1100` 和 `gfx906`。完整推理仍需目标机实测。  
Both `dynamic` and `service` passed cross-build, target and configuration checks for `gfx1100` and `gfx906`. Run full inference on the target machine before deployment.

**W7800 / `gfx1100`**　保留 32 线程归约。固定版本的 Maya 会编译包含 rocWMMA 的共享代码，如果报缺少 `rocwmma/rocwmma.hpp` 或 `internal/accessors.hpp`，安装[完整头文件](https://rocm.docs.amd.com/projects/rocWMMA/en/docs-7.1.0/install/installation.html)，或拉一份匹配版本的源码（下方为 ROCm 7.1.0 示例），在安装和编译前设好头文件路径。  
Keep 32-lane reductions. If the build misses `rocwmma/rocwmma.hpp` or `internal/accessors.hpp`, install the [full headers](https://rocm.docs.amd.com/projects/rocWMMA/en/docs-7.1.0/install/installation.html) or clone a matching ROCm tag before setup and compilation.

```bash
git clone --depth 1 --branch rocm-7.1.0 https://github.com/ROCm/rocWMMA.git .local/rocWMMA
INC="$PROJECT/.local/rocWMMA/library/include"
test -f "$INC/rocwmma/rocwmma.hpp" && test -f "$INC/rocwmma/internal/accessors.hpp"
export ROCWMMA_INCLUDE="$INC"
export CPLUS_INCLUDE_PATH="$INC${CPLUS_INCLUDE_PATH:+:$CPLUS_INCLUDE_PATH}"
```

`build.sh` 先检查两份头文件，通过后才创建编译目录。它会自动识别上面的本地目录。头文件检查失败时，补齐后重跑同一命令即可。

`build.sh` checks both headers before creating its build directory and auto-detects the local checkout above. After repairing a header preflight failure, rerun the same command.

**MI50 / `gfx906`**　AMD 已停止支持 MI50（[说明](https://rocm.docs.amd.com/en/docs-6.0.0/about/release-notes.html#amd-instinct-mi50-end-of-support-notice)），本机虽能编出 `gfx906` 代码，但 rocBLAS 目录里没有对应设备库，需要目标机自带匹配的 HIP / hipBLAS / rocBLAS。如果已有可用的 ROCm 6.x 环境，安装器支持按[上游文档](https://github.com/mw00/project-maya/blob/51748ca0ee993e970e7dd15f06bbac624531e102/docs/AMD_MAYA.md)传 `MAYA_HIP_ALLOW_ROCM6=1` 放行版本检查（未在 ROCm 6.x 上实测）。  
MI50 is end-of-support per [AMD's notice](https://rocm.docs.amd.com/en/docs-6.0.0/about/release-notes.html#amd-instinct-mi50-end-of-support-notice). Our host can compile for `gfx906` but lacks its rocBLAS device files. The target needs a matching HIP/hipBLAS/rocBLAS stack. On an existing ROCm 6.x setup, [upstream Maya](https://github.com/mw00/project-maya/blob/51748ca0ee993e970e7dd15f06bbac624531e102/docs/AMD_MAYA.md) accepts `MAYA_HIP_ALLOW_ROCM6=1` to bypass the version check (untested here).

```bash
find "${ROCM_ROOT:-/usr}/lib" -ipath '*rocblas*' -iname '*gfx906*' -print | head
```

另外，Maya 的 [hip_backend.cmake](https://github.com/mw00/project-maya/blob/51748ca0ee993e970e7dd15f06bbac624531e102/cmake/hip_backend.cmake) 会为 `gfx906` 开启 `MAYA_HIP_WAVE64=1`，[兼容层](https://github.com/mw00/project-maya/blob/51748ca0ee993e970e7dd15f06bbac624531e102/include/maya/hip_compat/intrinsics.hpp)把硬件 wave64 拆成两组逻辑 32 线程。应保留 32 线程索引、掩码和 shuffle 宽度，并使用设备实际报告的架构。  
Maya sets `MAYA_HIP_WAVE64=1` for `gfx906`, and its [compat header](https://github.com/mw00/project-maya/blob/51748ca0ee993e970e7dd15f06bbac624531e102/include/maya/hip_compat/intrinsics.hpp) maps each wave64 onto two logical 32-lane groups. Keep the 32-lane indices, masks and shuffle widths, and build for the actual architecture reported by the device.

**RX 7900 XTX / `gfx1100`**　架构与 W7800 相同，24 GB 显存可容纳的专家更少。可先把下方命令中的 `32768` 改为 `8192`，在本机核对缓存命中率和显存余量后再拉长上下文。  
The XTX shares the W7800 compiler target. Its 24 GB of VRAM holds fewer experts. Start at `8192` in place of `32768` below. Check cache hits and free memory before increasing the context.

**其他卡 / Other cards**　先查 `cmake/hip_backend.cmake` 和 `maya.py` 的目标列表（安装器支持范围可能比 CMake 窄）。换模型或量化版本需重新验证画像维度和内核形状。  
Check the target lists in both `cmake/hip_backend.cmake` and `maya.py` (the installer can be narrower than CMake), and revalidate profile shapes for other models or quantizations.

<a id="toolchain"></a>

## C. 编译、验证与启用 · Build, validate, and serve

按 [README](README.md#setup) 设置 `PROJECT`、`MAYA_SRC`、`MAYA_PACK`、`GGML_SRC` 和 A 节变量。首次安装时把 `--gpu 0 --context 262144` 换成 `--gpu "$GPU_ID" --context 32768`。如果用的是 `/opt/rocm` 下的 AMD 官方工具链，还需要设置工具链路径（Ubuntu 系统包可跳过）。  
Use [README](README.md#setup) to set `PROJECT`, `MAYA_SRC`, `MAYA_PACK`, `GGML_SRC`, and the variables from section A (change `--gpu 0 --context 262144` to `--gpu "$GPU_ID" --context 32768` on fresh setup). For `/opt/rocm` toolchains, export these first.

```bash
export ROCM_ROOT=/opt/rocm
export ROCM_PATH="$ROCM_ROOT"
export LLVM_BIN="$ROCM_ROOT/llvm/bin"
export CC="$LLVM_BIN/clang" CXX="$LLVM_BIN/clang++" HIP_COMPILER="$LLVM_BIN/clang++"
export PATH="$ROCM_ROOT/bin:$LLVM_BIN:$PATH"
```

先验证原版。使用实际设备编号，保持单卡。  
Start with stock Maya on the selected device. Run one GPU at a time.

```bash
unset GPU_MAX_HW_QUEUES HSA_ENABLE_SDMA MAYA_WV1030
bash tools/build.sh stock
python3 tools/configure.py stock --gpu "$GPU_ID" --context 32768 --driver-defaults --out "$CFG_DIR"
(cd "$MAYA_SRC" && python3 -m serve.server --engine maya \
  --config "$CFG_DIR/stock.json" --host 127.0.0.1 --port 8041)
```

完成一次生成后按 Ctrl+C 停服，等待显存释放。编译并检查发布版，`CMakeCache.txt` 里的两项架构都应与探针一致。  
Send one request, stop the server with Ctrl+C and wait for VRAM to clear. Build the service and check both CMake targets against the probe.

```bash
TARGET=dynamic
bash tools/build.sh "$TARGET"
engine="$BUILD_ROOT/$TARGET/build-wave1030"
grep -E '^(CMAKE_HIP_ARCHITECTURES|Q4_HIP_ARCHITECTURES):' "$engine/CMakeCache.txt"
HIP_VISIBLE_DEVICES="$GPU_ID" "$engine/maya-ds4" --wave-test
```

合成校验应输出 `WavePass 12 markov, 96 verify+bonus, 648 outputs exact`。出现 `invalid device function` 或 `no kernel image` 时，请核对可见设备、架构和运行库，改用空目录重编。  
Expect `WavePass 12 markov, 96 verify+bonus, 648 outputs exact`. For `invalid device function` or `no kernel image`, check device visibility, build targets and runtime libraries, then rebuild in an empty directory.

按目标选择下列一组命令。使用驱动默认设置，将 16 改成适合本机的 CPU 线程数。复测会加载完整模型，显卡空闲后运行。  
Choose the block matching your build. Use driver defaults and adjust the 16-worker limit for your CPU. The benchmark loads the full model and needs an idle GPU.

**动态通用 / Mixed workloads** · `TARGET=dynamic`

```bash
hw=(--gpu "$GPU_ID" --context 32768 --reserve 2304 --cpu-threads 16 --driver-defaults)
python3 tools/benchmark.py mixed "${hw[@]}" --run
python3 tools/configure.py dynamic --mixed "${hw[@]}" --out "$CFG_DIR"
(cd "$MAYA_SRC" && python3 -m serve.server --engine maya \
  --config "$CFG_DIR/dynamic.json" --host 127.0.0.1 --port 8041)
```

**静态专精 / Static workloads** · `TARGET=service`

将 C 节中 `TARGET=dynamic` 改成 `TARGET=service` 后运行上方构建与内核校验。下面以小说为例，代码任务将 `MODE` 改成 `code`。  
For the static presets, run the build and kernel check above with `TARGET=service`. Choose `MODE=novel` for fiction or `MODE=code` for programming.

```bash
MODE=novel
hw=(--gpu "$GPU_ID" --context 32768 --reserve 2048 --cpu-threads 16 --driver-defaults)
python3 tools/benchmark.py "$MODE" "${hw[@]}" --run
python3 tools/configure.py "$MODE" "${hw[@]}" --out "$CFG_DIR"
(cd "$MAYA_SRC" && python3 -m serve.server --engine maya \
  --config "$CFG_DIR/$MODE.json" --host 127.0.0.1 --port 8041)
```

基准测试两边共享 `--gpu`、`--context` 和 `--driver-defaults`，其余调参仅用于发布版。原版保留独显默认的 3,072 MiB 预留。更换配置时用新目录保存，保留原有文件。  
The benchmark applies `--gpu`, `--context` and `--driver-defaults` to both engines. Other tuning applies only to the service. Stock keeps Maya’s 3,072 MiB discrete GPU reserve. Use a new config directory for each set of parameters.

## D. 调参顺序 · Tuning order

| 现象 / Symptom | 建议 / Suggested check |
|---|---|
| 显存不足 / Low VRAM | 先缩到 8K 上下文，再试 `--reserve 2560` 或 `3072`。 / Try an 8K context, then more reserve. |
| 显存充足 / Spare VRAM | 从 32K 逐步增大，实测长提示。 / Increase the context in steps and test long inputs. |
| 草稿较慢 / Slow drafting | 静态版每次仅改一层。混合版固定槽位。 / For static presets, adjust one block at a time with `--draft-vram`. Mixed mode fixes its slot counts. |
| CPU 等待 / CPU stalls | 在物理核数内测试 16、24、32 线程。 / Try 16, 24 or 32 threads within the physical core count. |
| 速度异常 / Unexpected speed | 核对忙时显存频率、专家驻留和驱动日志。 / Check loaded clocks, residency and driver logs. Clock and display settings are device specific. |
