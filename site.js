(() => {
  if (!document.querySelector('link[data-vitalis-exact-logo]')) {
    const exactLogoStyles = document.createElement('link');
    exactLogoStyles.rel = 'stylesheet';
    exactLogoStyles.href = '/exact-logo-fix.css';
    exactLogoStyles.dataset.vitalisExactLogo = '';
    document.head.appendChild(exactLogoStyles);
  }

  if (!window.__vitalisMetricoolTrackerLoaded) {
    window.__vitalisMetricoolTrackerLoaded = true;
    const metricoolScript = document.createElement('script');
    metricoolScript.src = 'https://tracker.metricool.com/resources/be.js';
    metricoolScript.async = true;
    metricoolScript.addEventListener('load', () => {
      window.beTracker.t({ hash: 'f0e9f7ba2d868aa7d04d28c28366f0ec' });
    });
    document.head.appendChild(metricoolScript);
  }

  const saleNow = Date.now();
  document.querySelectorAll('[data-sale-banner]').forEach(banner => {
    const saleEnds = Date.parse(banner.dataset.saleEnds || '');
    if (Number.isFinite(saleEnds) && saleNow < saleEnds) {
      banner.hidden = false;
    } else {
      banner.remove();
    }
  });

  const menu = document.querySelector('[data-menu]');
  const nav = document.querySelector('[data-nav]');
  const setMenuState = open => {
    if (!menu || !nav) return;
    nav.classList.toggle('open', open);
    menu.setAttribute('aria-expanded', String(open));
    menu.setAttribute('aria-label', open ? 'Close navigation menu' : 'Open navigation menu');
  };

  menu?.addEventListener('click', () => setMenuState(!nav?.classList.contains('open')));
  nav?.querySelectorAll('a').forEach(link => link.addEventListener('click', () => {
    setMenuState(false);
  }));
  document.addEventListener('keydown', event => {
    if (event.key === 'Escape' && nav?.classList.contains('open')) { setMenuState(false); menu?.focus(); }
  });
  document.addEventListener('click', event => {
    if (!menu || !nav || !nav.classList.contains('open')) return;
    if (menu.contains(event.target) || nav.contains(event.target)) return;
    setMenuState(false);
  });

  window.matchMedia('(min-width: 901px)').addEventListener('change', event => { if (event.matches) setMenuState(false); });

  // Open the Updates archive when a link points at an entry inside it.
  const revealHashTarget = () => {
    let target = null;
    try { target = document.getElementById(decodeURIComponent(location.hash.slice(1))); } catch { return; }
    const archive = target?.closest('details');
    if (!archive) return;
    archive.open = true;
    requestAnimationFrame(() => target.scrollIntoView({ block: 'start', behavior: 'instant' }));
  };
  revealHashTarget();
  window.addEventListener('load', () => setTimeout(revealHashTarget, 0));
  window.addEventListener('hashchange', revealHashTarget);

  document.querySelectorAll('[data-year]').forEach(el => {
    el.textContent = new Date().getFullYear();
  });
})();
