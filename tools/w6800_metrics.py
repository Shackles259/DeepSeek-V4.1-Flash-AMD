# SPDX-License-Identifier: MIT
"""Optional, read-only W6800 capture for an explicit DRM card. No clock or display writes."""
import time
from statistics import median
from struct import unpack_from
from threading import Event, Thread

from configure import require


def read_device(card):
    d = card / 'device'
    require((d / 'vendor').read_text().strip() == '0x1002' and
            (d / 'device').read_text().strip() == '0x73a3', 'Expected the reference W6800 PCI device')
    raw = (d / 'gpu_metrics').read_bytes()
    require(len(raw) == 120 and unpack_from('<HBB', raw) == (120, 1, 3),
            'Only AMDGPU gpu_metrics v1.3 is supported by this optional check')
    def value(offset, fmt='<H'):
        return unpack_from(fmt, raw, offset)[0]
    free = int((d / 'mem_info_vram_total').read_text()) - int((d / 'mem_info_vram_used').read_text())
    return dict(dpm=(d / 'power_dpm_force_performance_level').read_text().strip(),
                busy=value(16), mhz=value(58), hot=value(6), vram_temp=value(8),
                throttle=bool(value(68, '<I') or value(112, '<Q')),
                ppt_only=value(68, '<I') == 0x2000 and value(112, '<Q') == 1, free=free / (1024 * 1024))


def summarize(samples):
    active = [s for s in samples if s['busy'] >= 70] or samples
    flagged = [s for s in samples if s['throttle']]
    return dict(ppt_only=int(len(flagged) == 1 and flagged[0].get('ppt_only', False)),
                samples=len(active), mhz=median(s['mhz'] for s in active),
                low=sum(s['mhz'] <= 100 for s in active),
                throttle=sum(s['throttle'] for s in samples), free=min(s['free'] for s in samples),
                hot=max(s['hot'] for s in samples), vram_temp=max(s['vram_temp'] for s in samples))


def check_health(row):
    if 'samples' not in row:
        return
    require(int(row['samples']) > 0, 'No W6800 samples')
    require(int(row['throttle']) == 0, 'Throttling observed. Let the card settle and inspect cooling and power.')
    require(int(row['low']) == 0 and float(row['mhz']) == 1000,
            'W6800 memory clock outside the reference run. Inspect clocks before comparing performance.')
    require(float(row['free']) > 460, 'Low VRAM headroom. Increase --reserve and repeat all arms.')
    require(0 < int(row['hot']) < 98 and 0 < int(row['vram_temp']) < 90,
            'W6800 temperatures outside the reference test limits')


def retry_ppt(row, repeated, total):
    # Never accept the flagged timing. Reject other throttle masks,
    # a repeated event in the same request, and sustained throttling.
    if not int(row.get('throttle', 0)):
        return False
    check_health(dict(row, throttle=0))
    require(int(row['throttle']) == 1 and row.get('ppt_only') == 1 and not repeated and total < 5,
            'Sustained or non-PPT0 throttling. Stop and inspect hardware conditions.')
    return True


def wait_ready(card, manual=False):
    # A protection daemon may release a manual clock during cooldown.
    # Give it time to recover instead of testing a low idle reading as load.
    deadline = time.monotonic() + 65
    while True:
        s = read_device(card)
        require(0 < s['hot'] < 98 and 0 < s['vram_temp'] < 90 and s['free'] > 460,
                'Temperature or VRAM outside the reference envelope')
        if not s['throttle'] and (not manual or (s['dpm'] == 'manual' and s['mhz'] == 1000)):
            return
        require(time.monotonic() < deadline, 'W6800 monitor did not recover within 65 s')
        time.sleep(1.5)


def settle(card, manual=False):
    time.sleep(3)
    for _ in range(3):
        wait_ready(card, manual)
        time.sleep(0.25)


class Capture:
    def __init__(self, card):
        self.card = card
        self.stop = Event()
        self.readings = []
        self.error = None
        self.thread = Thread(target=self._capture, daemon=True)

    def _capture(self):
        try:
            while not self.stop.wait(0.14):
                self.readings.append(read_device(self.card))
        except Exception as exc:
            self.error = exc

    def __enter__(self):
        if self.card:
            self.readings.append(read_device(self.card))
            self.thread.start()
        return self

    def __exit__(self, exc_type, exc, tb):
        if self.card:
            self.stop.set()
            self.thread.join()
            if self.error and exc_type is None:
                raise self.error

    def result(self):
        return summarize(self.readings) if self.readings else {}
