"""Build the bilingual Pages site and README charts from the Markdown guides.

For maintainers only. With markdown-it-py 3.0.0 installed, run
python3 -B tools/render_docs.py from the checkout, then update SHA256SUMS.
No packages are required by the published pages.
"""
from html import escape
from pathlib import Path
import re

from markdown_it import MarkdownIt

from readme_chart import draw

ROOT = Path(__file__).resolve().parent.parent
REPO = 'https://github.com/Shackles259/DeepSeek-V4.1-Flash-AMD'
SITE = ROOT / 'docs'
MD = MarkdownIt('commonmark', {'html': True}).enable('table')
GUIDES = {
    'overview': ('README', '概览', 'Overview'),
    'benchmarks': ('BENCHMARK', '基准测试', 'Benchmarks'),
    'amd': ('AMD', '显卡适配', 'AMD GPUs'),
    'release': ('RELEASE', '发布说明', 'Release'),
    'notices': ('THIRD_PARTY_NOTICES', '第三方声明', 'Notices'),
}
SECTIONS = {
    'overview': 'throughput presets setup verify models build serve troubleshoot license',
    'benchmarks': 'settings cache data wall quality switching memory reproduce',
    'amd': 'probe cards w7800 mi50 xtx other toolchain tuning',
    'release': '',
    'notices': 'included dependencies',
}
LANGS = ('zh', 'en')


def text(lang, zh, en):
    return zh if lang == 'zh' else en


def file_for(lang, key):
    return GUIDES[key][0] + text(lang, '.md', '.en.md')


def url(lang, key, section=''):
    return f'#{lang}/{key}' + ('/' + section if section else '')


def render(lang, key, markdown):
    """Keep relative guide links on this page and source links on GitHub."""
    names = {file_for(lang, k): k for k in GUIDES}

    def rewrite(match):
        value = match.group(1)
        if value.startswith('https://'):
            return match.group()
        path, _, anchor = value.partition('#')
        if path in names or not path:
            value = url(lang, names.get(path, key), anchor)
        elif path == 'docs/throughput.svg':
            value = 'throughput.svg'
        else:
            if not (ROOT / path).is_file():
                raise ValueError(value)
            value = f'{REPO}/blob/main/{path}'
        return f'href="{value}"'

    body = MD.render(markdown).strip()
    return re.sub(r'href="([^"]+)"', rewrite, body)


def chart(lang, table):
    """Use the published table directly, including its rounded speedups."""
    rows = [line.strip(' |').split('|') for line in table.splitlines()]
    labels = [label.strip() for label in rows[0][1:]]
    groups = []
    for row in rows[2:]:
        bars = []
        for label, cell in zip(labels, row[1:], strict=True):
            value, *gain = re.findall(r'\+?\d+[.]\d+%?', cell)
            width = float(value) / 45 * 100
            delta = gain[0] if gain else text(lang, '基线', 'Base')
            bars.append(f'<div class="bar"><span>{label}</span>'
                        f'<i aria-hidden="true"><b style="width:{width:.2f}%"></b></i>'
                        f'<strong>{value}</strong><small>{delta}</small></div>')
        groups.append(f'<div class="series"><h3>{row[0].strip()}</h3>{"".join(bars)}</div>')
    return f'''<figure>
  <figcaption>{text(lang, '解码速度', 'Decode throughput')} <span>tok/s</span></figcaption>
  {"".join(groups)}
  <div class="rig">Radeon PRO W6800 · 32 GiB &nbsp; / &nbsp; Maya 1.2.35<br>Maya-M-IQ3_XXS · DSpark XS2</div>
</figure>'''


def lead(lang, intro, table):
    tagline = text(lang, 'AMD GPU 推理加速', 'Faster inference on AMD GPUs')
    return f'''<div class="hero">
  <div class="intro">
    <p class="eyebrow">PROJECT MAYA &nbsp; / &nbsp; DSPARK XS2</p>
    <h1>DeepSeek V4.1 Flash<span>{tagline}</span></h1>
    {render(lang, "overview", intro)}
    <div class="actions">
      <a class="primary" href="{url(lang, "overview", "setup")}">{text(lang, '安装与运行', 'Get started')} <span>↓</span></a>
      <a href="{REPO}">GitHub <span>↗</span></a>
    </div>
  </div>
  {chart(lang, table)}
</div>'''


def overview(lang, source):
    """Reuse the README content while keeping the website's navigation and chart."""
    header, _, body = source.partition('</picture>')
    title = re.search(r'^# (.+)$', header, re.M)[1]
    intro = header.split('# ' + title + '\n\n', 1)[1].split('\n\n', 1)[0]
    intro = intro.replace('<br>', text(lang, '', ' '))
    table = re.search(r'^\| .+(?:\n\|.+)+', body, re.M)[0]
    draw(lang, table, SITE / 'readme')
    heading = text(lang, '## 测试平台与口径', '## How we measured performance')
    # The first disclosure contains the chart's text equivalent and measurement notes.
    methods, body = body.split('</details>', 1)
    scope = methods.split('<details>', 1)[0].strip()
    methods = scope + '\n\n' + methods.split(table, 1)[1].strip()
    body = body.split('\n---\n', 1)[0]
    # Numbered steps are always visible and directly addressable in Pages.
    pattern = r'<details(?: open)?>\s*<summary><strong>([1-5]\. [^<]+)</strong></summary>(.*?)</details>'
    body = re.sub(pattern, lambda m: '### ' + m[1] + '\n\n' + m[2].strip() + '\n', body, flags=re.S)
    return title, lead(lang, intro, table), heading + '\n\n' + methods + '\n\n' + body.strip()


