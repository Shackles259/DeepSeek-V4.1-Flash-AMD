# AMD GPU compatibility

[![简体中文](docs/tabs/zh.svg)](AMD.md) [![English](docs/tabs/en-current.svg)](AMD.en.md)

[**Online docs · Switch languages in place ↗**](https://shackles259.github.io/DeepSeek-V4.1-Flash-AMD/#en/amd) · [Overview](README.en.md) · [Benchmarks](BENCHMARK.en.md) · [Release notes](RELEASE.en.md) · [Third-party notices](THIRD_PARTY_NOTICES.en.md)

Cards with 32 GB VRAM can start from the same expert rankings, though each target needs its own build. Only the W6800 has full-model numbers. The rows below are starting points.

| GPU | `GPU_ARCH` | Wave | Starting point | Status |
|---|---|---|---|---|
| Radeon PRO W6800 32 GB | `gfx1030` | 32 | Reference settings | Full model |
| [Radeon PRO W7800 32 GB](https://www.amd.com/en/products/graphics/workstations/radeon-pro/w7800.html) | `gfx1100` | 32 | Start at 32K, reserve 2,304 MiB mixed or 2,048 MiB static | Cross-built only |
| [Instinct MI50 32 GB](https://www.amd.com/en/products/specifications/accelerators.html) | `gfx906` | 64 | Check BLAS, then stock | Experimental, cross-built only |
| RX 7900 XTX 24 GB | `gfx1100` | 32 | Start at 8K–32K, check residency | Untested |
| Other dGPUs | Probe | Query | Check upstream target lists | Unverified |

See AMD's [ROCm 7.1.1 Linux matrix](https://rocm.docs.amd.com/projects/install-on-linux/en/docs-7.1.1/reference/system-requirements.html) and [HIP wave-size docs](https://rocm.docs.amd.com/projects/HIP/en/docs-7.1.1/how-to/hip_cpp_language_extensions.html#warpsize).

## A. Identify GPU and check BLAS

Run these commands from the project root on a host with HIP and hipBLAS development packages. Verify the HIP ordinal and PCI address.

```bash
export PROJECT="$PWD"
mkdir -p .local
hipconfig --version
rocminfo | grep -E 'Name: +gfx|Marketing Name:|Wavefront Size:'
hipcc -std=c++17 tools/hip_probe.cpp -lhipblas -o .local/hip-probe
.local/hip-probe
```

Set `GPU_ID` and `GPU_ARCH` (strip suffixes like `:xnack-`), then run `--gemm` on an idle GPU.

```bash
export GPU_ID=0
export GPU_ARCH=gfx1100
export BUILD_ROOT="$PROJECT/.local/targets/$GPU_ARCH/build"
export CFG_DIR="$PROJECT/.local/targets/$GPU_ARCH/config"
.local/hip-probe --gemm "$GPU_ID"
```

When `GPU_ARCH` is set, the probe checks it against the selected device before GEMM. The optional offline inventory below checks filenames in one specific library directory. Exit 0 means both file sets list the target, 1 means a per-target set lacks it, and 2 means inconclusive or invalid input. A real GEMM remains necessary.

```bash
# Example directory on this Linux host. Select the actual library directory on yours.
python3 tools/rocblas_check.py /usr/lib/x86_64-linux-gnu/rocblas/5.1.0/library --arch gfx906
```

Expect `SGEMM 128x128 OK`. Fix any runtime or device issues before downloading the model.

## B. Card-specific notes

Both `dynamic` and `service` passed cross-build, target and configuration checks for `gfx1100` and `gfx906`. Run full inference on the target machine before deployment.

### Radeon PRO W7800 · `gfx1100`

The pinned Maya code includes rocWMMA in the shared build. Keep 32-lane reductions. If the build misses `rocwmma/rocwmma.hpp` or `internal/accessors.hpp`, install the [full headers](https://rocm.docs.amd.com/projects/rocWMMA/en/docs-7.1.0/install/installation.html) or clone a matching ROCm tag before setup and compilation.

```bash
git clone --depth 1 --branch rocm-7.1.0 https://github.com/ROCm/rocWMMA.git .local/rocWMMA
INC="$PROJECT/.local/rocWMMA/library/include"
test -f "$INC/rocwmma/rocwmma.hpp" && test -f "$INC/rocwmma/internal/accessors.hpp"
export ROCWMMA_INCLUDE="$INC"
export CPLUS_INCLUDE_PATH="$INC${CPLUS_INCLUDE_PATH:+:$CPLUS_INCLUDE_PATH}"
```

`build.sh` checks both headers before creating its build directory and auto-detects the local checkout above. After repairing a header preflight failure, rerun the same command.

### Instinct MI50 · `gfx906`

MI50 is end-of-support per [AMD's notice](https://rocm.docs.amd.com/en/docs-6.0.0/about/release-notes.html#amd-instinct-mi50-end-of-support-notice). Our host can compile for `gfx906` but lacks its rocBLAS device files. The target needs a matching HIP/hipBLAS/rocBLAS stack. On an existing ROCm 6.x setup, [upstream Maya](https://github.com/mw00/project-maya/blob/51748ca0ee993e970e7dd15f06bbac624531e102/docs/AMD_MAYA.md) accepts `MAYA_HIP_ALLOW_ROCM6=1` to bypass the version check (untested here).

```bash
find "${ROCM_ROOT:-/usr}/lib" -ipath '*rocblas*' -iname '*gfx906*' -print | head
```

Maya’s [hip_backend.cmake](https://github.com/mw00/project-maya/blob/51748ca0ee993e970e7dd15f06bbac624531e102/cmake/hip_backend.cmake) sets `MAYA_HIP_WAVE64=1` for `gfx906`, and its [compat header](https://github.com/mw00/project-maya/blob/51748ca0ee993e970e7dd15f06bbac624531e102/include/maya/hip_compat/intrinsics.hpp) maps each wave64 onto two logical 32-lane groups. Keep the 32-lane indices, masks and shuffle widths, and build for the actual architecture reported by the device.

### RX 7900 XTX · `gfx1100`

The XTX shares the W7800 compiler target. Its 24 GB of VRAM holds fewer experts. Start at `8192` in place of `32768` below. Check cache hits and free memory before increasing the context.

### Other GPUs

Check the target lists in both `cmake/hip_backend.cmake` and `maya.py` (the installer can be narrower than CMake), and revalidate profile shapes for other models or quantizations.

<a id="toolchain"></a>

## C. Build, validate, and serve

Use [README](README.en.md#setup) to set `PROJECT`, `MAYA_SRC`, `MAYA_PACK`, `GGML_SRC`, and the variables from section A (change `--gpu 0 --context 262144` to `--gpu "$GPU_ID" --context 32768` on fresh setup). For `/opt/rocm` toolchains, export these first.

```bash
export ROCM_ROOT=/opt/rocm
export ROCM_PATH="$ROCM_ROOT"
export LLVM_BIN="$ROCM_ROOT/llvm/bin"
export CC="$LLVM_BIN/clang" CXX="$LLVM_BIN/clang++" HIP_COMPILER="$LLVM_BIN/clang++"
export PATH="$ROCM_ROOT/bin:$LLVM_BIN:$PATH"
```

Start with stock Maya on the selected device. Run one GPU at a time.

```bash
unset GPU_MAX_HW_QUEUES HSA_ENABLE_SDMA MAYA_WV1030
bash tools/build.sh stock
python3 tools/configure.py stock --gpu "$GPU_ID" --context 32768 --driver-defaults --out "$CFG_DIR"
(cd "$MAYA_SRC" && python3 -m serve.server --engine maya \
  --config "$CFG_DIR/stock.json" --host 127.0.0.1 --port 8041)
```

Send one request, stop the server with Ctrl+C and wait for VRAM to clear. Build the service and check both CMake targets against the probe.

```bash
TARGET=dynamic
bash tools/build.sh "$TARGET"
engine="$BUILD_ROOT/$TARGET/build-wave1030"
grep -E '^(CMAKE_HIP_ARCHITECTURES|Q4_HIP_ARCHITECTURES):' "$engine/CMakeCache.txt"
HIP_VISIBLE_DEVICES="$GPU_ID" "$engine/maya-ds4" --wave-test
```

Expect `WavePass 12 markov, 96 verify+bonus, 648 outputs exact`. For `invalid device function` or `no kernel image`, check device visibility, build targets and runtime libraries, then rebuild in an empty directory.

Choose the block matching your build. Use driver defaults and adjust the 16-worker limit for your CPU. The benchmark loads the full model and needs an idle GPU.

**Mixed workloads** · `TARGET=dynamic`

```bash
hw=(--gpu "$GPU_ID" --context 32768 --reserve 2304 --cpu-threads 16 --driver-defaults)
python3 tools/benchmark.py mixed "${hw[@]}" --run
python3 tools/configure.py dynamic --mixed "${hw[@]}" --out "$CFG_DIR"
(cd "$MAYA_SRC" && python3 -m serve.server --engine maya \
  --config "$CFG_DIR/dynamic.json" --host 127.0.0.1 --port 8041)
```

**Static workloads** · `TARGET=service`

For the static presets, run the build and kernel check above with `TARGET=service`. Choose `MODE=novel` for fiction or `MODE=code` for programming.

```bash
MODE=novel
hw=(--gpu "$GPU_ID" --context 32768 --reserve 2048 --cpu-threads 16 --driver-defaults)
python3 tools/benchmark.py "$MODE" "${hw[@]}" --run
python3 tools/configure.py "$MODE" "${hw[@]}" --out "$CFG_DIR"
(cd "$MAYA_SRC" && python3 -m serve.server --engine maya \
  --config "$CFG_DIR/$MODE.json" --host 127.0.0.1 --port 8041)
```

The benchmark applies `--gpu`, `--context` and `--driver-defaults` to both engines. Other tuning applies only to the service. Stock keeps Maya’s 3,072 MiB discrete GPU reserve. Use a new config directory for each set of parameters.

## D. Tuning order

| Symptom | Suggested check |
|---|---|
| Low VRAM | Try an 8K context, then more reserve. |
| Spare VRAM | Increase the context in steps and test long inputs. |
| Slow drafting | For static presets, adjust one block at a time with `--draft-vram`. Mixed mode fixes its slot counts. |
| CPU stalls | Try 16, 24 or 32 threads within the physical core count. |
| Unexpected speed | Check loaded clocks, residency and driver logs. Clock and display settings are device specific. |
