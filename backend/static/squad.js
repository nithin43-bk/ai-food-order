/*
 * AI.ORDER — Secure User Login & SquadCart Live v2
 * Fixes all previous sync/UI bugs and adds:
 *   - Targeted live DOM updates (NEVER wipes search results or typing focus!)
 *   - Live − / + quantity buttons + cooking/spice note on every dish
 *   - Live Squad Mini-Chat across ALL friends' phones
 *   - Live Restaurant Poll with real-time animated vote bars
 *   - Quick Popular Dishes strip for 1-tap adding
 *   - Ready Progress Bar (e.g. 2/3 Friends OK!)
 *   - Host live Delivery Location editor
 *   - 1-Tap Copy Split Bill for WhatsApp settlement
 *   - Clean invite banner when opening ?squad=CODE without a saved name
 *   - Subtle audio/toast ping on live friend updates & SSE health indicator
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
      if (u) {
        hdr.style.background = 'var(--accent-soft)';
        hdr.style.borderColor = 'var(--accent-border)';
        hdr.style.color = 'var(--price)';
        hdr.style.fontWeight = '800';
        hdr.style.fontSize = '13px';
      } else {
        hdr.style.background = '';
        hdr.style.borderColor = '';
        hdr.style.color = '';
      }
    }
    if (drw && !drw.classList.contains('drw-account-btn')) {
      drw.textContent = u ? `👤 ${u.name} (Account / Logout)` : '👤 Login / Create Account';
    }
    if (typeof window.syncDrawerFooter === 'function') window.syncDrawerFooter();
  }

  function clearSquadQueryParam() {
    try {
      const url = new URL(window.location.href);
      if (url.searchParams.has('squad')) {
        url.searchParams.delete('squad');
        window.history.replaceState({}, '', url.pathname + url.search);
      }
    } catch {}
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
      } catch { errEl.textContent = 'Network error — please try again.'; }
    };
  };

  // ==================== SQUADCART LIVE v2 ====================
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
      <div class="sheet" style="max-width:780px;width:96vw;max-height:92dvh;display:flex;flex-direction:column;border-radius:22px;border:1px solid var(--border-strong);">
        <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;">
          <div>
            <h2 style="margin:0;">🤝 SquadCart Live</h2>
            <div class="subtle">Group Order • Live Chat • Restaurant Poll • Instant Bill Split across ALL phones</div>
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
      clearSquadQueryParam();
      const myName = getMemberName();
      const myLoc = localStorage.getItem('saved_location') || 'Bengaluru';
      let myRooms = [];
      try {
        const rr = await fetch(`/squad/my?member_id=${encodeURIComponent(getMemberId())}`);
        myRooms = (await rr.json()).rooms || [];
      } catch {}

      bodyEl.innerHTML = `
        ${cleanInit ? `<div class="warn" style="border-color:rgba(16,185,129,0.5);background:rgba(16,185,129,0.14);color:#6ee7b7;">🎉 You're invited to Squad Room <strong>${esc(cleanInit)}</strong>! Enter your name below and tap <strong>Join Squad Room</strong>.</div>` : ''}
        <div class="order-item" style="display:grid;gap:8px;">
          <strong style="font-size:13.5px;">1️⃣ Your Name (shown to all friends)</strong>
          <input id="sqMyName" value="${esc(myName)}" placeholder="Enter your name (e.g. Nithin, Priya)" style="margin:0;" />
        </div>
        <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:10px;">
          <div class="card" style="padding:13px;display:flex;flex-direction:column;gap:8px;">
            <strong style="font-size:14px;color:var(--price);">Start New Squad Order</strong>
            <input id="sqRoomTitle" value="Friends Feast" placeholder="Room Name" style="margin:0;padding:8px 10px;font-size:12.5px;" />
            <input id="sqLoc" value="${esc(myLoc)}" placeholder="Delivery Location" style="margin:0;padding:8px 10px;font-size:12.5px;" />
            <button type="button" id="sqCreateBtn" class="btn-yes" style="padding:9px;border-radius:999px;font-weight:700;cursor:pointer;">+ Create &amp; Get Invite Link</button>
          </div>
          <div class="card" style="padding:13px;display:flex;flex-direction:column;gap:8px;">
            <strong style="font-size:14px;color:#6ee7b7;">Join Friend's Code / Link</strong>
            <input id="sqJoinCode" value="${esc(cleanInit)}" placeholder="6-char Code (e.g. A7K9P2)" style="margin:0;padding:8px 10px;font-size:13px;text-transform:uppercase;letter-spacing:2px;font-weight:700;" />
            <div class="subtle">Friends can also open your WhatsApp invite link directly!</div>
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

      const nameInput = bodyEl.querySelector('#sqMyName');
      if (cleanInit && !myName && nameInput) nameInput.focus();

      const ensureName = () => {
        const n = nameInput.value.trim();
        if (!n) {
          bodyEl.querySelector('#sqErr').textContent = 'Please enter your name first!';
          nameInput.focus();
          return null;
        }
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
      let currentRoom = null;
      let activeTab = 'basket'; // basket | chat | poll
      let mounted = false;

      function mountShell(room) {
        const link = inviteUrl(room.code);
        const waText = `Join my AI.ORDER SquadCart "${room.room_name}" and add your food! Code: ${room.code}\n${link}`;
        bodyEl.innerHTML = `
          <div id="sqReceiptMount"></div>
          <div id="sqLiveWrap" style="display:flex;flex-direction:column;gap:10px;">
            <div class="order-item" style="border-color:var(--accent-border);">
              <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:6px;">
                <div>
                  <strong id="sqTitleTxt" style="font-size:15px;">${esc(room.room_name)}</strong>
                  <span class="tag" style="margin-left:6px;letter-spacing:1.2px;">${esc(room.code)}</span>
                </div>
                <span id="sqSyncBadge" class="subtle" style="color:#6ee7b7;font-weight:700;">● Live Synced</span>
              </div>
              <div style="display:flex;gap:6px;flex-wrap:wrap;margin-top:8px;">
                <button type="button" id="sqCopy" class="btn-cancel" style="padding:5px 11px;border-radius:999px;font-size:11.5px;cursor:pointer;">📋 Copy Link</button>
                <a href="https://wa.me/?text=${encodeURIComponent(waText)}" target="_blank" rel="noopener noreferrer" style="padding:5px 11px;border-radius:999px;font-size:11.5px;font-weight:700;text-decoration:none;background:rgba(16,185,129,0.18);border:1px solid rgba(16,185,129,0.45);color:#6ee7b7;">📲 WhatsApp Invite</a>
                <button type="button" id="sqShare" class="btn-cancel" style="padding:5px 11px;border-radius:999px;font-size:11.5px;cursor:pointer;">↗ Share</button>
                <button type="button" id="sqLobby" class="btn-cancel" style="padding:5px 11px;border-radius:999px;font-size:11.5px;cursor:pointer;margin-left:auto;">← Lobby</button>
              </div>
            </div>

            <div id="sqMembersBox" class="order-item"></div>

            <div style="display:flex;gap:6px;">
              <button type="button" data-sqtab="basket" class="btn-yes" style="flex:1;padding:7px;border-radius:999px;font-size:12px;font-weight:700;cursor:pointer;">🛒 Food Basket</button>
              <button type="button" data-sqtab="chat" class="btn-cancel" style="flex:1;padding:7px;border-radius:999px;font-size:12px;font-weight:700;cursor:pointer;">💬 Live Chat</button>
              <button type="button" data-sqtab="poll" class="btn-cancel" style="flex:1;padding:7px;border-radius:999px;font-size:12px;font-weight:700;cursor:pointer;">🗳️ Vote Poll</button>
            </div>

            <div id="sqTabBasket" style="display:flex;flex-direction:column;gap:10px;">
              <div class="order-item">
                <div style="font-size:12px;font-weight:700;margin-bottom:6px;">Quick Add or Search Menu</div>
                <div style="display:flex;gap:5px;flex-wrap:wrap;margin-bottom:7px;">
                  ${['Chicken Biryani', 'Masala Dosa', 'Ragi Mudde', 'Margherita Pizza', 'Cold Coffee', 'Filter Coffee'].map(d =>
                    `<button type="button" data-quick="${d}" class="tag" style="cursor:pointer;background:var(--surface);color:var(--text);">${d}</button>`
                  ).join('')}
                </div>
                <div style="display:flex;gap:6px;flex-wrap:wrap;">
                  <input id="sqDishQ" placeholder="Search any dish (biryani, dosa, burger...)" style="flex:2;min-width:150px;margin:0;padding:8px 10px;font-size:12.5px;" />
                  <input id="sqDishNote" placeholder="Note (e.g. spicy)" style="flex:1;min-width:100px;margin:0;padding:8px 10px;font-size:12px;" />
                  <button type="button" id="sqFindBtn" class="btn-select" style="padding:8px 14px;">Search</button>
                </div>
                <div id="sqSearchOut" style="display:flex;flex-direction:column;gap:6px;margin-top:8px;"></div>
              </div>
              <div id="sqBasketBox" class="order-item"></div>
            </div>

            <div id="sqTabChat" style="display:none;flex-direction:column;gap:8px;">
              <div id="sqChatLog" class="order-item" style="max-height:210px;overflow-y:auto;display:flex;flex-direction:column;gap:6px;"></div>
              <div style="display:flex;gap:6px;">
                <input id="sqChatIn" placeholder="Message friends (e.g. 'Add extra chutney!')" style="flex:1;margin:0;padding:9px 11px;font-size:12.5px;" />
                <button type="button" id="sqChatSend" class="btn-select" style="padding:8px 15px;">Send</button>
              </div>
            </div>

            <div id="sqTabPoll" style="display:none;flex-direction:column;gap:8px;">
              <div id="sqPollBox" class="order-item"></div>
              <div class="order-item" style="display:grid;gap:6px;">
                <strong style="font-size:12px;">Start New Poll</strong>
                <input id="sqPollQ" value="Where should we order from?" style="margin:0;padding:7px 10px;font-size:12px;" />
                <input id="sqPollOpts" value="Meghana Foods, Karnataka Mane Oota, Brew & Bites Kitchen" placeholder="Comma-separated options" style="margin:0;padding:7px 10px;font-size:12px;" />
                <button type="button" id="sqPollCreate" class="btn-yes" style="padding:8px;border-radius:999px;font-size:12px;font-weight:700;cursor:pointer;">Launch Poll to All Friends</button>
              </div>
            </div>

            <div id="sqFooterBox"></div>
            <div id="sqRoomErr" class="err"></div>
          </div>
        `;

        // Static shell bindings (bound once — NEVER wiped on SSE update!)
        bodyEl.querySelector('#sqCopy').onclick = () => {
          navigator.clipboard?.writeText(link).catch(() => {});
          if (typeof showToast === 'function') showToast('📋 Invite link copied!');
        };
        bodyEl.querySelector('#sqShare').onclick = () => {
          if (navigator.share) navigator.share({ title: `AI.ORDER SquadCart (${room.code})`, text: waText, url: link }).catch(() => {});
          else { navigator.clipboard?.writeText(link).catch(() => {}); if (typeof showToast === 'function') showToast('Link copied!'); }
        };
        bodyEl.querySelector('#sqLobby').onclick = () => renderLobby();

        bodyEl.querySelectorAll('[data-sqtab]').forEach(btn => {
          btn.onclick = () => {
            activeTab = btn.dataset.sqtab;
            bodyEl.querySelectorAll('[data-sqtab]').forEach(b => { b.className = b.dataset.sqtab === activeTab ? 'btn-yes' : 'btn-cancel'; });
            bodyEl.querySelector('#sqTabBasket').style.display = activeTab === 'basket' ? 'flex' : 'none';
            bodyEl.querySelector('#sqTabChat').style.display = activeTab === 'chat' ? 'flex' : 'none';
            bodyEl.querySelector('#sqTabPoll').style.display = activeTab === 'poll' ? 'flex' : 'none';
          };
        });

        async function runMenuSearch(queryText) {
          const out = bodyEl.querySelector('#sqSearchOut');
          const errEl = bodyEl.querySelector('#sqRoomErr');
          errEl.textContent = '';
          if (!queryText) return;
          out.innerHTML = '<div class="subtle">Searching live menu...</div>';
          const res = await fetch(`/menu?q=${encodeURIComponent(queryText)}`);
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
              const note = (bodyEl.querySelector('#sqDishNote')?.value || '').trim();
              const r = await fetch(`/squad/${encodeURIComponent(code)}/items`, {
                method: 'POST', headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                  member_id: myId, member_name: getMemberName() || 'Friend',
                  restaurant_name: item.restaurant_name, app: item.app, item_name: item.item_name, quantity: 1, note,
                }),
              });
              const updated = await r.json();
              if (r.ok) {
                if (bodyEl.querySelector('#sqDishNote')) bodyEl.querySelector('#sqDishNote').value = '';
                updateDynamic(updated);
                if (typeof showToast === 'function') showToast(`+ Added ${item.item_name}!`);
              } else errEl.textContent = updated.detail || 'Could not add item.';
            };
          });
        }

        bodyEl.querySelector('#sqFindBtn').onclick = () => runMenuSearch(bodyEl.querySelector('#sqDishQ').value.trim());
        bodyEl.querySelector('#sqDishQ').onkeydown = (e) => { if (e.key === 'Enter') runMenuSearch(e.target.value.trim()); };
        bodyEl.querySelectorAll('[data-quick]').forEach(q => q.onclick = () => {
          bodyEl.querySelector('#sqDishQ').value = q.dataset.quick;
          runMenuSearch(q.dataset.quick);
        });

        async function sendChat() {
          const inp = bodyEl.querySelector('#sqChatIn');
          const txt = inp.value.trim();
          if (!txt) return;
          inp.value = '';
          const r = await fetch(`/squad/${encodeURIComponent(code)}/chat`, {
            method: 'POST', headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ member_id: myId, member_name: getMemberName() || 'Friend', text: txt }),
          });
          if (r.ok) updateDynamic(await r.json());
        }
        bodyEl.querySelector('#sqChatSend').onclick = sendChat;
        bodyEl.querySelector('#sqChatIn').onkeydown = (e) => { if (e.key === 'Enter') sendChat(); };

        bodyEl.querySelector('#sqPollCreate').onclick = async () => {
          const q = bodyEl.querySelector('#sqPollQ').value.trim();
          const opts = bodyEl.querySelector('#sqPollOpts').value.split(',').map(x => x.trim()).filter(Boolean);
          const r = await fetch(`/squad/${encodeURIComponent(code)}/poll`, {
            method: 'POST', headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ creator_name: getMemberName() || 'Friend', question: q, options: opts }),
          });
          const d = await r.json();
          if (r.ok) updateDynamic(d);
          else bodyEl.querySelector('#sqRoomErr').textContent = d.detail || 'Need at least 2 poll options.';
        };

        mounted = true;
      }

      function updateDynamic(room) {
        if (!room || !bodyEl.isConnected) return;
        const prevCount = currentRoom ? (currentRoom.messages || []).length : 0;
        const prevStatus = currentRoom ? currentRoom.status : room.status;
        currentRoom = room;
        if (!mounted) mountShell(room);

        // Toast alert for live events from other friends
        if (prevCount && (room.messages || []).length > prevCount && room.status === 'open') {
          const lastMsg = room.messages[room.messages.length - 1];
          if (lastMsg && lastMsg.sender_id !== myId && typeof showToast === 'function') {
            showToast(`💬 ${lastMsg.sender_name}: ${lastMsg.text.slice(0, 40)}`);
          }
        }
        if (prevStatus === 'open' && room.status === 'ordered' && typeof showToast === 'function') {
          showToast('🎉 Squad Order Confirmed on ALL phones!');
        }

        const isHost = room.host_id === myId;
        const me = (room.members || []).find(m => m.member_id === myId);
        const recMount = bodyEl.querySelector('#sqReceiptMount');
        const liveWrap = bodyEl.querySelector('#sqLiveWrap');

        if (room.status === 'ordered' && room.order_receipt) {
          const rec = room.order_receipt;
          try { localStorage.setItem('last_order_receipt', JSON.stringify(rec)); } catch {}
          const splits = Object.entries(rec.per_friend_split || {});
          const dp = rec.delivery_partner || {};
          const copySplitText = `AI.ORDER SquadCart Bill (${rec.order_id})\nRoom: ${rec.room_name}\n` +
            splits.map(([n, a]) => `• ${n}: ₹${Number(a).toFixed(2)}`).join('\n') +
            `\nTotal: ₹${Number(rec.grand_total).toFixed(2)}`;

          liveWrap.style.display = 'none';
          recMount.innerHTML = `
            <div class="receipt" style="padding:14px;">
              <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:6px;">
                <strong style="font-size:16px;">🎉 Squad Order Confirmed!</strong>
                <span class="tag">${esc(rec.order_id)} • ALL PHONES SYNCED</span>
              </div>
              <div class="subtle" style="margin-top:4px;">Room: <strong>${esc(rec.room_name)}</strong> (${esc(rec.squad_code)}) • Placed by ${esc(rec.placed_by)}</div>
              <div class="subtle">Deliver to: <strong>${esc(rec.location)}</strong> • Rider: ${esc(dp.name || 'Assigned')} (${esc(dp.vehicle || 'EV Scooter')})</div>
              <div style="margin-top:10px;padding-top:8px;border-top:1px solid var(--border);">
                <div style="font-size:11px;font-weight:700;color:var(--muted);margin-bottom:5px;">PER-FRIEND BILL SPLIT</div>
                <div style="display:flex;flex-wrap:wrap;gap:6px;">
                  ${splits.map(([n, a]) => `<span class="tag" style="background:var(--surface);color:var(--text);"><strong>${esc(n)}</strong>: ₹${Number(a).toFixed(2)}</span>`).join('')}
                </div>
              </div>
              <div style="margin-top:10px;padding-top:8px;border-top:1px solid var(--border);">
                ${(rec.items || []).map(it => `<div style="display:flex;justify-content:space-between;font-size:12.5px;padding:3px 0;"><span><strong>${esc(it.added_by_name)}</strong> → ${esc(it.item_name)} × ${it.quantity}${it.note ? ` <span class="subtle">(${esc(it.note)})</span>` : ''}</span><strong>₹${Number(it.total).toFixed(2)}</strong></div>`).join('')}
              </div>
              <div style="display:flex;justify-content:space-between;font-size:17px;font-weight:800;margin-top:10px;color:var(--price);">
                <span>Grand Total</span><span>₹${Number(rec.grand_total).toFixed(2)}</span>
              </div>
              <div class="subtle" style="margin-top:4px;">Preview order • No real payment charged</div>
              <div style="display:flex;gap:6px;margin-top:12px;flex-wrap:wrap;">
                <button type="button" id="sqTrack" class="btn-select" style="flex:1;min-width:120px;">📍 Track Together</button>
                <button type="button" id="sqCopySplit" class="btn-cancel" style="flex:1;min-width:120px;padding:8px;border-radius:999px;cursor:pointer;">📋 Copy Bill Split</button>
                <button type="button" id="sqNew" class="btn-cancel" style="flex:1;min-width:100px;padding:8px;border-radius:999px;cursor:pointer;">+ New Squad</button>
              </div>
            </div>
          `;
          recMount.querySelector('#sqTrack').onclick = () => { closeAll(); if (typeof openOrderTrackingSheet === 'function') openOrderTrackingSheet(rec); };
          recMount.querySelector('#sqCopySplit').onclick = () => {
            navigator.clipboard?.writeText(copySplitText).catch(() => {});
            if (typeof showToast === 'function') showToast('📋 Split bill copied for WhatsApp!');
          };
          recMount.querySelector('#sqNew').onclick = () => renderLobby();
          return;
        }

        recMount.innerHTML = '';
        liveWrap.style.display = 'flex';

        // Members + Ready progress bar
        const readyPct = room.members.length ? Math.round((room.ready_count || 0) * 100 / room.members.length) : 0;
        bodyEl.querySelector('#sqMembersBox').innerHTML = `
          <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:5px;">
            <span class="subtle" style="font-weight:700;">FRIENDS (${room.members.length}) • ${room.ready_count || 0}/${room.members.length} READY</span>
            <span class="subtle">${room.all_ready ? '✅ Everyone OK!' : 'Waiting for friends...'}</span>
          </div>
          <div style="height:5px;border-radius:999px;background:var(--surface);overflow:hidden;margin-bottom:7px;">
            <div style="width:${readyPct}%;height:100%;background:var(--brand-violet, #5B20B6);border-radius:999px;transition:width .35s cubic-bezier(0.22,1,0.36,1);"></div>
          </div>
          <div style="display:flex;flex-wrap:wrap;gap:6px;">
            ${room.members.map(m => `
              <div style="display:inline-flex;align-items:center;gap:6px;padding:4px 10px;border-radius:999px;background:var(--surface);border:1px solid ${m.ready ? '#10b981' : 'var(--border)'};font-size:12px;">
                <span style="width:8px;height:8px;border-radius:50%;background:${esc(m.color)};"></span>
                <strong>${esc(m.name)}${m.is_host ? ' 👑' : ''}</strong>
                <span class="subtle">${m.ready ? '✅' : '⏳'} ₹${Number(m.subtotal).toFixed(0)}</span>
              </div>
            `).join('')}
          </div>
        `;

        // Basket items with − / + qty controls
        bodyEl.querySelector('#sqBasketBox').innerHTML = `
          <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px;flex-wrap:wrap;gap:6px;">
            <strong style="font-size:12.5px;">Shared Basket (${room.item_count} items • ${room.restaurant_count || 0} hotel${room.restaurant_count === 1 ? '' : 's'})</strong>
            <strong style="color:var(--price);font-size:15px;">₹${Number(room.grand_total).toFixed(2)}</strong>
          </div>
          ${room.items.length ? room.items.map(it => `
            <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;padding:7px 0;border-top:1px solid var(--border);font-size:12.5px;">
              <div style="flex:1;min-width:0;">
                <span style="display:inline-block;width:8px;height:8px;border-radius:50%;background:${esc(it.added_by_color)};margin-right:5px;"></span>
                <strong>${esc(it.added_by_name)}</strong>: ${esc(it.item_name)}${it.note ? ` <span class="tag" style="font-size:10px;">${esc(it.note)}</span>` : ''}
                <div class="subtle">${esc(it.restaurant_name)} [${esc(it.app)}] • ₹${Number(it.line_total).toFixed(2)}</div>
              </div>
              ${(it.added_by_id === myId || isHost) ? `
                <div style="display:flex;align-items:center;gap:4px;">
                  <button type="button" data-q="${esc(it.entry_id)}|-1" class="icon-btn" style="width:26px;height:26px;border:1px solid var(--border);font-size:14px;">−</button>
                  <span style="min-width:18px;text-align:center;font-weight:700;">${it.quantity}</span>
                  <button type="button" data-q="${esc(it.entry_id)}|1" class="icon-btn" style="width:26px;height:26px;border:1px solid var(--border);font-size:14px;">+</button>
                </div>
              ` : `<span class="tag">×${it.quantity}</span>`}
            </div>
          `).join('') : '<div class="subtle">No dishes yet — tap a quick dish or search above!</div>'}
        `;
        bodyEl.querySelectorAll('[data-q]').forEach(btn => {
          btn.onclick = async () => {
            const [eid, dlt] = btn.dataset.q.split('|');
            const r = await fetch(`/squad/${encodeURIComponent(code)}/items/qty`, {
              method: 'POST', headers: { 'Content-Type': 'application/json' },
              body: JSON.stringify({ entry_id: eid, member_id: myId, delta: Number(dlt) }),
            });
            if (r.ok) updateDynamic(await r.json());
          };
        });

        // Chat tab count badge & log
        const msgs = room.messages || [];
        const chatTabBtn = bodyEl.querySelector('[data-sqtab="chat"]');
        if (chatTabBtn) chatTabBtn.textContent = `💬 Chat (${msgs.length})`;
        const chatLog = bodyEl.querySelector('#sqChatLog');
        chatLog.innerHTML = msgs.map(m => `
          <div style="font-size:12px;">
            <strong style="color:${esc(m.color || 'var(--accent-link)')};">${esc(m.sender_name)}</strong>
            <span class="subtle" style="font-size:10px;margin-left:4px;">${esc(m.time)}</span>
            <div>${esc(m.text)}</div>
          </div>
        `).join('');
        chatLog.scrollTop = chatLog.scrollHeight;

        // Poll tab
        const pollBox = bodyEl.querySelector('#sqPollBox');
        if (room.poll && Array.isArray(room.poll.options)) {
          const totalVotes = room.poll.options.reduce((s, o) => s + (o.votes || []).length, 0);
          pollBox.innerHTML = `
            <strong style="font-size:13px;">🗳️ ${esc(room.poll.question)}</strong>
            <div class="subtle" style="margin-bottom:8px;">Started by ${esc(room.poll.created_by)} • ${totalVotes} vote(s)</div>
            <div style="display:flex;flex-direction:column;gap:7px;">
              ${room.poll.options.map((opt, idx) => {
                const vc = (opt.votes || []).length;
                const pct = totalVotes ? Math.round((vc * 100) / totalVotes) : 0;
                const voted = (opt.votes || []).includes(myId);
                return `
                  <button type="button" data-vote="${idx}" style="text-align:left;padding:8px 10px;border-radius:10px;border:1px solid ${voted ? 'var(--accent)' : 'var(--border)'};background:var(--surface);color:var(--text);cursor:pointer;">
                    <div style="display:flex;justify-content:space-between;font-size:12.5px;"><strong>${voted ? '✓ ' : ''}${esc(opt.label)}</strong><span>${vc} (${pct}%)</span></div>
                    <div style="height:5px;border-radius:999px;background:rgba(255,255,255,0.08);margin-top:5px;overflow:hidden;"><div style="width:${pct}%;height:100%;background:linear-gradient(90deg,var(--accent),var(--accent-end));"></div></div>
                  </button>
                `;
              }).join('')}
            </div>
          `;
          pollBox.querySelectorAll('[data-vote]').forEach(vb => {
            vb.onclick = async () => {
              const r = await fetch(`/squad/${encodeURIComponent(code)}/poll/vote`, {
                method: 'POST', headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ member_id: myId, option_index: Number(vb.dataset.vote) }),
              });
              if (r.ok) updateDynamic(await r.json());
            };
          });
        } else {
          pollBox.innerHTML = '<div class="subtle">No active vote yet — launch a restaurant poll below!</div>';
        }

        // Footer: Location + Ready + Host Checkout
        bodyEl.querySelector('#sqFooterBox').innerHTML = `
          <div style="display:flex;align-items:center;justify-content:space-between;gap:8px;margin-bottom:8px;font-size:12px;">
            <span class="subtle">📍 Delivering to: <strong style="color:var(--text);">${esc(room.location)}</strong></span>
            ${isHost ? `<button type="button" id="sqEditLoc" class="btn-cancel" style="padding:3px 9px;border-radius:999px;font-size:11px;cursor:pointer;">Edit</button>` : ''}
          </div>
          <div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center;">
            <button type="button" id="sqReadyBtn" class="${me && me.ready ? 'btn-cancel' : 'btn-yes'}" style="flex:1;min-width:140px;padding:10px;border-radius:999px;font-weight:800;cursor:pointer;">
              ${me && me.ready ? '⏳ Change Food' : '✅ I\'m OK / Ready!'}
            </button>
            ${isHost ? `
              <button type="button" id="sqOrderBtn" class="btn-select" style="flex:1.2;min-width:170px;padding:10px;font-size:13px;" ${room.items.length ? '' : 'disabled'}>
                Place Squad Order (₹${Number(room.grand_total).toFixed(0)})
              </button>
            ` : `<span class="subtle" style="flex:1;text-align:center;">Waiting for Host <strong>${esc(room.host_name)}</strong> to confirm...</span>`}
          </div>
        `;

        const elBtn = bodyEl.querySelector('#sqEditLoc');
        if (elBtn) {
          elBtn.onclick = async () => {
            const nextLoc = window.prompt('Update Squad delivery address:', room.location);
            if (!nextLoc || !nextLoc.trim()) return;
            const r = await fetch(`/squad/${encodeURIComponent(code)}/location`, {
              method: 'POST', headers: { 'Content-Type': 'application/json' },
              body: JSON.stringify({ host_id: myId, location: nextLoc.trim() }),
            });
            if (r.ok) updateDynamic(await r.json());
          };
        }

        bodyEl.querySelector('#sqReadyBtn').onclick = async () => {
          const r = await fetch(`/squad/${encodeURIComponent(code)}/ready`, {
            method: 'POST', headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ member_id: myId, ready: !(me && me.ready) }),
          });
          if (r.ok) updateDynamic(await r.json());
        };

        const ordBtn = bodyEl.querySelector('#sqOrderBtn');
        if (ordBtn) {
          ordBtn.onclick = async () => {
            const ok = window.confirm(`Confirm Squad Order for ${room.members.length} friend(s)?\nTotal: ₹${Number(room.grand_total).toFixed(2)}\n(Preview mode — no real payment.)`);
            if (!ok) return;
            const r = await fetch(`/squad/${encodeURIComponent(code)}/order`, {
              method: 'POST', headers: { 'Content-Type': 'application/json' },
              body: JSON.stringify({ host_id: myId, location: room.location || localStorage.getItem('saved_location') || 'Bengaluru', confirmation: 'Yes' }),
            });
            const updated = await r.json();
            if (r.ok) updateDynamic(updated);
            else bodyEl.querySelector('#sqRoomErr').textContent = updated.detail || 'Could not place order.';
          };
        }
      }

      if (initialData) updateDynamic(initialData);
      else fetch(`/squad/${encodeURIComponent(code)}`).then(r => r.json()).then(d => {
        if (d.code) updateDynamic(d); else renderLobby();
      }).catch(() => renderLobby());

      // Live SSE stream with status indicator
      try {
        activeSse = new EventSource(`/squad/${encodeURIComponent(code)}/events`);
        activeSse.onopen = () => {
          const b = bodyEl.querySelector('#sqSyncBadge');
          if (b) { b.textContent = '● Live Synced'; b.style.color = '#6ee7b7'; }
        };
        activeSse.onerror = () => {
          const b = bodyEl.querySelector('#sqSyncBadge');
          if (b) { b.textContent = '↻ Polling Live'; b.style.color = '#fde68a'; }
        };
        activeSse.onmessage = (ev) => {
          try { updateDynamic(JSON.parse(ev.data)); } catch {}
        };
      } catch {}

      // Fallback polling every 3s for mobile networks that buffer SSE
      activePoll = setInterval(async () => {
        if (!bodyEl.isConnected) { stopSync(); return; }
        try {
          const r = await fetch(`/squad/${encodeURIComponent(code)}`);
          if (!r.ok) return;
          const d = await r.json();
          if (currentRoom && (d.updated_at !== currentRoom.updated_at || d.status !== currentRoom.status)) updateDynamic(d);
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

  document.addEventListener('DOMContentLoaded', () => {
    syncAuthBadge();
    try {
      const code = new URLSearchParams(window.location.search).get('squad');
      if (code) setTimeout(() => window.openSquadCart(code), 350);
    } catch {}
  });
})();
