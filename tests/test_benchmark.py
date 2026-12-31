# SPDX-License-Identifier: MIT
"""Offline regression checks on the public measurements and protocol."""
import csv
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from configure import MODES, profile_bytes
from summary import read_results, speed, validate
from w6800_metrics import retry_ppt


class BenchmarkTests(unittest.TestCase):
    def setUp(self):
        self.plan = json.loads((ROOT / 'benchmarks/novel.json').read_text(encoding='utf-8'))
        with (ROOT / 'results/novel.csv').open(encoding='utf-8', newline='') as f:
            self.rows = list(csv.DictReader(f))

    def test_references(self):
        for kind in ('novel', 'code'):
            arms = read_results(kind, ROOT / 'results')
            self.assertEqual(set(arms), {'stock', kind})
            for rows in arms.values():
                self.assertEqual(len(rows), 14)
                self.assertNotIn('warm', {r['phase'] for r in rows})
            self.assertEqual(len(profile_bytes(kind)), 43 * 384 * 4)
            self.assertEqual(MODES[kind]['variant'], 'service')
        self.assertEqual(MODES['stock'], dict(variant='stock', reserve_mib=3072))

    def test_dynamic_profile(self):
        self.assertEqual(MODES['dynamic']['variant'], 'dynamic')
        self.assertNotIn('profile', MODES['dynamic'])
        self.assertNotIn('repeatable', MODES['dynamic'])
        data = ROOT / 'results/dynamic'
        fingerprint = None
        for kind in ('novel', 'code'):
            arms = read_results(kind, data, dynamic=True)
            self.assertEqual(len(arms['dynamic']), 14)
            meta = json.loads((data / (kind + '.json')).read_text())
            self.assertEqual(arms['stock'], read_results(kind, ROOT / 'results')['stock'])
            self.assertTrue(meta['profile_updated'])
            for counter in ('markov', 'verify', 'dual_batches', 'swaps'):
                self.assertGreater(meta['activity'][counter], 0)
            measured = meta['binary_sha256'], meta['options'], meta['driver']
            if fingerprint is not None:
                self.assertEqual(measured, fingerprint)
            fingerprint = measured

    def test_reject_replaced_dynamic_baseline(self):
        src = ROOT / 'results/dynamic'
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder / 'novel.json').write_bytes((src / 'novel.json').read_bytes())
            with (src / 'novel.csv').open(encoding='utf-8', newline='') as stream:
                rows = list(csv.DictReader(stream))
            rows[2]['decode_ms'] = '1000'
            with (folder / 'novel.csv').open('w', encoding='utf-8', newline='') as stream:
                writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
                writer.writeheader()
                writer.writerows(rows)
            with self.assertRaisesRegex(ValueError, 'Stock reference rows differ'):
                read_results('novel', folder, dynamic=True)

    def test_mixed(self):
        import struct
        from mixed import SETTINGS, calibration
        seed, prior = calibration()
        self.assertEqual(len(seed), 66048)
        self.assertEqual(len(prior), 2 * 40 * 384 * 4)
        for row in struct.iter_unpack('<384I', prior):
            self.assertEqual(sum(v >= 4096 for v in row), 40)
            self.assertTrue(all(0 < v <= 65535 for v in row))
        for row in list(struct.iter_unpack('<384I', seed))[40:]:
            self.assertFalse(any(row[128:]))
        results = ROOT / 'results/dynamic'
        meta = [json.loads((results / (k + '.json')).read_text()) for k in ('novel', 'code')]
        for d in meta:
            self.assertTrue(d['mixed'])
            self.assertEqual(d['order'], ['novel', 'code'])
            self.assertEqual(d['settings'], SETTINGS)
            self.assertEqual(d['routes'], meta[0]['routes'])
            self.assertEqual(d['activity'], meta[0]['activity'])
            self.assertGreater(d['routes']['transitions'], 0)

    def test_total_time_weighting(self):
        rows = [dict(tokens=100, decode_ms=1000, wall_s=2), dict(tokens=300, decode_ms=9000, wall_s=14)]
        self.assertEqual(speed(rows), 40)
        self.assertEqual(speed(rows, True), 25)

    def test_reject_missing_or_mismatched_pairs(self):
        with self.assertRaises(ValueError):
            validate('novel', self.plan, self.rows[1:])
        for k, value in dict(request=3, seed=1, limit=1, tokens=0, reused=1, input_sha256='0' * 64,
                             decode_ms='nan', wall_s=0, mode='stock', throttle=1, mhz=96).items():
            rows = [r.copy() for r in self.rows]
            rows[16][k] = value
            with self.subTest(k=k), self.assertRaises(ValueError):
                validate('novel', self.plan, rows)

    def test_ppt_retry_limit(self):
        row = dict(self.rows[0], ppt_only=1, throttle=1)
        self.assertTrue(retry_ppt(row, False, 0))
        for r, already, total in ((row, True, 0), (row, False, 5), (dict(row, ppt_only=0), False, 0)):
            with self.assertRaises(ValueError):
                retry_ppt(r, already, total)


if __name__ == '__main__':
    unittest.main()
