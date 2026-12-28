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

    // 9. OPEN ANY IN-APP SECTION/FEATURE & EXPLAIN ITS INFORMATION (EN / KN / Kanglish / HI)
    const isKn = /[\u0C80-\u0CFF]|(?:bagge|andre|enu|heli|madu|torsi|torisu|tege|nann)/i.test(clean);
    const isHi = /[\u0900-\u097F]|(?:kholo|dikhao|baare|kya hai|batao)/i.test(clean);
    const pick = (en, kn, hi) => (isKn ? kn : (isHi ? hi : en));

    const openAndInfoTable = [
      [/(?:new\s+search|food\s+search|search\s+screen|search\s+app)/i,
        () => window.openNewSearchSheet && window.openNewSearchSheet(),
        () => pick(
          'Opened New Food Search — recent searches, dish suggestions, veg, budget and rating filters ready.',
          'New Food Search open madidini — haledu searches, suggestions, veg, budget mattu rating filters illi ide.',
          'New Food Search खोल दिया — हाल की खोज, सुझाव, वेज, बजट और रेटिंग फ़िल्टर उपलब्ध हैं।')],
      [/(?:side\s*menu|drawer|navigation|all\s*options)/i,
        () => window.openDrawer && window.openDrawer(),
        () => pick(
          'Opened the side menu — access Search, Full Menu, Deals, Cart, Payment, TARA, Digital Twin, MealTwin, SquadCart and Themes.',
          'Side menu open madidini — Search, Full Menu, Deals, Cart, Payment, TARA, Digital Twin, MealTwin, SquadCart mattu Themes ella illi ide.',
          'साइड मेनू खोल दिया — यहाँ से सर्च, फुल मेन्यू, डील्स, कार्ट, पेमेंट, तारा, डिजिटल ट्विन और थीम खोल सकते हैं।')],
      [/(?:theme\s*picker|themes|theme\s*studio|colors|colours|theme\s*settings)/i,
        () => window.openThemePicker && window.openThemePicker(),
        () => pick(
          'Opened Theme & Colors Studio — choose from 6 presets or pick your own custom accent color.',
          'Theme Studio open madidini — 6 ready themes illa ninage bekada custom color select madbahudu.',
          'थीम स्टूडियो खोल दिया — 6 प्रीसेट थीम या अपना पसंदीदा कस्टम रंग चुनें।')],
      [/(?:payment\s*methods?|payments?|upi\s*settings?|pay\s*option)/i,
        () => window.openPaymentSheet && window.openPaymentSheet(),
        () => pick(
          'Opened Payment Methods — choose UPI, Cash on Delivery, Card, or Wallet preview (demo only, no real charges).',
          'Payment Methods open madidini — UPI, Cash on Delivery, Card athava Wallet select madbahudu (demo only, real charge illa).',
          'पेमेंट मेथड्स खोल दिया — UPI, कैश ऑन डिलीवरी, कार्ड या वॉलेट चुनें (डेमो मोड, कोई असली चार्ज नहीं)।')],
      [/(?:logout|log\s*out|sign\s*out)/i,
        () => window.openAuthModal && window.openAuthModal(),
        () => pick(
          'Opened your Account — tap Logout there to safely sign out after confirmation.',
          'Account open madidini — confirm madi safe agi Logout madbahudu.',
          'आपका अकाउंट खोल दिया — कन्फ़र्म करके लॉग आउट करें।')],
      [/(?:view\s*cart|my\s*cart|show\s*cart|\bcart\b|checkout|basket)/i,
        () => window.openCartSheet && window.openCartSheet(),
        () => pick(
          'Opened your Cart — adjust quantities, pick location and payment method, and place a demo order.',
          'Cart open madidini — quantity change madi, location mattu payment select madi demo order madbahudu.',
          'कार्ट खोल दिया — मात्रा बदलें, लोकेशन और पेमेंट चुनें और डेमो ऑर्डर करें।')],
      [/(?:full\s*menu|browse\s*menu|menu\s*browser|\bmenu\b|categories)/i,
        () => window.openMenuBrowser && window.openMenuBrowser(),
        () => pick(
          'Opened Full Menu — 345 dishes across 33 categories with sticky tabs, veg toggle, search, and floating cart bar.',
          'Full Menu open madidini — 33 categories alli 345 dishes ide, veg filter mattu search inda instant add madbahudu.',
          'फुल मेन्यू खोल दिया — 33 कैटेगरी में 345 डिश, वेज फ़िल्टर और सर्च के साथ।')],
      [/(?:daily\s*deals|\bdeals\b|offers?|discounts?)/i,
        () => window.openDealsSheet && window.openDealsSheet(),
        () => pick(
          'Opened Daily Deals — sample demo discounts sorted by highest savings with veg and under ₹200 filters.',
          'Daily Deals open madidini — sample menu discounts, veg mattu under ₹200 filters illi ide.',
          'डेली डील्स खोल दिया — डेमो डिस्काउंट, वेज और ₹200 से कम के फ़िल्टर के साथ।')],
      [/(?:budget\s*tracker|my\s*budget|spending|\bbudget\b)/i,
        () => window.openBudgetTrackerSheet && window.openBudgetTrackerSheet(),
        () => pick(
          'Opened Food Budget Tracker — set your monthly limit, track weekly spending chart, and get an 80% alert.',
          'Budget Tracker open madidini — monthly limit set madi, weekly chart mattu 80% alert nodbahudu.',
          'बजट ट्रैकर खोल दिया — मासिक सीमा सेट करें, साप्ताहिक चार्ट और 80% अलर्ट देखें।')],
      [/(?:digital\s*twin|ai\s*twin|taste\s*twin)/i,
        () => window.openDigitalTwin && window.openDigitalTwin('profile'),
        () => pick(
          'Opened AI Food Digital Twin — edit your veg, spice, and budget preferences to see matched dishes with reasons.',
          'AI Food Digital Twin open madidini — veg, spice mattu budget preference set madidre why-this-dish reason jothe matches thorisutte.',
          'AI फूड डिजिटल ट्विन खोल दिया — वेज, मसाला और बजट सेट करें और कारण सहित मैच देखें।')],
      [/(?:mealtwin(?:\s*lab)?|meal\s*twin|taste\s*dna|eco\s*footprint|timing\s*advisor)/i,
        () => window.openMealTwinLab && window.openMealTwinLab('timing'),
        () => pick(
          'Opened MealTwin Lab — 3-step lab for surge timing advisor, Taste DNA radar, and calories/walk/eco impact.',
          'MealTwin Lab open madidini — surge timing, Taste DNA radar mattu calories/eco footprint 3-step alli nodbahudu.',
          'MealTwin लैब खोल दिया — टाइमिंग एडवाइजर, टेस्ट DNA और कैलोरी/इको प्रभाव देखें।')],
      [/(?:squad\s*cart|group\s*order|friends?\s*order)/i,
        () => window.openSquadCart && window.openSquadCart(),
        () => pick(
          'Opened SquadCart — share an invite link so friends add dishes together and split the bill per person.',
          'SquadCart open madidini — invite link send madi friends jothe order madi bill split madbahudu.',
          'SquadCart खोल दिया — इनवाइट लिंक शेयर करें, दोस्तों संग ऑर्डर करें और बिल बाँटें।')],
      [/(?:games?|arcade|play\s*games?|mini\s*games?)/i,
        () => window.openGameArcade && window.openGameArcade(localStorage.getItem('last_ordered_dish') || 'Your Order'),
        () => pick(
          'Opened the 30-Game Arcade — play quick mini-games while waiting for your order.',
          '30-Game Arcade open madidini — order baruva vargu 30 mini-games adbahudu!',
          '30-गेम आर्केड खोल दिया — ऑर्डर आने तक मिनी-गेम्स खेलें।')],
      [/(?:track(?:\s*order)?|tracking|delivery\s*boy|rider\s*info)/i,
        () => window.openLastOrderTracking && window.openLastOrderTracking(),
        () => pick(
          'Opened Order Tracking — simulated timeline, ETA, map preview, and demo Call/Comment rider options.',
          'Order Tracking open madidini — simulated ETA, map preview, demo rider call mattu comment option illi ide.',
          'ऑर्डर ट्रैकिंग खोल दिया — सिम्युलेटेड टाइमलाइन, ETA, मैप और डेमो राइडर कॉल/कमेंट देखें।')],
      [/(?:restaurants?|reviews?|ratings?|hotels?)/i,
        () => window.openRestaurantInfoSheet && window.openRestaurantInfoSheet('', ''),
        () => pick(
          'Opened Restaurants & Reviews — search, filter Open Only, view 5-to-1 rating breakdowns, and add your review.',
          'Restaurants & Reviews open madidini — search, Open Only filter, rating breakdown mattu review add madbahudu.',
          'रेस्टोरेंट और रिव्यू खोल दिया — सर्च करें, रेटिंग देखें और अपना रिव्यू जोड़ें।')],
      [/(?:login|sign\s*in|account|profile|register)/i,
        () => window.openAuthModal && window.openAuthModal(),
        () => pick(
          'Opened Account & Login — view your profile, saved addresses, food preferences, and logout option.',
          'Account & Login open madidini — profile, saved addresses, food preferences mattu logout illi ide.',
          'अकाउंट और लॉगिन खोल दिया — प्रोफ़ाइल, पते, पसंद और लॉगआउट देखें।')],
      [/(?:camera|scan\s*food|photo\s*scanner|image\s*search)/i,
        () => { const pi = document.getElementById('photoInput'); if (pi) pi.click(); },
        () => pick(
          'Opened Food Photo Scanner — upload a food photo to identify dishes and check real menu availability.',
          'Food Photo Scanner open madidini — food photo upload madi menu availability mattu price check madbahudu.',
          'फ़ूड फोटो स्कैनर खोल दिया — फोटो अपलोड करके डिश और उसकी कीमत देखें।')],
      [/(?:favorites?|favourites?|saved\s*dishes)/i,
        () => window.openFavoritesSheet && window.openFavoritesSheet(),
        () => pick(
          'Opened Favorites — quickly view and reorder your saved dishes.',
          'Favorites open madidini — save madida dishes na quick agi reorder madbahudu.',
          'फ़ेवरिट्स खोल दिया — सेव की गई डिश दोबारा तुरंत ऑर्डर करें।')],
      [/(?:analytics|dashboard|stats|ai\s*status)/i,
        () => window.openDashboardSheet && window.openDashboardSheet(),
        () => pick(
          'Opened Project Analytics Dashboard — view menu counts, categories, and live AI model metrics.',
          'Analytics Dashboard open madidini — menu counts, categories mattu AI model metrics nodbahudu.',
          'एनालिटिक्स डैशबोर्ड खोल दिया — मेन्यू आँकड़े और AI मॉडल जानकारी देखें।')],
      [/(?:about|references?)/i,
        () => window.openAboutSheet && window.openAboutSheet(),
        () => pick(
          'Opened About AI.ORDER — project details, demo disclaimer, and official Swiggy & Zomato references.',
          'About page open madidini — project info, demo disclaimer mattu Swiggy & Zomato reference links ide.',
          'About पेज खोल दिया — प्रोजेक्ट जानकारी और Swiggy/Zomato रेफ़रेंस लिंक यहाँ हैं।')],
      [/(?:\bswiggy\b)/i,
        () => window.openAboutSheet && window.openAboutSheet(),
        () => pick(
          'AI.ORDER is an independent demo that references Swiggy menu ideas. Opened About so you can tap the official Swiggy link.',
          'AI.ORDER Swiggy reference use maduva independent demo. About open madidini — official Swiggy link allide.',
          'AI.ORDER एक स्वतंत्र डेमो है जो Swiggy को रेफ़रेंस करता है। आधिकारिक लिंक के लिए About खोला गया।')],
      [/(?:\bzomato\b)/i,
        () => window.openAboutSheet && window.openAboutSheet(),
        () => pick(
          'AI.ORDER is an independent demo that references Zomato menu ideas. Opened About so you can tap the official Zomato link.',
          'AI.ORDER Zomato reference use maduva independent demo. About open madidini — official Zomato link allide.',
          'AI.ORDER एक स्वतंत्र डेमो है जो Zomato को रेफ़रेंस करता है। आधिकारिक लिंक के लिए About खोला गया।')],
      [/(?:\bchatgpt\b)/i,
        () => window.open('https://chatgpt.com/', '_blank', 'noopener,noreferrer'),
        () => pick(
          'Opened ChatGPT in a new tab for detailed recipes and open-ended AI Q&A.',
          'Detailed recipes mattu open AI chat ge ChatGPT new tab alli open madidini.',
          'डिटेल्ड रेसिपी और सवालों के लिए ChatGPT नए टैब में खोला गया।')],
    ];

    const wantsOpenOrInfo = /(?:open|show|go\s*to|launch|start|explain|about|info|information|what\s+is|tell\s+me|bagge|andre|enu|heli|tege|torsi|torisu|kholo|dikhao|baare|batao)/i.test(low)
      || openAndInfoTable.some(([re]) => re.test(low) && low.split(/\s+/).length <= 4);

    if (wantsOpenOrInfo && !/(?:order|buy|add|find|cheapest|under\s*\d|spicy|biryani|dosa|idli|pizza|burger)/i.test(low)) {
      for (const [re, fn, msgFn] of openAndInfoTable) {
        if (re.test(low)) {
          try { fn(); } catch {}
          const msg = msgFn();
          if (typeof window.showToast === 'function') window.showToast(msg);
          return { handled: true, closeOverlay: true, reply: msg };
        }
      }
    }

    return { handled: false };
  };
})();
