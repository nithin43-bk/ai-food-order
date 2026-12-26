/*
 * AI.ORDER — Secure User Login & SquadCart (Live Multi-Friend Shared Order Rooms)
 * Works seamlessly across 2, 3, or 10+ friends' phones simultaneously via
 * Server-Sent Events (/squad/{code}/events) + automatic 3s polling fallback.
 */
(function () {
  const TOKEN_KEY = 'ai_order_auth_token';
  const USER_KEY = 'ai_order_auth_user';
  const GUEST_ID_KEY = 'ai_order_member_id';
  const GUEST_NAME_KEY = 'ai_order_member_name';

  function esc(s) {
    return String(s == null ? '' : s)
      .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;').replace(/'/g, '&#39;');
  }

  function getAuthUser() {
    try { return JSON.parse(localStorage.getItem(USER_KEY) || 'null'); } catch { return null; }
  }

  function getMemberId() {
    const u = getAuthUser();
    if (u && u.id) return u.id;
    let id = localStorage.getItem(GUEST_ID_KEY);
    if (!id) {
      id = 'G-' + Math.random().toString(36).slice(2, 8).toUpperCase();
      localStorage.setItem(GUEST_ID_KEY, id);
    }
    return id;
  }

  function getMemberName() {
    const u = getAuthUser();
    if (u && u.name) return u.name;
    return localStorage.getItem(GUEST_NAME_KEY) || '';
  }

  function syncAuthBadge() {
    const u = getAuthUser();
    const hdr = document.getElementById('authHdrBtn');
    const drw = document.getElementById('authDrawerBtn');
    if (hdr) {
      hdr.textContent = u ? (u.name.charAt(0).toUpperCase()) : '👤';
      hdr.title = u ? `Signed in as ${u.name}` : 'Login / Sign Up';
      if (u) hdr.style.cssText += ';background:var(--accent-soft);border-color:var(--accent-border);color:var(--price);font-weight:800;font-size:13px;';
    }
    if (drw) {
      drw.textContent = u ? `👤 ${u.name} (Account / Logout)` : '👤 Login / Create Account';
    }
  }

  // ==================== USER LOGIN / REGISTER MODAL ====================
  window.openAuthModal = function openAuthModal() {
    const existing = document.getElementById('authOverlay');
    if (existing) existing.remove();
    const u = getAuthUser();
    const overlay = document.createElement('div');
    overlay.id = 'authOverlay';
    overlay.className = 'overlay show';
    overlay.style.alignItems = 'center';

    if (u) {
      overlay.innerHTML = `
        <div class="sheet" style="max-width:420px;width:94vw;border-radius:22px;border:1px solid var(--border-strong);">
          <div style="display:flex;justify-content:space-between;align-items:center;">
            <h2 style="margin:0;">👤 Your Account</h2>
            <button type="button" class="icon-btn" id="auClose">✕</button>
          </div>
          <div class="order-item" style="margin-top:12px;">
            <div style="font-size:17px;font-weight:800;color:var(--price);">${esc(u.name)}</div>
            <div class="subtle">${esc(u.email)}${u.phone ? ` • ${esc(u.phone)}` : ''}</div>
            <div class="subtle" style="margin-top:4px;">ID: ${esc(u.id)}</div>
          </div>
          <div class="sheet-actions">
            <button type="button" class="btn-cancel" id="auSquad">🤝 SquadCart</button>
            <button type="button" class="btn-yes" id="auLogout" style="background:#ef4444;color:#fff;">Sign Out</button>
          </div>
        </div>
      `;
      document.body.appendChild(overlay);
      overlay.onclick = (e) => { if (e.target === overlay) overlay.remove(); };
      overlay.querySelector('#auClose').onclick = () => overlay.remove();
      overlay.querySelector('#auSquad').onclick = () => { overlay.remove(); window.openSquadCart(); };
      overlay.querySelector('#auLogout').onclick = () => {
        localStorage.removeItem(TOKEN_KEY);
        localStorage.removeItem(USER_KEY);
        syncAuthBadge();
        overlay.remove();
        if (typeof showToast === 'function') showToast('Signed out cleanly!');
      };
      return;
    }

    let mode = 'login';
    overlay.innerHTML = `
      <div class="sheet" style="max-width:420px;width:94vw;border-radius:22px;border:1px solid var(--border-strong);">
        <div style="display:flex;justify-content:space-between;align-items:center;">
          <h2 style="margin:0;">👤 Welcome to AI.ORDER</h2>
          <button type="button" class="icon-btn" id="auClose">✕</button>
        </div>
        <div style="display:flex;gap:8px;margin:10px 0;">
          <button type="button" id="tabLogin" class="btn-yes" style="flex:1;padding:8px;border-radius:999px;font-size:12.5px;font-weight:700;cursor:pointer;">Login</button>
          <button type="button" id="tabReg" class="btn-cancel" style="flex:1;padding:8px;border-radius:999px;font-size:12.5px;font-weight:700;cursor:pointer;">Create Account</button>
        </div>
        <div id="auNameWrap" style="display:none;">
          <input id="auName" placeholder="Your Full Name (e.g. Nithin)" style="margin-top:6px;" />
          <input id="auPhone" placeholder="Phone (optional)" style="margin-top:8px;" />
        </div>
        <input id="auEmail" placeholder="Email or Phone ID" style="margin-top:8px;" />
        <input id="auPass" type="password" placeholder="Password (min 4 chars)" style="margin-top:8px;" />
        <div id="auErr" class="err"></div>
        <div class="sheet-actions">
          <button type="button" class="btn-cancel" id="auCancel">Cancel</button>
          <button type="button" class="btn-yes" id="auSubmit">Login</button>
        </div>
      </div>
    `;
    document.body.appendChild(overlay);
    overlay.onclick = (e) => { if (e.target === overlay) overlay.remove(); };
    overlay.querySelector('#auClose').onclick = () => overlay.remove();
    overlay.querySelector('#auCancel').onclick = () => overlay.remove();

    const setMode = (m) => {
      mode = m;
      overlay.querySelector('#tabLogin').className = m === 'login' ? 'btn-yes' : 'btn-cancel';
      overlay.querySelector('#tabReg').className = m === 'register' ? 'btn-yes' : 'btn-cancel';
      overlay.querySelector('#auNameWrap').style.display = m === 'register' ? 'block' : 'none';
      overlay.querySelector('#auSubmit').textContent = m === 'register' ? 'Create Account' : 'Login';
      overlay.querySelector('#auErr').textContent = '';
    };
    overlay.querySelector('#tabLogin').onclick = () => setMode('login');
    overlay.querySelector('#tabReg').onclick = () => setMode('register');

    overlay.querySelector('#auSubmit').onclick = async () => {
      const errEl = overlay.querySelector('#auErr');
      const email = overlay.querySelector('#auEmail').value.trim();
      const password = overlay.querySelector('#auPass').value;
      const body = mode === 'register'
        ? { name: overlay.querySelector('#auName').value.trim(), phone: overlay.querySelector('#auPhone').value.trim(), email, password }
        : { email, password };
      errEl.textContent = 'Checking...';
      try {
        const res = await fetch(mode === 'register' ? '/auth/register' : '/auth/login', {
          method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body),
        });
        const data = await res.json();
        if (!res.ok) { errEl.textContent = data.detail || 'Authentication failed.'; return; }
        localStorage.setItem(TOKEN_KEY, data.token);
        localStorage.setItem(USER_KEY, JSON.stringify(data.user));
        localStorage.setItem(GUEST_NAME_KEY, data.user.name);
        syncAuthBadge();
        overlay.remove();
        if (typeof showToast === 'function') showToast(`Welcome, ${data.user.name}!`);
      } catch (e) { errEl.textContent = 'Network error — please try again.'; }
    };
  };

  // ==================== SQUADCART LIVE MULTI-FRIEND ROOM ====================
  let activeSse = null;
  let activePoll = null;
  let activeOverlay = null;

  function stopSync() {
    if (activeSse) { try { activeSse.close(); } catch {} activeSse = null; }
    if (activePoll) { clearInterval(activePoll); activePoll = null; }
  }

  function inviteUrl(code) {
    return `${window.location.origin}/?squad=${encodeURIComponent(code)}`;
  }

  window.openSquadCart = async function openSquadCart(initialCode = '') {
    stopSync();
    if (activeOverlay) activeOverlay.remove();

    const overlay = document.createElement('div');
    overlay.className = 'overlay show';
    overlay.style.alignItems = 'center';
    activeOverlay = overlay;
    overlay.innerHTML = `
      <div class="sheet" style="max-width:740px;width:96vw;max-height:92dvh;display:flex;flex-direction:column;border-radius:22px;border:1px solid var(--border-strong);">
        <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;">
          <div>
            <h2 style="margin:0;">🤝 SquadCart — Live Group Order</h2>
            <div class="subtle">Invite friends with 1 link • Everyone picks their food • Receipt syncs live on ALL phones!</div>
          </div>
          <button type="button" class="icon-btn" id="sqClose" style="border:1px solid var(--border);">✕</button>
        </div>
        <div id="sqBody" style="overflow-y:auto;flex:1;margin-top:10px;display:flex;flex-direction:column;gap:10px;"></div>
      </div>
    `;
    document.body.appendChild(overlay);
    const closeAll = () => { stopSync(); overlay.remove(); activeOverlay = null; };
    overlay.onclick = (e) => { if (e.target === overlay) closeAll(); };
    overlay.querySelector('#sqClose').onclick = closeAll;

    const bodyEl = overlay.querySelector('#sqBody');
    const cleanInit = (initialCode || '').trim().toUpperCase();

    async function renderLobby() {
      stopSync();
      const myName = getMemberName();
      const myLoc = localStorage.getItem('saved_location') || 'Bengaluru';
      let myRooms = [];
      try {
        const rr = await fetch(`/squad/my?member_id=${encodeURIComponent(getMemberId())}`);
        myRooms = (await rr.json()).rooms || [];
      } catch {}

      bodyEl.innerHTML = `
        <div class="order-item" style="display:grid;gap:8px;">
          <strong style="font-size:13.5px;">1️⃣ Your Name (shown to friends)</strong>
          <input id="sqMyName" value="${esc(myName)}" placeholder="Enter your name (e.g. Nithin, Priya)" style="margin:0;" />
        </div>
        <div style="display:grid;grid-template-columns:1fr 1fr;gap:10px;">
          <div class="card" style="padding:13px;display:flex;flex-direction:column;gap:8px;">
            <strong style="font-size:14px;color:var(--price);">Start New Squad Order</strong>
            <input id="sqRoomTitle" value="Friends Feast" placeholder="Room Name" style="margin:0;padding:8px 10px;font-size:12.5px;" />
            <input id="sqLoc" value="${esc(myLoc)}" placeholder="Delivery Location" style="margin:0;padding:8px 10px;font-size:12.5px;" />
            <button type="button" id="sqCreateBtn" class="btn-yes" style="padding:9px;border-radius:999px;font-weight:700;cursor:pointer;">+ Create &amp; Get Link</button>
          </div>
          <div class="card" style="padding:13px;display:flex;flex-direction:column;gap:8px;">
            <strong style="font-size:14px;color:#6ee7b7;">Join Friend's Link / Code</strong>
            <input id="sqJoinCode" value="${esc(cleanInit)}" placeholder="6-digit Code (e.g. A7K9P2)" style="margin:0;padding:8px 10px;font-size:13px;text-transform:uppercase;letter-spacing:2px;font-weight:700;" />
            <div class="subtle">Or just open your friend's invite link on your phone!</div>
            <button type="button" id="sqJoinBtn" class="btn-select" style="padding:9px;margin-top:auto;">Join Squad Room</button>
          </div>
        </div>
        ${myRooms.length ? `
          <div class="order-item">
            <div class="subtle" style="font-weight:700;margin-bottom:6px;">YOUR RECENT SQUAD ROOMS</div>
            ${myRooms.map(r => `
              <button type="button" data-open="${esc(r.code)}" class="drawer-btn" style="margin-bottom:5px;display:flex;justify-content:space-between;align-items:center;">
                <span><strong>${esc(r.room_name)}</strong> (${esc(r.code)}) • ${r.member_count} friends</span>
                <span class="tag">${r.status === 'ordered' ? '✓ Ordered' : '● Live'} • ₹${r.grand_total}</span>
              </button>
            `).join('')}
          </div>
        ` : ''}
        <div id="sqErr" class="err"></div>
      `;

      const ensureName = () => {
        const n = bodyEl.querySelector('#sqMyName').value.trim();
        if (!n) { bodyEl.querySelector('#sqErr').textContent = 'Please enter your name first!'; return null; }
        localStorage.setItem(GUEST_NAME_KEY, n);
        return n;
      };

      bodyEl.querySelector('#sqCreateBtn').onclick = async () => {
        const name = ensureName(); if (!name) return;
        const res = await fetch('/squad/create', {
          method: 'POST', headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            host_name: name, host_id: getMemberId(),
            room_name: bodyEl.querySelector('#sqRoomTitle').value.trim() || 'Friends Squad Order',
            location: bodyEl.querySelector('#sqLoc').value.trim() || 'Bengaluru',
          }),
        });
        const room = await res.json();
        if (res.ok) enterRoom(room.code, room);
        else bodyEl.querySelector('#sqErr').textContent = room.detail || 'Could not create room.';
      };

      bodyEl.querySelector('#sqJoinBtn').onclick = async () => {
        const name = ensureName(); if (!name) return;
        const code = bodyEl.querySelector('#sqJoinCode').value.trim().toUpperCase();
        if (!code) { bodyEl.querySelector('#sqErr').textContent = 'Enter room code!'; return; }
        const res = await fetch(`/squad/${encodeURIComponent(code)}/join`, {
          method: 'POST', headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ member_name: name, member_id: getMemberId() }),
        });
        const room = await res.json();
        if (res.ok) enterRoom(room.code, room);
        else bodyEl.querySelector('#sqErr').textContent = room.detail || 'Room not found.';
      };

      bodyEl.querySelectorAll('[data-open]').forEach(b => b.onclick = () => enterRoom(b.dataset.open));
    }

    function enterRoom(code, initialData = null) {
      stopSync();
      const myId = getMemberId();
      let currentRoom = initialData;
      let dishQuery = '';

      function renderRoom(room) {
        if (!room || !bodyEl.isConnected) return;
        currentRoom = room;
        const isHost = room.host_id === myId;
        const me = (room.members || []).find(m => m.member_id === myId);
        const link = inviteUrl(room.code);
        const waText = `Join my AI.ORDER SquadCart "${room.room_name}" and add your food! Code: ${room.code}\n${link}`;

        // Save confirmed shared order receipt to localStorage on EVERY friend's phone!
        if (room.status === 'ordered' && room.order_receipt) {
          try { localStorage.setItem('last_order_receipt', JSON.stringify(room.order_receipt)); } catch {}
        }

        // Preserve dish search input text across live sync re-renders
        const prevSearch = bodyEl.querySelector('#sqDishQ');
        if (prevSearch) dishQuery = prevSearch.value;

        if (room.status === 'ordered' && room.order_receipt) {
          const rec = room.order_receipt;
          const splits = Object.entries(rec.per_friend_split || {});
          const dp = rec.delivery_partner || {};
          bodyEl.innerHTML = `
            <div class="receipt" style="padding:14px;">
              <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:6px;">
                <strong style="font-size:16px;">🎉 Squad Order Confirmed!</strong>
                <span class="tag">${esc(rec.order_id)} • SYNCED ON ALL PHONES</span>
              </div>
              <div class="subtle" style="margin-top:4px;">Room: <strong>${esc(rec.room_name)}</strong> (${esc(rec.squad_code)}) • Placed by ${esc(rec.placed_by)}</div>
              <div class="subtle">Deliver to: <strong>${esc(rec.location)}</strong> • Rider: ${esc(dp.name || 'Assigned')} (${esc(dp.vehicle || 'Demo Scooter')})</div>
              <div style="margin-top:10px;padding-top:8px;border-top:1px solid var(--border);">
                <div style="font-size:11.5px;font-weight:700;color:var(--muted);margin-bottom:5px;">PER-FRIEND BILL SPLIT</div>
                <div style="display:flex;flex-wrap:wrap;gap:6px;">
                  ${splits.map(([name, amt]) => `<span class="tag" style="background:var(--surface);color:var(--text);"><strong>${esc(name)}</strong>: ₹${Number(amt).toFixed(2)}</span>`).join('')}
                </div>
              </div>
              <div style="margin-top:10px;padding-top:8px;border-top:1px solid var(--border);">
                ${(rec.items || []).map(it => `<div style="display:flex;justify-content:space-between;font-size:12.5px;padding:3px 0;"><span><strong>${esc(it.added_by_name)}</strong> → ${esc(it.item_name)} × ${it.quantity} (${esc(it.app)})</span><strong>₹${Number(it.total).toFixed(2)}</strong></div>`).join('')}
              </div>
              <div style="display:flex;justify-content:space-between;font-size:17px;font-weight:800;margin-top:10px;color:var(--price);">
                <span>Grand Total</span><span>₹${Number(rec.grand_total).toFixed(2)}</span>
              </div>
              <div class="subtle" style="margin-top:4px;">Preview order • No real payment charged</div>
              <div style="display:flex;gap:8px;margin-top:12px;flex-wrap:wrap;">
                <button type="button" id="sqTrack" class="btn-select" style="flex:1;">📍 Track Together</button>
                <button type="button" id="sqNew" class="btn-cancel" style="flex:1;padding:9px;border-radius:999px;cursor:pointer;">+ New Squad</button>
              </div>
            </div>
          `;
          bodyEl.querySelector('#sqTrack').onclick = () => { closeAll(); if (typeof openOrderTrackingSheet === 'function') openOrderTrackingSheet(rec); };
          bodyEl.querySelector('#sqNew').onclick = () => renderLobby();
          return;
        }

        bodyEl.innerHTML = `
          <div class="order-item" style="border-color:var(--accent-border);">
            <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:6px;">
              <div>
                <strong style="font-size:15px;">${esc(room.room_name)}</strong>
                <span class="tag" style="margin-left:6px;letter-spacing:1.2px;">${esc(room.code)}</span>
              </div>
              <span class="subtle" style="color:#6ee7b7;">● Live Synced</span>
            </div>
            <div style="display:flex;gap:6px;flex-wrap:wrap;margin-top:8px;">
              <button type="button" id="sqCopy" class="btn-cancel" style="padding:6px 11px;border-radius:999px;font-size:11.5px;cursor:pointer;">📋 Copy Invite Link</button>
              <a href="https://wa.me/?text=${encodeURIComponent(waText)}" target="_blank" rel="noopener noreferrer" style="padding:6px 11px;border-radius:999px;font-size:11.5px;font-weight:700;text-decoration:none;background:rgba(16,185,129,0.18);border:1px solid rgba(16,185,129,0.45);color:#6ee7b7;">📲 WhatsApp Invite</a>
              <button type="button" id="sqShare" class="btn-cancel" style="padding:6px 11px;border-radius:999px;font-size:11.5px;cursor:pointer;">↗ Share</button>
              <button type="button" id="sqLobby" class="btn-cancel" style="padding:6px 11px;border-radius:999px;font-size:11.5px;cursor:pointer;margin-left:auto;">← Lobby</button>
            </div>
          </div>

          <div class="order-item">
            <div class="subtle" style="font-weight:700;margin-bottom:6px;">JOINED FRIENDS (${room.members.length}) ${room.all_ready ? '• ✅ ALL READY!' : ''}</div>
            <div style="display:flex;flex-wrap:wrap;gap:6px;">
              ${room.members.map(m => `
                <div style="display:inline-flex;align-items:center;gap:6px;padding:5px 10px;border-radius:999px;background:var(--surface);border:1px solid ${m.ready ? '#10b981' : 'var(--border)'};font-size:12px;">
                  <span style="width:9px;height:9px;border-radius:50%;background:${esc(m.color)};"></span>
                  <strong>${esc(m.name)}${m.is_host ? ' 👑' : ''}</strong>
                  <span class="subtle">${m.ready ? '✅ OK' : '⏳'} • ₹${Number(m.subtotal).toFixed(0)}</span>
                </div>
              `).join('')}
            </div>
          </div>

          <div class="order-item">
            <div style="font-size:12px;font-weight:700;margin-bottom:6px;">Add Your Food From Real Menu</div>
            <div style="display:flex;gap:6px;">
              <input id="sqDishQ" value="${esc(dishQuery)}" placeholder="Search dish (e.g. biryani, dosa, pizza, coffee)..." style="flex:1;margin:0;padding:8px 10px;font-size:12.5px;" />
              <button type="button" id="sqFindBtn" class="btn-select" style="padding:8px 14px;">Search</button>
            </div>
            <div id="sqSearchOut" style="display:flex;flex-direction:column;gap:6px;margin-top:8px;"></div>
          </div>

          <div class="order-item">
            <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px;">
              <strong style="font-size:12.5px;">Shared Squad Basket (${room.item_count} items)</strong>
              <strong style="color:var(--price);font-size:15px;">₹${Number(room.grand_total).toFixed(2)}</strong>
            </div>
            ${room.items.length ? room.items.map(it => `
              <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;padding:7px 0;border-top:1px solid var(--border);font-size:12.5px;">
                <div style="flex:1;min-width:0;">
                  <span style="display:inline-block;width:8px;height:8px;border-radius:50%;background:${esc(it.added_by_color)};margin-right:5px;"></span>
                  <strong>${esc(it.added_by_name)}</strong>: ${esc(it.item_name)} × ${it.quantity}
                  <div class="subtle">${esc(it.restaurant_name)} [${esc(it.app)}] • ₹${Number(it.line_total).toFixed(2)}</div>
                </div>
                ${(it.added_by_id === myId || isHost) ? `<button type="button" data-rm="${esc(it.entry_id)}" class="btn-cancel" style="padding:3px 8px;border-radius:8px;font-size:11px;cursor:pointer;">✕</button>` : ''}
              </div>
            `).join('') : '<div class="subtle">No dishes yet — search above to add yours!</div>'}
          </div>

          <div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center;">
            <button type="button" id="sqReadyBtn" class="${me && me.ready ? 'btn-cancel' : 'btn-yes'}" style="flex:1;min-width:140px;padding:10px;border-radius:999px;font-weight:800;cursor:pointer;">
              ${me && me.ready ? '⏳ Change Selection' : '✅ I\'m OK / Ready!'}
            </button>
            ${isHost ? `
              <button type="button" id="sqOrderBtn" class="btn-select" style="flex:1.2;min-width:170px;padding:10px;font-size:13px;" ${room.items.length ? '' : 'disabled'}>
                Place Squad Order (₹${Number(room.grand_total).toFixed(0)})
              </button>
            ` : `<span class="subtle" style="flex:1;text-align:center;">Waiting for Host <strong>${esc(room.host_name)}</strong> to confirm &amp; order...</span>`}
          </div>
          <div id="sqRoomErr" class="err"></div>
        `;

        bodyEl.querySelector('#sqCopy').onclick = () => {
          navigator.clipboard?.writeText(link).catch(() => {});
          if (typeof showToast === 'function') showToast('📋 Invite link copied! Send to friends.');
        };
        bodyEl.querySelector('#sqShare').onclick = () => {
          if (navigator.share) navigator.share({ title: `AI.ORDER SquadCart (${room.code})`, text: waText, url: link }).catch(() => {});
          else { navigator.clipboard?.writeText(link).catch(() => {}); if (typeof showToast === 'function') showToast('Link copied!'); }
        };
        bodyEl.querySelector('#sqLobby').onclick = () => renderLobby();

        bodyEl.querySelector('#sqFindBtn').onclick = async () => {
          const q = bodyEl.querySelector('#sqDishQ').value.trim();
          const out = bodyEl.querySelector('#sqSearchOut');
          if (!q) return;
          out.innerHTML = '<div class="subtle">Searching live menu...</div>';
          const res = await fetch(`/menu?q=${encodeURIComponent(q)}`);
          const data = await res.json();
          const hits = (data.items || []).slice(0, 5);
          if (!hits.length) { out.innerHTML = '<div class="subtle">No matching dishes found.</div>'; return; }
          out.innerHTML = hits.map((h, i) => `
            <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;padding:7px 9px;border-radius:10px;background:var(--surface);font-size:12.5px;">
              <div><strong>${esc(h.item_name)}</strong><div class="subtle">${esc(h.restaurant_name)} [${esc(h.app)}] • ₹${h.price}</div></div>
              <button type="button" data-add="${i}" class="btn-select" style="padding:5px 11px;font-size:11px;">+ Add</button>
            </div>
          `).join('');
          out.querySelectorAll('[data-add]').forEach(btn => {
            btn.onclick = async () => {
              const item = hits[Number(btn.dataset.add)];
              const r = await fetch(`/squad/${encodeURIComponent(code)}/items`, {
                method: 'POST', headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                  member_id: myId,
                  member_name: getMemberName() || 'Friend',
                  restaurant_name: item.restaurant_name,
                  app: item.app,
                  item_name: item.item_name,
                  quantity: 1,
                }),
              });
              const updated = await r.json();
              if (r.ok) renderRoom(updated);
              else bodyEl.querySelector('#sqRoomErr').textContent = updated.detail || 'Could not add item.';
            };
          });
        };

        bodyEl.querySelectorAll('[data-rm]').forEach(btn => {
          btn.onclick = async () => {
            const r = await fetch(`/squad/${encodeURIComponent(code)}/items/remove`, {
              method: 'POST', headers: { 'Content-Type': 'application/json' },
              body: JSON.stringify({ entry_id: btn.dataset.rm, member_id: myId }),
            });
            const updated = await r.json();
            if (r.ok) renderRoom(updated);
          };
        });

        bodyEl.querySelector('#sqReadyBtn').onclick = async () => {
          const nextReady = !(me && me.ready);
          const r = await fetch(`/squad/${encodeURIComponent(code)}/ready`, {
            method: 'POST', headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ member_id: myId, ready: nextReady }),
          });
          const updated = await r.json();
          if (r.ok) renderRoom(updated);
        };

        const ordBtn = bodyEl.querySelector('#sqOrderBtn');
        if (ordBtn) {
          ordBtn.onclick = async () => {
            const ok = window.confirm(`Confirm Squad Order for ${room.members.length} friend(s)?\nGrand Total: ₹${Number(room.grand_total).toFixed(2)}\n(Preview mode — no real payment.)`);
            if (!ok) return;
            const r = await fetch(`/squad/${encodeURIComponent(code)}/order`, {
              method: 'POST', headers: { 'Content-Type': 'application/json' },
              body: JSON.stringify({ host_id: myId, location: room.location || localStorage.getItem('saved_location') || 'Bengaluru', confirmation: 'Yes' }),
            });
            const updated = await r.json();
            if (r.ok) {
              renderRoom(updated);
              if (typeof showToast === 'function') showToast('🎉 Squad Order Confirmed on all phones!');
            } else bodyEl.querySelector('#sqRoomErr').textContent = updated.detail || 'Could not place order.';
          };
        }
      }

      // 1. Initial load
      if (initialData) renderRoom(initialData);
      else fetch(`/squad/${encodeURIComponent(code)}`).then(r => r.json()).then(d => {
        if (d.code) renderRoom(d); else renderLobby();
      }).catch(() => renderLobby());

      // 2. Real-time SSE live stream to ALL connected phones
      try {
        activeSse = new EventSource(`/squad/${encodeURIComponent(code)}/events`);
        activeSse.onmessage = (ev) => {
          try {
            const data = JSON.parse(ev.data);
            // Don't interrupt user typing in dish search box
            const active = document.activeElement;
            if (active && active.id === 'sqDishQ' && data.status === currentRoom?.status && data.items?.length === currentRoom?.items?.length && data.members?.length === currentRoom?.members?.length) return;
            renderRoom(data);
          } catch {}
        };
      } catch {}

      // 3. Fallback polling every 3s for mobile networks that buffer SSE
      activePoll = setInterval(async () => {
        if (!bodyEl.isConnected) { stopSync(); return; }
        const active = document.activeElement;
        if (active && active.id === 'sqDishQ') return;
        try {
          const r = await fetch(`/squad/${encodeURIComponent(code)}`);
          if (!r.ok) return;
          const d = await r.json();
          if (currentRoom && d.updated_at !== currentRoom.updated_at) renderRoom(d);
        } catch {}
      }, 3000);
    }

    if (cleanInit) {
      const n = getMemberName();
      if (n) {
        fetch(`/squad/${encodeURIComponent(cleanInit)}/join`, {
          method: 'POST', headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ member_name: n, member_id: getMemberId() }),
        }).then(r => r.json()).then(d => {
          if (d.code) enterRoom(d.code, d); else renderLobby();
        }).catch(() => renderLobby());
      } else {
        renderLobby();
      }
    } else {
      renderLobby();
    }
  };

  // Auto-run on page load: sync Login badge + auto-open invite link (?squad=CODE)!
  document.addEventListener('DOMContentLoaded', () => {
    syncAuthBadge();
    try {
      const code = new URLSearchParams(window.location.search).get('squad');
      if (code) setTimeout(() => window.openSquadCart(code), 350);
    } catch {}
  });
})();
