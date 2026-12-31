"""Render the README's performance graphics from its editable Markdown table."""
from html import escape
from pathlib import Path
import re

FONTS = 'Inter,Segoe UI,Arial,Noto Sans CJK SC,PingFang SC,Microsoft YaHei,sans-serif'
NUMBERS = 'SFMono-Regular,Consolas,Liberation Mono,monospace'
COLORS = ('#9eb2cb', '#55e2c8', '#bfafff')


def draw(lang, table, directory: Path):
    """Use a common zero baseline and a shared 45 tok/s scale for both workloads."""
    cells = [[s.strip() for s in line.strip('|').split('|')] for line in table.splitlines()]
    labels = cells[0][1:]
    samples = cells[2:]
    assert len(samples) == 2 and len(labels) == 3
    zh = lang == 'zh'
    title = '解码速度' if zh else 'Decode throughput'
    host = 'Radeon PRO W6800 32 GiB'
    model = 'Maya-M-IQ3_XXS  ·  DSpark XS2'
    legend = '原版 Maya 1.2.35' if zh else 'Stock Maya 1.2.35'
    for mobile in (False, True):
        width, height = (440, 510) if mobile else (924, 300)
        output = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" '
                  f'width="{width}" height="{height}" role="img" aria-labelledby="title">',
                  f'<title id="title">{title} · {host} · {model}</title>',
                  '<defs><linearGradient id="bg" x2="100%" y2="65%">'
                  '<stop stop-color="#0b192c"/><stop offset="1" stop-color="#172b44"/>'
                  '</linearGradient></defs>',
                  f'<rect width="{width}" height="{height}" rx="19" fill="url(#bg)"/>']
        add = output.append

        def text(x, y, content, size=15, color='#f7fbff', weight=500, align='start', font=FONTS):
            add(f'<text x="{x}" y="{y}" font-family="{font}" font-weight="{weight}" '
                f'font-size="{size}" fill="{color}" text-anchor="{align}">{escape(content)}</text>')

        def rule(x, y, dx, dy):
            add(f'<path d="M{x} {y}l{dx} {dy}" stroke="#344863" fill="none"/>')

        pad = 20 if mobile else 26
        for i, color in enumerate(COLORS):
            add(f'<path d="M{pad+9*i} 44l9-21h6l-9 21Z" fill="{color}"/>')
        text(pad+44, 42, title, 22, weight=700)
        unit_x = width-pad if mobile else pad+(154 if zh else 275)
        text(unit_x, 41, 'tok/s', 16, '#c1d3e8', font=NUMBERS, align='end' if mobile else 'start')
        text(pad, 73, model, 15, '#b6c9e0')
        if not mobile:
            text(width-pad, 41, host, 16, '#deebf8', 600, align='end')
        rule(pad, 90, width-2*pad, 0)
        if mobile:
            rule(pad, 281, width-2*pad, 0)
            text(pad, height-18, host, 13, '#b6c9e0')
            text(width-pad, height-18, legend, 13, '#b6c9e0', align='end')
        else:
            rule(width//2, 110, 0, 163)
            text(width-pad, 73, legend, 15, '#b6c9e0', align='end')
        for i, row in enumerate(samples):
            x = pad if mobile else pad+i*462
            y = 127 + (i*190 if mobile else 0)
            side = 400 if mobile else 410
            path = ('M1 3q5-2 10 1v16q-5-3-10-1ZM21 3q-5-2-10 1v16q5-3 10-1Z' if i == 0
                    else 'M6 5l-5 6 5 6M16 5l5 6-5 6M14 2 8 20')
            add(f'<path d="{path}" transform="translate({x} {y-18})" fill="none" '
                'stroke="#c2d6ee" stroke-width="1.8" stroke-linejoin="round" stroke-linecap="round"/>')
            text(x+33, y, row[0], 21, weight=700)
            for j, cell in enumerate(row[1:]):
                rate, *gain = re.findall(r'\+?\d+\.\d+%?', cell)
                value = float(rate)
                assert 0 < value <= 45
                line = y+39+j*39
                text(x, line, labels[j], 15, '#d6e2f0')
                span = side-249
                for w, color in ((span, '#2a405a'), (span*value/45, COLORS[j])):
                    add(f'<rect x="{x+96}" y="{line-11}" width="{w:.2f}" height="10" rx="3" fill="{color}"/>')
                text(x+side-82, line+1, rate, 19, '#ffffff', 700, 'end', NUMBERS)
                delta = gain[0] if gain else ('基线' if zh else 'Base')
                text(x+side, line, delta, 15, COLORS[j], 600, 'end', NUMBERS if gain else FONTS)
        add('</svg>')
        suffix = '-mobile' if mobile else ''
        (directory / f'speed-{lang}{suffix}.svg').write_text('\n'.join(output)+'\n', encoding='utf-8')
