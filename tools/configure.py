#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Generate a local Maya config without editing an existing service or model."""
import argparse
import csv
import hashlib
import json
import os
import re
import struct
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TABLES = ROOT / 'profiles'
MODES = json.loads((TABLES / 'index.json').read_text(encoding='utf-8'))
ARCH = os.environ.get('GPU_ARCH') or 'gfx1030'
if not re.fullmatch(r'gfx[0-9][0-9a-f]{2,3}', ARCH):
    raise ValueError('Use one bare GPU_ARCH, for example gfx1100')
SUFFIX = '' if ARCH == 'gfx1030' else ARCH
BUILD = Path(os.environ.get('BUILD_ROOT') or ROOT / '.local/build' / SUFFIX).resolve()
CONFIG = ROOT / '.local/config' / SUFFIX


def require(condition, msg):
    if not condition:
        raise ValueError(msg)


def profile_bytes(mode):
    spec = MODES[mode]
    with (TABLES / (spec['profile'] + '.csv')).open(encoding='ascii', newline='') as f:
        rows = [list(map(int, r)) for r in csv.reader(f)]
    require(len(rows) == 43 and all(len(r) == 384 for r in rows), 'Expected 43 x 384 counters')
    require(all(not any(r[128:]) for r in rows[40:]), 'DSpark padding must be zero')
    raw = b''.join(struct.pack('<384I', *r) for r in rows)
    require(hashlib.sha256(raw).hexdigest() == spec['sha256'], f'Bad profile hash for {mode}')
    return raw


def put_once(path, content):
    """Never overwrite an existing config or profile, including a symlink."""
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    require(not path.is_symlink(), f'Refusing symlink {path}')
    try:
        with path.open('xb') as f:
            f.write(content)
    except FileExistsError:
        require(path.is_file() and path.read_bytes() == content,
                f'Different contents at {path}. Choose a new output directory.')


def local_paths():
    require(all(os.environ.get(k) for k in ('MAYA_SRC', 'MAYA_PACK')),
            'Export MAYA_SRC and MAYA_PACK first')
    src, pack = [Path(os.environ[k]).resolve() for k in ('MAYA_SRC', 'MAYA_PACK')]
    require((src / 'serve/server.py').is_file(), 'Expected a Project Maya source tree')
    version = (src / 'VERSION').read_text().strip()
    require(version == '1.2.35', f'Expected Maya 1.2.35, found {version}')
    if (src / '.git').exists():
        head = subprocess.check_output(['git', '-C', str(src), 'rev-parse', 'HEAD'], text=True).strip()
        require(head == (ROOT / 'MAYA_REV').read_text().strip(), 'Use the revision in MAYA_REV')
    for item in ('ds4.txt', 'engram.bin', 'tensors.txt', 'tokenizer/vocab.json', 'tokenizer/chat_template.jinja'):
        require((pack / item).is_file(), f'Missing pack file {item}')
    meta = dict(line.split(maxsplit=1) for line in (pack / 'ds4.txt').read_text().splitlines()
                if len(line.split()) >= 2)
    required = dict(model_name='DeepSeek-V4.1-Flash-1214 Maya-M', vocab_size='129280',
                    hidden_size='5120', num_hidden_layers='40', n_routed_experts='384',
                    dspark_block_size='5', dspark_markov_rank='256', dspark_n_routed_experts='128')
    for k, v in required.items():
        require(meta.get(k) == v, f'Unsupported or missing {k} in ds4.txt')
    base = Path(meta['model_dir'])
    files = [base / l.split(maxsplit=2)[2] for l in (pack / 'tensors.txt').read_text().splitlines()
             if l.startswith('file ')]
    require(len(files) == 7 and sum(p.suffix == '.gguf' for p in files) == 6
            and any(p.name == 'dspark-xs2.bin' for p in files), 'Expected six GGUF shards and DSpark XS2')
    for p in files:
        require(p.is_file() and p.stat().st_size > 0, f'Missing or empty model file {p.name}')
    return src, pack


def draft_limits(text):
    values = text.split(',')
    if len(values) != 3 or any(not re.fullmatch(r'[0-9]{1,3}', v) or int(v) > 128 for v in values):
        raise argparse.ArgumentTypeError('Use three DSpark caps in 0..128, e.g. 102,84,40')
    return ','.join(str(int(v)) for v in values)


def bounded(lo, hi):
    def number(text):
        n = int(text)
        if not lo <= n <= hi:
            raise argparse.ArgumentTypeError(f'Expected a number between {lo} and {hi}')
        return n
    return number


def hardware_args(ap):
    ap.add_argument('--gpu', type=bounded(0, 65535), default=0, help='Single visible HIP ordinal')
    ap.add_argument('--context', type=bounded(512, 262144), default=262144, help='Context ceiling in tokens')
    ap.add_argument('--cpu-threads', type=bounded(1, 100000), help='CPU worker limit, default 32 for static')
    ap.add_argument('--reserve', type=bounded(1, 1048576), help='VRAM reserve in MiB, at least the profile default')
    ap.add_argument('--draft-vram', type=draft_limits, help='DSpark slot limits, e.g. 102,84,40')
    ap.add_argument('--driver-defaults', action='store_true', help='Omit W6800 queue and SDMA overrides')


def hardware_options(a):
    return {k: getattr(a, k) for k in ('gpu', 'context', 'cpu_threads', 'reserve', 'draft_vram', 'driver_defaults')}