def guide(lang, key):
    source = (ROOT / file_for(lang, key)).read_text(encoding='utf-8').strip()
    if key == 'overview':
        title, hero, body = overview(lang, source)
    else:
        title, tabs, nav, body = source.split('\n\n', maxsplit=3)
        assert title.startswith('# ') and 'docs/tabs/' in tabs and url(lang, key) in nav
        title = title[2:]
        hero = ''
        if key == 'release':
            # Keep the release download, chart, and license links.
            body = '[' + nav.split(' · [', 1)[1] + '\n\n' + body

    body = re.sub(r'<a id="[\w-]+"></a>\s*', '', body)
    content = render(lang, key, body)
    headings = list(re.finditer(r'<h([23])>(.*?)</h\1>', content))
    slugs = SECTIONS[key].split()
    toc = []
    for slug, match in zip(slugs, headings, strict=True):
        level, label = match.groups()
        name = re.sub(r'<[^>]+>', '', label)
        ref = url(lang, key, slug)
        toc.append(f'<a class="level{level}" href="{ref}">{name}</a>')
        content = content.replace(match[0], f'<h{level} id="{lang}-{key}-{slug}" data-section="{slug}">'
                                  f'<a href="{ref}">{label}</a></h{level}>', 1)
    content = content.replace('<table>', '<div class="table-wrap" tabindex="0"><table>')
    content = content.replace('</table>', '</table></div>')
    if key != 'overview':
        content = f'<h1>{escape(title)}</h1>\n' + content
    if not toc:
        toc = [f'<a href="{url(lang, k)}">{v[1 if lang == "zh" else 2]}</a>'
               for k, v in GUIDES.items() if k != key]
    label = text(lang, '本页目录', 'On this page') if headings else text(lang, '相关文档', 'Related guides')
    side = f'<aside><div class="toc"><strong>{label}</strong>{"".join(toc)}</div></aside>'
    hidden = ' hidden' if key != 'overview' else ''
    return f'''<section data-page="{key}" data-title="{escape(title)}"{hidden}>
{hero}
<div class="layout">{side}
<article>{content}</article></div>
</section>'''


def panel(lang):
    flag = '' if lang == 'zh' else ' hidden'
    return (f'<main id="panel-{lang}" role="tabpanel" tabindex="0" aria-labelledby="tab-{lang}"'
            f' lang="{text(lang, "zh-CN", "en")}"{flag}>\n'
            + '\n'.join(guide(lang, key) for key in GUIDES) + '\n</main>')


def nav(lang):
    hidden = '' if lang == 'zh' else ' hidden'
    links = [f'<a data-nav="{key}" href="{url(lang, key)}">{names[1 if lang == "zh" else 2]}</a>'
             for key, names in GUIDES.items()]
    return f'<nav lang="{lang}" id="nav-{lang}" aria-label="{text(lang, "文档", "Guides")}"{hidden}>{"".join(links)}</nav>'


def main():
    html = f'''<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>DeepSeek V4.1 Flash 推理加速 · AMD GPU</title>
  <meta name="description" content="基于 Project Maya 和 DSpark 的 AMD GPU 推理优化。DeepSeek V4.1 Flash inference on AMD GPUs with Project Maya and DSpark.">
  <meta name="theme-color" content="#102033">
  <link rel="stylesheet" href="site.css">
  <script defer src="site.js"></script>
</head>
<body>
<header>
  <div class="top">
    <a class="brand" href="#zh/overview">
      <svg aria-hidden="true" width="37" height="27" viewBox="0 0 37 27">
        <path fill="#0F2338" d="M0 25 10 2h6L6 25z"/>
        <path fill="#008775" d="M10 25 20 2h6L16 25z"/>
        <path fill="#7964D3" d="M20 25 30 2h6L26 25z"/>
      </svg>
      <span>DeepSeek V4.1 Flash <b>AMD</b></span>
    </a>
    {nav("zh")}
    {nav("en")}
    <div class="switch" role="tablist" aria-label="语言 / Language">
      <button type="button" role="tab" id="tab-zh" lang="zh-CN" aria-controls="panel-zh" aria-selected="true">简体中文</button>
      <button type="button" role="tab" id="tab-en" lang="en" aria-controls="panel-en" aria-selected="false" tabindex="-1">English</button>
    </div>
  </div>
</header>
<noscript><p><a href="{REPO}">中文文档</a> · <a href="{REPO}/blob/main/README.en.md">English documentation</a></p></noscript>
{panel('zh')}
{panel('en')}
<footer><span>DeepSeek V4.1 Flash AMD &nbsp; · &nbsp; v1.0.0</span>
  <a href="{REPO}/blob/main/LICENSE">MIT</a><a href="{REPO}">GitHub ↗</a><a href="#zh/overview" id="back">回到顶部 ↑</a>
</footer>
</body>
</html>
'''
    (SITE / 'index.html').write_text(html, encoding='utf-8')


if __name__ == '__main__':
    main()
