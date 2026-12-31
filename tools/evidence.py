#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Summarize the bundled measurements without running a model. Optional pack accounting."""
import argparse
import csv
import json
from collections import Counter
from pathlib import Path

from configure import ROOT, require
from summary import read_results, speed


def fraction(rows, num, den):
    pairs = [(int(r[num]), int(r[den])) for r in rows]
    require(all(0 <= a <= b for a, b in pairs), f'Invalid {num}/{den}')
    count = sum(b for _, b in pairs)
    require(count > 0, f'Missing {den}')
    return 100 * sum(a for a, _ in pairs) / count


def stats(rows, tasks):
    prompt = sum(float(r['prompt_ms']) for r in rows)
    inputs = sum(tasks[r['label']]['input_tokens'] for r in rows)
    require(prompt > 0 and inputs > 0, 'Invalid prompt timing')
    return dict(decode=speed(rows), wall=speed(rows, True), prompt_ms=prompt / len(rows),
                prompt_rate=1000 * inputs / prompt, draft_pct=fraction(rows, 'kept', 'offered'),
                hit_pct=fraction(rows, 'hits', 'lookups'), min_free_mib=min(float(r['free']) for r in rows))


def paired(stock, rows):
    """Keep both seeds of each prompt together. Preserve the original execution order."""
    counts = Counter(r['label'] for r in stock)
    require(len(counts) == 7 and set(counts.values()) == {2}, 'Expected 7 pairs of seeds')
    for a, b in zip(stock, rows, strict=True):
        require(all(a[k] == b[k] for k in ('label', 'seed', 'input_sha256')), 'Unpaired results')

    def by_prompt(group):
        return {label: speed([r for r in group if r['label'] == label]) for label in counts}

    base, run = by_prompt(stock), by_prompt(rows)
    effects = {label: 100 * (run[label] / base[label] - 1) for label in counts}
    omitted = []
    for label in counts:
        remaining = speed([r for r in rows if r['label'] != label])
        reference = speed([r for r in stock if r['label'] != label])
        omitted.append(100 * (remaining / reference - 1))
    identical = sum(a['output_sha256'] == b['output_sha256']
                    for a, b in zip(stock, rows, strict=True))
    return dict(wins=sum(x > 0 for x in effects.values()), prompts=len(counts),
                low=min(omitted), high=max(omitted), effects=effects, stock_by_prompt=base,
                decode_by_prompt=run, identical=identical, requests=len(stock))


def audit():
    results = {}
    for task in ('novel', 'code'):
        folder = ROOT / 'results'
        reference = read_results(task, folder)
        mixed = read_results(task, folder / 'dynamic', True)
        require(reference['stock'] == mixed['stock'], 'Inconsistent reference arm')
        groups = {'stock': reference['stock'], 'dynamic': mixed['dynamic'], 'static': reference[task]}
        tasks = json.loads((ROOT / 'benchmarks' / (task + '.json')).read_text(encoding='utf-8'))['tasks']
        results[task] = {key: stats(rows, tasks) for key, rows in groups.items()}
        for key in ('dynamic', 'static'):
            results[task][key].update(paired(groups['stock'], groups[key]))

    with (ROOT / 'results/dynamic/code.csv').open(encoding='utf-8', newline='') as src:
        series = [row for row in csv.DictReader(src) if row['mode'] == 'dynamic']
    require(len(series) == 15 and series[0]['phase'] == 'warm', 'Missing switch warm-up')
    results['switch'] = [dict(request=int(row['request']), warm=row['phase'] == 'warm',
                              hit_pct=fraction([row], 'hits', 'lookups'), decode=speed([row]))
                         for row in series]
    return results


def inventory(pack):
    """Read metadata and stat the seven files, without loading any weights."""
    meta = dict(line.split(maxsplit=1) for line in (pack / 'ds4.txt').read_text().splitlines()
                if len(line.split()) >= 2)
    directory = Path(meta['model_dir'])
    if not directory.is_absolute():
        directory = pack / directory
    sizes, tables = {}, {}
    for line in (pack / 'tensors.txt').read_text().splitlines():
        if line.startswith('file '):
            _, index, name = line.split(maxsplit=2)
            require(index not in sizes, 'Duplicate file index')
            sizes[index] = (directory / name).stat().st_size
        elif line.startswith('t ') and '.engram.embed.weight ' in line:
            _, name, dtype, index, offset, length, *_ = line.split()
            require(dtype == 'Q6_K' and name not in tables, 'Unexpected Engram layout')
            tables[name] = (index, int(offset), int(length))
    require(len(sizes) == 7 and len(tables) == 2, 'Expected Maya-M with DSpark XS2')
    require(all(i in sizes and 0 <= pos < pos + n <= sizes[i] for i, pos, n in tables.values()),
            'Bad tensor range')
    total = sum(sizes.values())
    embeddings = sum(n for i, pos, n in tables.values())
    return dict(total_bytes=total, engram_bytes=embeddings, other_bytes=total - embeddings)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--pack', type=Path, help='Optional local Maya-M pack directory')
    parser.add_argument('--json', action='store_true')
    args = parser.parse_args()
    results = audit()
    if args.pack:
        results['files'] = inventory(args.pack)
    if args.json:
        print(json.dumps(results, indent=2, ensure_ascii=False))
        return
    print('task/preset  decode  wall  prompt-ms  input-tok/s  draft-%  hit-%  min-free-MiB')
    for task in ('novel', 'code'):
        for key, row in results[task].items():
            print(f'{task}/{key}  {row["decode"]:.2f}  {row["wall"]:.2f}  {row["prompt_ms"]:.1f}  '
                  f'{row["prompt_rate"]:.1f}  {row["draft_pct"]:.2f}  {row["hit_pct"]:.2f}  {row["min_free_mib"]:.1f}')
            if key != 'stock':
                print(f'  faster {row["wins"]}/{row["prompts"]} | leave-one-prompt-out {row["low"]:+.2f}% to '
                      f'{row["high"]:+.2f}% | identical ID sequences {row["identical"]}/{row["requests"]}')
                for label, gain in row['effects'].items():
                    base, rate = row['stock_by_prompt'][label], row['decode_by_prompt'][label]
                    print(f'    {label}  {base:.2f} -> {rate:.2f} tok/s  {gain:+.2f}%')
    print('Fiction to code, first request is warm-up (hit %, decode tok/s)')
    for s in results['switch']:
        print(s['request'], f'{s["hit_pct"]:.1f}', f'{s["decode"]:.2f}')
    if 'files' in results:
        for key, n in results['files'].items():
            print(key, n, f'{n/2**30:.2f} GiB')


if __name__ == '__main__':
    main()
