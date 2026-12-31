#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Check paired Maya results and compute speed from total tokens and total time."""
import argparse
import csv
import hashlib
import json
import math
from pathlib import Path
import re

from configure import MODES, ROOT, profile_bytes, require
from w6800_metrics import check_health


def sha_file(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def sha_ok(s):
    return isinstance(s, str) and re.fullmatch('[0-9a-f]{64}', s) is not None


def read_results(kind, folder, dynamic=False):
    preset = 'dynamic' if dynamic else kind
    target = MODES[preset]['variant']
    name = kind + '.json'
    meta = json.loads((folder / name).read_text(encoding='utf-8'))
    plan = ROOT / 'benchmarks' / name
    schedule = json.loads(plan.read_text(encoding='utf-8'))
    require(meta['maya'] == (ROOT / 'MAYA_REV').read_text().strip(), 'Wrong Maya revision')
    require(meta['patch_sha256'] == sha_file(ROOT / 'patches/service.patch'), 'Wrong service patch')
    require(meta.get('preset', kind) == preset, 'Wrong benchmark preset')
    if dynamic:
        require(meta['dynamic_patch_sha256'] == sha_file(ROOT / 'patches/dynamic.patch'),
                'Wrong dynamic patch')
        activity = meta['activity']
        require(set(activity) == {'markov', 'verify', 'joint_head', 'dual_batches', 'swaps'} and
                all(type(v) is int and v >= 0 for v in activity.values()), 'Invalid dispatch counts')
        require(meta['profile_updated'] is True, 'Missing profile update')
        if meta.get('mixed'):
            from mixed import SETTINGS, calibration
            seed, prior = calibration()
            require(meta['mixed_seed_sha256'] == hashlib.sha256(seed).hexdigest() and
                    meta['priors_sha256'] == hashlib.sha256(prior).hexdigest() and
                    meta['order'] == ['novel', 'code'] and meta['settings'] == SETTINGS,
                    'Mixed calibration or schedule mismatch')
            routes = meta['routes']
            require(set(routes) == {'fiction', 'code', 'transitions'} and
                    all(type(v) is int and v >= 0 for v in routes.values()) and
                    0 <= routes['transitions'] <= routes['fiction'] + routes['code'] and
                    type(meta['extra_requests']) is int and meta['extra_requests'] >= 0,
                    'Bad cache activity')
    else:
        require(meta['profile_sha256'] == hashlib.sha256(profile_bytes(kind)).hexdigest(), 'Wrong expert table')
    require(meta['schedule_sha256'] == sha_file(plan), 'Wrong benchmark schedule')
    binaries = meta['binary_sha256']
    require(set(binaries) == {'stock', target} and all(map(sha_ok, binaries.values())) and
            binaries['stock'] != binaries[target], 'Need two distinct binaries')
    require(meta['seed_sha256'] == '44fb8ea94ba449b1eb2218e867453ff432613ac7fa285ba7087bd683296c97e2',
            'Wrong Maya expert seed')
    driver = dict(GPU_MAX_HW_QUEUES='3', HSA_ENABLE_SDMA='0')
    if meta['options']['driver_defaults']:
        driver = dict.fromkeys(driver)
    require(meta['driver'] == driver, 'Inconsistent driver settings')
    with (folder / (kind + '.csv')).open(encoding='utf-8', newline='') as stream:
        reader = csv.DictReader(stream)
        columns = reader.fieldnames or []
        require(len(columns) == len(set(columns)), 'Duplicate CSV column')
        rows = list(reader)
    if dynamic and 'stock_source' in meta:
        # Only the published W6800 measurements share a reference.
        # Local runs always measure a new stock arm.
        source = ROOT / 'results' / (kind + '.csv')
        require(meta['stock_source'] == source.relative_to(ROOT).as_posix() and
                meta['stock_source_sha256'] == sha_file(source), 'Stock source fingerprint mismatch')
        reference = json.loads(source.with_suffix('.json').read_text(encoding='utf-8'))
        require(binaries['stock'] == reference['binary_sha256']['stock'] and
                meta['driver'] == reference['driver'] and meta['architecture'] == reference['architecture'] and
                all(meta['options'][k] == reference['options'][k] for k in ('gpu', 'context')),
                'Stock reference setup differs')
        with source.open(encoding='utf-8', newline='') as stream:
            baseline = [r for r in csv.DictReader(stream) if r['mode'] == 'stock']
        require([r for r in rows if r['mode'] == 'stock'] == baseline, 'Stock reference rows differ')
    return validate(preset, schedule, rows)


def validate(kind, schedule, rows):
    expected = schedule['requests']
    require(len(expected) == 15 and expected[0][0] == 'warm' and
            all(r[0] != 'warm' for r in expected[1:]), 'Expected one warm-up and 14 scored requests')
    require(len(rows) == 2 * len(expected), 'Incomplete or duplicate results')
    arms = {}
    for mode in ('stock', kind):
        group = [row for row in rows if row['mode'] == mode]
        require(len(group) == len(expected), f'Wrong row count for {mode}')
        for i, (r, plan) in enumerate(zip(group, expected), 1):
            require(None not in r and int(r['request']) == i, 'Invalid CSV or request sequence')
            require([r['phase'], r['label'], int(r['seed']), int(r['limit'])] == plan,
                    f'Unexpected task or sampling seed at {mode} request {i}')
            require(r['input_sha256'] == schedule['tasks'][r['label']]['input_sha256'],
                    'Prompt token IDs differ')
            require(sha_ok(r['output_sha256']) and 0 < int(r['tokens']) <= int(r['limit']) and
                    int(r['reused']) == 0 and int(r['attempt']) in (1, 2), 'Bad output or prefix reuse')
            for key in ('decode_ms', 'wall_s', 'prompt_ms'):
                require(math.isfinite(float(r[key])) and float(r[key]) > 0, 'Bad timing')
            require(float(r['decode_ms']) <= 1000 * float(r['wall_s']) + 1, 'Impossible decode time')
            check_health(r)
        arms[mode] = group[1:]
    return arms


def speed(rows, wall=False):
    seconds = sum(float(r['wall_s']) if wall else float(r['decode_ms']) / 1000 for r in rows)
    return sum(int(r['tokens']) for r in rows) / seconds


def metrics(kind, arms):
    before, after = arms['stock'], arms[kind]
    stock, release = speed(before), speed(after)
    return dict(stock=stock, release=release, gain=100 * (release / stock - 1),
                stock_wall=speed(before, True), release_wall=speed(after, True),
                identical=sum(a['output_sha256'] == b['output_sha256']
                              for a, b in zip(before, after, strict=True)), count=len(before))


def report(kind, folder, dynamic=False):
    preset = 'dynamic' if dynamic else kind
    d = metrics(preset, read_results(kind, folder, dynamic))
    if dynamic:
        print('Dynamic', end='  ')
    print(f"{kind:6}  Maya {d['stock']:.2f}  DeepSeek-V4.1-Flash-AMD {d['release']:.2f} tok/s  "
          f"{d['gain']:+.2f}%  |  with prompt {d['stock_wall']:.2f} -> {d['release_wall']:.2f} tok/s"
          f"  |  identical output IDs {d['identical']}/{d['count']}")
    return d


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('kind', nargs='?', choices=['novel', 'code'])
    ap.add_argument('--dynamic', action='store_true', help='Read the dynamic results')
    ap.add_argument('--dir', type=Path)
    args = ap.parse_args()
    for k in ([args.kind] if args.kind else ['novel', 'code']):
        folder = args.dir or ROOT / ('results/dynamic' if args.dynamic else 'results')
        report(k, folder, args.dynamic)