def make(mode, out, exe=None, reserve=None, *, gpu=0, context=262144,
         cpu_threads=None, draft_vram=None, driver_defaults=False):
    src, pack = local_paths()
    spec = MODES[mode]
    if exe is None:
        exe = BUILD / spec['variant'] / 'build-wave1030' / 'maya-ds4'
    exe = Path(exe).resolve()
    require(exe.is_file() and os.access(exe, os.X_OK), f'Build or supply the executable {exe}')
    cache = exe.parent / 'CMakeCache.txt'
    if cache.is_file():
        for key in ('CMAKE_HIP_ARCHITECTURES', 'Q4_HIP_ARCHITECTURES'):
            hit = re.search(r'^' + key + r':[^=\n]+=(.+)$', cache.read_text(), re.M)
            if hit:
                targets = [v.split(':', 1)[0] for v in hit[1].strip().split(';')]
                require(ARCH in targets, f'Expected {ARCH}, found {targets} in {key}')
    if 'MAYA_WV1030' in spec:
        selected = spec['MAYA_WV1030']
        proc = subprocess.run([str(exe), '--wave-config'], text=True, capture_output=True,
                              env=dict(os.environ, MAYA_WV1030=selected), timeout=15)
        require(proc.returncode == 0 and proc.stdout.strip() == selected,
                f'Expected a {mode} compatible build (selector {selected}). Check your build target.')
    if mode == 'stock':
        require(cpu_threads is None and draft_vram is None and reserve is None,
                'Keep Maya stock settings for the reference run')
    if reserve is None:
        reserve = spec['reserve_mib']
    require(reserve >= spec['reserve_mib'], 'Only increases to the measured reserve are supported')
    args = ['--pack', str(pack), '--max-context', str(context), '--tp', '1', '--threads', 'on',
            '--parallel', '1', '--vision', 'off', '--reserve-mib', str(reserve), '--dspark', 'on']
    # maya.py hip_reserve_mib() and mark_reserve() for a discrete GPU.
    if mode == 'stock':
        env = {'MAYA_VRAM_RESERVE_SETUP_MB': str(reserve)}
    else:
        env = dict(MAYA_VRAM_RESERVE_SETUP_MB='0', MAYA_DS4_LATE_MB='384')
    # Same HIP transport on both builds. No expert or sampler tuning for stock.
    if driver_defaults:
        for key in ('GPU_MAX_HW_QUEUES', 'HSA_ENABLE_SDMA'):
            require(key not in os.environ, f'Unset {key} before requesting driver defaults')
    else:
        env.update(GPU_MAX_HW_QUEUES='3', HSA_ENABLE_SDMA='0')
    if 'profile' in spec:
        dest = out / (spec['profile'] + '-' + spec['sha256'][:12] + '.bin')
        put_once(dest, profile_bytes(mode))
        args.extend(['--expert-profile', str(dest), '--profile-readonly', '--no-expert-cache',
                     '--cpu-threads', str(cpu_threads or 32), '--dspark-conf', spec['conf']])
        env.update(MAYA_DS4_DRAFT_VRAM=spec['draft_vram'], MAYA_DS4_PROMPT_PICK='length:128',
                   MAYA_DS4_DSPARK_CUM=spec['cum'])
    elif cpu_threads is not None:
        args.extend(['--cpu-threads', str(cpu_threads)])
    if spec.get('repeatable'):
        args.append('--repeatable')
        env['MAYA_DS4_LAST_WINDOW'] = '1'
    if draft_vram is not None:
        env['MAYA_DS4_DRAFT_VRAM'] = draft_limits(draft_vram)
    if 'MAYA_WV1030' in spec:
        env['MAYA_WV1030'] = spec['MAYA_WV1030']
    require(not os.environ.get('MAYA_WV1030'), 'Unset MAYA_WV1030 in the parent shell first')
    return dict(exe=str(exe), args=args, cwd=str(src), tokenizer=str(pack / 'tokenizer'),
                backend='hip', model_name='deepseek-v4.1-flash-1214', gpu=[gpu],
                sampling=dict(temperature=1.0, top_p=1.0), reasoning_effort='high',
                lib_dirs=[str(Path(os.environ.get('ROCM_ROOT') or '/usr') / 'lib')], port=8041, host='127.0.0.1', env=env,
                log=str(out / (mode + '.log')),
                installer=dict(family='deepseek', quant='DeepSeek-V4.1-Flash-1214',
                               ds4_quant='1214-maya-m', ablate='off'))


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('mode', choices=list(MODES))
    ap.add_argument('--exe', type=Path, help='Path to a trusted maya-ds4 executable')
    ap.add_argument('--out', type=Path, default=CONFIG)
    ap.add_argument('--mixed', action='store_true', help='Automatic routing with the dynamic build')
    hardware_args(ap)
    a = ap.parse_args()
    os.umask(0o077)
    try:
        out = a.out.resolve()
        config = make(a.mode, out, a.exe, **hardware_options(a))
        if a.mixed:
            require(a.draft_vram is None, 'The mixed preset sets its own DSpark slots')
            from mixed import apply_settings
            apply_settings(config, out)
        path = out / (a.mode + '.json')
        put_once(path, (json.dumps(config, indent=2) + '\n').encode())
        print(path)
    except (OSError, ValueError, subprocess.SubprocessError) as e:
        ap.error(str(e))


if __name__ == '__main__':
    main()
