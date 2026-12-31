# SPDX-License-Identifier: MIT
"""Single-service routing priors built from two calibration tables."""
import hashlib
from pathlib import Path
import struct
from configure import profile_bytes, put_once, require

SETTINGS = dict(MAYA_DS4_PROMPT_PICK='length:128', MAYA_DS4_LAST_WINDOW='1',
                DS4_CACHE_INFLIGHT='32', DS4_CACHE_THREADS='2',
                DS4_CACHE_MARGIN='1.62', DS4_CACHE_BONUS='2.5',
                MAYA_DS4_DRAFT_VRAM='102,84,40', MAYA_DS4_DRAFT_COST='0')


def calibration():
    """Convert rank scores and counts to comparable per-layer weights."""
    tables = [list(struct.iter_unpack('<384I', profile_bytes(k))) for k in ('novel', 'code')]
    scaled = [bytearray(), bytearray()]
    seed = bytearray()
    for layer, rows in enumerate(zip(*tables, strict=True)):
        heat = []
        for domain, row in enumerate(rows):
            if layer < 40:
                # The 40th expert has weight 4096 on both curves. Fiction is
                # more concentrated. Expert ID resolves ties deterministically.
                offset = (14, 25)[domain]
                weights = [0] * 384
                for rank, i in enumerate(sorted(range(384), key=lambda e: (-row[e], e))):
                    weights[i] = 4096 * (39 + offset)**2 // (rank + offset)**2
                require(sum(v >= 4096 for v in weights) == 40, 'Invalid rank band')
                scaled[domain].extend(struct.pack('<384I', *weights))
            else:
                weights = row
            total = sum(weights)
            require(total > 0, 'Empty calibration row')
            heat.append([(v * 4096 + total // 2) // total for v in weights])
        seed.extend(struct.pack('<384I', *(a + b for a, b in zip(*heat, strict=True))))
    return bytes(seed), bytes(scaled[0] + scaled[1])


def apply_settings(cfg, out, private_pack=False):
    require(cfg['env'].get('MAYA_WV1030') == '31', 'Use --mixed with dynamic')
    require('--no-expert-cache' not in cfg['args'] and '--repeatable' not in cfg['args'],
            'The mixed preset requires a writable expert cache')
    seed, prior = calibration()
    tag = hashlib.sha256(prior + seed).hexdigest()[:12]
    path = out / ('priors-' + tag + '.bin')
    put_once(path, prior)
    cfg['env'].update(SETTINGS, MAYA_WV_PRIORS=str(path))
    if private_pack:
        # Only the benchmark creates this isolated pack.
        dest = out / 'pack/expert-profile.bin'
        require(dest.is_file() and not dest.is_symlink() and
                dest.parent == Path(cfg['args'][cfg['args'].index('--pack') + 1]),
                'Expected a fresh private benchmark pack')
        dest.write_bytes(seed)
    else:
        dest = out / ('mixed-' + tag + '.bin')
        if dest.exists():
            require(dest.is_file() and not dest.is_symlink() and dest.stat().st_size == len(seed),
                    'Invalid writable profile. Use a fresh --out directory.')
        else:
            put_once(dest, seed)
        cfg['args'].extend(['--expert-profile', str(dest)])
