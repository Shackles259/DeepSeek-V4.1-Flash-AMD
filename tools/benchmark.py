#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Compare an unmodified Project Maya build with one DeepSeek-V4.1-Flash-AMD preset."""
import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import threading
import time

from configure import ARCH, BUILD, MODES, ROOT, hardware_args, hardware_options, local_paths, make, require
from w6800_metrics import Capture, check_health, read_device, retry_ppt, settle, wait_ready

PROJECT_NAME = 'DeepSeek-V4.1-Flash-AMD'


def digest(ids):
    return hashlib.sha256(struct.pack(f'<{len(ids)}i', *ids)).hexdigest()


def file_hash(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def render(pack, schedule, chat_parts):
    tok, template, _ = chat_parts(dict(tokenizer=str(pack / 'tokenizer'), reasoning_effort='high'))
    encoded = {}
    for key, row in schedule['tasks'].items():
        text = template.render([dict(role='user', content=row['prompt'])], enable_thinking=False)
        ids = list(tok.encode(text, parse_special=True))
        require(len(ids) == row['input_tokens'] and digest(ids) == row['input_sha256'],
                f'Tokenization differs for {key}')
        encoded[key] = ids
    return encoded


def prepare(kind):
    src, pack = local_paths()
    sys.path[:0] = [str(src), str(src / 'tools')]
    import calibrate_draft as cd
    import serve.server as api
    schedule = json.loads((ROOT / 'benchmarks' / (kind + '.json')).read_text(encoding='utf-8'))
    inputs = render(pack, schedule, cd.chat_parts)
    require(len(inputs) == 8 and len(schedule['requests']) == 15, 'Incomplete schedule')
    return schedule, inputs, pack, api


def check_builds(target='service'):
    """Check both exported source trees, including the shipped DS4 seed."""
    src, _ = local_paths()
    rev = (ROOT / 'MAYA_REV').read_text().strip()
    require(target in ('service', 'dynamic'), 'Unknown benchmark build')
    patches = [ROOT / 'patches/service.patch']
    if target == 'dynamic':
        patches.append(ROOT / 'patches/dynamic.patch')
    def files(tree):
        return {p.relative_to(tree): file_hash(p) for sub in ('src', 'include')
                for p in (tree / sub).rglob('*') if p.is_file()}
    with tempfile.TemporaryDirectory() as tmp:
        expected = Path(tmp)
        archive = subprocess.check_output(['git', '-C', src, 'archive', rev,
                                           'src', 'include', 'data/expert-profile-ds4.bin'])
        subprocess.run(['tar', '-xf', '-', '-C', tmp], input=archive, check=True)
        hashes = {}
        for build in ('stock', target):
            for patch in (patches if build == target else []):
                subprocess.run(['git', 'apply', '--whitespace=error-all', patch], cwd=tmp, check=True,
                               env=dict(os.environ, GIT_CEILING_DIRECTORIES=str(expected.parent)))
            tree = BUILD / build
            require(files(tree) == files(expected), f'Unexpected source changes in {tree}')
            seed = 'data/expert-profile-ds4.bin'
            require(file_hash(tree / seed) == file_hash(expected / seed), 'Wrong upstream seed')
            hashes[build] = file_hash(tree / 'build-wave1030/maya-ds4')
    require(hashes['stock'] != hashes[target], 'Expected two different builds')
    return hashes


def configure_run(mode, out, pack, opts):
    """Keep engine learning, scratch files and calibration inside this run."""
    out.mkdir(mode=0o700)
    options = opts if mode != 'stock' else {k: opts[k] for k in ('gpu', 'context', 'driver_defaults')}
    c = make(mode, out, **options)
    local = out / 'pack'
    local.mkdir(mode=0o700)
    for name in ('ds4.txt', 'tensors.txt', 'engram.bin'):
        shutil.copyfile(pack / name, local / name)
    c['args'][c['args'].index('--pack') + 1] = str(local)
    if mode in ('stock', 'dynamic'):
        # Same initial 40 x 384 table as maya.py ds4_seed_profile().
        seed = BUILD / 'stock/data/expert-profile-ds4.bin'
        require(seed.stat().st_size == 40 * 384 * 4, 'Bad upstream seed size')
        shutil.copyfile(seed, local / 'expert-profile.bin')
    return c


def clean_env(api, c):
    # Neither engine may inherit expert tuning, a profile, or a draft override
    # from the parent process. Keep HIP visibility and library paths.
    tuning = ('MAYA_', 'STRATA_', 'DS4_', 'GPU_MAX_HW_QUEUES', 'HSA_ENABLE_SDMA')
    env = api.child_env(c)
    for key in list(env):
        if key.startswith(tuning):
            del env[key]
    api.maya_names.export_env(env, c['env'])
    require(all(env.get(k) == v for k, v in c['env'].items()), 'Unexpected Maya environment')
    return env


def measure(engine, inputs, schedule, request, card, manual, out, mode, retries):
    phase, label, seed, limit = schedule['requests'][request - 1]
    params = dict(schedule['sampling'], seed=seed)
    prompt = inputs[label]
    for attempt in (1, 2):
        if card:
            wait_ready(card, manual)
        with Capture(card) as monitor:
            start = time.monotonic()
            ids = [int(x) for x in engine.generate(prompt, limit, params, threading.Event())
                   if x is not None]
            wall = time.monotonic() - start
        last = dict(engine.last)
        require(last['generated'] == len(ids) > 0 and last['reused'] == 0 and
                last['prompt_tokens'] == len(prompt) and last['decode_ms'] > 0, 'Invalid request')
        row = dict(mode=mode, request=request, phase=phase, label=label, seed=seed, limit=limit,
                   input_sha256=digest(prompt), tokens=len(ids), output_sha256=digest(ids),
                   decode_ms=last['decode_ms'], wall_s=round(wall, 6), prompt_ms=last['prompt_ms'],
                   reused=last['reused'], offered=last['drafts_offered'], kept=last['drafts_accepted'],
                   hits=last['hits'], lookups=last['lookups'], attempt=attempt, **monitor.result())
        with (out / 'attempts.jsonl').open('a', encoding='utf-8') as stream:
            print(json.dumps(row, ensure_ascii=False), file=stream)
        if retry_ppt(row, attempt == 2, retries):
            print('PPT0 detected, waiting before repeating request', request, flush=True)
            settle(card, manual)
            continue
        check_health(row)
        return row
    raise RuntimeError('No clean measurement')


def run_arm(kind, mode, prepared, out, opts, card=None):
    blocks = list(prepared.values()) if kind == 'mixed' else [prepared]
    _, _, pack, api = blocks[0]
    c = configure_run(mode, out, pack, opts)
    if kind == 'mixed':
        from mixed import apply_settings
        apply_settings(c, out, private_pack=True)
        c['env']['MAYA_WV_ASSERT'] = '1'
    env = clean_env(api, c)
    log = Path(c['log'])
    (out / 'run-config.json').write_text(json.dumps(c, indent=2) + '\n')
    manual = bool(card) and read_device(card)['dpm'] == 'manual'
    if card:
        wait_ready(card, manual)
    start = time.monotonic()
    print('Loading', mode, flush=True)
    engine = api.StrataEngine(c['exe'], api.engine_args(c), cwd=c['cwd'], log=str(log), env=env)
    rows = []
    try:
        require(engine.max_context == opts['context'], 'Unexpected context limit')
        contents = log.read_text(errors='replace')
        if mode != 'stock':
            require(PROJECT_NAME + ' profile ' + MODES[mode]['MAYA_WV1030'] + ' active' in contents,
                    'Inactive preset')
        else:
            require(PROJECT_NAME + ' profile' not in contents, 'Patched reference engine')
        print('Loaded', mode, round(time.monotonic() - start, 1), 's', flush=True)
        engine.sampling_keys = lambda p: api.StrataEngine.sampling_keys(p) + ' cold=1'
        retries = 0
        for schedule, inputs, _, _ in blocks:
            for i in range(1, len(schedule['requests']) + 1):
                if rows and len(rows) % 3 == 0:
                    time.sleep(1.25)
                row = measure(engine, inputs, schedule, i, card, manual, out, mode, retries)
                rows.append(row)
                retries += row['attempt'] - 1
                print(mode, i, row['label'], row['tokens'], round(1000 * row['tokens'] / row['decode_ms'], 2),
                      'tok/s', flush=True)
    finally:
        engine.stop(timeout=50)
    require(engine.proc.returncode == 0, 'Engine did not exit normally')
    if 'Signals leaked' in log.read_text(errors='replace'):
        require(mode == 'stock', 'Unexpected signal pool warning in service build')
        print('Stock HIP runtime reported a signal pool warning at exit', flush=True)
    print('Finished', mode, round(time.monotonic() - start, 1), 's', flush=True)
    return rows


def dynamic_activity(folder):
    """Read aggregate dispatch counters after the model has shut down."""
    log = (folder / 'dynamic.log').read_text(errors='replace')
    counts = re.findall(rf'^{re.escape(PROJECT_NAME)} dynamic markov=(\d+) verify=(\d+) joint_head=(\d+) '
                        r'dual_batches=(\d+) swaps=(\d+)$', log, re.M)
    require(len(counts) == 1, 'Missing or ambiguous dynamic dispatch summary')
    counters = dict(zip(('markov', 'verify', 'joint_head', 'dual_batches', 'swaps'),
                        map(int, counts[0]), strict=True))
    after = folder / 'pack/expert-profile.bin'
    seed = (BUILD / 'stock/data/expert-profile-ds4.bin').read_bytes()
    require(after.stat().st_size == 43 * 384 * 4 and after.read_bytes()[:len(seed)] != seed,
            'No main-expert counts were learned in the private profile')
    return counters


def run_pair(kind, prepared, out, opts, card=None, dynamic=False):
    preset = 'dynamic' if dynamic else kind
    hashes = check_builds(MODES[preset]['variant'])
    rows = []
    for mode in ('stock', preset):
        rows.extend(run_arm(kind, mode, prepared, out / mode, opts, card))
    configs = [json.loads((out / m / 'run-config.json').read_text()) for m in ('stock', preset)]
    save_pair(kind, preset, out, opts, rows, configs, hashes)
    return rows


def save_pair(kind, preset, out, opts, rows, configs, hashes):
    from summary import validate
    plan = ROOT / 'benchmarks' / (kind + '.json')
    validate(preset, json.loads(plan.read_text(encoding='utf-8')), rows)
    driver = {k: configs[0]['env'].get(k) for k in ('GPU_MAX_HW_QUEUES', 'HSA_ENABLE_SDMA')}
    require(all(c['env'].get(k) == v for c in configs for k, v in driver.items()), 'Different HIP transport')
    with (out / (kind + '.csv')).open('x', encoding='utf-8', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)
    info = dict(architecture=ARCH, maya=(ROOT / 'MAYA_REV').read_text().strip(),
                patch_sha256=file_hash(ROOT / 'patches/service.patch'), binary_sha256=hashes, options=opts, driver=driver,
                seed_sha256=file_hash(BUILD / 'stock/data/expert-profile-ds4.bin'),
                preset=preset, schedule_sha256=file_hash(plan))
    if preset == 'dynamic':
        info.update(dynamic_patch_sha256=file_hash(ROOT / 'patches/dynamic.patch'),
                    activity=dynamic_activity(out / preset), profile_updated=True)
    else:
        info['profile_sha256'] = MODES[preset]['sha256']
    (out / (kind + '.json')).write_text(json.dumps(info, indent=2) + '\n')
    return info


def save_mixed(kind, out, index, stock, candidate, configs, hashes, opts, extra=0):
    from mixed import SETTINGS, calibration
    seed, prior = calibration()
    path = out / 'dynamic'
    require((path / 'pack/expert-profile.bin').read_bytes()[:61440] != seed[:61440],
            'No main-expert learning')
    require(Path(configs[1]['env']['MAYA_WV_PRIORS']).read_bytes() == prior and
            all(configs[1]['env'][k] == v for k, v in SETTINGS.items()), 'Mixed configuration differs')
    log = (path / 'dynamic.log').read_text(errors='replace')
    counts = re.findall(rf'^{re.escape(PROJECT_NAME)} routes fiction=(\d+) code=(\d+) transitions=(\d+)$', log, re.M)
    require(len(counts) == 1 and 'WaveFail' not in log and 'failed move discarded' not in log,
            'Missing or invalid route checks')
    require(len(candidate) == 30 and kind == ('novel', 'code')[index], 'Unexpected workload order')
    selected = candidate[15 * index:15 * (index + 1)]
    meta = save_pair(kind, 'dynamic', out, opts, stock + selected, configs, hashes)
    meta.update(mixed=True, mixed_seed_sha256=hashlib.sha256(seed).hexdigest(),
                priors_sha256=hashlib.sha256(prior).hexdigest(), settings=SETTINGS,
                order=['novel', 'code'], extra_requests=extra,
                routes=dict(zip(('fiction', 'code', 'transitions'), map(int, counts[0]), strict=True)))
    (out / (kind + '.json')).write_text(json.dumps(meta, indent=2) + '\n')
    return meta


def run_mixed(tasks, out, opts, card):
    hashes = check_builds('dynamic')
    stock = {k: run_arm(k, 'stock', task, out / ('stock-' + k), opts, card)
             for k, task in tasks.items()}
    candidate = run_arm('mixed', 'dynamic', tasks, out / 'dynamic', opts, card)
    for i, k in enumerate(tasks):
        configs = [json.loads((out / d / 'run-config.json').read_text())
                   for d in ('stock-' + k, 'dynamic')]
        save_mixed(k, out, i, stock[k], candidate, configs, hashes, opts)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('kind', choices=['novel', 'code', 'mixed'])
    ap.add_argument('--dynamic', action='store_true', help='Compare stock with the adaptive preset')
    ap.add_argument('--run', action='store_true', help='Load both engines sequentially and measure')
    ap.add_argument('--w6800-metrics', type=Path, help='Optional W6800 DRM card path, gpu_metrics v1.3')
    hardware_args(ap)
    a = ap.parse_args()
    os.umask(0o077)
    if a.kind == 'mixed':
        if a.dynamic or a.draft_vram is not None:
            ap.error('mixed selects dynamic and supplies its own DSpark slot limits')
        if a.reserve is None:
            a.reserve = 2304
        from mixed import calibration
        calibration()
        prepared = {k: prepare(k) for k in ('novel', 'code')}
        print('Verified two schedules for one continuous dynamic run')
    else:
        prepared = prepare(a.kind)
        print(a.kind, len(prepared[1]), 'prompts verified per engine')
    if not a.run:
        return
    base = ROOT / '.local/runs'
    base.mkdir(parents=True, exist_ok=True)
    out = Path(tempfile.mkdtemp(prefix=a.kind + '-', dir=base))
    print('Private run directory', out, flush=True)
    from summary import report
    if a.kind == 'mixed':
        run_mixed(prepared, out, hardware_options(a), a.w6800_metrics)
        for k in prepared:
            report(k, out, True)
    else:
        run_pair(a.kind, prepared, out, hardware_options(a), a.w6800_metrics, a.dynamic)
        report(a.kind, out, a.dynamic)


if __name__ == '__main__':
    main()
