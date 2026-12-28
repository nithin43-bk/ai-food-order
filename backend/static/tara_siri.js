/*
 * AI.ORDER — Siri-Style Listening Overlay for TARA
 * Reuses existing TARA_BG wake listener, /tara/execute API, applyNitaSideEffects & addToCart.
 * Features:
 *   - Subtle theme-aware edge hairline while actively listening
 *   - Real mic volume-reactive 60fps Canvas orb/wave (AudioContext + AnalyserNode)
 *   - Soft Web Audio chime + short haptic vibration on listen start
 *   - Localized labels (Kanglish default, Kannada, English, Hindi)
 *   - 8s silence auto-close, "Stop Tara", tap outside, X, Android back button
 *   - "Type instead" inline input fallback, mic permission help, reduced-motion support
 *   - Stops mic immediately when app goes to background (visibilitychange)
 */
(function () {
  'use strict';

  const LABELS = {
    kanglish: {
      listening: 'Keltidini...',
      thinking: 'Yochane madta idini...',
      speaking: 'TARA helta idare',
      error: 'Keloke aaglilla, innomme heli',
      deniedTitle: 'Microphone permission beku',
      deniedBody: 'Browser lock icon athva Android Settings → Apps → AI.ORDER → Permissions → Microphone → Allow kodi.',
      typeInstead: 'Type instead',
      retry: 'Try again',
      placeholder: 'Type your food order...',
      stopped: 'Okay, Tara stopped.',
      add: 'Add',
      added: 'Added',
    },
    kannada: {
      listening: 'ಕೇಳುತ್ತಿದ್ದೇನೆ...',
      thinking: 'ಯೋಚಿಸುತ್ತಿದ್ದೇನೆ...',
      speaking: 'ತಾರಾ ಹೇಳುತ್ತಿದ್ದಾರೆ',
      error: 'ಕೇಳಿಸಲಿಲ್ಲ, ಮತ್ತೊಮ್ಮೆ ಹೇಳಿ',
      deniedTitle: 'ಮೈಕ್ರೊಫೋನ್ ಅನುಮತಿ ಬೇಕು',
      deniedBody: 'ಬ್ರೌಸರ್ ಲಾಕ್ ಐಕಾನ್ ಅಥವಾ Android Settings → Apps → AI.ORDER → Permissions → Microphone → Allow ಕೊಡಿ.',
      typeInstead: 'ಟೈಪ್ ಮಾಡಿ',
      retry: 'ಮತ್ತೆ ಪ್ರಯತ್ನಿಸಿ',
      placeholder: 'ನಿಮ್ಮ ಆರ್ಡರ್ ಟೈಪ್ ಮಾಡಿ...',
      stopped: 'ಸರಿ, ತಾರಾ ನಿಲ್ಲಿಸಿದರು.',
      add: 'ಸೇರಿಸಿ',
      added: 'ಸೇರಿಸಲಾಗಿದೆ',
    },
    english: {
      listening: 'Listening...',
      thinking: 'Thinking...',
      speaking: 'TARA is speaking',
      error: "Couldn't hear, please try again",
      deniedTitle: 'Microphone permission needed',
      deniedBody: 'Tap the lock icon in your browser bar or go to Android Settings → Apps → AI.ORDER → Permissions → Microphone → Allow.',
      typeInstead: 'Type instead',
      retry: 'Retry',
      placeholder: 'Type what you want to eat...',
      stopped: 'Okay, stopped listening.',
      add: 'Add',
      added: 'Added',
    },
    hindi: {
      listening: 'सुन रही हूँ...',
      thinking: 'सोच रही हूँ...',
      speaking: 'तारा बोल रही हैं',
      error: 'सुनाई नहीं दिया, फिर से बोलें',
      deniedTitle: 'माइक्रोफोन परमिशन चाहिए',
      deniedBody: 'ब्राउज़र लॉक आइकन या Android Settings → Apps → AI.ORDER → Permissions → Microphone → Allow करें।',
      typeInstead: 'टाइप करें',
      retry: 'फिर से बोलें',
      placeholder: 'अपना ऑर्डर टाइप करें...',
      stopped: 'ठीक है, तारा रुक गईं।',
      add: 'जोड़ें',
      added: 'जोड़ दिया',
    },
  };

  function getLangKey() {
    const sel = (document.getElementById('nitaLang') && document.getElementById('nitaLang').value) || 'auto';
    if (sel.startsWith('kn')) return 'kannada';
    if (sel.startsWith('hi')) return 'hindi';
    if (sel.startsWith('en')) return 'english';
    return 'kanglish';
  }
  function getSpeechBcp() {
    const sel = (document.getElementById('nitaLang') && document.getElementById('nitaLang').value) || 'auto';
    if (sel !== 'auto') return sel;
    return 'en-IN';
  }
  function L() { return LABELS[getLangKey()] || LABELS.kanglish; }

  // Inject clean CSS (respects prefers-reduced-motion!)
  const css = document.createElement('style');
  css.textContent = `
    .siri-ov {
      position: fixed; inset: 0; z-index: 120;
      display: flex; flex-direction: column; justify-content: flex-end;
      background: var(--header-bg, rgba(255, 255, 255, 0.94));
      backdrop-filter: blur(22px); -webkit-backdrop-filter: blur(22px);
      opacity: 0; visibility: hidden; pointer-events: none;
      transition: opacity 220ms cubic-bezier(0.22, 1, 0.36, 1), visibility 220ms ease-out;
      font-family: var(--font-sans, "Inter", "Noto Sans Kannada", "Noto Sans Devanagari", sans-serif);
      color: var(--text, #111827);
    }
    .siri-ov.show { opacity: 1; visibility: visible; pointer-events: auto; }

    /* Calm subtle edge hairline while listening (no harsh neon strobe) */
    .siri-edge {
      position: fixed; inset: 0; pointer-events: none; z-index: 121;
      opacity: 0; transition: opacity 260ms ease;
      box-shadow: inset 0 0 0 2px var(--brand-violet, #5B20B6);
    }
    .siri-ov.listening .siri-edge { opacity: 0.45; animation: siriEdgePulse 2.4s ease-in-out infinite; }
    .siri-ov.speaking .siri-edge { opacity: 0.25; }
    .siri-ov.error .siri-edge {
      opacity: 0.55;
      box-shadow: inset 0 0 0 2px var(--error, #EF4444);
    }
    @keyframes siriEdgePulse {
      0%, 100% { opacity: 0.28; }
      50% { opacity: 0.52; }
    }

    .siri-top {
      position: fixed; top: calc(14px + env(safe-area-inset-top)); left: 16px; right: 16px;
      display: flex; align-items: center; justify-content: space-between; z-index: 122;
    }
    .siri-state-tag {
      font-size: 13px; font-weight: 600; color: var(--brand-violet, #5B20B6);
      padding: 6px 14px; border-radius: 999px;
      background: var(--accent-soft, rgba(91, 32, 182, 0.08));
      border: 1px solid var(--accent-border, rgba(91, 32, 182, 0.28));
    }
    .siri-ov.error .siri-state-tag { color: var(--error, #B91C1C); background: rgba(239,68,68,0.10); border-color: rgba(239,68,68,0.35); }
    .siri-close {
      width: 40px; height: 40px; border-radius: 50%; border: 1px solid var(--border, #E5E0EE);
      background: var(--surface, #FFFFFF); color: var(--text, #111827);
      display: grid; place-items: center; cursor: pointer;
      transition: background 150ms ease, transform 140ms ease;
    }
    .siri-close:hover { background: var(--surface-raised, #EFEBF8); }
    .siri-close:active { transform: scale(0.94); }

    .siri-stage {
      position: relative; z-index: 122; width: 100%; max-width: 560px; margin: 0 auto;
      padding: 16px 20px calc(22px + env(safe-area-inset-bottom));
      display: flex; flex-direction: column; align-items: center; gap: 12px;
      max-height: 82dvh;
    }
    .siri-results {
      width: 100%; max-height: 220px; overflow-y: auto; scrollbar-width: none;
      display: flex; flex-direction: column; gap: 8px;
    }
    .siri-results::-webkit-scrollbar { display: none; }
    .siri-card {
      display: flex; align-items: center; gap: 10px; padding: 10px;
      border-radius: 14px; background: var(--surface, #FFFFFF); border: 1px solid var(--border, #E5E0EE);
      color: var(--text, #111827);
    }
    .siri-card img { width: 52px; height: 44px; border-radius: 9px; object-fit: cover; flex-shrink: 0; }
    .siri-transcript {
      width: 100%; text-align: center; font-size: 21px; font-weight: 600;
      line-height: 1.45; letter-spacing: -0.02em; color: var(--text, #111827);
      min-height: 36px; max-height: 130px; overflow-y: auto;
    }
    .siri-transcript.sub { font-size: 15px; font-weight: 500; color: var(--text-muted, #5C566E); }
    .siri-orb-box {
      position: relative; width: 156px; height: 156px;
      display: grid; place-items: center; cursor: pointer;
    }
    .siri-canvas { width: 156px; height: 156px; display: block; }
    .siri-ring {
      position: absolute; inset: 14px; border-radius: 50%;
      border: 2.5px solid transparent; border-top-color: var(--brand-violet, #5B20B6);
      opacity: 0; pointer-events: none;
    }
    .siri-ov.thinking .siri-ring { opacity: 1; animation: siriSpin 0.95s linear infinite; }
    @keyframes siriSpin { to { transform: rotate(360deg); } }

    .siri-actions {
      display: flex; gap: 10px; flex-wrap: wrap; justify-content: center; width: 100%;
    }
    .siri-btn {
      height: 40px; padding: 0 18px; border-radius: 999px;
      border: 1px solid var(--border, #E5E0EE);
      background: var(--surface, #FFFFFF); color: var(--text, #111827);
      font-size: 13px; font-weight: 600; cursor: pointer;
      transition: background 150ms ease, border-color 150ms ease;
    }
    .siri-btn:hover { background: var(--surface-raised, #EFEBF8); }
    .siri-btn.pri { background: var(--brand-lime, #B8F359); color: #111827; border-color: var(--brand-lime, #B8F359); }
    .siri-type-row {
      width: 100%; display: none; gap: 8px; align-items: center;
    }
    .siri-type-row.show { display: flex; }
    .siri-type-input {
      flex: 1; height: 44px; padding: 0 14px; border-radius: 999px;
      border: 1px solid var(--border-strong, #D1C9E2); background: var(--surface, #FFFFFF); color: var(--text, #111827);
      font-size: 14px; outline: none;
    }
    .siri-type-input:focus { border-color: var(--brand-violet, #5B20B6); }

    .siri-help {
      width: 100%; padding: 12px 14px; border-radius: 14px;
      background: rgba(239,68,68,0.12); border: 1px solid rgba(239,68,68,0.4);
      font-size: 13px; line-height: 1.5; color: #FCA5A5; text-align: center;
    }

    @media (prefers-reduced-motion: reduce) {
      .siri-ov, .siri-edge, .siri-ring { transition: none !important; animation: none !important; }
    }
  `;
  document.head.appendChild(css);

  // Soft chime via Web Audio API (no external audio file needed!)
  function playStartChime() {
    try {
      const AC = window.AudioContext || window.webkitAudioContext;
      if (!AC) return;
      const ctx = new AC();
      const now = ctx.currentTime;
      const osc = ctx.createOscillator();
      const gain = ctx.createGain();
      osc.type = 'sine';
      osc.frequency.setValueAtTime(587.33, now);       // D5
      osc.frequency.exponentialRampToValueAtTime(880, now + 0.11); // A5
      gain.gain.setValueAtTime(0.001, now);
      gain.gain.exponentialRampToValueAtTime(0.08, now + 0.03);
      gain.gain.exponentialRampToValueAtTime(0.0001, now + 0.24);
      osc.connect(gain); gain.connect(ctx.destination);
      osc.start(now); osc.stop(now + 0.26);
      setTimeout(() => { try { ctx.close(); } catch {} }, 400);
    } catch {}
    try { if (navigator.vibrate) navigator.vibrate(28); } catch {}
  }

  let ov = null, state = 'idle', rec = null, stream = null, audioCtx = null, analyser = null;
  let rafId = 0, silenceTimer = null, phase = 0, micActuallyOn = false, historyPushed = false;
  let lastSpeakEnergy = 0;

  const REDUCED_MOTION = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  function esc(s) {
    return String(s == null ? '' : s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
  }

  function ensureOverlay() {
    if (ov) return ov;
    ov = document.createElement('div');
    ov.id = 'taraSiriOverlay';
    ov.className = 'siri-ov';
    ov.innerHTML = `
      <div class="siri-edge"></div>
      <div class="siri-top">
        <span id="siriStateTag" class="siri-state-tag">TARA</span>
        <div style="display:flex;align-items:center;gap:6px;">
          <button type="button" id="siriLangBtn" class="siri-btn" style="height:34px;padding:0 11px;font-size:12px;" title="Switch language">Auto</button>
          <button type="button" id="siriMuteBtn" class="siri-close" style="width:36px;height:36px;" aria-label="Mute or unmute" title="Mute / Unmute">
            <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polygon points="11 5 6 9 2 9 2 15 6 15 11 19 11 5"/><path d="M15.54 8.46a5 5 0 0 1 0 7.07"/><path d="M19.07 4.93a10 10 0 0 1 0 14.14"/></svg>
          </button>
          <button type="button" id="siriCloseBtn" class="siri-close" aria-label="Close">
            <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M18 6 6 18"/><path d="m6 6 12 12"/></svg>
          </button>
        </div>
      </div>
      <div class="siri-stage" id="siriStage">
        <div id="siriHistory" style="width:100%;max-height:110px;overflow-y:auto;scrollbar-width:none;display:flex;flex-direction:column;gap:6px;"></div>
        <div id="siriResults" class="siri-results"></div>
        <div id="siriHelp" class="siri-help" style="display:none;"></div>
        <div id="siriTranscript" class="siri-transcript"></div>
        <div id="siriOrbBox" class="siri-orb-box" title="Tap to listen or interrupt">
          <canvas id="siriCanvas" class="siri-canvas" width="312" height="312"></canvas>
          <div class="siri-ring"></div>
        </div>
        <div id="siriChips" style="display:flex;gap:6px;flex-wrap:wrap;justify-content:center;width:100%;"></div>
        <div id="siriActions" class="siri-actions">
          <button type="button" id="siriTypeToggle" class="siri-btn">${L().typeInstead}</button>
          <button type="button" id="siriRetryBtn" class="siri-btn pri" style="display:none;">${L().retry}</button>
        </div>
        <div id="siriTypeRow" class="siri-type-row">
          <input id="siriTypeInput" class="siri-type-input" placeholder="${L().placeholder}" />
          <button type="button" id="siriTypeSend" class="siri-btn pri">Go</button>
        </div>
      </div>
    `;
    document.body.appendChild(ov);
    ov.addEventListener('click', (e) => { if (e.target === ov) closeTaraSiri(false); });
    ov.querySelector('#siriCloseBtn').onclick = () => closeTaraSiri(false);
    const muteBtn = ov.querySelector('#siriMuteBtn');
    const syncMuteUI = () => {
      const muted = localStorage.getItem('tara_siri_muted') === '1';
      muteBtn.style.opacity = muted ? '0.55' : '1';
      muteBtn.innerHTML = muted
        ? '<svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polygon points="11 5 6 9 2 9 2 15 6 15 11 19 11 5"/><line x1="23" x2="17" y1="9" y2="15"/><line x1="17" x2="23" y1="9" y2="15"/></svg>'
        : '<svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polygon points="11 5 6 9 2 9 2 15 6 15 11 19 11 5"/><path d="M15.54 8.46a5 5 0 0 1 0 7.07"/><path d="M19.07 4.93a10 10 0 0 1 0 14.14"/></svg>';
    };
    syncMuteUI();
    muteBtn.onclick = () => {
      const next = localStorage.getItem('tara_siri_muted') === '1' ? '0' : '1';
      localStorage.setItem('tara_siri_muted', next);
      if (next === '1' && 'speechSynthesis' in window) window.speechSynthesis.cancel();
      syncMuteUI();
    };
    const langCycle = [
      { val: 'auto', lbl: 'Auto' },
      { val: 'kn-IN', lbl: 'ಕನ್ನಡ' },
      { val: 'en-IN', lbl: 'EN' },
      { val: 'hi-IN', lbl: 'हिन्दी' },
    ];
    const langBtn = ov.querySelector('#siriLangBtn');
    const syncLangBtn = () => {
      const cur = (document.getElementById('nitaLang') && document.getElementById('nitaLang').value) || 'auto';
      const hit = langCycle.find(x => x.val === cur) || langCycle[0];
      langBtn.textContent = hit.lbl;
    };
    syncLangBtn();
    langBtn.onclick = () => {
      const sel = document.getElementById('nitaLang');
      if (!sel) return;
      const curIdx = langCycle.findIndex(x => x.val === sel.value);
      const next = langCycle[(curIdx + 1) % langCycle.length];
      sel.value = next.val;
      syncLangBtn();
      renderQuickChips();
      if (state === 'listening') beginListening();
    };
    ov.querySelector('#siriOrbBox').onclick = () => {
      if (state === 'speaking') {
        if ('speechSynthesis' in window) window.speechSynthesis.cancel();
        beginListening();
      } else if (state === 'listening') {
        stopMic();
        setState('idle', '');
      } else {
        beginListening();
      }
    };
    ov.querySelector('#siriTypeToggle').onclick = () => {
      stopMic();
      resetSilenceTimer(60000);
      const row = ov.querySelector('#siriTypeRow');
      row.classList.toggle('show');
      if (row.classList.contains('show')) ov.querySelector('#siriTypeInput').focus();
    };
    ov.querySelector('#siriRetryBtn').onclick = () => beginListening();
    ov.querySelector('#siriTypeSend').onclick = () => {
      const val = ov.querySelector('#siriTypeInput').value.trim();
      if (val) { ov.querySelector('#siriTypeInput').value = ''; sendCommand(val); }
    };
    ov.querySelector('#siriTypeInput').addEventListener('keydown', (e) => {
      if (e.key === 'Enter') {
        const val = e.target.value.trim();
        if (val) { e.target.value = ''; sendCommand(val); }
      }
    });
    return ov;
  }

  function resetSilenceTimer(ms = 8000) {
    clearTimeout(silenceTimer);
    silenceTimer = setTimeout(() => {
      if (ov && ov.classList.contains('show') && state !== 'thinking' && state !== 'speaking') {
        closeTaraSiri(false);
      }
    }, ms);
  }

  function setState(newState, text, isSub = false) {
    state = newState;
    if (!ov) return;
    // STRICT HONESTY: Never display "listening" if mic is not genuinely on!
    if (newState === 'listening' && !micActuallyOn) newState = 'idle';
    ov.className = 'siri-ov show ' + newState;
    const tag = ov.querySelector('#siriStateTag');
    const tr = ov.querySelector('#siriTranscript');
    const retry = ov.querySelector('#siriRetryBtn');
    const txt = L();
    if (tag) {
      if (newState === 'listening') tag.textContent = txt.listening;
      else if (newState === 'thinking') tag.textContent = txt.thinking;
      else if (newState === 'speaking') tag.textContent = txt.speaking;
      else if (newState === 'error') tag.textContent = 'Error';
      else tag.textContent = 'TARA';
    }
    if (tr && text !== undefined) {
      tr.textContent = text;
      tr.className = 'siri-transcript' + (isSub ? ' sub' : '');
    }
    if (retry) retry.style.display = newState === 'error' ? 'inline-block' : 'none';
  }

  function stopMic() {
    micActuallyOn = false;
    if (rec) { try { rec.onend = null; rec.stop(); } catch {} rec = null; }
    if (stream) { try { stream.getTracks().forEach(t => t.stop()); } catch {} stream = null; }
    if (audioCtx) { try { audioCtx.close(); } catch {} audioCtx = null; analyser = null; }
  }

  async function enableAnalyser() {
    try {
      if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) return;
      stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const AC = window.AudioContext || window.webkitAudioContext;
      if (!AC) return;
      audioCtx = new AC();
      const src = audioCtx.createMediaStreamSource(stream);
      analyser = audioCtx.createAnalyser();
      analyser.fftSize = 128;
      src.connect(analyser);
    } catch {}
  }

  function startCanvasLoop() {
    cancelAnimationFrame(rafId);
    const canvas = ov && ov.querySelector('#siriCanvas');
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    const data = new Uint8Array(64);
    const W = canvas.width, H = canvas.height, cx = W / 2, cy = H / 2;

    function frame() {
      if (!ov || !ov.classList.contains('show')) return;
      phase += REDUCED_MOTION ? 0.01 : 0.055;
      ctx.clearRect(0, 0, W, H);

      let energy = 0.08;
      if (state === 'listening' && analyser && micActuallyOn) {
        analyser.getByteFrequencyData(data);
        let sum = 0;
        for (let i = 0; i < data.length; i++) sum += data[i];
        energy = Math.min(1, (sum / data.length) / 90);
      } else if (state === 'speaking') {
        lastSpeakEnergy = 0.25 + Math.abs(Math.sin(phase * 1.9)) * 0.42;
        energy = lastSpeakEnergy;
      } else if (state === 'thinking') {
        energy = 0.22;
      } else if (state === 'error') {
        energy = 0.05;
      }

      // Read live theme color so orb always matches the active preset cleanly
      const cs = getComputedStyle(document.documentElement);
      const primary = cs.getPropertyValue('--brand-violet').trim() || '#5B20B6';
      const isError = state === 'error';

      // Subtle monochrome ambient halo (no clashing rainbow glow)
      const glowR = 64 + energy * 30;
      ctx.save();
      ctx.globalAlpha = isError ? 0.22 : (0.14 + energy * 0.14);
      ctx.fillStyle = isError ? '#EF4444' : primary;
      ctx.beginPath();
      ctx.arc(cx, cy, glowR, 0, Math.PI * 2);
      ctx.fill();
      ctx.restore();

      // Two calm minimal concentric voice rings
      for (let rIdx = 0; rIdx < 2; rIdx++) {
        ctx.beginPath();
        const baseR = 48 + rIdx * 10;
        for (let a = 0; a <= Math.PI * 2 + 0.05; a += 0.1) {
          const wave = Math.sin(a * (3 + rIdx) + phase * (0.9 + rIdx * 0.25)) * (2.5 + energy * (11 + rIdx * 4));
          const rad = baseR + (REDUCED_MOTION ? 0 : wave);
          const x = cx + Math.cos(a) * rad;
          const y = cy + Math.sin(a) * rad;
          if (a === 0) ctx.moveTo(x, y);
          else ctx.lineTo(x, y);
        }
        ctx.closePath();
        ctx.save();
        ctx.globalAlpha = rIdx === 0 ? 0.55 : 0.26;
        ctx.strokeStyle = isError ? '#EF4444' : primary;
        ctx.lineWidth = rIdx === 0 ? 2.5 : 1.5;
        ctx.stroke();
        ctx.restore();
      }

      // Crisp clean solid core with subtle radial highlight
      const coreR = 34 + energy * 6;
      const core = ctx.createRadialGradient(cx - 10, cy - 12, 4, cx, cy, coreR + 8);
      if (isError) {
        core.addColorStop(0, '#F87171');
        core.addColorStop(1, '#DC2626');
      } else {
        core.addColorStop(0, primary);
        core.addColorStop(1, primary);
      }
      ctx.fillStyle = core;
      ctx.beginPath();
      ctx.arc(cx, cy, coreR, 0, Math.PI * 2);
      ctx.fill();

      // Soft inner white mic dot glyph
      ctx.fillStyle = 'rgba(255,255,255,0.94)';
      ctx.beginPath();
      if (ctx.roundRect) ctx.roundRect(cx - 5, cy - 11, 10, 16, 5);
      else ctx.rect(cx - 5, cy - 11, 10, 16);
      ctx.fill();
      ctx.strokeStyle = 'rgba(255,255,255,0.94)';
      ctx.lineWidth = 2.2;
      ctx.lineCap = 'round';
      ctx.beginPath();
      ctx.arc(cx, cy - 1, 9, 0.15 * Math.PI, 0.85 * Math.PI);
      ctx.stroke();
      ctx.beginPath();
      ctx.moveTo(cx, cy + 8);
      ctx.lineTo(cx, cy + 13);
      ctx.stroke();

      rafId = requestAnimationFrame(frame);
    }
    rafId = requestAnimationFrame(frame);
  }

  function beginListening() {
    ensureOverlay();
    const help = ov.querySelector('#siriHelp');
    help.style.display = 'none';
    ov.querySelector('#siriTypeToggle').textContent = L().typeInstead;
    ov.querySelector('#siriRetryBtn').textContent = L().retry;
    ov.querySelector('#siriTypeInput').placeholder = L().placeholder;

    if (typeof window.stopTaraBg === 'function') window.stopTaraBg();
    if ('speechSynthesis' in window) window.speechSynthesis.cancel();
    stopMic();

    const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SR) {
      setState('error', L().error);
      help.style.display = 'block';
      help.textContent = 'Voice recognition is not supported in this browser. Tap "Type instead" below.';
      ov.querySelector('#siriTypeRow').classList.add('show');
      return;
    }

    const r = new SR();
    rec = r;
    r.lang = getSpeechBcp();
    r.interimResults = true;
    r.continuous = false;
    let finalTxt = '';

    r.onstart = () => {
      micActuallyOn = true;
      playStartChime();
      setState('listening', L().listening);
      resetSilenceTimer(8000);
      enableAnalyser();
    };

    r.onresult = (e) => {
      resetSilenceTimer(8000);
      let interim = '';
      for (let i = e.resultIndex; i < e.results.length; i++) {
        const piece = (e.results[i][0] && e.results[i][0].transcript) || '';
        if (e.results[i].isFinal) finalTxt += piece + ' ';
        else interim += piece;
      }
      const live = (finalTxt + interim).trim();
      if (live) {
        const tr = ov.querySelector('#siriTranscript');
        if (tr) { tr.textContent = live; tr.className = 'siri-transcript'; }
      }
    };

    r.onerror = (e) => {
      const code = e && e.error;
      stopMic();
      if (code === 'not-allowed' || code === 'service-not-allowed') {
        setState('error', L().deniedTitle);
        help.style.display = 'block';
        help.textContent = L().deniedBody;
      } else {
        setState('error', L().error);
      }
      resetSilenceTimer(8000);
    };

    r.onend = () => {
      const spoken = finalTxt.trim();
      stopMic();
      if (!ov || !ov.classList.contains('show')) return;
      if (!spoken) {
        if (state !== 'error') setState('error', L().error);
        resetSilenceTimer(8000);
        return;
      }
      if (/\b(?:stop tara|tara stop|band madu|bye tara|close tara)\b/i.test(spoken) || spoken.includes('ನಿಲ್ಲಿಸು')) {
        closeTaraSiri(false);
        return;
      }
      sendCommand(spoken);
    };

    try {
      r.start();
    } catch {
      setState('error', L().error);
    }
  }

  const siriHistory = [];
  function pushHistory(role, text) {
    if (!text) return;
    siriHistory.push({ role, text: String(text).slice(0, 140) });
    if (siriHistory.length > 4) siriHistory.shift();
    const box = ov && ov.querySelector('#siriHistory');
    if (!box) return;
    box.innerHTML = siriHistory.slice(0, -1).map(h => `
      <div style="font-size:12px;line-height:1.35;padding:5px 10px;border-radius:10px;max-width:88%;align-self:${h.role === 'user' ? 'flex-end' : 'flex-start'};background:${h.role === 'user' ? 'var(--accent-soft,rgba(91,32,182,0.08))' : 'var(--surface,#fff)'};border:1px solid var(--border,#e5e0ee);color:var(--text,#111827);">
        ${esc(h.text)}
      </div>
    `).join('');
    box.scrollTop = box.scrollHeight;
  }

  function renderQuickChips() {
    const box = ov && ov.querySelector('#siriChips');
    if (!box) return;
    const lk = getLangKey();
    const chips = lk === 'kannada'
      ? ['ಪೂರ್ಣ ಮೆನು ತೆರೆಯಿರಿ', 'ಚಿಕನ್ ಬಿರಿಯಾನಿ ₹400 ಒಳಗೆ', 'ನೀನು ಹೇಗಿದ್ದೀಯ?', 'ಡಾರ್ಕ್ ಮೋಡ್']
      : (lk === 'hindi'
        ? ['फुल मेन्यू खोलो', '2 चिकन बिरयानी 400 में', 'कैसे हो?', 'डार्क मोड']
        : ['Open full menu', '2 chicken biryani ≤₹400', 'En samachara?', 'Open SquadCart']);
    box.innerHTML = chips.map(c => `<button type="button" class="siri-btn" data-schip="${esc(c)}" style="height:32px;padding:0 12px;font-size:12px;">${esc(c)}</button>`).join('');
    box.querySelectorAll('[data-schip]').forEach(b => b.onclick = () => sendCommand(b.dataset.schip));
  }

  function playConfirmChime() {
    try {
      const AC = window.AudioContext || window.webkitAudioContext;
      if (!AC) return;
      const ctx = new AC();
      const now = ctx.currentTime;
      const osc = ctx.createOscillator();
      const gain = ctx.createGain();
      osc.type = 'sine';
      osc.frequency.setValueAtTime(784, now); // G5 -> E5 soft tick
      osc.frequency.exponentialRampToValueAtTime(659.25, now + 0.08);
      gain.gain.setValueAtTime(0.001, now);
      gain.gain.exponentialRampToValueAtTime(0.05, now + 0.02);
      gain.gain.exponentialRampToValueAtTime(0.0001, now + 0.16);
      osc.connect(gain); gain.connect(ctx.destination);
      osc.start(now); osc.stop(now + 0.18);
      setTimeout(() => { try { ctx.close(); } catch {} }, 300);
    } catch {}
  }

  function pickNaturalVoice(bcp) {
    if (!('speechSynthesis' in window)) return null;
    const voices = window.speechSynthesis.getVoices() || [];
    const target = String(bcp || 'en-IN').toLowerCase();
    const prefix = target.split('-')[0];
    const score = (v) => {
      const l = (v.lang || '').toLowerCase();
      const n = (v.name || '').toLowerCase();
      let s = 0;
      if (l === target) s += 10;
      else if (l.startsWith(prefix)) s += 6;
      if (n.includes('natural') || n.includes('neural') || n.includes('google')) s += 4;
      if (n.includes('female') || n.includes('heera') || n.includes('neerja') || n.includes('aditi') || n.includes('raveena')) s += 2;
      return s;
    };
    const ranked = voices.filter(v => score(v) >= 6).sort((a, b) => score(b) - score(a));
    return ranked[0] || null;
  }

  function speakSiri(text, bcp, onDone) {
    const isMuted = localStorage.getItem('tara_siri_muted') === '1';
    if (isMuted || !('speechSynthesis' in window) || !text) {
      if (onDone) setTimeout(onDone, 900);
      return;
    }
    window.speechSynthesis.cancel();
    const u = new SpeechSynthesisUtterance(String(text));
    u.lang = bcp || getSpeechBcp();
    const best = pickNaturalVoice(u.lang);
    if (best) u.voice = best;
    u.rate = (typeof window.getTaraSpeechRate === 'function') ? window.getTaraSpeechRate() : 1.02;
    u.pitch = 1.04;
    let doneCalled = false;
    const finish = () => {
      if (doneCalled) return;
      doneCalled = true;
      if (onDone) onDone();
    };
    u.onend = finish;
    u.onerror = finish;
    setTimeout(finish, 11000);
    window.speechSynthesis.speak(u);
  }

  async function sendCommand(command) {
    clearTimeout(silenceTimer);
    pushHistory('user', command);
    setState('thinking', command, true);
    const resWrap = ov.querySelector('#siriResults');
    resWrap.innerHTML = '';

    // Instant full-app voice control (scroll, back/close, themes, confirm/cancel, add item, rider call, open+info)
    if (typeof window.tryRunClientVoiceCommand === 'function') {
      const local = window.tryRunClientVoiceCommand(command);
      if (local && local.handled) {
        playConfirmChime();
        pushHistory('assistant', local.reply);
        setState('speaking', local.reply, true);
        speakSiri(local.reply, getSpeechBcp(), () => {
          if (local.closeOverlay) {
            if (ov && ov.classList.contains('show')) window.closeTaraSiri();
          } else if (ov && ov.classList.contains('show') && state === 'speaking') {
            beginListening();
          }
        });
        if (local.closeOverlay) {
          setTimeout(() => { if (ov && ov.classList.contains('show')) window.closeTaraSiri(); }, 650);
        }
        return;
      }
    }

    try {
      if (!navigator.onLine) {
        setState('error', 'No internet connection. Tap Retry when online.');
        resetSilenceTimer(8000);
        return;
      }
      const res = await fetch('/tara/execute', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          command,
          session_id: (typeof NITA_UI !== 'undefined' && NITA_UI.sessionId) || 'default',
          cart_items: (typeof cartItems !== 'undefined' && cartItems) || [],
          recent_orders: [],
          user_location: localStorage.getItem('saved_location') || 'Bengaluru',
        }),
      });
      if (!res.ok) throw new Error(`Server error (${res.status})`);
      const data = await res.json();
      if (typeof window.applyNitaSideEffects === 'function') window.applyNitaSideEffects(data);

      // Show results as cards INSIDE the Siri overlay!
      const items = (data.results || []).slice(0, 4);
      resWrap.innerHTML = items.map((it, i) => `
        <div class="siri-card">
          <img src="${esc(it.image_url)}" alt="${esc(it.item_name)}" onerror="this.style.visibility='hidden'" />
          <div style="flex:1;min-width:0;">
            <div style="font-size:14px;font-weight:600;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">${esc(it.item_name)}</div>
            <div style="font-size:12px;color:#8B93A7;">${esc(it.restaurant_name)} • ₹${Number(it.price || 0).toFixed(0)}</div>
          </div>
          <button type="button" class="siri-btn pri" style="height:34px;padding:0 14px;" data-sadd="${i}">${L().add}</button>
        </div>
      `).join('');
      resWrap.querySelectorAll('[data-sadd]').forEach(b => b.onclick = () => {
        if (typeof window.addToCart === 'function') window.addToCart(items[Number(b.dataset.sadd)]);
        b.textContent = L().added;
      });

      const reply = data.reply_text || 'Done!';
      playConfirmChime();
      pushHistory('assistant', reply);
      setState('speaking', reply, true);
      speakSiri(reply, data.speech_lang || getSpeechBcp(), () => {
        if (ov && ov.classList.contains('show') && state === 'speaking') {
          beginListening();
        }
      });
    } catch {
      setState('error', L().error);
      resetSilenceTimer(8000);
    }
  }

  window.openTaraSiri = function () {
    ensureOverlay();
    ov.querySelector('#siriResults').innerHTML = '';
    ov.querySelector('#siriTypeRow').classList.remove('show');
    renderQuickChips();
    ov.classList.add('show');
    if (!historyPushed) {
      try { window.history.pushState({ taraSiri: true }, ''); historyPushed = true; } catch {}
    }
    startCanvasLoop();
    beginListening();
  };

  // Instant animation + immediate command execution when user says "Hello Tara, <command>"
  window.openTaraSiriWithCommand = function (command) {
    ensureOverlay();
    ov.querySelector('#siriResults').innerHTML = '';
    ov.querySelector('#siriTypeRow').classList.remove('show');
    renderQuickChips();
    ov.classList.add('show');
    if (!historyPushed) {
      try { window.history.pushState({ taraSiri: true }, ''); historyPushed = true; } catch {}
    }
    playStartChime();
    try { if (navigator.vibrate) navigator.vibrate(25); } catch {}
    startCanvasLoop();
    sendCommand(command);
  };

  window.closeTaraSiri = function (fromPop) {
    clearTimeout(silenceTimer);
    cancelAnimationFrame(rafId);
    stopMic();
    if ('speechSynthesis' in window) window.speechSynthesis.cancel();
    if (ov) ov.className = 'siri-ov';
    if (!fromPop && historyPushed) {
      historyPushed = false;
      try {
        if (window.history.state && window.history.state.taraSiri) window.history.back();
      } catch {}
    } else if (fromPop) {
      historyPushed = false;
    }
    if (typeof window.scheduleTaraRestart === 'function') window.scheduleTaraRestart(700);
  };

  window.addEventListener('popstate', () => {
    if (ov && ov.classList.contains('show')) window.closeTaraSiri(true);
  });

  // Turn mic off whenever app/tab goes to the background
  document.addEventListener('visibilitychange', () => {
    if (document.hidden && ov && ov.classList.contains('show')) {
      stopMic();
      if ('speechSynthesis' in window) window.speechSynthesis.cancel();
      clearTimeout(silenceTimer);
    }
  });
})();
