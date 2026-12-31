#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Export the pinned commit into an empty build directory. Never patch the input repo.
set -euo pipefail
root=$(cd "$(dirname "$0")/.." && pwd)
variant=${1:-service}
arch=${GPU_ARCH:-gfx1030}
if [[ ! "$arch" =~ ^gfx[0-9][0-9a-f]{2,3}$ ]]; then
    echo 'GPU_ARCH must be one bare target, e.g. gfx1030, gfx1100 or gfx906.' >&2
    exit 2
fi
base="$root/.local/build"
if [[ "$arch" != gfx1030 ]]; then
    base="$base/$arch"
    echo "Cross-target build for $arch. This project has measured only gfx1030 on a W6800." >&2
fi
if [[ "$arch" = gfx906 ]]; then
    echo 'Experimental wave64 target. Confirm HIP and rocBLAS support for gfx906 before use.' >&2
fi
case "$variant" in stock|service|dynamic) ;; *) echo 'Choose stock, service or dynamic' >&2;exit 2;; esac
: "${MAYA_SRC:?Path to a local git clone of Project Maya is required}"
maya=$(cd "$MAYA_SRC" && pwd)
ggml=$(cd "${GGML_SRC:-$maya/third_party/llama.cpp}" && pwd)
rev=$(cat "$root/MAYA_REV")
ggrev=$(cat "$root/GGML_REV")
git -C "$maya" cat-file -e "$rev^{commit}"
test -f "$ggml/ggml/CMakeLists.txt" || { echo "Set GGML_SRC to llama.cpp $ggrev" >&2; exit 1; }
if [[ -e "$ggml/.git" ]]; then
    [[ $(git -C "$ggml" rev-parse HEAD) = "$ggrev" ]] || { echo "Expected llama.cpp at $ggrev" >&2;exit 1; }
else
    echo "ggml from an archive. Confirm it matches llama.cpp $ggrev." >&2
fi
rocm=${ROCM_ROOT:-/usr}
llvm=${LLVM_BIN:-/usr/lib/llvm-21/bin}
export PATH="$llvm:$PATH"
export CC="${CC:-/usr/bin/clang-21}" CXX="${CXX:-/usr/bin/clang++-21}"
hip="${HIP_COMPILER:-$llvm/clang++}"
# Fail before allocating a build directory. A local rocWMMA checkout
# is enough for gfx11/12 and requires no system-wide header install.
case "$arch" in
    gfx11*|gfx12*)
        inc=${ROCWMMA_INCLUDE:-}
        if [[ -z "$inc" && -d "$root/.local/rocWMMA/library/include" ]]; then
            inc="$root/.local/rocWMMA/library/include"
        fi
        if [[ -n "$inc" ]]; then
            inc=$(cd "$inc" && pwd)
            if [[ ! -f "$inc/rocwmma/rocwmma.hpp" || ! -f "$inc/rocwmma/internal/accessors.hpp" ]]; then
                echo 'ROCWMMA_INCLUDE needs a complete library/include tree.' >&2
                exit 1
            fi
            export CPLUS_INCLUDE_PATH="$inc${CPLUS_INCLUDE_PATH:+:$CPLUS_INCLUDE_PATH}"
        fi
        if ! "$hip" -x c++ -std=c++17 -E -I"$rocm/include" - >/dev/null <<'CHECK'
#if !__has_include(<rocwmma/rocwmma.hpp>) || !__has_include(<rocwmma/internal/accessors.hpp>)
#error Incomplete rocWMMA installation
#endif
CHECK
        then
            echo 'Set ROCWMMA_INCLUDE to a complete rocWMMA library/include directory and retry.' >&2
            exit 1
        fi
        ;;
esac
out="${BUILD_ROOT:-$base}/$variant"
mkdir -p "$(dirname "$out")"
mkdir "$out" || { echo 'Use a fresh BUILD_ROOT or an unused variant directory.' >&2; exit 1; }
out=$(cd "$out" && pwd)
git -C "$maya" archive "$rev" | tar -xf - -C "$out"
cd "$out"
export GIT_CEILING_DIRECTORIES="$(dirname "$out")"
if [[ "$variant" != stock ]]; then
    git apply --check "$root/patches/service.patch"
    git apply "$root/patches/service.patch"
    if [[ "$variant" = dynamic ]]; then
        git apply --check "$root/patches/dynamic.patch"
        git apply "$root/patches/dynamic.patch"
    fi
    test -f src/ds4/wv1030.h
fi
cmake -G Ninja -B build-wave1030 -S . -DCMAKE_BUILD_TYPE=Release \
 -DMAYA_ENABLE_HIP=ON -DMAYA_ENABLE_CUDA=OFF -DMAYA_PREFILL_MMQ=ON \
 -DMAYA_NATIVE_EXPERTS=ON -DMAYA_BUILD_TESTS=OFF "-DCMAKE_HIP_ARCHITECTURES=$arch" \
 "-DQ4_HIP_ARCHITECTURES=$arch" "-DCMAKE_HIP_COMPILER=$hip" \
 "-DCMAKE_PREFIX_PATH=$rocm" -DMAYA_GGML_DIR="$ggml" "-DCMAKE_HIP_COMPILER_ROCM_ROOT=$rocm"
grep -Eq "^CMAKE_HIP_ARCHITECTURES:[^=]+=$arch$" build-wave1030/CMakeCache.txt
grep -Eq "^Q4_HIP_ARCHITECTURES:[^=]+=$arch$" build-wave1030/CMakeCache.txt
cmake --build build-wave1030 --target maya-ds4 -j "${JOBS:-8}"
bin="$out/build-wave1030/maya-ds4"
"$bin" --version
if [[ "$variant" != stock ]]; then
    modes=(11 15)
    if [[ "$variant" = dynamic ]]; then modes+=(31); fi
    for mode in "${modes[@]}"; do
        test "$(MAYA_WV1030=$mode "$bin" --wave-config)" = "$mode"
    done
fi
printf 'Executable %s\n' "$bin"
