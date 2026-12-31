#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Inventory architecture-specific rocBLAS files without loading HIP or a model."""
import argparse
import os
from pathlib import Path
import re


def check(directory, arch):
    files = [p.name for p in directory.iterdir() if p.is_file()]
    pattern = re.compile(r'(?<![a-z0-9])(gfx[0-9][0-9a-f]{2,3})(?![a-z0-9])')
    def targets(names):
        return {m[1] for n in names if (m := pattern.search(n))}
    kernels = targets(f for f in files if f.endswith(('.hsaco', '.co')))
    tables = targets(f for f in files if f.startswith('TensileLibrary'))
    print(directory)
    for label, names in [('kernels', kernels), ('tables', tables)]:
        print(label, ' '.join(sorted(names)) or 'no per-target filenames')
    if (kernels and arch not in kernels) or (tables and arch not in tables):
        print(f'{arch} missing from a per-target file set. Check the rocBLAS selected on the target host.')
        return 1
    if not (kernels and tables):
        print('Inconclusive layout. Test the target GPU with hip-probe --gemm.')
        return 2
    print(f'{arch} filenames found. Verify the loaded libraries with hip-probe --gemm.')
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('directory', type=Path, help='The specific rocBLAS .../library directory to inspect')
    ap.add_argument('--arch', default=os.environ.get('GPU_ARCH'))
    a = ap.parse_args()
    if not re.fullmatch(r'gfx[0-9][0-9a-f]{2,3}', a.arch or ''):
        ap.error('Set GPU_ARCH or pass --arch, for example --arch gfx906')
    try:
        return check(a.directory, a.arch)
    except OSError as e:
        ap.error(str(e))


if __name__ == '__main__':
    raise SystemExit(main())
