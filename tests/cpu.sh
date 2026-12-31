#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Exercise compiled CPU paths from a patched Maya build. No model or GPU required.
set -euo pipefail
root=$(cd "$(dirname "$0")/.." && pwd)
tree=${1:-${BUILD_ROOT:-$root/.local/build}/service}
obj="$tree/build-wave1030"
ggml=${GGML_SRC:-${MAYA_SRC:?Set MAYA_SRC or GGML_SRC}/third_party/llama.cpp}/ggml
scratch=$(mktemp -d)
trap 'rm -rf -- "$scratch"' EXIT
for t in qtest stress; do
    "${CXX:-clang++-21}" -std=c++17 -O3 -DNDEBUG -pthread -I"$tree/src/ds4" \
      -I"$ggml/include" -I"$ggml/src" -I"$tree/include" "$root/tests/$t.cpp" \
      "$obj/CMakeFiles/maya-ds4.dir/src/ds4/ds4_iq_cpu.cpp.o" "$obj/libmaya_kernels_cpu.a" \
      "$obj"/ggml/src/libggml-{cpu,base}.a -lm -o "$scratch/$t"
    "$scratch/$t"
done
