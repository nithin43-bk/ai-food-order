/*
 * AI.ORDER — Pro Screens Upgrade Layer
 * Unified Design System: #e0e1e5ff bg, #151922 surface, #232936 border, #B8F359 accent, Inter, Lucide outline icons.
 * Adds Android Back Button stack, loading/empty/error states, 360px safe layouts & honest demo labels
 * across all side-menu options WITHOUT breaking any existing backend routes or handlers.
 */
(function () {
  'use strict';

  const RECENT_SEARCH_KEY = 'aiorder_recent_searches';
  const ADDR_KEY = 'aiorder_saved_addresses';
  const PREFS_KEY = 'aiorder_food_prefs';
  const MEALTWIN_KEY = 'aiorder_mealtwin_saved';
  const ORDER_HIST_KEY = 'aiorder_order_history';
  const AUTH_USER_KEY = 'ai_order_auth_user';
  const AUTH_TOKEN_KEY = 'ai_order_auth_token';

  const ICONS = {
    back: '<path d="m15 18-6-6 6-6"/>',
    close: '<path d="M18 6 6 18"/><path d="m6 6 12 12"/>',
    search: '<circle cx="11" cy="11" r="8"/><path d="m21 21-4.3-4.3"/>',
    clock: '<circle cx="12" cy="12" r="10"/><polyline points="12 6 12 12 16 14"/>',
    trash: '<path d="M3 6h18"/><path d="M19 6v14c0 1-1 2-2 2H7c-1 0-2-1-2-2V6"/><path d="M8 6V4c0-1 1-2 2-2h4c1 0 2 1 2 2v2"/>',
    pin: '<path d="M20 10c0 4.993-5.539 10.193-7.399 11.799a1 1 0 0 1-1.202 0C9.539 20.193 4 14.993 4 10a8 8 0 0 1 16 0"/><circle cx="12" cy="10" r="3"/>',
    star: '<polygon points="12 2 15.09 8.26 22 9.27 17 14.14 18.18 21.02 12 17.77 5.82 21.02 7 14.14 2 9.27 8.91 8.26 12 2"/>',
    cart: '<circle cx="8" cy="21" r="1"/><circle cx="19" cy="21" r="1"/><path d="M2.05 2.05h2l2.66 12.42a2 2 0 0 0 2 1.58h9.78a2 2 0 0 0 1.95-1.57l1.65-7.43H5.12"/>',
    flame: '<path d="M8.5 14.5A2.5 2.5 0 0 0 11 12c0-1.38-.5-2-1-3-1.072-2.143-.224-4.054 2-6 .5 2.5 2 4.9 4 6.5 2 1.6 3 3.5 3 5.5a7 7 0 1 1-14 0c0-1.153.433-2.294 1-3a2.5 2.5 0 0 0 2.5 2.5z"/>',
    alert: '<path d="m21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3Z"/><line x1="12" x2="12" y1="9" y2="13"/><line x1="12" x2="12.01" y1="17" y2="17"/>',
    plus: '<path d="M5 12h14"/><path d="M12 5v14"/>',
    check: '<polyline points="20 6 9 17 4 12"/>',
    logout: '<path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4"/><polyline points="16 17 21 12 16 7"/><line x1="21" x2="9" y1="12" y2="12"/>',
    bookmark: '<path d="m19 21-7-4-7 4V5a2 2 0 0 1 2-2h10a2 2 0 0 1 2 2v16z"/>',
    sparkles: '<path d="M9.937 15.5A2 2 0 0 0 8.5 14.063l-6.135-1.582a.5.5 0 0 1 0-.962L8.5 9.936A2 2 0 0 0 9.937 8.5l1.582-6.135a.5.5 0 0 1 .963 0L14.063 8.5A2 2 0 0 0 15.5 9.937l6.135 1.581a.5.5 0 0 1 0 .964L15.5 14.063a2 2 0 0 0-1.437 1.437l-1.582 6.135a.5.5 0 0 1-.963 0z"/>',
    leaf: '<path d="M11 20A7 7 0 0 1 9.8 6.1C15.5 5 17 4.48 19 2c1 2 2 4.18 2 8 0 5.5-4.78 10-10 10Z"/><path d="M2 21c0-3 1.85-5.36 5.08-6C9.5 14.52 12 13 13 12"/>',
    users: '<path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M22 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/>',
    refresh: '<path d="M3 12a9 9 0 0 1 9-9 9.75 9.75 0 0 1 6.74 2.74L21 8"/><path d="M21 3v5h-5"/><path d="M21 12a9 9 0 0 1-9 9 9.75 9.75 0 0 1-6.74-2.74L3 16"/><path d="M3 21v-5h5"/>',
  };

  function ico(name, size = 18, color = 'currentColor') {
    return `<svg width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="${color}" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round" style="flex-shrink:0;">${ICONS[name] || ''}</svg>`;
  }

  function esc(s) {
    return String(s == null ? '' : s)
      .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;').replace(/'/g, '&#39;');
  }

  function readJson(key, fallback) {
    try { return JSON.parse(localStorage.getItem(key) || 'null') ?? fallback; } catch { return fallback; }
  }
  function writeJson(key, val) {
    try { localStorage.setItem(key, JSON.stringify(val)); } catch { }
  }

  // Inject clean unified CSS once
  const style = document.createElement('style');
  style.textContent = `
    .pro-bg {
      position: fixed; inset: 0; z-index: 88;
      background: #0B0D12; color: #F5F7FA;
      font-family: "Inter", -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
      display: flex; flex-direction: column;
      animation: proIn 200ms ease-out;
    }
    @keyframes proIn { from { opacity: 0; transform: translateY(10px); } to { opacity: 1; transform: translateY(0); } }
    .pro-hdr {
      height: calc(56px + env(safe-area-inset-top));
      padding: env(safe-area-inset-top) 12px 0;
      display: flex; align-items: center; gap: 8px;
      border-bottom: 1px solid #232936;
      background: #0B0D12; flex-shrink: 0;
    }
    .pro-hdr h2 {
      flex: 1; min-width: 0; margin: 0;
      font-size: 16px; font-weight: 700; letter-spacing: -0.02em;
      white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
    }
    .pro-icon-btn {
      width: 40px; height: 40px; border-radius: 12px; border: none;
      background: transparent; color: #F5F7FA;
      display: grid; place-items: center; cursor: pointer; flex-shrink: 0;
    }
    .pro-icon-btn:hover { background: #151922; }
    .pro-icon-btn:active { transform: scale(0.94); }
    .pro-body {
      flex: 1; min-height: 0; overflow-y: auto; overscroll-behavior: contain;
      padding: 16px 16px calc(28px + env(safe-area-inset-bottom));
      display: flex; flex-direction: column; gap: 12px;
      scrollbar-width: none;
    }
    .pro-body::-webkit-scrollbar { display: none; }
    .pro-card {
      background: #151922; border: 1px solid #232936;
      border-radius: 16px; padding: 14px;
    }
    .pro-input {
      width: 100%; padding: 11px 14px; border-radius: 12px;
      border: 1px solid #232936; background: #151922; color: #F5F7FA;
      font-family: "Inter", sans-serif; font-size: 14px; outline: none;
    }
    .pro-input:focus { border-color: #B8F359; }
    .pro-pills {
      display: flex; gap: 8px; overflow-x: auto; flex-wrap: nowrap;
      padding-bottom: 2px; scrollbar-width: none;
    }
    .pro-pills::-webkit-scrollbar { display: none; }
    .pro-pills.wrap { flex-wrap: wrap; overflow-x: visible; }
    .pro-pill {
      flex: 0 0 auto; border: 1px solid #232936; border-radius: 999px;
      background: #151922; color: #F5F7FA;
      font-family: "Inter", sans-serif; font-size: 12.5px; font-weight: 500;
      padding: 7px 12px; cursor: pointer; white-space: nowrap;
      display: inline-flex; align-items: center; gap: 6px;
    }
    .pro-pill.active {
      background: rgba(184,243,89,0.14); border-color: #B8F359; color: #B8F359;
    }
    .pro-btn {
      border: none; border-radius: 12px; padding: 11px 16px;
      background: #B8F359; color: #0B0D12;
      font-family: "Inter", sans-serif; font-size: 14px; font-weight: 600;
      cursor: pointer; display: inline-flex; align-items: center; justify-content: center; gap: 8px;
    }
    .pro-btn:active { transform: scale(0.98); }
    .pro-btn.sec { background: #151922; border: 1px solid #232936; color: #F5F7FA; }
    .pro-btn.danger { background: #EF4444; color: #FFFFFF; }
    .pro-btn.sm { padding: 7px 12px; font-size: 12.5px; border-radius: 999px; }
    .pro-lbl {
      font-size: 11px; font-weight: 600; text-transform: uppercase;
      letter-spacing: 0.08em; color: #8B93A7;
    }
    .pro-muted { font-size: 12.5px; color: #8B93A7; line-height: 1.4; }
    .pro-demo {
      font-size: 11.5px; color: #8B93A7; padding: 8px 12px;
      border-radius: 10px; background: #151922; border: 1px solid #232936;
      display: flex; align-items: center; gap: 8px;
    }
    .pro-badge {
      font-size: 11px; font-weight: 600; padding: 3px 8px; border-radius: 999px;
      background: rgba(184,243,89,0.14); color: #B8F359; white-space: nowrap;
    }
    .pro-badge.muted { background: #0B0D12; color: #8B93A7; border: 1px solid #232936; }
    .pro-empty {
      text-align: center; padding: 32px 16px; color: #8B93A7;
      display: flex; flex-direction: column; align-items: center; gap: 10px;
      font-size: 13.5px;
    }
    .pro-err {
      padding: 12px 14px; border-radius: 12px;
      background: rgba(239,68,68,0.12); border: 1px solid rgba(239,68,68,0.4);
      color: #FCA5A5; font-size: 13px;
      display: flex; align-items: center; justify-content: space-between; gap: 10px;
    }
    .pro-sticky-tabs {
      position: sticky; top: -16px; z-index: 4;
      background: #0B0D12; padding: 10px 0 8px; margin: -10px 0 -2px;
      border-bottom: 1px solid #232936;
    }
    .pro-float-cart {
      position: fixed; left: 16px; right: 16px; bottom: calc(16px + env(safe-area-inset-bottom));
      max-width: 560px; margin: 0 auto; z-index: 89;
      background: #B8F359; color: #0B0D12;
      border: none; border-radius: 14px; padding: 13px 16px;
      display: flex; align-items: center; justify-content: space-between;
      font-family: "Inter", sans-serif; font-size: 14px; font-weight: 700;
      box-shadow: 0 12px 30px rgba(184,243,89,0.32); cursor: pointer;
    }
    .pro-item-row {
      display: flex; gap: 10px; align-items: center;
      background: #151922; border: 1px solid #232936;
      border-radius: 14px; padding: 10px;
    }
    .pro-item-row img {
      width: 60px; height: 50px; border-radius: 10px; object-fit: cover; flex-shrink: 0; background: #0B0D12;
    }
    .pro-alert {
      background: rgba(184,243,89,0.12); border: 1px solid #B8F359;
      border-radius: 12px; padding: 11px 12px; color: #F5F7FA;
      font-size: 12.5px; display: flex; align-items: center; gap: 9px;
    }
    .pro-modal-scrim {
      position: fixed; inset: 0; z-index: 99;
      background: rgba(0,0,0,0.68); backdrop-filter: blur(8px);
      display: flex; align-items: center; justify-content: center; padding: 16px;
    }
    .pro-modal-box {
      width: 100%; max-width: 340px; background: #151922;
      border: 1px solid #232936; border-radius: 20px; padding: 18px;
      display: flex; flex-direction: column; gap: 12px;
    }
    /* Hide floating TARA / old colors cleanly behind pro screens */
    body.pro-open .tara-status-inline { display: none !important; }
  `;
  document.head.appendChild(style);

  // ==================== SHARED ANDROID BACK STACK ====================
  const stack = [];
  let ignorePop = false;

  function openScreen(id, title, bodyHtml, onBack) {
    closeScreenById(id, true);
    const wrap = document.createElement('div');
    wrap.id = id;
    wrap.className = 'pro-bg';
    wrap.innerHTML = `
      <div class="pro-hdr">
        <button type="button" class="pro-icon-btn" data-pro-back aria-label="Back">${ico('back', 22)}</button>
        <h2>${esc(title)}</h2>
        <span class="pro-badge muted" style="font-size:10px;">Demo</span>
      </div>
      <div class="pro-body" data-pro-body>${bodyHtml || ''}</div>
    `;
    document.body.appendChild(wrap);
    document.body.classList.add('pro-open');
    const closeFn = (fromPop) => {
      const idx = stack.findIndex(x => x.id === id);
      if (idx !== -1) stack.splice(idx, 1);
      wrap.remove();
      if (!stack.length) document.body.classList.remove('pro-open');
      if (typeof onBack === 'function') onBack();
      if (!fromPop) {
        try {
          if (window.history.state && window.history.state.proScreen === id) {
            ignorePop = true;
            window.history.back();
          }
        } catch { }
      }
    };
    stack.push({ id, closeFn });
    try { window.history.pushState({ proScreen: id }, ''); } catch { }
    wrap.querySelector('[data-pro-back]').onclick = () => closeFn(false);
    return { wrap, body: wrap.querySelector('[data-pro-body]'), close: () => closeFn(false) };
  }

  function closeScreenById(id, silent) {
    const idx = stack.findIndex(x => x.id === id);
    if (idx !== -1) stack.splice(idx, 1);
    const el = document.getElementById(id);
    if (el) el.remove();
    if (!stack.length && !silent) document.body.classList.remove('pro-open');
  }

  window.addEventListener('popstate', () => {
    if (ignorePop) { ignorePop = false; return; }
    if (stack.length) {
      const top = stack[stack.length - 1];
      top.closeFn(true);
    } else if (document.getElementById('nitaStudio')?.classList.contains('show')) {
      if (typeof window.closeNitaStudio === 'function') window.closeNitaStudio();
    }
  });

  // Helper: persist order history client-side so Budget Tracker & Recent Orders survive Render sleep
  function getOrderHistoryLocal() {
    const list = readJson(ORDER_HIST_KEY, []);
    const last = readJson('last_order_receipt', null);
    if (last && last.order_id && !list.some(o => o.order_id === last.order_id)) {
      list.unshift(last);
      writeJson(ORDER_HIST_KEY, list.slice(0, 40));
    }
    return list;
  }
  window.saveOrderHistoryLocal = function (receipt) {
    if (!receipt || !receipt.order_id) return;
    const list = readJson(ORDER_HIST_KEY, []);
    if (!list.some(o => o.order_id === receipt.order_id)) {
      list.unshift(receipt);
      writeJson(ORDER_HIST_KEY, list.slice(0, 40));
    }
  };

  function calcItemTotal(it) {
    const q = Math.max(1, Number(it.quantity || 1));
    const sub = Number(it.price || 0) * q;
    const fee = Number(it.delivery_fee || 0);
    const tax = Math.round(sub * Number(it.tax_percent || 5)) / 100;
    const disc = Number(it.discount || 0);
    return Math.max(0, Math.round((sub + fee + tax - disc) * 100) / 100);
  }

  function safeAddToCart(it) {
    if (typeof window.addToCart === 'function') {
      window.addToCart(it);
    }
    if (typeof window.syncDrawerFooter === 'function') window.syncDrawerFooter();
  }

  function cartCountAndTotal() {
    const list = (typeof cartItems !== 'undefined' && Array.isArray(cartItems)) ? cartItems : readJson('food_cart', []);
    const qty = list.reduce((s, c) => s + Number(c.quantity || 1), 0);
    const amt = list.reduce((s, c) => s + calcItemTotal(c), 0);
    return { qty, amt: Math.round(amt * 100) / 100 };
  }

  // ==================== 1 & 2. NEW FOOD SEARCH + QUICK DISHES ====================
  window.openNewSearchSheet = function (preset) {
    const p = preset || {};
    const scr = openScreen('proSearchScreen', 'New Food Search', `
      <div class="pro-demo">${ico('sparkles', 15, '#B8F359')} Sample Swiggy &amp; Zomato comparison data — not live prices.</div>
      <div style="display:flex;gap:8px;">
        <input id="psQuery" class="pro-input" placeholder="Search biryani, dosa, pizza, gobi..." value="${esc(p.query || '')}" />
        <button type="button" id="psGo" class="pro-btn" style="padding:0 16px;">${ico('search', 18, '#0B0D12')}</button>
      </div>
      <div class="pro-pills">
        <button type="button" id="psVeg" class="pro-pill ${p.veg ? 'active' : ''}">${ico('leaf', 14)} Veg Only</button>
        <button type="button" class="pro-pill ${!p.budget ? 'active' : ''}" data-psb="">Any ₹</button>
        <button type="button" class="pro-pill ${p.budget === 150 ? 'active' : ''}" data-psb="150">≤ ₹150</button>
        <button type="button" class="pro-pill ${p.budget === 250 ? 'active' : ''}" data-psb="250">≤ ₹250</button>
        <button type="button" class="pro-pill ${p.budget === 400 ? 'active' : ''}" data-psb="400">≤ ₹400</button>
        <button type="button" class="pro-pill active" data-psr="0">All ★</button>
        <button type="button" class="pro-pill" data-psr="4.0">4.0+</button>
        <button type="button" class="pro-pill" data-psr="4.3">4.3+</button>
      </div>
      <div style="display:flex;align-items:center;justify-content:space-between;gap:8px;">
        <span class="pro-muted">Quantity</span>
        <div style="display:flex;align-items:center;gap:10px;">
          <button type="button" id="psQDec" class="pro-pill" style="padding:5px 12px;">−</button>
          <strong id="psQVal" style="min-width:20px;text-align:center;">${Number(p.quantity || 1)}</strong>
          <button type="button" id="psQInc" class="pro-pill" style="padding:5px 12px;">+</button>
        </div>
      </div>
      <div id="psRecentWrap"></div>
      <div id="psResults" style="display:flex;flex-direction:column;gap:8px;"></div>
    `);

    const state = {
      veg: !!p.veg,
      budget: p.budget ? Number(p.budget) : null,
      minRating: 0,
      quantity: Number(p.quantity || 1),
    };
    const qEl = scr.body.querySelector('#psQuery');
    const resEl = scr.body.querySelector('#psResults');
    const recEl = scr.body.querySelector('#psRecentWrap');

    function renderRecentAndSuggestions() {
      const recents = readJson(RECENT_SEARCH_KEY, []);
      const sugg = ['Chicken Biryani', 'Masala Dosa', 'Veg Pulao', 'Pizza', 'Gobi Manchurian', 'Ragi Mudde'];
      recEl.innerHTML = `
        ${recents.length ? `
          <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px;">
            <span class="pro-lbl">Recent Searches</span>
            <button type="button" id="psClearRec" style="border:none;background:none;color:#B8F359;font-size:12px;cursor:pointer;">Clear</button>
          </div>
          <div class="pro-pills wrap" style="margin-bottom:10px;">
            ${recents.slice(0, 6).map(r => `<button type="button" class="pro-pill" data-psq="${esc(r)}">${ico('clock', 13)} ${esc(r)}</button>`).join('')}
          </div>` : ''}
        <div class="pro-lbl" style="margin-bottom:6px;">Suggestions</div>
        <div class="pro-pills wrap">
          ${sugg.map(s => `<button type="button" class="pro-pill" data-psq="${esc(s)}">${esc(s)}</button>`).join('')}
        </div>
      `;
      const clr = recEl.querySelector('#psClearRec');
      if (clr) clr.onclick = () => { writeJson(RECENT_SEARCH_KEY, []); renderRecentAndSuggestions(); };
      recEl.querySelectorAll('[data-psq]').forEach(b => b.onclick = () => { qEl.value = b.dataset.psq; runSearch(); });
    }

    async function runSearch() {
      const q = qEl.value.trim();
      if (!q) {
        resEl.innerHTML = `<div class="pro-empty">${ico('search', 28)}<div>Type a dish name to compare sample prices.</div></div>`;
        return;
      }
      // Save recent
      let rec = readJson(RECENT_SEARCH_KEY, []).filter(x => x.toLowerCase() !== q.toLowerCase());
      rec.unshift(q);
      writeJson(RECENT_SEARCH_KEY, rec.slice(0, 8));
      renderRecentAndSuggestions();

      resEl.innerHTML = `<div class="pro-empty">${ico('refresh', 24, '#B8F359')}<div>Searching sample menus...</div></div>`;
      try {
        const res = await fetch('/search-direct', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            query: q,
            quantity: state.quantity,
            budget: state.budget,
            veg_only: state.veg,
            user_location: localStorage.getItem('saved_location') || null,
          }),
        });
        const data = await res.json();
        if (!res.ok) throw new Error(data.detail || 'Search failed');
        let rows = (data.options || data.results || []).filter(it => Number(it.rating || 0) >= state.minRating);
        if (!rows.length) {
          resEl.innerHTML = `<div class="pro-empty">${ico('search', 28)}<div>No matching dishes found with current filters. Try relaxing budget or rating.</div></div>`;
          return;
        }
        resEl.innerHTML = rows.map((it, i) => `
          <div class="pro-item-row">
            <img src="${esc(it.image_url)}" alt="${esc(it.item_name)}" onerror="this.style.visibility='hidden'" />
            <div style="flex:1;min-width:0;">
              <div style="font-size:14px;font-weight:600;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">${esc(it.item_name)}</div>
              <div class="pro-muted" style="font-size:11.5px;">${esc(it.restaurant_name)} • ${esc(it.app)} • ${it.rating}★</div>
              <div style="font-size:13px;font-weight:700;color:#A3E635;">₹${Number(it.total || it.price).toFixed(0)} <span class="pro-muted" style="font-weight:400;font-size:11px;">for ${it.quantity || state.quantity}</span></div>
            </div>
            <button type="button" class="pro-btn sm" data-psadd="${i}">Add</button>
          </div>
        `).join('');
        resEl.querySelectorAll('[data-psadd]').forEach(b => b.onclick = () => {
          safeAddToCart(rows[Number(b.dataset.psadd)]);
          b.textContent = 'Added';
        });
      } catch (err) {
        resEl.innerHTML = `<div class="pro-err"><span>${esc(err.message || 'Could not search right now.')}</span><button type="button" class="pro-btn sm sec" id="psRetry">Retry</button></div>`;
        const rt = resEl.querySelector('#psRetry');
        if (rt) rt.onclick = runSearch;
      }
    }

    scr.body.querySelector('#psGo').onclick = runSearch;
    qEl.addEventListener('keydown', (e) => { if (e.key === 'Enter') runSearch(); });
    scr.body.querySelector('#psVeg').onclick = (e) => {
      state.veg = !state.veg;
      e.currentTarget.classList.toggle('active', state.veg);
      if (qEl.value.trim()) runSearch();
    };
    scr.body.querySelectorAll('[data-psb]').forEach(b => b.onclick = () => {
      scr.body.querySelectorAll('[data-psb]').forEach(x => x.classList.remove('active'));
      b.classList.add('active');
      state.budget = b.dataset.psb ? Number(b.dataset.psb) : null;
      if (qEl.value.trim()) runSearch();
    });
    scr.body.querySelectorAll('[data-psr]').forEach(b => b.onclick = () => {
      scr.body.querySelectorAll('[data-psr]').forEach(x => x.classList.remove('active'));
      b.classList.add('active');
      state.minRating = Number(b.dataset.psr || 0);
      if (qEl.value.trim()) runSearch();
    });
    scr.body.querySelector('#psQDec').onclick = () => {
      state.quantity = Math.max(1, state.quantity - 1);
      scr.body.querySelector('#psQVal').textContent = state.quantity;
      if (qEl.value.trim()) runSearch();
    };
    scr.body.querySelector('#psQInc').onclick = () => {
      state.quantity = Math.min(10, state.quantity + 1);
      scr.body.querySelector('#psQVal').textContent = state.quantity;
      if (qEl.value.trim()) runSearch();
    };

    renderRecentAndSuggestions();
    if (p.query) runSearch();
  };

  window.openQuickDish = function (query, quantity = 1, budget = null, veg = false) {
    window.openNewSearchSheet({ query, quantity, budget, veg });
  };

  // ==================== 3. ACCOUNT (PROFILE, SAVED ADDRESSES, FOOD PREFS, LOGOUT CONFIRM) ====================
  const origOpenAuthModal = window.openAuthModal;
  window.openAuthModal = function () {
    const user = readJson(AUTH_USER_KEY, null);
    if (!user) {
      if (typeof origOpenAuthModal === 'function') origOpenAuthModal();
      return;
    }
    const scr = openScreen('proAccountScreen', 'Account', '');
    function draw() {
      const addrs = readJson(ADDR_KEY, [localStorage.getItem('saved_location') || 'Bengaluru 560035'].filter(Boolean));
      const prefs = readJson(PREFS_KEY, { diet: 'both', spice: 'medium', max_budget: 300 });
      scr.body.innerHTML = `
        <div class="pro-card" style="display:flex;align-items:center;gap:14px;">
          <div style="width:52px;height:52px;border-radius:50%;background:rgba(184,243,89,0.14);color:#B8F359;font-size:22px;font-weight:700;display:grid;place-items:center;flex-shrink:0;">${esc((user.name || 'U').charAt(0).toUpperCase())}</div>
          <div style="min-width:0;flex:1;">
            <div style="font-size:17px;font-weight:700;">${esc(user.name)}</div>
            <div class="pro-muted">${esc(user.email || '')}${user.phone ? ' • ' + esc(user.phone) : ''}</div>
          </div>
        </div>

        <div class="pro-card" style="display:flex;flex-direction:column;gap:10px;">
          <div class="pro-lbl">Saved Addresses</div>
          ${addrs.length ? addrs.map((a, i) => `
            <div style="display:flex;align-items:center;gap:8px;padding:8px 10px;border-radius:10px;background:#0B0D12;border:1px solid #232936;">
              ${ico('pin', 16, '#B8F359')}
              <span style="flex:1;min-width:0;font-size:13px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">${esc(a)}</span>
              <button type="button" class="pro-btn sm sec" data-aset="${i}">Use</button>
              <button type="button" class="pro-icon-btn" style="width:32px;height:32px;" data-adel="${i}">${ico('trash', 15, '#8B93A7')}</button>
            </div>
          `).join('') : '<div class="pro-muted">No saved addresses yet.</div>'}
          <div style="display:flex;gap:8px;">
            <input id="paNewAddr" class="pro-input" placeholder="Add new address..." />
            <button type="button" id="paAddAddr" class="pro-btn sm">${ico('plus', 16, '#0B0D12')}</button>
          </div>
        </div>

        <div class="pro-card" style="display:flex;flex-direction:column;gap:10px;">
          <div class="pro-lbl">Food Preferences</div>
          <div class="pro-pills wrap">
            ${[['veg', 'Veg Only'], ['both', 'Veg & Non-Veg'], ['nonveg', 'Non-Veg']].map(([k, l]) => `<button type="button" class="pro-pill ${prefs.diet === k ? 'active' : ''}" data-pdiet="${k}">${l}</button>`).join('')}
          </div>
          <div class="pro-pills wrap">
            ${[['mild', 'Mild'], ['medium', 'Medium'], ['spicy', 'Spicy']].map(([k, l]) => `<button type="button" class="pro-pill ${prefs.spice === k ? 'active' : ''}" data-pspice="${k}">${l}</button>`).join('')}
          </div>
          <div style="display:flex;align-items:center;justify-content:space-between;gap:10px;">
            <span class="pro-muted">Preferred Max Budget (₹)</span>
            <input id="paBudget" type="number" class="pro-input" style="width:110px;padding:7px 10px;" value="${Number(prefs.max_budget || 300)}" />
          </div>
          <button type="button" id="paSavePrefs" class="pro-btn sm">Save Preferences</button>
        </div>

        <button type="button" id="paLogoutAsk" class="pro-btn sec" style="color:#FCA5A5;border-color:rgba(239,68,68,0.35);">${ico('logout', 18, '#FCA5A5')} Sign Out</button>
      `;

      scr.body.querySelectorAll('[data-aset]').forEach(b => b.onclick = () => {
        const chosen = addrs[Number(b.dataset.aset)];
        localStorage.setItem('saved_location', chosen);
        if (typeof window.updateLocBar === 'function') window.updateLocBar();
        if (typeof window.showToast === 'function') window.showToast(`Delivery set: ${chosen}`);
      });
      scr.body.querySelectorAll('[data-adel]').forEach(b => b.onclick = () => {
        addrs.splice(Number(b.dataset.adel), 1);
        writeJson(ADDR_KEY, addrs);
        draw();
      });
      scr.body.querySelector('#paAddAddr').onclick = () => {
        const v = scr.body.querySelector('#paNewAddr').value.trim();
        if (!v) return;
        addrs.unshift(v);
        writeJson(ADDR_KEY, [...new Set(addrs)].slice(0, 6));
        localStorage.setItem('saved_location', v);
        if (typeof window.updateLocBar === 'function') window.updateLocBar();
        draw();
      };
      scr.body.querySelectorAll('[data-pdiet]').forEach(b => b.onclick = () => { prefs.diet = b.dataset.pdiet; writeJson(PREFS_KEY, prefs); draw(); });
      scr.body.querySelectorAll('[data-pspice]').forEach(b => b.onclick = () => { prefs.spice = b.dataset.pspice; writeJson(PREFS_KEY, prefs); draw(); });
      scr.body.querySelector('#paSavePrefs').onclick = () => {
        prefs.max_budget = Math.max(80, Number(scr.body.querySelector('#paBudget').value || 300));
        writeJson(PREFS_KEY, prefs);
        if (typeof window.showToast === 'function') window.showToast('Food preferences saved!');
      };
      scr.body.querySelector('#paLogoutAsk').onclick = () => {
        const m = document.createElement('div');
        m.className = 'pro-modal-scrim';
        m.innerHTML = `
          <div class="pro-modal-box">
            <div style="font-size:16px;font-weight:700;">Sign out of AI.ORDER?</div>
            <div class="pro-muted">You can sign back in anytime to sync SquadCart and preferences.</div>
            <div style="display:flex;gap:8px;">
              <button type="button" id="lgNo" class="pro-btn sec" style="flex:1;">Cancel</button>
              <button type="button" id="lgYes" class="pro-btn danger" style="flex:1;">Sign Out</button>
            </div>
          </div>
        `;
        document.body.appendChild(m);
        m.querySelector('#lgNo').onclick = () => m.remove();
        m.querySelector('#lgYes').onclick = () => {
          localStorage.removeItem(AUTH_TOKEN_KEY);
          localStorage.removeItem(AUTH_USER_KEY);
          m.remove();
          scr.close();
          if (typeof window.syncDrawerFooter === 'function') window.syncDrawerFooter();
          if (typeof window.showToast === 'function') window.showToast('Signed out.');
        };
      };
    }
    draw();
  };

  // ==================== 6. DAILY DEALS (HONEST SAMPLE DATA, EXPIRY, FILTERS) ====================
  window.openDealsSheet = async function () {
    const scr = openScreen('proDealsScreen', 'Daily Deals', `
      <div class="pro-demo">${ico('flame', 15, '#B8F359')} Sample discounts from demo menu data — not live offers.</div>
      <div class="pro-pills" id="dlFilters">
        <button type="button" class="pro-pill active" data-df="all">All Deals</button>
        <button type="button" class="pro-pill" data-df="veg">${ico('leaf', 13)} Veg</button>
        <button type="button" class="pro-pill" data-df="under200">Under ₹200</button>
        <button type="button" class="pro-pill" data-df="high">Top Savings</button>
      </div>
      <div id="dlList" style="display:flex;flex-direction:column;gap:8px;"><div class="pro-empty">${ico('refresh', 24, '#B8F359')}<div>Loading sample deals...</div></div></div>
    `);
    let allDeals = [];
    let filter = 'all';

    function drawDeals() {
      const listEl = scr.body.querySelector('#dlList');
      let rows = allDeals.slice();
      if (filter === 'veg') rows = rows.filter(it => it.is_veg);
      else if (filter === 'under200') rows = rows.filter(it => Number(it.price || 0) <= 200);
      else if (filter === 'high') rows = rows.sort((a, b) => Number(b.discount) - Number(a.discount));
      if (!rows.length) {
        listEl.innerHTML = `<div class="pro-empty">${ico('flame', 28)}<div>No deals match this filter.</div></div>`;
        return;
      }
      listEl.innerHTML = rows.slice(0, 20).map((it, i) => `
        <div class="pro-item-row">
          <img src="${esc(it.image_url)}" alt="${esc(it.item_name)}" onerror="this.style.visibility='hidden'" />
          <div style="flex:1;min-width:0;">
            <div style="display:flex;align-items:center;gap:6px;justify-content:space-between;">
              <strong style="font-size:13.5px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">${esc(it.item_name)}</strong>
              <span class="pro-badge">Save ₹${Number(it.discount)}</span>
            </div>
            <div class="pro-muted" style="font-size:11.5px;">${esc(it.restaurant_name)} • ${esc(it.app)} • ${it.rating}★</div>
            <div style="display:flex;align-items:center;gap:8px;margin-top:2px;">
              <strong style="color:#A3E635;font-size:13px;">₹${Math.max(0, Number(it.price) - Number(it.discount)).toFixed(0)}</strong>
              <span class="pro-muted" style="text-decoration:line-through;font-size:11.5px;">₹${Number(it.price).toFixed(0)}</span>
              <span class="pro-muted" style="font-size:10.5px;">Ends 11:59 PM (demo)</span>
            </div>
          </div>
          <button type="button" class="pro-btn sm" data-dladd="${i}">Add</button>
        </div>
      `).join('');
      listEl.querySelectorAll('[data-dladd]').forEach(b => b.onclick = () => {
        safeAddToCart(rows[Number(b.dataset.dladd)]);
        b.textContent = 'Added';
      });
    }

    scr.body.querySelectorAll('[data-df]').forEach(b => b.onclick = () => {
      scr.body.querySelectorAll('[data-df]').forEach(x => x.classList.remove('active'));
      b.classList.add('active');
      filter = b.dataset.df;
      drawDeals();
    });

    try {
      const res = await fetch('/menu');
      const data = await res.json();
      allDeals = (data.items || []).filter(it => Number(it.discount || 0) > 0).sort((a, b) => Number(b.discount) - Number(a.discount));
      drawDeals();
    } catch {
      scr.body.querySelector('#dlList').innerHTML = `<div class="pro-err"><span>Could not load deals.</span><button type="button" class="pro-btn sm sec" onclick="window.openDealsSheet()">Retry</button></div>`;
    }
  };

  // ==================== 7. BUDGET TRACKER (MONTHLY LIMIT, 80% ALERT, WEEKLY SVG CHART) ====================
  window.openBudgetTrackerSheet = async function () {
    const scr = openScreen('proBudgetScreen', 'Food Budget Tracker', `<div class="pro-empty">${ico('refresh', 24, '#B8F359')}<div>Calculating spending...</div></div>`);
    let orders = getOrderHistoryLocal();
    try {
      const res = await fetch('/orders');
      const d = await res.json();
      (d.orders || []).forEach(o => {
        if (!orders.some(x => x.order_id === o.order_id)) orders.push(o);
      });
    } catch { }

    const spent = orders.reduce((s, o) => s + Number(o.grand_total || (o.item && o.item.total) || 0), 0);
    const days = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];
    const weekTotals = [0, 0, 0, 0, 0, 0, 0];
    orders.forEach(o => {
      const dt = o.placed_at ? new Date(String(o.placed_at).replace(' ', 'T')) : new Date();
      const idx = (isNaN(dt.getTime()) ? new Date().getDay() : dt.getDay() + 6) % 7;
      weekTotals[idx] += Number(o.grand_total || (o.item && o.item.total) || 0);
    });
    const maxW = Math.max(100, ...weekTotals);

    function draw() {
      const limit = Math.max(200, Number(localStorage.getItem('monthly_food_budget') || 3000));
      const pct = Math.min(100, Math.round((spent * 100) / limit));
      const rem = limit - spent;
      const barColor = pct >= 100 ? '#EF4444' : (pct >= 80 ? '#B8F359' : '#A3E635');

      scr.body.innerHTML = `
        <div class="pro-demo">${ico('sparkles', 15, '#B8F359')} Tracked from your demo orders stored on this device.</div>
        ${pct >= 80 ? `
          <div class="pro-alert">
            ${ico('alert', 18, '#B8F359')}
            <div style="flex:1;"><strong>${pct >= 100 ? 'Budget Limit Reached!' : '80% Budget Alert'}</strong><div class="pro-muted">You've used ${pct}% of ₹${limit}. Check Daily Deals to save.</div></div>
            <button type="button" class="pro-btn sm" id="btDeals">Deals</button>
          </div>` : ''}
        <div class="pro-card">
          <div style="display:flex;justify-content:space-between;align-items:baseline;">
            <span style="font-size:26px;font-weight:700;color:#A3E635;">₹${spent.toFixed(0)}</span>
            <span class="pro-muted">of ₹${limit} (${pct}%)</span>
          </div>
          <div style="height:10px;border-radius:999px;background:#0B0D12;margin:12px 0;overflow:hidden;border:1px solid #232936;">
            <div style="width:${pct}%;height:100%;background:${barColor};transition:width .4s ease;"></div>
          </div>
          <div class="pro-muted">${rem >= 0 ? `Remaining: <strong style="color:#F5F7FA;">₹${rem.toFixed(0)}</strong>` : `Over limit by <strong style="color:#FCA5A5;">₹${Math.abs(rem).toFixed(0)}</strong>`} • ${orders.length} demo order(s)</div>
        </div>

        <div class="pro-card">
          <div class="pro-lbl" style="margin-bottom:10px;">Weekly Spending Chart</div>
          <svg viewBox="0 0 280 110" width="100%" style="display:block;">
            ${weekTotals.map((val, i) => {
        const bh = Math.max(4, Math.round((val / maxW) * 76));
        const x = i * 40 + 8;
        return `
                <rect x="${x}" y="${84 - bh}" width="24" height="${bh}" rx="6" fill="${val > 0 ? '#B8F359' : '#232936'}" />
                <text x="${x + 12}" y="102" text-anchor="middle" fill="#8B93A7" font-size="10" font-family="Inter,sans-serif">${days[i]}</text>
              `;
      }).join('')}
          </svg>
        </div>

        <div class="pro-card" style="display:flex;flex-direction:column;gap:10px;">
          <div class="pro-lbl">Monthly Limit (₹)</div>
          <div style="display:flex;gap:8px;">
            <input id="btLim" type="number" min="200" class="pro-input" value="${limit}" />
            <button type="button" id="btSave" class="pro-btn">Save</button>
          </div>
        </div>
      `;
      const dBtn = scr.body.querySelector('#btDeals');
      if (dBtn) dBtn.onclick = () => window.openDealsSheet();
      scr.body.querySelector('#btSave').onclick = () => {
        const v = Math.max(200, Number(scr.body.querySelector('#btLim').value || 3000));
        localStorage.setItem('monthly_food_budget', String(v));
        draw();
        if (typeof window.showToast === 'function') window.showToast(`Monthly limit updated: ₹${v}`);
      };
    }
    draw();
  };

  // ==================== 8. AI FOOD DIGITAL TWIN (EDITABLE PROFILE + "WHY THIS DISH") ====================
  window.openDigitalTwin = function (initialTab = 'profile') {
    const scr = openScreen('proTwinScreen', 'AI Food Digital Twin', `
      <div class="pro-demo">${ico('sparkles', 15, '#B8F359')} Personalized using your sample choices &amp; preferences.</div>
      <div class="pro-pills" id="dtTabBar">
        <button type="button" class="pro-pill active" data-dtt="profile">Taste Profile</button>
        <button type="button" class="pro-pill" data-dtt="recs">Matches &amp; Why</button>
      </div>
      <div id="dtContent" style="display:flex;flex-direction:column;gap:10px;"></div>
    `);
    const content = scr.body.querySelector('#dtContent');
    let tab = initialTab === 'simulate' ? 'recs' : 'profile';

    function setTab(t) {
      tab = t;
      scr.body.querySelectorAll('[data-dtt]').forEach(b => b.classList.toggle('active', b.dataset.dtt === t));
      if (t === 'profile') renderProfile();
      else loadMatches();
    }

    function renderProfile() {
      const p = readJson(PREFS_KEY, { diet: 'both', spice: 'medium', max_budget: 300, goal: 'balanced' });
      content.innerHTML = `
        <div class="pro-card" style="display:flex;flex-direction:column;gap:12px;">
          <div><div class="pro-lbl" style="margin-bottom:6px;">Diet</div>
            <div class="pro-pills wrap">${[['veg', 'Veg Only'], ['both', 'Both'], ['nonveg', 'Non-Veg']].map(([k, l]) => `<button type="button" class="pro-pill ${p.diet === k ? 'active' : ''}" data-td="${k}">${l}</button>`).join('')}</div>
          </div>
          <div><div class="pro-lbl" style="margin-bottom:6px;">Spice Level</div>
            <div class="pro-pills wrap">${[['mild', 'Mild'], ['medium', 'Medium'], ['spicy', 'Spicy']].map(([k, l]) => `<button type="button" class="pro-pill ${p.spice === k ? 'active' : ''}" data-ts="${k}">${l}</button>`).join('')}</div>
          </div>
          <div><div class="pro-lbl" style="margin-bottom:6px;">Goal</div>
            <div class="pro-pills wrap">${[['savings', 'Save Money'], ['balanced', 'Balanced'], ['health', 'Lighter Meals']].map(([k, l]) => `<button type="button" class="pro-pill ${p.goal === k ? 'active' : ''}" data-tg="${k}">${l}</button>`).join('')}</div>
          </div>
          <div><div class="pro-lbl" style="margin-bottom:6px;">Max Meal Budget (₹)</div>
            <input id="dtMaxB" type="number" class="pro-input" value="${Number(p.max_budget || 300)}" />
          </div>
          <button type="button" id="dtSaveBtn" class="pro-btn">Save &amp; See Matches</button>
        </div>
      `;
      content.querySelectorAll('[data-td]').forEach(b => b.onclick = () => { p.diet = b.dataset.td; writeJson(PREFS_KEY, p); renderProfile(); });
      content.querySelectorAll('[data-ts]').forEach(b => b.onclick = () => { p.spice = b.dataset.ts; writeJson(PREFS_KEY, p); renderProfile(); });
      content.querySelectorAll('[data-tg]').forEach(b => b.onclick = () => { p.goal = b.dataset.tg; writeJson(PREFS_KEY, p); renderProfile(); });
      content.querySelector('#dtSaveBtn').onclick = () => {
        p.max_budget = Math.max(80, Number(content.querySelector('#dtMaxB').value || 300));
        writeJson(PREFS_KEY, p);
        setTab('recs');
      };
    }

    async function loadMatches() {
      const p = readJson(PREFS_KEY, { diet: 'both', spice: 'medium', max_budget: 300, goal: 'balanced' });
      content.innerHTML = `<div class="pro-empty">${ico('refresh', 24, '#B8F359')}<div>Building your Digital Twin matches...</div></div>`;
      try {
        const res = await fetch('/digital-twin/profile', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            veg_preference: p.diet === 'both' ? 'any' : p.diet,
            spice_level: p.spice,
            budget_max: p.max_budget,
            history_items: getOrderHistoryLocal().slice(0, 10).map(o => o.item).filter(Boolean),
          }),
        });
        const data = await res.json();
        const recs = data.top_matches || data.top_recommendations || [];
        if (!recs.length) {
          content.innerHTML = `<div class="pro-empty">${ico('sparkles', 28)}<div>No matches found. Try raising your budget.</div></div>`;
          return;
        }
        content.innerHTML = `
          <div class="pro-card">
            <div style="font-size:16px;font-weight:700;color:#B8F359;">${esc(data.persona || 'Smart Foodie')}</div>
            <div class="pro-muted" style="margin-top:4px;">${esc(data.summary || 'Matched to your taste & budget profile.')}</div>
          </div>
          ${recs.slice(0, 8).map((r, i) => `
            <div class="pro-item-row" style="flex-direction:column;align-items:stretch;gap:8px;">
              <div style="display:flex;gap:10px;align-items:center;">
                <img src="${esc(r.image_url)}" alt="${esc(r.item_name)}" onerror="this.style.visibility='hidden'" />
                <div style="flex:1;min-width:0;">
                  <strong style="font-size:14px;">${esc(r.item_name)}</strong>
                  <div class="pro-muted" style="font-size:11.5px;">${esc(r.restaurant_name)} • ₹${Number(r.price || 0).toFixed(0)}</div>
                </div>
                <button type="button" class="pro-btn sm" data-dadd="${i}">Add</button>
              </div>
              <div class="pro-muted" style="font-size:11.5px;background:#0B0D12;padding:7px 10px;border-radius:8px;border:1px solid #232936;">
                <strong style="color:#A3E635;">Why this dish:</strong> ${esc(r.why || (r.price <= p.max_budget ? `Fits under your ₹${p.max_budget} budget (${p.spice} preference)` : `Top-rated match for your ${p.diet} profile`))}
              </div>
            </div>
          `).join('')}
        `;
        content.querySelectorAll('[data-dadd]').forEach(b => b.onclick = () => { safeAddToCart(recs[Number(b.dataset.dadd)]); b.textContent = 'Added'; });
      } catch {
        content.innerHTML = `<div class="pro-err"><span>Could not load Digital Twin.</span><button type="button" class="pro-btn sm sec" id="dtRetry">Retry</button></div>`;
        content.querySelector('#dtRetry').onclick = loadMatches;
      }
    }

    scr.body.querySelectorAll('[data-dtt]').forEach(b => b.onclick = () => setTab(b.dataset.dtt));
    setTab(tab);
  };

  // ==================== 10. RESTAURANTS & REVIEWS (SEARCH, SORT, FILTERS, BREAKDOWN, ADD REVIEW) ====================
  window.openRestaurantInfoSheet = async function (name = '', app = '') {
    const scr = openScreen('proRestScreen', name ? name : 'Restaurants & Reviews', `<div class="pro-empty">${ico('refresh', 24, '#B8F359')}<div>Loading restaurants...</div></div>`);

    async function showDetail(rName, rApp) {
      scr.body.innerHTML = `<div class="pro-empty">${ico('refresh', 24, '#B8F359')}<div>Loading reviews...</div></div>`;
      try {
        const res = await fetch(`/restaurant/info?name=${encodeURIComponent(rName)}${rApp ? `&app=${encodeURIComponent(rApp)}` : ''}`);
        const d = await res.json();
        const r = d.restaurant || d;
        const reviews = d.reviews || (d.ratings_summary && d.ratings_summary.reviews) || [];
        const breakdown = [5, 4, 3, 2, 1].map(st => {
          const cnt = reviews.filter(rv => Math.round(Number(rv.food_rating || rv.stars || 0)) === st).length;
          const pct = reviews.length ? Math.round((cnt * 100) / reviews.length) : (st === 5 ? 60 : (st === 4 ? 25 : 5));
          return { st, cnt, pct };
        });
        scr.body.innerHTML = `
          <div class="pro-demo">${ico('sparkles', 15, '#B8F359')} Sample restaurant profile &amp; demo reviews.</div>
          <button type="button" class="pro-btn sm sec" id="rrBackAll" style="align-self:flex-start;">${ico('back', 15)} All Restaurants</button>
          <div class="pro-card">
            <div style="font-size:18px;font-weight:700;">${esc(r.restaurant_name || rName)}</div>
            <div class="pro-muted" style="margin-top:4px;">${esc(r.app || rApp)} • ${esc(r.area || 'Bengaluru')} • ${r.rating || 4.3}★ • ${r.delivery_time_mins || 25}m</div>
          </div>
          <div class="pro-card">
            <div class="pro-lbl" style="margin-bottom:8px;">Rating Breakdown</div>
            ${breakdown.map(b => `
              <div style="display:flex;align-items:center;gap:8px;margin-bottom:6px;font-size:12px;">
                <span style="width:26px;">${b.st}★</span>
                <div style="flex:1;height:7px;border-radius:999px;background:#0B0D12;overflow:hidden;"><div style="width:${b.pct}%;height:100%;background:#B8F359;"></div></div>
                <span class="pro-muted" style="width:28px;text-align:right;">${b.pct}%</span>
              </div>
            `).join('')}
          </div>
          <div class="pro-card" style="display:flex;flex-direction:column;gap:8px;">
            <div class="pro-lbl">Add Review</div>
            <select id="rrStars" class="pro-input" style="padding:8px 12px;">
              <option value="5">5 Stars — Excellent</option>
              <option value="4">4 Stars — Good</option>
              <option value="3">3 Stars — Okay</option>
              <option value="2">2 Stars — Needs Work</option>
              <option value="1">1 Star — Poor</option>
            </select>
            <input id="rrComment" class="pro-input" placeholder="Share a quick review..." />
            <button type="button" id="rrSubmit" class="pro-btn sm">Submit Review</button>
          </div>
          <div class="pro-lbl">Recent Reviews (${reviews.length})</div>
          ${reviews.length ? reviews.map(rv => `
            <div class="pro-card">
              <div style="display:flex;justify-content:space-between;font-size:13px;"><strong>${esc(rv.user_name || 'Guest')}</strong><span style="color:#B8F359;">${rv.food_rating || 5}★</span></div>
              <div class="pro-muted" style="margin-top:4px;">${esc(rv.comment || 'Great taste!')}</div>
            </div>
          `).join('') : '<div class="pro-muted">No reviews yet — be the first!</div>'}
        `;
        scr.body.querySelector('#rrBackAll').onclick = showList;
        scr.body.querySelector('#rrSubmit').onclick = async () => {
          const user = readJson(AUTH_USER_KEY, null);
          const comment = scr.body.querySelector('#rrComment').value.trim();
          const stars = Number(scr.body.querySelector('#rrStars').value || 5);
          try {
            await fetch('/ratings', {
              method: 'POST',
              headers: { 'Content-Type': 'application/json' },
              body: JSON.stringify({
                order_id: 'REV-' + Date.now().toString(36).toUpperCase(),
                restaurant_name: r.restaurant_name || rName,
                app: r.app || rApp || 'Swiggy',
                food_rating: stars,
                delivery_rating: stars,
                delivery_partner_name: 'Demo Partner',
                comment: comment || 'Nice food!',
                user_name: (user && user.name) || 'Guest',
              }),
            });
            if (typeof window.showToast === 'function') window.showToast('Review added!');
            showDetail(rName, rApp);
          } catch {
            if (typeof window.showToast === 'function') window.showToast('Could not submit review.');
          }
        };
      } catch {
        scr.body.innerHTML = `<div class="pro-err"><span>Could not load restaurant details.</span><button type="button" class="pro-btn sm sec" onclick="window.openRestaurantInfoSheet()">Back</button></div>`;
      }
    }

    async function showList() {
      let rests = [];
      try {
        const res = await fetch('/restaurants');
        const d = await res.json();
        rests = d.restaurants || [];
      } catch {
        scr.body.innerHTML = `<div class="pro-err"><span>Could not load restaurants.</span><button type="button" class="pro-btn sm sec" onclick="window.openRestaurantInfoSheet()">Retry</button></div>`;
        return;
      }
      scr.body.innerHTML = `
        <div class="pro-demo">${ico('sparkles', 15, '#B8F359')} Sample Swiggy &amp; Zomato restaurant directory.</div>
        <input id="rlQ" class="pro-input" placeholder="Search restaurants..." />
        <div class="pro-pills">
          <button type="button" class="pro-pill active" data-rso="rating">Top Rated</button>
          <button type="button" class="pro-pill" data-rso="fast">Fastest</button>
          <button type="button" class="pro-pill" data-rso="name">A–Z</button>
          <button type="button" class="pro-pill" id="rlOpen">Open Only</button>
        </div>
        <div id="rlList" style="display:flex;flex-direction:column;gap:8px;"></div>
      `;
      let sortBy = 'rating', openOnly = false;
      const listEl = scr.body.querySelector('#rlList');
      const qEl = scr.body.querySelector('#rlQ');

      function draw() {
        const q = qEl.value.trim().toLowerCase();
        let rows = rests.filter(r => (!openOnly || r.is_open !== false) && (!q || String(r.restaurant_name || '').toLowerCase().includes(q)));
        if (sortBy === 'rating') rows.sort((a, b) => Number(b.rating || 0) - Number(a.rating || 0));
        else if (sortBy === 'fast') rows.sort((a, b) => Number(a.delivery_time_mins || 99) - Number(b.delivery_time_mins || 99));
        else rows.sort((a, b) => String(a.restaurant_name).localeCompare(String(b.restaurant_name)));
        listEl.innerHTML = rows.length ? rows.map((r, i) => `
          <button type="button" class="pro-item-row" data-rpick="${i}" style="text-align:left;cursor:pointer;color:#F5F7FA;">
            <div style="width:42px;height:42px;border-radius:12px;background:rgba(184,243,89,0.14);color:#B8F359;font-weight:700;display:grid;place-items:center;flex-shrink:0;">${Number(r.rating || 4).toFixed(1)}</div>
            <div style="flex:1;min-width:0;">
              <div style="font-size:14.5px;font-weight:600;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">${esc(r.restaurant_name)}</div>
              <div class="pro-muted" style="font-size:11.5px;">${esc(r.app)} • ${esc(r.area || 'Bengaluru')} • ${r.delivery_time_mins || 25}m</div>
            </div>
            <span class="pro-badge ${r.is_open === false ? 'muted' : ''}">${r.is_open === false ? 'Closed' : 'Open'}</span>
          </button>
        `).join('') : `<div class="pro-empty">${ico('search', 26)}<div>No restaurants match.</div></div>`;
        listEl.querySelectorAll('[data-rpick]').forEach(b => b.onclick = () => {
          const picked = rows[Number(b.dataset.rpick)];
          showDetail(picked.restaurant_name, picked.app);
        });
      }

      qEl.oninput = draw;
      scr.body.querySelectorAll('[data-rso]').forEach(b => b.onclick = () => {
        scr.body.querySelectorAll('[data-rso]').forEach(x => x.classList.remove('active'));
        b.classList.add('active'); sortBy = b.dataset.rso; draw();
      });
      scr.body.querySelector('#rlOpen').onclick = (e) => {
        openOnly = !openOnly; e.currentTarget.classList.toggle('active', openOnly); draw();
      };
      draw();
    }

    if (name) showDetail(name, app);
    else showList();
  };

  // ==================== 11. MEALTWIN LAB (1-LINE INTRO, 3-STEP FLOW, SAVE RESULTS) ====================
  window.openMealTwinLab = function (initialTab = 'timing', defaultDish = 'Chicken Biryani') {
    const scr = openScreen('proMealTwinScreen', 'MealTwin Lab', `
      <div class="pro-card" style="font-size:13px;color:#F5F7FA;line-height:1.45;">
        Compare timing, taste balance, and meal eco impact before you order (sample data).
      </div>
      <div class="pro-pills" id="mtStepTabs">
        <button type="button" class="pro-pill active" data-mts="timing">1. Timing</button>
        <button type="button" class="pro-pill" data-mts="dna">2. Taste DNA</button>
        <button type="button" class="pro-pill" data-mts="impact">3. Burn &amp; Eco</button>
        <button type="button" class="pro-pill" data-mts="saved">Saved</button>
      </div>
      <div id="mtContent" style="display:flex;flex-direction:column;gap:10px;"></div>
    `);
    const content = scr.body.querySelector('#mtContent');

    function saveResult(entry) {
      const list = readJson(MEALTWIN_KEY, []);
      list.unshift({ ...entry, time: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }) });
      writeJson(MEALTWIN_KEY, list.slice(0, 12));
      if (typeof window.showToast === 'function') window.showToast('Result saved!');
    }

    async function loadStep(step) {
      scr.body.querySelectorAll('[data-mts]').forEach(b => b.classList.toggle('active', b.dataset.mts === step));
      if (step === 'saved') {
        const list = readJson(MEALTWIN_KEY, []);
        content.innerHTML = list.length ? list.map(r => `
          <div class="pro-card">
            <div style="display:flex;justify-content:space-between;"><strong>${esc(r.title)}</strong><span class="pro-muted">${esc(r.time)}</span></div>
            <div class="pro-muted" style="margin-top:4px;">${esc(r.summary)}</div>
          </div>
        `).join('') : `<div class="pro-empty">${ico('bookmark', 26)}<div>No saved results yet.</div></div>`;
        return;
      }
      content.innerHTML = `<div class="pro-empty">${ico('refresh', 24, '#B8F359')}<div>Running step analysis...</div></div>`;
      try {
        if (step === 'timing') {
          const d = await (await fetch('/timing-advisor?weather=clear')).json();
          content.innerHTML = `
            <div class="pro-card">
              <div style="display:flex;justify-content:space-between;align-items:center;"><strong>${esc(d.verdict)}</strong><span class="pro-badge">${d.pressure_index}/100</span></div>
              <div style="height:8px;border-radius:999px;background:#0B0D12;margin:10px 0;overflow:hidden;"><div style="width:${d.pressure_index}%;height:100%;background:#B8F359;"></div></div>
              <div class="pro-muted">${esc(d.advice)}</div>
              <div class="pro-muted" style="margin-top:6px;font-size:11px;">Simulated kitchen load (${d.open_restaurants}/${d.total_restaurants} open in sample data).</div>
            </div>
            <div style="display:flex;gap:8px;">
              <button type="button" class="pro-btn sec" id="mtSave1" style="flex:1;">${ico('bookmark', 16)} Save</button>
              <button type="button" class="pro-btn" id="mtNext1" style="flex:1;">Next: Taste DNA</button>
            </div>
          `;
          content.querySelector('#mtSave1').onclick = () => saveResult({ title: `Timing: ${d.pressure_index}/100`, summary: d.verdict });
          content.querySelector('#mtNext1').onclick = () => loadStep('dna');
        } else if (step === 'dna') {
          const items = getOrderHistoryLocal().slice(0, 8).map(o => o.item).filter(Boolean);
          const d = await (await fetch('/taste-dna', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ items }) })).json();
          const axesArr = Array.isArray(d.axes) ? d.axes : [];
          content.innerHTML = `
            <div class="pro-card">
              <strong style="color:#B8F359;">${esc(d.persona || 'Balanced Foodie')}</strong>
              <div class="pro-muted" style="font-size:11.5px;margin-top:2px;">${esc(d.tagline || '')}</div>
              <div style="display:flex;flex-direction:column;gap:8px;margin-top:10px;">
                ${axesArr.map(a => `
                  <div style="font-size:12px;"><div style="display:flex;justify-content:space-between;margin-bottom:3px;"><span>${esc(a.label)}</span><span>${Number(a.score)}/100</span></div>
                  <div style="height:6px;border-radius:999px;background:#0B0D12;overflow:hidden;"><div style="width:${Math.min(100, Number(a.score))}%;height:100%;background:#B8F359;"></div></div></div>
                `).join('') || '<div class="pro-muted">Order a few demo dishes to build richer Taste DNA!</div>'}
              </div>
            </div>
            <div style="display:flex;gap:8px;">
              <button type="button" class="pro-btn sec" id="mtSave2" style="flex:1;">${ico('bookmark', 16)} Save</button>
              <button type="button" class="pro-btn" id="mtNext2" style="flex:1;">Next: Burn &amp; Eco</button>
            </div>
          `;
          content.querySelector('#mtSave2').onclick = () => saveResult({ title: `Taste DNA: ${d.persona || 'Profile'}`, summary: axesArr.map(a => `${a.label}:${a.score}`).join(', ') });
          content.querySelector('#mtNext2').onclick = () => loadStep('impact');
        } else {
          const d = await (await fetch(`/impact?dish=${encodeURIComponent(defaultDish)}&quantity=1`)).json();
          const kcal = d.calories_kcal || d.calories || 0;
          const walkM = (d.burn && d.burn.walk_mins) || d.burn_mins || 0;
          const ecoG = (d.eco && d.eco.grade) || d.eco_grade || 'B';
          const swap = (d.eco && d.eco.greener_swap) || d.greener_swap || null;
          content.innerHTML = `
            <div class="pro-card">
              <strong>${esc(d.dish || defaultDish)}</strong>
              <div style="display:grid;grid-template-columns:repeat(3,1fr);gap:8px;margin-top:10px;text-align:center;">
                <div style="background:#0B0D12;border-radius:10px;padding:10px;"><strong style="color:#B8F359;">${kcal}</strong><div class="pro-muted" style="font-size:11px;">kcal</div></div>
                <div style="background:#0B0D12;border-radius:10px;padding:10px;"><strong style="color:#B8F359;">${walkM}m</strong><div class="pro-muted" style="font-size:11px;">walk</div></div>
                <div style="background:#0B0D12;border-radius:10px;padding:10px;"><strong style="color:#B8F359;">${esc(ecoG)}</strong><div class="pro-muted" style="font-size:11px;">eco grade</div></div>
              </div>
              ${swap ? `<div class="pro-muted" style="margin-top:10px;">Lighter swap: <strong style="color:#F5F7FA;">${esc(swap.item_name || swap.dish || swap)}</strong></div>` : ''}
            </div>
            <button type="button" class="pro-btn" id="mtSave3">${ico('bookmark', 16)} Save Impact Result</button>
          `;
          content.querySelector('#mtSave3').onclick = () => saveResult({ title: `Impact: ${d.dish || defaultDish}`, summary: `${kcal} kcal • ${walkM}m walk • Eco ${ecoG}` });
        }
      } catch {
        content.innerHTML = `<div class="pro-err"><span>Could not run MealTwin step.</span><button type="button" class="pro-btn sm sec" id="mtRetry">Retry</button></div>`;
        content.querySelector('#mtRetry').onclick = () => loadStep(step);
      }
    }

    scr.body.querySelectorAll('[data-mts]').forEach(b => b.onclick = () => loadStep(b.dataset.mts));
    loadStep(initialTab === 'dna' ? 'dna' : (initialTab === 'impact' ? 'impact' : 'timing'));
  };

  // ==================== 12. FULL MENU (EXACT CATEGORY COUNT, STICKY TABS, VEG TOGGLE, FLOATING CART BAR) ====================
  window.openMenuBrowser = async function (initialCategory = 'All') {
    const scr = openScreen('proMenuScreen', 'Full Menu', `
      <div class="pro-demo">${ico('sparkles', 15, '#B8F359')} Sample demo menu across Swiggy &amp; Zomato references.</div>
      <div style="display:flex;gap:8px;align-items:center;">
        <input id="pmSearch" class="pro-input" placeholder="Search dishes..." />
        <button type="button" id="pmVegBtn" class="pro-pill" style="padding:10px 12px;">${ico('leaf', 14)} Veg</button>
      </div>
      <div class="pro-sticky-tabs"><div id="pmCats" class="pro-pills"></div></div>
      <div id="pmCount" class="pro-muted">Loading menu...</div>
      <div id="pmList" style="display:flex;flex-direction:column;gap:8px;padding-bottom:64px;"></div>
    `);

    let allItems = [], cats = [], activeCat = initialCategory || 'All', vegOnly = false;
    let floatBar = document.createElement('button');
    floatBar.type = 'button';
    floatBar.className = 'pro-float-cart';
    floatBar.style.display = 'none';
    floatBar.onclick = () => { if (typeof window.openCartSheet === 'function') window.openCartSheet(); };
    document.body.appendChild(floatBar);
    const origClose = scr.close;
    const myEntry = stack.find(x => x.id === 'proMenuScreen');
    if (myEntry) {
      const oldFn = myEntry.closeFn;
      myEntry.closeFn = (f) => { floatBar.remove(); oldFn(f); };
    }

    function syncFloatCart() {
      const { qty, amt } = cartCountAndTotal();
      if (qty > 0 && document.getElementById('proMenuScreen')) {
        floatBar.style.display = 'flex';
        floatBar.innerHTML = `<span>${qty} item${qty > 1 ? 's' : ''} • ₹${amt.toFixed(0)}</span><span style="display:inline-flex;align-items:center;gap:6px;">${ico('cart', 17, '#0B0D12')} View Cart</span>`;
      } else {
        floatBar.style.display = 'none';
      }
    }

    function drawCats() {
      const box = scr.body.querySelector('#pmCats');
      const all = [{ name: 'All', count: allItems.length }, ...cats];
      box.innerHTML = all.map(c => `<button type="button" class="pro-pill ${activeCat === c.name ? 'active' : ''}" data-pc="${esc(c.name)}">${esc(c.name)} (${c.count})</button>`).join('');
      box.querySelectorAll('[data-pc]').forEach(b => b.onclick = () => { activeCat = b.dataset.pc; drawCats(); drawItems(); });
    }

    function drawItems() {
      const q = scr.body.querySelector('#pmSearch').value.trim().toLowerCase();
      let rows = allItems.filter(it => {
        if (vegOnly && !it.is_veg) return false;
        if (activeCat !== 'All' && it.category !== activeCat) return false;
        if (q && !it.item_name.toLowerCase().includes(q) && !String(it.restaurant_name || '').toLowerCase().includes(q)) return false;
        return true;
      });
      scr.body.querySelector('#pmCount').textContent = `${rows.length} dishes • ${cats.length} categories`;
      const listEl = scr.body.querySelector('#pmList');
      listEl.innerHTML = rows.length ? rows.slice(0, 80).map((it, i) => `
        <div class="pro-item-row">
          <img src="${esc(it.image_url)}" alt="${esc(it.item_name)}" onerror="this.style.visibility='hidden'" />
          <div style="flex:1;min-width:0;">
            <div style="font-size:13.5px;font-weight:600;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">${esc(it.item_name)}</div>
            <div class="pro-muted" style="font-size:11.5px;">${esc(it.category)} • ${esc(it.restaurant_name)} [${esc(it.app)}]</div>
            <div style="color:#A3E635;font-weight:700;font-size:13px;">₹${Number(it.price || 0).toFixed(0)}</div>
          </div>
          <button type="button" class="pro-btn sm" data-pmadd="${i}">Add</button>
        </div>
      `).join('') : `<div class="pro-empty">${ico('search', 26)}<div>No dishes match your filter.</div></div>`;
      listEl.querySelectorAll('[data-pmadd]').forEach(b => b.onclick = () => {
        safeAddToCart(rows[Number(b.dataset.pmadd)]);
        b.textContent = 'Added';
        syncFloatCart();
      });
      syncFloatCart();
    }

    scr.body.querySelector('#pmSearch').oninput = drawItems;
    scr.body.querySelector('#pmVegBtn').onclick = (e) => {
      vegOnly = !vegOnly;
      e.currentTarget.classList.toggle('active', vegOnly);
      drawItems();
    };

    try {
      const res = await fetch('/menu');
      const data = await res.json();
      allItems = data.items || [];
      cats = data.categories || [];
      // Keep side menu category badge accurate from real backend data!
      const badge = document.querySelector('[data-drw="menu"] .drw-badge');
      if (badge && cats.length) badge.textContent = String(cats.length);
      drawCats();
      drawItems();
    } catch {
      scr.body.querySelector('#pmList').innerHTML = `<div class="pro-err"><span>Could not load menu.</span><button type="button" class="pro-btn sm sec" onclick="window.openMenuBrowser()">Retry</button></div>`;
    }
  };

  // ==================== WHITE & LUXURY / DARK LUXURY / SYSTEM THEME SWITCHER ====================
  const THEME_MODE_KEY = 'aiorder_theme_mode_v5';

  function applyThemeMode(mode) {
    const m = (mode === 'dark' || mode === 'system') ? mode : 'light';
    document.documentElement.setAttribute('data-theme', m);
    try { localStorage.setItem(THEME_MODE_KEY, m); } catch { }
    const isDark = m === 'dark' || (m === 'system' && window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches);
    const meta = document.querySelector('meta[name="theme-color"]');
    if (meta) meta.setAttribute('content', isDark ? '#141210' : '#FAF8F5');
  }

  // Apply White & Luxury theme immediately on load
  applyThemeMode(localStorage.getItem(THEME_MODE_KEY) || 'light');
  if (window.matchMedia) {
    try {
      window.matchMedia('(prefers-color-scheme: dark)').addEventListener('change', () => {
        if ((localStorage.getItem(THEME_MODE_KEY) || 'light') === 'system') applyThemeMode('system');
      });
    } catch { }
  }

  window.openThemePicker = function () {
    const cur = localStorage.getItem(THEME_MODE_KEY) || 'light';
    const scr = openScreen('proThemeScreen', 'Appearance', `
      <div class="pro-muted">Choose how AI.ORDER looks. Every screen updates automatically with WCAG AA (4.5:1+) contrast.</div>
      <div class="pro-card" style="display:flex;flex-direction:column;gap:8px;">
        <div class="pro-lbl" style="margin-bottom:4px;">Theme Mode</div>
        ${[
        ['light', 'White & Luxury (Default)', '#FFFFFF pure white • #2563EB blue voice button • Clean ChatGPT style'],
        ['dark', 'Dark Luxury', '#212121 background • #171717 sidebar • #ECECEC dark mode'],
        ['system', 'System', 'Follows your phone or browser appearance automatically'],
      ].map(([k, title, desc]) => `
          <button type="button" class="pro-item-row" data-thmode="${k}" style="text-align:left;cursor:pointer;border-color:${cur === k ? '#B88D3B' : 'var(--border)'};background:${cur === k ? 'var(--accent-soft)' : 'var(--surface)'};">
            <div style="width:24px;height:24px;border-radius:50%;background:${k === 'light' ? '#FAF8F5' : (k === 'dark' ? '#141210' : 'linear-gradient(135deg,#FAF8F5 50%,#141210 50%)')};border:2px solid #B88D3B;flex-shrink:0;"></div>
            <div style="flex:1;min-width:0;">
              <div style="font-size:15px;font-weight:600;color:var(--text);">${title}</div>
              <div class="pro-muted" style="font-size:12px;">${desc}</div>
            </div>
            ${cur === k ? `<span class="pro-badge">Active</span>` : ''}
          </button>
        `).join('')}
      </div>
      <div class="pro-card">
        <div class="pro-lbl" style="margin-bottom:8px;">Typography Preview (EN / KN / HI)</div>
        <div style="font-size:15px;line-height:1.68;">Order Smart. Eat Happy. • ₹190.00</div>
        <div lang="kn" style="font-size:15px;line-height:1.68;margin-top:4px;">ಎರಡು ಚಿಕನ್ ಬಿರಿಯಾನಿ 400 ಒಳಗೆ</div>
        <div lang="hi" style="font-size:15px;line-height:1.68;margin-top:4px;">दो चिकन बिरयानी 400 के अंदर</div>
      </div>
    `);
    scr.body.querySelectorAll('[data-thmode]').forEach(b => b.onclick = () => {
      applyThemeMode(b.dataset.thmode);
      if (typeof window.showToast === 'function') window.showToast(`Theme set to ${b.dataset.thmode}`);
      window.openThemePicker();
    });
  };

  // ==================== UPDATE REAL DRAWER CATEGORY BADGE (22 -> 33) ON START ====================
  fetch('/menu').then(r => r.json()).then(d => {
    const badge = document.querySelector('[data-drw="menu"] .drw-badge');
    if (badge && Array.isArray(d.categories) && d.categories.length) {
      badge.textContent = String(d.categories.length);
    }
  }).catch(() => { });

  // Keep order history synced whenever localStorage receipt updates
  const origSetItem = localStorage.setItem.bind(localStorage);
  localStorage.setItem = function (k, v) {
    origSetItem(k, v);
    if (k === 'last_order_receipt') {
      try { window.saveOrderHistoryLocal(JSON.parse(v)); } catch { }
    }
  };
})();
