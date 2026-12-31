(() => {
  'use strict';

  const byId = id => document.getElementById(id);
  const tabs = [...document.querySelectorAll('[role=tab]')];
  const header = document.querySelector('header');
  const back = byId('back');
  const panels = {zh: byId('panel-zh'), en: byId('panel-en')};
  let active, lang, page;

  function currentSection() {
    if (!active || window.scrollY < 2) return '';
    let current = '';
    const edge = header.offsetHeight + 48;
    for (const heading of active.querySelectorAll('[data-section]')) {
      if (heading.getBoundingClientRect().top > edge) break;
      current = heading.dataset.section;
    }
    if (window.innerHeight + window.scrollY >= document.documentElement.scrollHeight - 3) {
      const anchor = location.hash.split('/')[2];
      const focus = anchor && byId([lang, page, anchor].join('-'));
      if (focus && focus.getBoundingClientRect().top >= header.offsetHeight) return anchor;
      current = [...active.querySelectorAll('[data-section]')].at(-1)?.dataset.section || '';
    }
    return current;
  }

  function highlight() {
    const section = currentSection();
    for (const link of active.querySelectorAll('.toc a')) {
      if (section && link.hash.endsWith('/' + section)) link.setAttribute('aria-current', 'location');
      else link.removeAttribute('aria-current');
    }
  }

  function show() {
    const [language, topic, anchor] = location.hash.slice(1).split('/');
    lang = language === 'en' ? 'en' : 'zh';
    const panel = panels[lang];
    const guides = Array.from(panel.querySelectorAll('section[data-page]'));
    active = guides.find(item => item.dataset.page === topic) || guides[0];
    page = active.dataset.page;
    for (const tab of tabs) {
      const code = tab.id.slice(4);
      const selected = code === lang;
      tab.setAttribute('aria-selected', String(selected));
      tab.tabIndex = selected ? 0 : -1;
      panels[code].hidden = !selected;
      byId('nav-' + code).hidden = !selected;
    }
    document.documentElement.lang = panel.lang;
    for (const item of guides) item.hidden = item !== active;
    for (const link of byId('nav-' + lang).querySelectorAll('a')) {
      if (link.dataset.nav === page) link.setAttribute('aria-current', 'page');
      else link.removeAttribute('aria-current');
    }
    document.title = active.dataset.title + (page === 'overview' || page === 'release' ? '' : ' · DeepSeek V4.1 Flash AMD');
    document.querySelector('.brand').href = '#' + lang + '/overview';
    back.href = '#' + lang + '/' + page;
    back.textContent = lang === 'en' ? 'Back to top ↑' : '回到顶部 ↑';
    const destination = anchor && byId([lang, page, anchor].join('-'));
    if (destination && active.contains(destination)) destination.scrollIntoView({block: 'start'});
    else window.scrollTo(0, 0);
    highlight();
  }

  function switchTo(tab) {
    const next = tab.id.slice(4);
    if (next !== lang) {
      const target = currentSection();
      const hash = '#' + next + '/' + page + (target ? '/' + target : '');
      history.pushState(null, '', hash);
      show();
    }
    tab.focus({preventScroll: true});
  }

  for (const tab of tabs) {
    tab.addEventListener('click', () => switchTo(tab));
    tab.addEventListener('keydown', event => {
      if (!['ArrowLeft', 'ArrowRight', 'Home', 'End'].includes(event.key)) return;
      event.preventDefault();
      if (event.key === 'Home') switchTo(tabs[0]);
      else if (event.key === 'End') switchTo(tabs[1]);
      else switchTo(tabs.find(other => other !== tab));
    });
  }

  for (const pre of document.querySelectorAll('pre')) {
    const code = pre.querySelector('code');
    if (!code || !navigator.clipboard) continue;
    const en = pre.closest('main').lang === 'en';
    const bar = document.createElement('div');
    bar.className = 'code-head';
    bar.textContent = code.className.replace('language-', '') || 'shell';
    const button = document.createElement('button');
    button.type = 'button';
    button.setAttribute('aria-live', 'polite');
    const label = en ? 'Copy' : '复制';
    button.textContent = label;
    button.addEventListener('click', async () => {
      try {
        await navigator.clipboard.writeText(code.textContent);
        button.textContent = en ? 'Copied' : '已复制';
      } catch {
        const range = document.createRange();
        range.selectNodeContents(code);
        const selection = window.getSelection();
        selection.removeAllRanges();
        selection.addRange(range);
        button.textContent = en ? 'Select and copy' : '请手动复制';
      }
      setTimeout(() => { button.textContent = label; }, 1800);
    });
    bar.append(button);
    pre.before(bar);
  }

  document.addEventListener('click', event => {
    const link = event.target.closest('a[href^="#"]');
    if (link && link.hash === location.hash && !event.metaKey && !event.ctrlKey && !event.shiftKey) {
      event.preventDefault();
      show();
    }
  });
  window.addEventListener('hashchange', show);
  window.addEventListener('scroll', highlight, {passive: true});
  window.addEventListener('resize', highlight);
  history.scrollRestoration = 'manual';
  show();
})();
