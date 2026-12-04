(() => {
  // Links to the old one-page site (jaschablume.nl/#about etc.) land on the matching new page.
  const legacy = { '#about': 'about/', '#thinking': 'about/#ch-thinking', '#recognition': 'about/#ch-timeline', '#contact': 'about/#contact' };
  if (document.querySelector('.poster[data-live]') && legacy[location.hash]) {
    location.replace(legacy[location.hash]);
    return;
  }

  const sheet = document.querySelector('.sheet');
  if (!sheet || sheet.dataset.plate === 'none') return;

  const reduce = matchMedia('(prefers-reduced-motion: reduce)');
  const dwellOf = el => {
    if (reduce.matches) return 0;
    const own = el && el.dataset.delay;
    return Number(own != null ? own : (sheet.dataset.delay || 1200));
  };

  const words = sheet.querySelector('.locus__words > span');
  const defaultWords = words ? words.textContent : '';
  const defaultLang = words ? words.getAttribute('lang') : null;
  let timer = 0;
  let printed;

  const print = el => {
    if (printed) printed.classList.remove('is-overprinted');
    printed = el;
    if (el && el.dataset.plate === 'none') {
      sheet.classList.remove('is-printed');
      return;
    }
    const said = el ? el.dataset.words : defaultWords;
    if (words) {
      words.textContent = said;
      const lang = el ? el.dataset.wordsLang : defaultLang;
      if (lang) words.lang = lang;
      else words.removeAttribute('lang');
    }
    sheet.classList.toggle('is-wordless', !said);
    if (el) el.classList.add('is-overprinted');
    sheet.classList.add('is-printed');
  };

  // The plate waits for the reader: it lands only once the pointer, focus or scroll has been still for the dwell.
  const rest = el => {
    clearTimeout(timer);
    if (el === printed && sheet.classList.contains('is-printed')) return;
    const dwell = dwellOf(el);
    if (dwell) timer = setTimeout(() => print(el), dwell);
    else print(el);
  };

  const live = sheet.querySelector('.poster[data-live]');
  if (live) {
    let over = null;
    live.addEventListener('pointermove', e => {
      if (e.pointerType === 'touch') return;
      over = e.target.closest('.work');
      rest(over);
    });
    live.addEventListener('pointerleave', e => {
      if (e.pointerType === 'touch') return;
      over = null;
      rest(null);
    });
    live.addEventListener('focusin', e => {
      const w = e.target.closest('.work');
      if (w) rest(w);
    });
    live.addEventListener('focusout', e => {
      if (!live.contains(e.relatedTarget)) rest(null);
    });

    if (matchMedia('(hover: none)').matches) {
      let idle = 0;
      addEventListener('scroll', () => {
        clearTimeout(timer);
        clearTimeout(idle);
        idle = setTimeout(() => {
          const mid = innerHeight / 2;
          let best = null, dist = Infinity;
          for (const w of live.querySelectorAll('.work')) {
            const r = w.getBoundingClientRect();
            const d = Math.abs(r.top + r.height / 2 - mid);
            if (d < dist) { dist = d; best = w; }
          }
          if (best && dist < innerHeight / 2) rest(best);
        }, 160);
      }, { passive: true });
    }
  }

  if (sheet.hasAttribute('data-autoprint')) rest(sheet.querySelector('.work[aria-current="page"]'));
})();
