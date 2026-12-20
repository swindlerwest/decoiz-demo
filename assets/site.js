/* Decoiz presentation site: intro, scroll "evening", menus, quote list, filters, demo forms,
   country names, the home slider, elevation sheet, production line, plate, register and globe. Plain JavaScript, no dependencies. */
(() => {
  const root = document.documentElement;
  const body = document.body;
  const BASE = root.dataset.base || '';   // "/repository" when served as a GitHub Pages project site
  const isEntry = body.dataset.page === 'entry';
  const reduce = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  // Intro (once per browser session; click skips it). When it ends, the night scene in the
  // hero "lights up": the photo goes from almost dark to full light (see .lights-on in CSS).
  const lightsOn = () => {
    body.classList.add('lights-on');
    window.dispatchEvent(new Event('decoiz:lights'));
  };
  const intro = document.querySelector('[data-intro]');
  if (intro && !reduce && !sessionStorage.getItem('decoiz-intro')) {
    sessionStorage.setItem('decoiz-intro', '1');
    let done = false;
    const finish = () => {
      if (done) return;
      done = true;
      intro.classList.add('is-done');
      lightsOn();
      setTimeout(() => intro.remove(), 1100);
    };
    intro.addEventListener('click', finish);
    setTimeout(finish, 2300);
  } else {
    if (intro) intro.remove();
    setTimeout(lightsOn, reduce ? 0 : 120);
  }

  // Evening: the hero darkens as the visitor scrolls; the header turns solid over the hero.
  const header = document.querySelector('[data-header]');
  const setNight = () => {
    root.style.setProperty('--night', Math.min(1, window.scrollY / 700).toFixed(3));
    if (header) header.classList.toggle('is-scrolled', window.scrollY > 40);
  };
  setNight();
  window.addEventListener('scroll', setNight, { passive: true });

  // Mobile menu
  const menuBtn = document.querySelector('[data-menu]');
  if (header && menuBtn) {
    menuBtn.addEventListener('click', () => {
      const open = header.classList.toggle('open');
      menuBtn.setAttribute('aria-expanded', String(open));
    });
  }

  // Country names in the current language (browser's own region names).
  let names = null;
  let activeLang = body.dataset.lang || 'tr';
  const setNames = (code) => {
    try { names = new Intl.DisplayNames([code], { type: 'region' }); } catch (_) { names = null; }
  };
  const countryName = (iso) => {
    if (!names) return iso;
    try { return names.of(iso) || iso; } catch (_) { return iso; }
  };
  setNames(activeLang);
  document.querySelectorAll('[data-country]').forEach((li) => { li.textContent = countryName(li.dataset.country); });

  // Quote list (kept in localStorage)
  const KEY = 'decoiz-quote';
  const readQuote = () => {
    try { return JSON.parse(localStorage.getItem(KEY) || '[]'); } catch (_) { return []; }
  };
  const writeQuote = (list) => {
    localStorage.setItem(KEY, JSON.stringify(list));
    paintQuote();
  };
  const renderQuotePanel = (ul, list) => {
    const catalogEl = document.getElementById('catalog');
    const catalog = catalogEl ? JSON.parse(catalogEl.textContent) : {};
    ul.innerHTML = '';
    list.forEach((code) => {
      const item = catalog[code];
      if (!item) return;
      const li = document.createElement('li');
      const pic = document.createElement('img');
      pic.className = 'ql-img';
      pic.alt = '';
      if (item.img) pic.src = item.img;
      li.append(pic);
      const a = document.createElement('a');
      a.href = item.url;
      a.textContent = `${code} · ${item.name}`;
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.dataset.remove = code;
      btn.textContent = '×';
      btn.setAttribute('aria-label', `${ul.dataset.removeLabel || 'Remove'} ${code}`);
      li.append(a, btn);
      ul.append(li);
    });
    const empty = document.querySelector('[data-quote-empty]');
    if (empty) empty.hidden = list.length > 0;
  };
  const paintQuote = () => {
    const list = readQuote();
    document.querySelectorAll('[data-quote-count]').forEach((el) => { el.textContent = String(list.length); });
    document.querySelectorAll('[data-add]').forEach((btn) => {
      const on = list.includes(btn.dataset.add);
      btn.textContent = on ? btn.dataset.added : btn.dataset.label;
      btn.setAttribute('aria-pressed', String(on));
    });
    const panel = document.querySelector('[data-quote-list]');
    if (panel) renderQuotePanel(panel, list);
    window.dispatchEvent(new Event('decoiz:quote'));
  };
  document.addEventListener('click', (ev) => {
    const add = ev.target.closest('[data-add]');
    if (add) {
      const code = add.dataset.add;
      const list = readQuote();
      writeQuote(list.includes(code) ? list.filter((c) => c !== code) : [...list, code]);
      return;
    }
    const rm = ev.target.closest('[data-remove]');
    if (rm) writeQuote(readQuote().filter((c) => c !== rm.dataset.remove));
  });
  paintQuote();

  // WhatsApp lamp: hangs in the corner, swings with the scroll and opens WhatsApp with a ready
  // message: the quote list's products if there are any, else the product on this page, else a greeting.
  const wa = document.querySelector('[data-wa]');
  if (wa) {
    const d = wa.dataset;
    const hintEl = wa.querySelector('[data-wa-hint]');
    const countEl = wa.querySelector('[data-wa-count]');
    const addBtn = document.querySelector('main [data-add]');   // only a product page has one
    const code = addBtn ? addBtn.dataset.add : '';
    const base = wa.getAttribute('href').split('?')[0];
    const fill = (s, vars) => s.replace(/\{(\w+)\}/g, (m, k) => (k in vars ? vars[k] : m));
    let hintTimer = null;
    const flashHint = (ms) => {
      wa.classList.add('is-hint');
      clearTimeout(hintTimer);
      hintTimer = setTimeout(() => wa.classList.remove('is-hint'), ms);
    };
    let lastCount = -1;
    const updateWa = () => {
      const list = readQuote();
      let msg = d.msg;
      let hint = d.hint;
      if (list.length) {
        msg = fill(d.msgQuote, { codes: list.join(', ') });
        hint = fill(d.hintQuote, { n: list.length });
      } else if (code) {
        msg = fill(d.msgProduct, { code });
        hint = fill(d.hintProduct, { code });
      }
      wa.href = `${base}?text=${encodeURIComponent(msg)}`;
      hintEl.textContent = hint;
      countEl.textContent = String(list.length);
      countEl.hidden = list.length === 0;
      if (lastCount !== -1 && list.length !== lastCount && wa.classList.contains('is-shown')) flashHint(2600);
      lastCount = list.length;
    };
    updateWa();
    window.addEventListener('decoiz:quote', updateWa);

    // Appears once the visitor starts reading (on the home page: after the slider); the first
    // time in a session it says what it is for a moment.
    const threshold = () => (body.dataset.page === '' ? window.innerHeight * 0.6 : 140);
    let angle = 0;
    let vel = 0;
    let raf = 0;
    let lastY = window.scrollY;
    let lastT = performance.now();
    const swing = () => {
      vel += -angle * 0.05;
      vel *= 0.92;
      angle = Math.max(-14, Math.min(14, angle + vel));
      if (Math.abs(angle) < 0.03 && Math.abs(vel) < 0.03) {
        angle = 0; vel = 0; raf = 0;
        wa.style.setProperty('--swing', '0deg');
        return;
      }
      wa.style.setProperty('--swing', `${angle.toFixed(2)}deg`);
      raf = requestAnimationFrame(swing);
    };
    const onScroll = () => {
      const shown = window.scrollY > threshold();
      if (shown && !wa.classList.contains('is-shown')) {
        wa.classList.add('is-shown');
        if (!sessionStorage.getItem('decoiz-wa')) { sessionStorage.setItem('decoiz-wa', '1'); flashHint(3200); }
      } else if (!shown && wa.classList.contains('is-shown')) {
        wa.classList.remove('is-shown');
      }
      if (reduce) return;
      const now = performance.now();
      const v = (window.scrollY - lastY) / Math.max(16, now - lastT);   // px per ms
      lastY = window.scrollY;
      lastT = now;
      vel += Math.max(-1.6, Math.min(1.6, -v * 0.9));
      if (!raf) raf = requestAnimationFrame(swing);
    };
    window.addEventListener('scroll', onScroll, { passive: true });
    onScroll();
  }

  // Product filters (also honours ?family=<id> from the home page)
  const grid = document.querySelector('[data-product-grid]');
  const applyFilter = (key) => {
    document.querySelectorAll('[data-filter]').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.filter === key)));
    if (!grid) return;
    grid.querySelectorAll('[data-family]').forEach((card) => {
      card.hidden = key !== 'all' && card.dataset.family !== key;
    });
  };
  document.querySelectorAll('[data-filter]').forEach((b) => b.addEventListener('click', () => applyFilter(b.dataset.filter)));
  const family = new URLSearchParams(window.location.search).get('family');
  if (family) applyFilter(family);

  // Demo forms: nothing is sent in the presentation version.
  document.querySelectorAll('form[data-demo]').forEach((form) => {
    form.addEventListener('submit', (ev) => {
      ev.preventDefault();
      const msg = form.querySelector('.form-msg');
      if (msg) { msg.hidden = false; msg.textContent = form.dataset.demo; }
      form.reset();
    });
  });

  const clamp01 = (v) => Math.max(0, Math.min(1, v));
  const sectionProgress = (sec) => {
    const span = sec.offsetHeight - window.innerHeight;
    return span > 0 ? clamp01(-sec.getBoundingClientRect().top / span) : 1;
  };

  // Home slider: full-screen night scenes. Each new scene starts dark and its lamps come on one
  // pole after another, nearest first; then the street brightens. One button switches the lights
  // off (the show stops in the dark) and on again (the lamps light up in order, the show goes on).
  const slider = document.querySelector('[data-slider]');
  if (slider) {
    const slides = Array.from(slider.querySelectorAll('[data-slide]'));
    const items = Array.from(slider.querySelectorAll('[data-go]'));
    const lightBtn = slider.querySelector('[data-light]');
    const DUR = 6500;
    let cur = 0;
    let timer = null;
    let lit = true;
    const paused = () => reduce || !lit;
    let started = false;
    slider.style.setProperty('--dur', `${DUR}ms`);
    const restartBar = () => {
      const it = items[cur];
      if (!it) return;
      it.classList.remove('is-active');
      void it.offsetWidth;
      it.classList.add('is-active');
    };
    const schedule = () => {
      clearTimeout(timer);
      if (!paused() && started && !document.hidden) timer = setTimeout(() => show(cur + 1), DUR);
    };
    const show = (i) => {
      const next = (i + slides.length) % slides.length;
      if (next === cur) { schedule(); return; }
      const prev = slides[cur];
      slides.forEach((s) => s.classList.remove('is-prev'));
      prev.classList.remove('is-active');
      prev.classList.add('is-prev');
      cur = next;
      slides[cur].classList.add('is-active');
      items.forEach((it, k) => it.classList.toggle('is-active', k === cur));
      setTimeout(() => prev.classList.remove('is-prev'), 1500);
      schedule();
    };
    const setLights = (value) => {
      lit = value;
      slider.classList.toggle('is-off', !lit);
      slider.classList.toggle('is-paused', paused());
      if (lightBtn) {
        lightBtn.classList.toggle('is-on', lit);
        const label = lit ? lightBtn.dataset.labelOff : lightBtn.dataset.labelOn;
        lightBtn.querySelector('.hl-text').textContent = label;
      }
      if (paused()) clearTimeout(timer); else { restartBar(); schedule(); }
    };
    // Picking a scene in the dark switches the lights back on.
    items.forEach((it) => it.querySelector('button').addEventListener('click', () => {
      show(Number(it.dataset.go));
      if (!lit) setLights(true);
    }));
    if (lightBtn) lightBtn.addEventListener('click', () => setLights(!lit));
    document.addEventListener('visibilitychange', () => { if (document.hidden) clearTimeout(timer); else { restartBar(); schedule(); } });
    // Start once the intro has finished and the first scene is lit.
    slider.classList.add('is-waiting');
    const start = () => {
      if (started) return;
      started = true;
      slider.classList.remove('is-waiting');
      restartBar();
      schedule();
    };
    if (body.classList.contains('lights-on')) start(); else window.addEventListener('decoiz:lights', start, { once: true });
    setLights(true);
  }

  // Reference logos: each tile's lamp comes on under the pointer (CSS :hover). Touch screens have
  // no hover, so there the lamps come on one after another, like a street at dusk, when the grid
  // scrolls into view, and stay on.
  if (window.matchMedia('(hover: none)').matches && 'IntersectionObserver' in window) {
    document.querySelectorAll('[data-ref-logos]').forEach((grid) => {
      const tiles = Array.from(grid.children);
      const io = new IntersectionObserver((entries) => {
        if (!entries.some((en) => en.isIntersecting)) return;
        io.disconnect();
        tiles.forEach((li, i) => setTimeout(() => li.classList.add('is-lit'), reduce ? 0 : 250 + i * 320));
      }, { threshold: 0.35 });
      io.observe(grid);
    });
  }

  // Elevation sheet: pointing at a pole (or its row) lights that pole and dims the others.
  // On phones (same media query as the CSS) the sheet sits beside the list and stays on screen;
  // scrolling walks through the families: the row opens and the drawing slides to its pole.
  const elevMq = window.matchMedia('(max-width: 980px) and (prefers-reduced-motion: no-preference)');
  document.querySelectorAll('[data-elev]').forEach((el) => {
    const keys = Array.from(el.querySelectorAll('[data-elev-key]'));
    const track = el.closest('[data-elev-track]');
    const strip = el.querySelector('.elev-poles');
    const draw = el.querySelector('.elev-draw');
    const poles = Array.from(el.querySelectorAll('.elev-pole'));
    const marks = Array.from(el.querySelectorAll('[data-pip], [data-now]'));   // progress pips, height readout
    const stick = el.closest('.elev-stick') || el;   // the block that stays on screen
    const scrollMode = () => Boolean(track && strip && draw && poles.length) && elevMq.matches;
    const set = (k) => {
      if (k === null) el.removeAttribute('data-active'); else el.dataset.active = k;
      keys.forEach((n) => n.classList.toggle('is-on', n.dataset.elevKey === k));
      marks.forEach((m) => m.classList.toggle('is-on', (m.dataset.pip ?? m.dataset.now) === k));
    };
    keys.forEach((n) => {
      n.addEventListener('pointerenter', () => { if (!scrollMode()) set(n.dataset.elevKey); });
      n.addEventListener('pointerleave', () => { if (!scrollMode()) set(null); });
      n.addEventListener('focus', () => { if (!scrollMode()) set(n.dataset.elevKey); });
      n.addEventListener('blur', () => { if (!scrollMode()) set(null); });
    });
    if (!track) return;
    let current = -1;
    const pan = (k) => {
      const p = poles[k];
      const x = draw.clientWidth / 2 - (strip.offsetLeft + p.offsetLeft + p.offsetWidth / 2);
      strip.style.setProperty('--pan', `${x.toFixed(1)}px`);
    };
    const update = () => {
      if (!scrollMode()) {
        if (current !== -1) { current = -1; set(null); strip.style.removeProperty('--pan'); }
        return;
      }
      const top = parseFloat(getComputedStyle(stick).top) || 0;
      const span = track.offsetHeight - stick.offsetHeight;
      const p = span > 0 ? clamp01((top - track.getBoundingClientRect().top) / span) : 0;
      const k = Math.min(poles.length - 1, Math.floor(p * poles.length));
      if (k !== current) { current = k; set(String(k)); }
      pan(k);
    };
    window.addEventListener('scroll', update, { passive: true });
    window.addEventListener('resize', update);
    if (elevMq.addEventListener) elevMq.addEventListener('change', update);
    update();
  });

  // Production line: the scroll position builds the pole (drawing, cut steel, welding sparks,
  // zinc, paint, then night and light with the inspection stamp).
  document.querySelectorAll('[data-line]').forEach((sec) => {
    const stage = sec.querySelector('.line-stage');
    const steps = Array.from(sec.querySelectorAll('.line-step'));
    let lastK = -1;
    const update = () => {
      const s = reduce ? 6 : sectionProgress(sec) * 6.2;
      stage.style.setProperty('--r1', clamp01(s - 1).toFixed(3));
      stage.style.setProperty('--sp', s >= 2 && s < 3 ? '1' : '0');
      stage.style.setProperty('--od', (1 - clamp01((s - 2) * 1.5) * 0.92).toFixed(3));
      stage.style.setProperty('--r3', clamp01(s - 3).toFixed(3));
      stage.style.setProperty('--r4', clamp01(s - 4).toFixed(3));
      stage.style.setProperty('--r5', clamp01(s - 5).toFixed(3));
      const k = Math.min(steps.length - 1, Math.floor(s));
      if (k !== lastK) {
        steps.forEach((li, i) => { li.classList.toggle('is-on', i === k); li.classList.toggle('is-done', i < k); });
        lastK = k;
      }
    };
    update();
    window.addEventListener('scroll', update, { passive: true });
    window.addEventListener('resize', update);
  });

  // Manufacturer plate: tilts slightly and catches the light under the pointer.
  document.querySelectorAll('[data-plate]').forEach((plate) => {
    if (reduce || !window.matchMedia('(hover: hover)').matches) return;
    plate.addEventListener('pointermove', (ev) => {
      const r = plate.getBoundingClientRect();
      plate.style.setProperty('--mx', (((ev.clientX - r.left) / r.width) * 2 - 1).toFixed(3));
      plate.style.setProperty('--my', (((ev.clientY - r.top) / r.height) * 2 - 1).toFixed(3));
    });
    plate.addEventListener('pointerleave', () => { plate.style.setProperty('--mx', '0'); plate.style.setProperty('--my', '0'); });
  });

  // Article register: a scene follows the cursor over the rows.
  document.querySelectorAll('[data-register]').forEach((reg) => {
    if (!window.matchMedia('(hover: hover)').matches) return;
    const fig = reg.querySelector('.reg-preview');
    const img = fig.querySelector('img');
    const rtl = root.dir === 'rtl';
    let x = 0; let y = 0; let tx = 0; let ty = 0; let raf = 0; let first = true;
    const loop = () => {
      x += (tx - x) * 0.2;
      y += (ty - y) * 0.2;
      fig.style.transform = `translate3d(${x.toFixed(1)}px, ${y.toFixed(1)}px, 0)`;
      raf = (fig.classList.contains('on') || Math.abs(tx - x) + Math.abs(ty - y) > 1) ? requestAnimationFrame(loop) : 0;
    };
    const place = (ev) => {
      const w = fig.offsetWidth || 300;
      const h = fig.offsetHeight || 225;
      let nx = rtl ? ev.clientX - w - 28 : ev.clientX + 28;
      if (nx + w > window.innerWidth - 8) nx = ev.clientX - w - 28;
      if (nx < 8) nx = ev.clientX + 28;
      tx = nx;
      ty = Math.max(8, Math.min(window.innerHeight - h - 8, ev.clientY - h / 2));
      if (first) { x = tx; y = ty; first = false; }
      if (!raf) raf = requestAnimationFrame(loop);
    };
    reg.addEventListener('pointermove', place);
    reg.querySelectorAll('[data-preview]').forEach((row) => {
      row.addEventListener('pointerenter', (ev) => {
        place(ev);
        if (img.getAttribute('src') !== row.dataset.preview) img.src = row.dataset.preview;
        fig.classList.add('on');
        if (!raf) raf = requestAnimationFrame(loop);
      });
      row.addEventListener('pointerleave', () => fig.classList.remove('on'));
    });
    reg.addEventListener('pointerleave', () => { first = true; });
  });

  // Globe of light points (canvas). Land is a grid of points; export countries glow.
  // "scroll" mode (home manifest): the scroll position turns the globe from Ankara to each
  // export country in turn and fills the waybill. "free" mode (entry page): it turns slowly
  // and can be dragged. In both, clicking a country opens the site in its language.
  const initGlobe = async (wrap) => {
    const canvas = wrap.querySelector('canvas');
    const ctx = canvas.getContext('2d');
    if (!ctx) return;
    const mode = wrap.dataset.mode || 'free';
    const scope = wrap.closest('section') || document;
    const status = scope.querySelector('[data-map-status]');
    const note = scope.querySelector('[data-map-note]');
    const tip = wrap.querySelector('[data-globe-tip]');
    let G;
    try { G = await (await fetch(`${BASE}/assets/globe.json`)).json(); } catch (_) { return; }
    const rad = Math.PI / 180;
    const D = G.d;
    const N = D.length / 3;
    const sinLat = new Float32Array(N); const cosLat = new Float32Array(N);
    const lonR = new Float32Array(N); const cIdx = new Uint16Array(N);
    for (let i = 0; i < N; i++) {
      const la = (D[i * 3 + 1] / 10) * rad;
      sinLat[i] = Math.sin(la); cosLat[i] = Math.cos(la);
      lonR[i] = (D[i * 3] / 10) * rad; cIdx[i] = D[i * 3 + 2];
    }
    const isoIndex = new Map(G.isos.map((iso, i) => [iso, i]));
    const kind = new Uint8Array(G.isos.length);          // 0 translation pending, 1 language, 2 export
    G.isos.forEach((iso, i) => { kind[i] = G.lang[i] ? 1 : 0; });
    const exIdx = G.ex.map((iso) => isoIndex.get(iso));
    exIdx.forEach((i) => { if (i !== undefined) kind[i] = 2; });
    const lit = new Uint8Array(G.isos.length);
    const litAt = new Float64Array(G.isos.length);
    const total = G.ex.length;
    const O = G.o;
    const vec = (lon, lat) => [Math.cos(lat * rad) * Math.cos(lon * rad), Math.cos(lat * rad) * Math.sin(lon * rad), Math.sin(lat * rad)];
    const A = vec(O[0], O[1]);
    const arcs = {};
    G.ex.forEach((iso) => {
      const c = G.c[iso];
      if (!c) return;
      const B = vec(c[0], c[1]);
      const w = Math.acos(Math.max(-1, Math.min(1, A[0] * B[0] + A[1] * B[1] + A[2] * B[2])));
      const sw = Math.sin(w) || 1;
      const pts = [];
      for (let k = 0; k <= 48; k++) {
        const t = k / 48;
        const a = Math.sin((1 - t) * w) / sw; const b = Math.sin(t * w) / sw;
        const v = [a * A[0] + b * B[0], a * A[1] + b * B[1], a * A[2] + b * B[2]];
        const lat = Math.asin(Math.max(-1, Math.min(1, v[2])));
        pts.push([Math.atan2(v[1], v[0]), Math.sin(lat), Math.cos(lat), 1 + Math.sin(Math.PI * t) * Math.min(0.2, 0.04 + w * 0.3)]);
      }
      arcs[iso] = { pts, km: Math.round((w * 6371) / 10) * 10 };
    });

    // Size
    let W = 0; let H = 0;
    const resize = () => {
      const r = canvas.getBoundingClientRect();
      const dpr = Math.min(2, window.devicePixelRatio || 1);
      W = r.width; H = r.height;
      canvas.width = Math.max(1, Math.round(W * dpr)); canvas.height = Math.max(1, Math.round(H * dpr));
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    };
    resize();
    if ('ResizeObserver' in window) new ResizeObserver(resize).observe(canvas);

    // Glow sprite for lit points
    const sprite = document.createElement('canvas');
    sprite.width = sprite.height = 32;
    {
      const g = sprite.getContext('2d');
      const gr = g.createRadialGradient(16, 16, 0, 16, 16, 16);
      gr.addColorStop(0, 'rgba(255,222,150,0.95)'); gr.addColorStop(0.35, 'rgba(255,190,100,0.35)'); gr.addColorStop(1, 'rgba(255,170,80,0)');
      g.fillStyle = gr; g.fillRect(0, 0, 32, 32);
    }

    // View
    const view = { lon: (mode === 'scroll' ? -40 : O[0] - 10) * rad, lat: 22 * rad };
    const target = { lon: view.lon, lat: view.lat };
    let hover = -1; let px = -1; let py = -1; let pointerMoved = false;
    let dragging = false; let dragDist = 0; let lastX = 0; let lastY = 0; let vx = 0;
    const angDiff = (a, b) => { let d = a - b; while (d > Math.PI) d -= 2 * Math.PI; while (d < -Math.PI) d += 2 * Math.PI; return d; };
    const lerp = (a, b, t) => a + (b - a) * t;

    // Manifest side panel (scroll mode)
    const side = {
      count: scope.querySelector('[data-count]'), dest: scope.querySelector('[data-dest]'),
      region: scope.querySelector('[data-region]'), km: scope.querySelector('[data-km]'),
      items: Array.from(scope.querySelectorAll('[data-manifest-item]')),
    };
    const nf = (() => { try { return new Intl.NumberFormat(`${root.lang || 'en'}-u-nu-latn`); } catch (_) { return new Intl.NumberFormat('en'); } })();
    let count = -1;
    const setCount = (n, now) => {
      if (n === count) return;
      for (let k = 0; k < total; k++) {
        const ci = exIdx[k];
        if (ci === undefined) continue;
        const on = k < n;
        if (on && !lit[ci]) litAt[ci] = now;
        lit[ci] = on ? 1 : 0;
      }
      count = n;
      if (side.count) side.count.textContent = String(n).padStart(2, '0');
      side.items.forEach((li, k) => { li.classList.toggle('on', k < n); li.classList.toggle('cur', k === n - 1); });
      const li = side.items[n - 1];
      if (side.dest) side.dest.textContent = li ? li.textContent : '—';
      if (side.region) side.region.textContent = li ? li.dataset.regionName : '—';
      const iso = G.ex[n - 1];
      if (side.km) side.km.textContent = iso && arcs[iso] ? `≈ ${nf.format(arcs[iso].km)}` : '—';
    };
    const ease = (t) => 1 - Math.pow(1 - t, 3);
    const scrollTarget = (now) => {
      const sec = wrap.closest('[data-manifest]');
      const p = reduce || !sec ? 1 : sectionProgress(sec);
      const intro = 0.07;
      let lon; let lat; let n;
      if (p < intro) {
        const t = ease(p / intro);
        lon = lerp(-40, O[0], t); lat = lerp(22, 32, t); n = 0;
      } else {
        const q = clamp01((p - intro) / (1 - intro - 0.04));
        n = Math.max(1, Math.min(total, Math.ceil(q * total)));
        const c = G.c[G.ex[n - 1]] || O;
        lon = O[0] * 0.3 + c[0] * 0.7;
        lat = Math.max(-5, Math.min(52, O[1] * 0.3 + c[1] * 0.7 - 4));
      }
      target.lon = lon * rad; target.lat = lat * rad;
      setCount(n, now);
    };
    if (mode !== 'scroll') {
      exIdx.forEach((ci) => { if (ci !== undefined) { lit[ci] = 1; litAt[ci] = -1e9; } });
    }

    // Draw
    const buckets = Array.from({ length: 8 }, () => []);
    const draw = (now) => {
      ctx.clearRect(0, 0, W, H);
      const R = (Math.min(W, H) / 2) * 0.9; const cx = W / 2; const cy = H / 2;
      const sl0 = Math.sin(view.lat); const cl0 = Math.cos(view.lat);
      // atmosphere and body
      const atm = ctx.createRadialGradient(cx, cy, R * 0.96, cx, cy, R * 1.12);
      atm.addColorStop(0, 'rgba(255,217,142,0.10)'); atm.addColorStop(1, 'rgba(255,217,142,0)');
      ctx.fillStyle = atm; ctx.beginPath(); ctx.arc(cx, cy, R * 1.12, 0, Math.PI * 2); ctx.fill();
      const bodyG = ctx.createRadialGradient(cx - R * 0.35, cy - R * 0.4, R * 0.1, cx, cy, R);
      bodyG.addColorStop(0, '#26241f'); bodyG.addColorStop(1, '#0e0d0b');
      ctx.fillStyle = bodyG; ctx.beginPath(); ctx.arc(cx, cy, R, 0, Math.PI * 2); ctx.fill();
      ctx.strokeStyle = 'rgba(242,237,227,0.10)'; ctx.lineWidth = 1; ctx.stroke();
      // points
      const base = Math.max(1.3, R / 190);
      for (const b of buckets) b.length = 0;
      const glow = [];
      let best = -1; let bestD = 81;
      for (let i = 0; i < N; i++) {
        const dl = lonR[i] - view.lon; const cdl = Math.cos(dl);
        const cosc = sl0 * sinLat[i] + cl0 * cosLat[i] * cdl;
        if (cosc <= 0.03) continue;
        const x = cx + R * cosLat[i] * Math.sin(dl);
        const y = cy - R * (cl0 * sinLat[i] - sl0 * cosLat[i] * cdl);
        const c = cIdx[i];
        const s = base * (0.5 + 0.5 * cosc);
        if (pointerMoved) {
          const d = (x - px) * (x - px) + (y - py) * (y - py);
          if (d < bestD) { bestD = d; best = c; }
        }
        if (lit[c] || c === hover) { glow.push(x, y, s, c); continue; }
        const a = (kind[c] === 0 ? 0.2 : 0.55) * (0.3 + 0.7 * cosc);
        buckets[Math.min(7, Math.floor(a * 12))].push(x - s / 2, y - s / 2, s);
      }
      for (let b = 0; b < 8; b++) {
        const list = buckets[b];
        if (!list.length) continue;
        ctx.fillStyle = `rgba(242,237,227,${((b + 0.5) / 12).toFixed(3)})`;
        for (let j = 0; j < list.length; j += 3) ctx.fillRect(list[j], list[j + 1], list[j + 2], list[j + 2]);
      }
      if (pointerMoved) {
        pointerMoved = false;
        setHover(best);
      }
      // lit points: a soft halo each (stronger for the country in focus), then a bright core
      const focusC = mode === 'scroll' && count > 0 ? isoIndex.get(G.ex[count - 1]) : -1;
      ctx.globalCompositeOperation = 'lighter';
      for (let j = 0; j < glow.length; j += 4) {
        const c = glow[j + 3];
        if (!lit[c]) continue;
        const k = clamp01((now - litAt[c]) / 700);
        const hot = c === focusC || c === hover;
        const g = glow[j + 2] * ((hot ? 3.2 : 2.2) + 4 * (1 - k));
        ctx.globalAlpha = (hot ? 0.3 : 0.13) + 0.25 * (1 - k);
        ctx.drawImage(sprite, glow[j] - g, glow[j + 1] - g, g * 2, g * 2);
      }
      ctx.globalAlpha = 1;
      ctx.globalCompositeOperation = 'source-over';
      for (let j = 0; j < glow.length; j += 4) {
        const c = glow[j + 3]; const s = glow[j + 2];
        ctx.fillStyle = lit[c] ? (c === hover ? '#ffffff' : '#ffe3a8') : 'rgba(255,255,255,0.95)';
        ctx.fillRect(glow[j] - s / 2, glow[j + 1] - s / 2, s, s);
      }
      // arcs from Ankara
      const projArc = (pt) => {
        const dl = pt[0] - view.lon; const cdl = Math.cos(dl);
        const cosc = sl0 * pt[1] + cl0 * pt[2] * cdl;
        const vis = cosc > 0 || pt[3] * Math.sqrt(Math.max(0, 1 - cosc * cosc)) > 1;
        return [cx + R * pt[3] * pt[2] * Math.sin(dl), cy - R * pt[3] * (cl0 * pt[1] - sl0 * pt[2] * cdl), vis];
      };
      ctx.lineWidth = 1.2; ctx.lineCap = 'round';
      const cur = mode === 'scroll' ? G.ex[count - 1] : '';
      G.ex.forEach((iso) => {
        const ci = isoIndex.get(iso);
        if (ci === undefined || !lit[ci] || !arcs[iso]) return;
        const pts = arcs[iso].pts;
        const k = mode === 'scroll' ? clamp01((now - litAt[ci]) / 1100) : 1;
        const last = Math.max(1, Math.round(ease(k) * (pts.length - 1)));
        ctx.strokeStyle = iso === cur ? 'rgba(255,217,142,0.95)' : 'rgba(255,217,142,0.38)';
        ctx.beginPath();
        let pen = false; let head = null;
        for (let q = 0; q <= last; q++) {
          const [x, y, vis] = projArc(pts[q]);
          if (!vis) { pen = false; continue; }
          if (pen) ctx.lineTo(x, y); else { ctx.moveTo(x, y); pen = true; }
          head = [x, y];
        }
        ctx.stroke();
        if (head && k < 1) {
          ctx.globalCompositeOperation = 'lighter';
          ctx.drawImage(sprite, head[0] - 12, head[1] - 12, 24, 24);
          ctx.globalCompositeOperation = 'source-over';
        }
      });
      // origin: Kahramankazan / Ankara
      const [ox, oy, ovis] = projArc([O[0] * rad, Math.sin(O[1] * rad), Math.cos(O[1] * rad), 1]);
      if (ovis) {
        const t = (now % 2200) / 2200;
        ctx.strokeStyle = `rgba(194,14,26,${(0.8 * (1 - t)).toFixed(3)})`;
        ctx.lineWidth = 1.5;
        ctx.beginPath(); ctx.arc(ox, oy, 4 + 16 * t, 0, Math.PI * 2); ctx.stroke();
        ctx.fillStyle = '#c20e1a'; ctx.beginPath(); ctx.arc(ox, oy, 4, 0, Math.PI * 2); ctx.fill();
        ctx.fillStyle = '#fff3d6'; ctx.beginPath(); ctx.arc(ox, oy, 1.6, 0, Math.PI * 2); ctx.fill();
      }
    };

    // Hover, tooltip, click
    const labelFor = (c) => {
      const iso = G.isos[c];
      const parts = [countryName(iso)];
      if (kind[c] === 2) parts.push(wrap.dataset.labelExport);
      parts.push(G.lang[c] ? wrap.dataset.labelFull : wrap.dataset.labelPending);
      return parts.filter(Boolean).join(' · ');
    };
    function setHover(c) {
      if (c === hover) { if (tip && c >= 0) { tip.style.left = `${px}px`; tip.style.top = `${py}px`; } return; }
      hover = c;
      if (tip) {
        tip.hidden = c < 0;
        if (c >= 0) { tip.textContent = countryName(G.isos[c]); tip.style.left = `${px}px`; tip.style.top = `${py}px`; }
      }
      if (status && c >= 0) status.textContent = labelFor(c);
    }
    const go = () => {
      if (hover < 0) return;
      const iso = G.isos[hover]; const lang = G.lang[hover];
      if (lang) window.location.href = `${BASE}/${lang}/${G.pages[iso] || ''}`;
      else if (note) note.hidden = false;
    };
    canvas.addEventListener('pointermove', (ev) => {
      const r = canvas.getBoundingClientRect();
      px = ev.clientX - r.left; py = ev.clientY - r.top;
      if (dragging) {
        const dx = ev.clientX - lastX; const dy = ev.clientY - lastY;
        dragDist += Math.abs(dx) + Math.abs(dy);
        const R = (Math.min(W, H) / 2) * 0.9;
        target.lon -= dx / R; target.lat = Math.max(-1.1, Math.min(1.1, target.lat + dy / R));
        vx = -dx / R;
        lastX = ev.clientX; lastY = ev.clientY;
        setHover(-1);
        return;
      }
      pointerMoved = true;
    });
    canvas.addEventListener('pointerleave', () => { px = -1e4; py = -1e4; setHover(-1); });
    if (mode === 'free') {
      canvas.addEventListener('pointerdown', (ev) => {
        dragging = true; dragDist = 0; lastX = ev.clientX; lastY = ev.clientY; vx = 0;
        wrap.classList.add('is-dragging');
        canvas.setPointerCapture(ev.pointerId);
      });
      const end = () => { dragging = false; wrap.classList.remove('is-dragging'); };
      canvas.addEventListener('pointerup', (ev) => { const wasDrag = dragDist > 6; end(); if (!wasDrag) { const r = canvas.getBoundingClientRect(); px = ev.clientX - r.left; py = ev.clientY - r.top; pointerMoved = true; draw(performance.now()); go(); } });
      canvas.addEventListener('pointercancel', end);
    } else {
      canvas.addEventListener('click', go);
    }

    // Loop (only while visible)
    let visible = false; let raf = 0;
    const frame = (now) => {
      if (mode === 'scroll') scrollTarget(now);
      else if (!dragging) {
        if (Math.abs(vx) > 0.0002) { target.lon += vx; vx *= 0.94; } else if (!reduce && hover < 0) target.lon += 0.0016;
      }
      const f = dragging ? 0.35 : 0.08;
      view.lon += angDiff(target.lon, view.lon) * f;
      view.lat += (target.lat - view.lat) * f;
      draw(now);
      raf = visible ? requestAnimationFrame(frame) : 0;
    };
    const io = new IntersectionObserver((entries) => {
      visible = entries.some((en) => en.isIntersecting);
      if (visible && !raf) raf = requestAnimationFrame(frame);
    });
    io.observe(canvas);
    if (reduce && mode === 'scroll') { scrollTarget(performance.now()); view.lon = target.lon; view.lat = target.lat; }
    draw(performance.now());
  };
  document.querySelectorAll('[data-globe]').forEach((w) => { initGlobe(w); });

  // Entry page: text follows the chosen language (stored, else browser, else English).
  if (isEntry) {
    const dict = JSON.parse(document.getElementById('entry-i18n').textContent);
    const choose = (code) => {
      const d = dict[code];
      activeLang = code;
      root.lang = code;
      root.dir = d.dir;
      document.title = d.site_title;
      const meta = document.querySelector('meta[name="description"]');
      if (meta) meta.setAttribute('content', d.site_description);
      document.querySelectorAll('[data-i18n]').forEach((el) => {
        const [group, key] = el.dataset.i18n.split('.');
        el.textContent = (d[group] && d[group][key]) || '';
      });
      const wrap = document.querySelector('[data-globe]');
      if (wrap) {
        wrap.dataset.labelFull = d.map.legend_full;
        wrap.dataset.labelPending = d.map.legend_pending;
        wrap.dataset.labelExport = d.map.legend_export;
        const canvas = wrap.querySelector('canvas');
        if (canvas) canvas.setAttribute('aria-label', d.map.title);
      }
      const status = document.querySelector('[data-map-status]');
      if (status) status.textContent = '';
      setNames(code);
      document.querySelectorAll('[data-choose]').forEach((a) => a.setAttribute('aria-current', String(a.dataset.choose === code)));
      try { localStorage.setItem('decoiz-lang', code); } catch (_) { /* private mode */ }
    };
    const stored = (() => { try { return localStorage.getItem('decoiz-lang'); } catch (_) { return null; } })();
    const browser = (navigator.language || 'en').slice(0, 2).toLowerCase();
    choose(stored && dict[stored] ? stored : (dict[browser] ? browser : 'en'));
  }
})();
