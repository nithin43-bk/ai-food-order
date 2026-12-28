/**
 * AI.ORDER — Full-App Hands-Free Voice Control Engine (v12)
 * Handles instant client-side voice control across every screen:
 *   - Scroll down / up / top / bottom inside any open screen or chat
 *   - Back / close / exit / home (closes Pro screens, Cart, Sheet, Drawer, Studio, Siri)
 *   - Instant theme switching (Dark Violet, White Violet, Gold, Dark Gold, Blue, ChatGPT Dark)
 *   - Hands-free confirm / cancel on Cart & Order Confirmation sheets
 *   - Add 1st / 2nd / 3rd visible item on Full Menu, Deals, or Search
 *   - Veg toggle, GPS Auto Detect, Simulated Rider Call, Checkout
 *   - Offline-ready direct navigation to every single screen in AI.ORDER
 */
(function () {
  function stripWake(text) {
    return String(text || '')
      .replace(/^(?:(?:hello|hey|hi|ok|okay|ಹಲೋ|नमस्ते|हैलो)\s+)?(?:tara|thara|taara|ತಾರಾ|तारा|தாரா|తారా|താര|mia|nita)[,\s.!?-]*/i, '')
      .trim();
  }

  function activeScroller() {
    const proBodies = document.querySelectorAll('.pro-bg .pro-body');
    if (proBodies.length) return proBodies[proBodies.length - 1];
    const cartBody = document.querySelector('#cartOverlay #cartBody');
    if (cartBody) return cartBody;
    return document.getElementById('chat') || document.documentElement;
  }

  function speakShort(msg) {
    if (typeof window.showToast === 'function') window.showToast(msg);
    return { handled: true, reply: msg };
  }

  function closeTopEverything() {
    if (document.getElementById('riderCallOv')) {
      const end = document.getElementById('rcEnd');
      if (end) end.click();
      else document.getElementById('riderCallOv').remove();
      return true;
    }
    if (document.getElementById('cartOverlay')) {
      document.getElementById('cartOverlay').remove();
      return true;
    }
    const ov = document.getElementById('overlay');
    if (ov && ov.classList.contains('show')) {
      if (typeof window.closeSheet === 'function') window.closeSheet();
      else ov.classList.remove('show');
      return true;
    }
    if (typeof window.closeTopProScreen === 'function' && window.closeTopProScreen()) {
      return true;
    }
    const anyOv = document.querySelector('.overlay.show');
    if (anyOv) { anyOv.remove(); return true; }
    const drw = document.getElementById('drawerBg');
    if (drw && drw.classList.contains('show')) {
      if (typeof window.closeDrawer === 'function') window.closeDrawer(false, true);
      return true;
    }
    const studio = document.getElementById('nitaStudio');
    if (studio && studio.classList.contains('show')) {
      if (typeof window.closeNitaStudio === 'function') window.closeNitaStudio();
      return true;
    }
    return false;
  }
  window.closeAllAppScreens = function () {
    let count = 0;
    while (count < 8 && closeTopEverything()) count++;
    return count > 0;
  };

  function getLastReceipt() {
    try { return JSON.parse(localStorage.getItem('last_order_receipt') || 'null'); } catch { return null; }
  }

  window.tryRunClientVoiceCommand = function (rawCommand) {
    const clean = stripWake(rawCommand);
    const low = clean.toLowerCase().trim();
    if (!low) return { handled: false };

    // 1. HANDS-FREE ORDER CONFIRM / CANCEL (only when confirmation or cart sheet is visible!)
    const cartOpen = !!document.getElementById('cartOverlay');
    const confirmOpen = !!document.getElementById('overlay')?.classList.contains('show');
    if (cartOpen || confirmOpen) {
      if (/^(?:yes|yeah|yep|ok|okay|confirm|place|place order|proceed|order now|haudu|hudu|sari|aythu|haan|ha|ji|ಹೌದು|ಸರಿ|हाँ)\b/i.test(low)) {
        const btn = confirmOpen ? document.getElementById('confirmBtn') : document.getElementById('cartCheckout');
        if (btn && !btn.disabled) {
          btn.click();
          return speakShort(confirmOpen ? 'Placing demo order now!' : 'Checking out your demo cart!');
        }
      }
      if (/^(?:no|nope|cancel|stop|dont|don't|beda|bada|nahi|mat|ಬೇಡ|ರದ್ದು|नहीं)\b/i.test(low)) {
        const cBtn = confirmOpen ? document.getElementById('cancelBtn') : document.getElementById('cartClose');
        if (cBtn) cBtn.click();
        return speakShort('Cancelled.');
      }
      if (cartOpen && /(?:clear cart|empty cart|remove all|cart khali)/i.test(low)) {
        const clr = document.getElementById('cartClear');
        if (clr) clr.click();
        return speakShort('Cart cleared.');
      }
    }

    // 2. INSTANT SCROLL CONTROL (works on Chat, Full Menu, Deals, Reviews, Digital Twin, etc.)
    if (/(?:scroll\s*down|go\s*down|move\s*down|page\s*down|kelage|keLage|niche|neeche|ಕೆಳಗೆ|नीचे)/i.test(low)) {
      const sc = activeScroller();
      sc.scrollBy({ top: 380, behavior: 'smooth' });
      return speakShort('Scrolling down.');
    }
    if (/(?:scroll\s*up|go\s*up|move\s*up|page\s*up|mele|upar|ಮೇಲೆ|ऊपर)/i.test(low)) {
      const sc = activeScroller();
      sc.scrollBy({ top: -380, behavior: 'smooth' });
      return speakShort('Scrolling up.');
    }
    if (/(?:scroll\s*top|go\s*to\s*top|back\s*to\s*top|top of page)/i.test(low)) {
      activeScroller().scrollTo({ top: 0, behavior: 'smooth' });
      return speakShort('Back at top.');
    }
    if (/(?:scroll\s*bottom|go\s*to\s*bottom|bottom of page)/i.test(low)) {
      const sc = activeScroller();
      sc.scrollTo({ top: sc.scrollHeight, behavior: 'smooth' });
      return speakShort('At the bottom.');
    }

    // 3. CLOSE / BACK / HOME (closes ANY open screen, drawer, modal, or cart!)
    if (/^(?:close|go\s*back|back|exit|dismiss|hide|band\s*madu|muccu|mucchu|wapus|peeche|ಮುಚ್ಚಿ|ಹಿಂದೆ|बंद|वापस)\b/i.test(low)) {
      const did = closeTopEverything();
      return speakShort(did ? 'Closed.' : 'Already on home screen.');
    }
    if (/^(?:go\s*home|home\s*screen|main\s*screen|open\s*home|home\s*page)$/i.test(low)) {
      window.closeAllAppScreens();
      return speakShort('Back on home screen.');
    }

    // 4. DIRECT THEME SWITCHING BY VOICE
    if (typeof window.applyThemePreset === 'function') {
      if (/(?:dark\s*gold|luxury\s*dark|gold\s*dark)/i.test(low)) {
        window.applyThemePreset('dark_gold', null);
        return speakShort('Switched to Dark Luxury Gold theme.');
      }
      if (/(?:white\s*gold|luxury\s*white|gold\s*theme)/i.test(low)) {
        window.applyThemePreset('white_gold', null);
        return speakShort('Switched to White & Luxury Gold theme.');
      }
      if (/(?:chatgpt\s*dark|charcoal\s*theme)/i.test(low)) {
        window.applyThemePreset('chatgpt_dark', null);
        return speakShort('Switched to ChatGPT Dark theme.');
      }
      if (/(?:blue\s*theme|white\s*blue|royal\s*blue)/i.test(low)) {
        window.applyThemePreset('white_blue', null);
        return speakShort('Switched to White & Royal Blue theme.');
      }
      if (/(?:dark\s*mode|dark\s*theme|night\s*mode|dark\s*violet)/i.test(low)) {
        window.applyThemePreset('dark_violet', null);
        return speakShort('Switched to Dark Violet & Lime theme.');
      }
      if (/(?:light\s*mode|light\s*theme|white\s*theme|day\s*mode|reset\s*theme|default\s*theme)/i.test(low)) {
        window.applyThemePreset('white_violet', null);
        return speakShort('Switched to White Violet & Lime theme.');
      }
    }

    // 5. VEG FILTER TOGGLE (Full Menu or global filter)
    if (/^(?:veg\s*only|only\s*veg|show\s*veg|turn\s*on\s*veg|veg\s*mode\s*on)$/i.test(low)) {
      const pmVeg = document.getElementById('pmVegBtn');
      if (pmVeg && !pmVeg.classList.contains('active')) pmVeg.click();
      const fv = document.getElementById('fVeg');
      if (fv) fv.checked = true;
      return speakShort('Showing veg dishes only.');
    }
    if (/^(?:all\s*food|show\s*all|non\s*veg\s*also|turn\s*off\s*veg|veg\s*mode\s*off)$/i.test(low)) {
      const pmVeg = document.getElementById('pmVegBtn');
      if (pmVeg && pmVeg.classList.contains('active')) pmVeg.click();
      const fv = document.getElementById('fVeg');
      if (fv) fv.checked = false;
      return speakShort('Showing both veg and non-veg dishes.');
    }

    // 6. QUICK ADD N-TH VISIBLE ITEM ON CURRENT SCREEN ("add first", "add second", "add 1")
    const ordMatch = low.match(/^(?:add|select|pick)\s+(?:the\s+)?(first|1st|1|one|second|2nd|2|two|third|3rd|3|three)(?:\s+(?:one|item|dish))?$/i);
    if (ordMatch) {
      const map = { first: 0, '1st': 0, '1': 0, one: 0, second: 1, '2nd': 1, '2': 1, two: 1, third: 2, '3rd': 2, '3': 2, three: 2 };
      const idx = map[ordMatch[1].toLowerCase()] ?? 0;
      const btns = document.querySelectorAll('.pro-bg [data-pmadd], .pro-bg [data-dladd], .pro-bg [data-psadd], #siriResults [data-sadd]');
      if (btns[idx]) {
        btns[idx].click();
        return speakShort(`Added item ${idx + 1} to cart.`);
      }
    }

    // 7. GPS AUTO DETECT LOCATION
    if (/(?:detect\s*(?:my\s*)?location|auto\s*detect\s*(?:location)?|find\s*my\s*location|gps\s*detect|current\s*location)/i.test(low)) {
      if (document.getElementById('gpsBtn') && confirmOpen) {
        document.getElementById('gpsBtn').click();
      } else if (typeof window.openLocPicker === 'function') {
        window.openLocPicker();
      }
      return speakShort('Detecting your location.');
    }

    // 8. SIMULATED DELIVERY RIDER CALL
    if (/(?:call\s*(?:the\s*)?(?:rider|delivery\s*boy|driver)|rider\s*call|rider\s*ge\s*call|delivery\s*boy\s*call)/i.test(low)) {
      const rec = getLastReceipt();
      if (rec && rec.delivery_partner && typeof window.openRiderCallDemo === 'function') {
        window.openRiderCallDemo(rec.delivery_partner.name || 'Rider', rec.delivery_partner.phone || '+91 98450 00000', rec.delivery_partner.vehicle || 'Bike');
        return speakShort(`Starting simulated demo call to ${rec.delivery_partner.name || 'delivery partner'}.`);
      }
      if (typeof window.openLastOrderTracking === 'function') {
        window.openLastOrderTracking();
        return speakShort('No active rider found yet — opening order tracker.');
      }
    }

    // 9. INSTANT DIRECT NAVIGATION (works even if offline or server is waking up!)
    const navTable = [
      [/^(?:open\s+)?(?:new\s+search|food\s+search|search\s+screen)$/i, () => window.openNewSearchSheet && window.openNewSearchSheet(), 'Opening food search.'],
      [/^(?:open\s+)?(?:side\s*menu|drawer|navigation|all\s*options)$/i, () => window.openDrawer && window.openDrawer(), 'Opening menu drawer.'],
      [/^(?:open\s+)?(?:theme\s*picker|themes|colors|colours|theme\s*settings)$/i, () => window.openThemePicker && window.openThemePicker(), 'Opening theme studio.'],
      [/^(?:open\s+)?(?:payment\s*methods?|payments?|upi\s*settings?)$/i, () => window.openPaymentSheet && window.openPaymentSheet(), 'Opening payment methods.'],
      [/^(?:open\s+)?(?:logout|log\s*out|sign\s*out)$/i, () => window.openAuthModal && window.openAuthModal(), 'Opening account to confirm logout.'],
      [/^(?:open\s+)?(?:view\s*cart|my\s*cart|show\s*cart|cart|checkout)$/i, () => window.openCartSheet && window.openCartSheet(), 'Opening your cart.'],
      [/^(?:open\s+)?(?:full\s*menu|browse\s*menu|menu\s*browser)$/i, () => window.openMenuBrowser && window.openMenuBrowser(), 'Opening full menu.'],
      [/^(?:open\s+)?(?:daily\s*deals|deals|offers)$/i, () => window.openDealsSheet && window.openDealsSheet(), 'Opening daily deals.'],
      [/^(?:open\s+)?(?:budget\s*tracker|my\s*budget|spending)$/i, () => window.openBudgetTrackerSheet && window.openBudgetTrackerSheet(), 'Opening budget tracker.'],
      [/^(?:open\s+)?(?:digital\s*twin|ai\s*twin)$/i, () => window.openDigitalTwin && window.openDigitalTwin('profile'), 'Opening AI Food Digital Twin.'],
      [/^(?:open\s+)?(?:mealtwin(?:\s*lab)?|meal\s*twin)$/i, () => window.openMealTwinLab && window.openMealTwinLab('timing'), 'Opening MealTwin Lab.'],
      [/^(?:open\s+)?(?:squad\s*cart|group\s*order)$/i, () => window.openSquadCart && window.openSquadCart(), 'Opening SquadCart.'],
      [/^(?:open\s+)?(?:games?|arcade|play\s*games?)$/i, () => window.openGameArcade && window.openGameArcade(localStorage.getItem('last_ordered_dish') || 'Your Order'), 'Opening 30-game arcade.'],
      [/^(?:open\s+)?(?:track(?:\s*order)?|tracking)$/i, () => window.openLastOrderTracking && window.openLastOrderTracking(), 'Opening order tracking.'],
      [/^(?:open\s+)?(?:restaurants?|reviews?|ratings?)$/i, () => window.openRestaurantInfoSheet && window.openRestaurantInfoSheet('', ''), 'Opening restaurants & reviews.'],
      [/^(?:open\s+)?(?:login|sign\s*in|account|profile)$/i, () => window.openAuthModal && window.openAuthModal(), 'Opening account.'],
      [/^(?:open\s+)?(?:camera|scan\s*food|photo\s*scanner)$/i, () => { const pi = document.getElementById('photoInput'); if (pi) pi.click(); }, 'Opening food scanner.'],
      [/^(?:open\s+)?(?:favorites?|favourites?|saved)$/i, () => window.openFavoritesSheet && window.openFavoritesSheet(), 'Opening favorites.'],
      [/^(?:open\s+)?(?:analytics|dashboard)$/i, () => window.openDashboardSheet && window.openDashboardSheet(), 'Opening dashboard.'],
      [/^(?:open\s+)?(?:about|references?)$/i, () => window.openAboutSheet && window.openAboutSheet(), 'Opening about page.'],
    ];
    for (const [re, fn, msg] of navTable) {
      if (re.test(low)) {
        try { fn(); } catch {}
        return { handled: true, closeOverlay: true, reply: msg };
      }
    }

    return { handled: false };
  };
})();
