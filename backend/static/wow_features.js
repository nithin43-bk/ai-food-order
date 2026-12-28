/**
 * AI.ORDER — Visual Discovery Upgrade (v17)
 * Adds a sleek, theme-aware discovery showcase inside #welcome (auto-hides on chat):
 *   1. Smart Time-of-Day greeting + 1-tap Mood / Budget filter pills
 *   2. Real-photo horizontal Trending Dishes carousel (from cached /menu — real data only!)
 *   3. Compact "Today's Top Demo Saving" highlight card with 1-tap Add
 *   4. Calm rotating voice command tip ("Say: 'Hello Tara, open full menu'")
 */
(function () {
  'use strict';

  const css = document.createElement('style');
  css.textContent = `
    .wow-wrap {
      width: 100%; max-width: 480px; margin: 18px auto 0;
      display: flex; flex-direction: column; gap: 14px;
      text-align: left;
    }
    .wow-greet {
      text-align: center; font-size: 12.5px; font-weight: 500;
      color: var(--text-muted, #5C566E); margin-top: -8px;
    }
    .wow-moods {
      display: flex; gap: 7px; overflow-x: auto; padding-bottom: 2px;
      scrollbar-width: none; -webkit-overflow-scrolling: touch;
    }
    .wow-moods::-webkit-scrollbar { display: none; }
    .wow-mood {
      flex: 0 0 auto; height: 34px; padding: 0 13px;
      border-radius: 999px; border: 1px solid var(--border, #E5E0EE);
      background: var(--surface, #FFFFFF); color: var(--text, #111827);
      font-family: var(--font-sans, "Inter", sans-serif);
      font-size: 12.5px; font-weight: 500; cursor: pointer;
      display: inline-flex; align-items: center; gap: 6px;
      transition: border-color 160ms ease, background 160ms ease, color 160ms ease;
    }
    .wow-mood:hover, .wow-mood.active {
      border-color: var(--brand-violet, #5B20B6);
      background: var(--accent-soft, rgba(91,32,182,0.08));
      color: var(--brand-violet, #5B20B6);
    }
    .wow-sec-head {
      display: flex; align-items: center; justify-content: space-between;
      padding: 0 2px;
    }
    .wow-sec-title {
      font-size: 11px; font-weight: 700; letter-spacing: 0.08em;
      text-transform: uppercase; color: var(--text-muted, #5C566E);
    }
    .wow-sec-link {
      border: none; background: none; padding: 0; cursor: pointer;
      font-size: 12px; font-weight: 600; color: var(--brand-violet, #5B20B6);
    }
    .wow-rail {
      display: flex; gap: 10px; overflow-x: auto; padding: 2px 2px 6px;
      scrollbar-width: none; scroll-snap-type: x proximity;
    }
    .wow-rail::-webkit-scrollbar { display: none; }
    .wow-dish {
      flex: 0 0 156px; scroll-snap-align: start;
      border: 1px solid var(--border, #E5E0EE);
      border-radius: 16px; overflow: hidden;
      background: var(--surface, #FFFFFF); color: var(--text, #111827);
      display: flex; flex-direction: column;
      box-shadow: 0 1px 4px rgba(17, 24, 39, 0.04);
      transition: transform 180ms cubic-bezier(0.22,1,0.36,1), border-color 180ms ease;
    }
    .wow-dish:hover { transform: translateY(-2px); border-color: var(--border-strong, #D1C9E2); }
    .wow-dish-img {
      width: 100%; height: 92px; object-fit: cover; display: block;
      background: var(--surface-soft, #F7F5FC);
    }
    .wow-dish-body {
      padding: 9px 10px 10px; display: flex; flex-direction: column; gap: 3px; flex: 1;
    }
    .wow-dish-name {
      font-size: 13px; font-weight: 600; line-height: 1.25;
      white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
      color: var(--text, #111827);
    }
    .wow-dish-meta {
      font-size: 11px; color: var(--text-muted, #5C566E);
      white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
    }
    .wow-dish-foot {
      margin-top: auto; padding-top: 6px;
      display: flex; align-items: center; justify-content: space-between; gap: 6px;
    }
    .wow-dish-price {
      font-size: 13px; font-weight: 700; color: var(--price, #5B20B6);
      font-variant-numeric: tabular-nums;
    }
    .wow-add-btn {
      border: none; border-radius: 999px; height: 26px; padding: 0 10px;
      background: var(--brand-lime, #B8F359); color: #111827;
      font-size: 11.5px; font-weight: 700; cursor: pointer;
    }
    .wow-add-btn:active { transform: scale(0.95); }
    .wow-deal-banner {
      display: flex; align-items: center; gap: 10px; padding: 11px 12px;
      border-radius: 16px; border: 1px solid var(--accent-border, rgba(91,32,182,0.28));
      background: var(--accent-soft, rgba(91,32,182,0.06));
      color: var(--text, #111827); cursor: pointer;
    }
    .wow-deal-banner img {
      width: 48px; height: 48px; border-radius: 12px; object-fit: cover; flex-shrink: 0;
      background: var(--surface, #FFFFFF);
    }
    .wow-tip {
      text-align: center; font-size: 11.5px; color: var(--text-muted, #5C566E);
      padding: 4px 10px; transition: opacity 260ms ease;
    }
    .wow-tip strong { color: var(--brand-violet, #5B20B6); font-weight: 600; }
  `;
  document.head.appendChild(css);

  function esc(s) {
    return String(s == null ? '' : s)
      .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
  }

  function getGreeting() {
    const h = new Date().getHours();
    if (h < 11) return 'Good morning — Breakfast picks ready';
    if (h < 16) return 'Good afternoon — Lunch deals ready';
    if (h < 19) return 'Good evening — Hot snack picks ready';
    return 'Good evening — Dinner favorites ready';
  }

  const MOODS = [
    { label: 'Pure Veg', fn: (it) => !!it.is_veg, query: 'veg biryani' },
    { label: 'Under ₹200', fn: (it) => Number(it.price || 999) <= 200, query: 'dosa under 200' },
    { label: 'Biryani', fn: (it) => /biryani/i.test(it.item_name || ''), query: 'chicken biryani' },
    { label: 'Top Rated', fn: (it) => Number(it.rating || 0) >= 4.4, query: 'best rated food' },
    { label: 'Desserts', fn: (it) => /sweet|cake|ice|payasa|holige|laddu|jamun|dessert/i.test((it.category || '') + ' ' + (it.item_name || '')), query: 'dessert' },
    { label: 'Drinks', fn: (it) => /tea|coffee|juice|shake|mocktail|drink/i.test((it.category || '') + ' ' + (it.item_name || '')), query: 'cold coffee' },
  ];

  const VOICE_TIPS = [
    'Say "Hello Tara, open full menu"',
    'Say "Hello Tara, 2 chicken biryani under 400"',
    'Say "Hello Tara, dark mode"',
    'Say "Hello Tara, open SquadCart"',
    'Say "Hello Tara, en samachara?"',
  ];

  let tipIdx = 0;
  let tipTimer = null;

  function pickShowcaseItems(allItems, moodIdx) {
    let pool = allItems.filter(it => it.is_open !== false && it.image_url);
    if (moodIdx >= 0 && MOODS[moodIdx]) {
      const filtered = pool.filter(MOODS[moodIdx].fn);
      if (filtered.length) pool = filtered;
    }
    // Deduplicate by dish name and prefer highest-rated sample dishes
    const seen = new Set();
    const picked = [];
    const sorted = pool.slice().sort((a, b) => (Number(b.rating || 0) - Number(a.rating || 0)) || (Number(b.discount || 0) - Number(a.discount || 0)));
    for (const it of sorted) {
      const key = String(it.item_name || '').toLowerCase();
      if (!key || seen.has(key)) continue;
      seen.add(key);
      picked.push(it);
      if (picked.length >= 10) break;
    }
    return picked;
  }

  async function mountWowShowcase() {
    const welcome = document.querySelector('#chat .welcome') || document.querySelector('.welcome');
    if (!welcome || welcome.querySelector('.wow-wrap')) return;

    const wrap = document.createElement('div');
    wrap.className = 'wow-wrap';
    wrap.innerHTML = `
      <div class="wow-greet">${getGreeting()}</div>
      <div class="wow-moods" id="wowMoods">
        ${MOODS.map((m, i) => `<button type="button" class="wow-mood" data-wm="${i}">${esc(m.label)}</button>`).join('')}
      </div>
      <div id="wowDealMount"></div>
      <div class="wow-sec-head">
        <span class="wow-sec-title">Popular on Demo Menu</span>
        <button type="button" class="wow-sec-link" id="wowSeeAll">See all 345 →</button>
      </div>
      <div class="wow-rail" id="wowRail">
        <div class="wow-dish" style="opacity:0.55;min-height:165px;justify-content:center;align-items:center;font-size:12px;color:var(--text-muted);">Loading dishes...</div>
      </div>
      <div class="wow-tip" id="wowTip">Try voice: <strong>${esc(VOICE_TIPS[0])}</strong></div>
    `;
    welcome.appendChild(wrap);

    const seeAll = wrap.querySelector('#wowSeeAll');
    if (seeAll) seeAll.onclick = () => { if (typeof window.openMenuBrowser === 'function') window.openMenuBrowser(); };

    let allItems = [];
    let activeMood = -1;

    function drawRail() {
      const rail = wrap.querySelector('#wowRail');
      if (!rail) return;
      const items = pickShowcaseItems(allItems, activeMood);
      if (!items.length) {
        rail.innerHTML = `<div style="font-size:12px;color:var(--text-muted);padding:10px;">Menu loading...</div>`;
        return;
      }
      rail.innerHTML = items.map((it, idx) => `
        <div class="wow-dish">
          <img class="wow-dish-img" src="${esc(it.image_url)}" alt="${esc(it.item_name)}" loading="lazy" onerror="this.style.visibility='hidden'" />
          <div class="wow-dish-body">
            <div class="wow-dish-name" title="${esc(it.item_name)}">${esc(it.item_name)}</div>
            <div class="wow-dish-meta">${esc(it.restaurant_name)} • ${it.rating || '4.2'}★</div>
            <div class="wow-dish-foot">
              <span class="wow-dish-price">₹${Number(it.price || 0).toFixed(0)}</span>
              <button type="button" class="wow-add-btn" data-wadd="${idx}">+ Add</button>
            </div>
          </div>
        </div>
      `).join('');
      rail.querySelectorAll('[data-wadd]').forEach(b => b.onclick = () => {
        const chosen = items[Number(b.dataset.wadd)];
        if (typeof window.addToCart === 'function' && chosen) {
          window.addToCart(chosen);
          b.textContent = 'Added';
          setTimeout(() => { if (b.isConnected) b.textContent = '+ Add'; }, 1200);
        }
      });
    }

    function drawTopDeal() {
      const mount = wrap.querySelector('#wowDealMount');
      if (!mount) return;
      const best = allItems
        .filter(it => Number(it.discount || 0) > 0 && it.image_url)
        .sort((a, b) => Number(b.discount) - Number(a.discount))[0];
      if (!best) return;
      const finalPrice = Math.max(0, Number(best.price || 0) - Number(best.discount || 0)).toFixed(0);
      mount.innerHTML = `
        <div class="wow-deal-banner" id="wowBestDeal">
          <img src="${esc(best.image_url)}" alt="${esc(best.item_name)}" onerror="this.style.visibility='hidden'" />
          <div style="flex:1;min-width:0;">
            <div style="font-size:10.5px;font-weight:700;text-transform:uppercase;letter-spacing:0.07em;color:var(--brand-violet,#5B20B6);">Top Sample Saving • Save ₹${Number(best.discount).toFixed(0)}</div>
            <div style="font-size:13.5px;font-weight:700;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">${esc(best.item_name)}</div>
            <div style="font-size:11.5px;color:var(--text-muted,#5C566E);">${esc(best.restaurant_name)} • ₹${finalPrice} after demo discount</div>
          </div>
          <span style="font-size:12px;font-weight:700;color:var(--brand-violet,#5B20B6);flex-shrink:0;">Deals →</span>
        </div>
      `;
      mount.querySelector('#wowBestDeal').onclick = () => {
        if (typeof window.openDealsSheet === 'function') window.openDealsSheet();
      };
    }

    wrap.querySelectorAll('[data-wm]').forEach(b => b.onclick = () => {
      const idx = Number(b.dataset.wm);
      activeMood = activeMood === idx ? -1 : idx;
      wrap.querySelectorAll('[data-wm]').forEach((x, xi) => x.classList.toggle('active', xi === activeMood));
      drawRail();
    });

    // Calm rotating voice tip (opacity fade only)
    clearInterval(tipTimer);
    tipTimer = setInterval(() => {
      const tipEl = document.getElementById('wowTip');
      if (!tipEl) { clearInterval(tipTimer); return; }
      tipIdx = (tipIdx + 1) % VOICE_TIPS.length;
      tipEl.style.opacity = '0';
      setTimeout(() => {
        if (tipEl.isConnected) {
          tipEl.innerHTML = `Try voice: <strong>${esc(VOICE_TIPS[tipIdx])}</strong>`;
          tipEl.style.opacity = '1';
        }
      }, 240);
    }, 5200);

    try {
      const data = typeof window.getMenuDataCached === 'function'
        ? await window.getMenuDataCached()
        : await fetch('/menu').then(r => r.json());
      allItems = data.items || [];
      drawTopDeal();
      drawRail();
    } catch {
      const rail = wrap.querySelector('#wowRail');
      if (rail) rail.innerHTML = '';
    }
  }

  // Mount after initial welcome render (and re-mount safely if renderWelcome runs again)
  const origRenderWelcome = window.renderWelcome;
  if (typeof origRenderWelcome === 'function') {
    window.renderWelcome = function () {
      origRenderWelcome.apply(this, arguments);
      setTimeout(mountWowShowcase, 30);
    };
  }
  setTimeout(mountWowShowcase, 80);
})();
