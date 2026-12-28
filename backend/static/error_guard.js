/*
 * AI.ORDER — Global Error Guard & Offline Resilience
 * Provides:
 *   - Live "No internet connection" / "Back online" banner
 *   - Global window error & unhandled promise capture (stored locally for debugging)
 *   - window.safeFetchJson(url, options, timeoutMs) with clean user-friendly messages
 */
(function () {
  'use strict';

  const LOG_KEY = 'aiorder_error_log';

  function recordError(kind, message, extra) {
    try {
      const list = JSON.parse(localStorage.getItem(LOG_KEY) || '[]');
      list.unshift({
        time: new Date().toISOString(),
        kind,
        message: String(message || 'Unknown error').slice(0, 260),
        extra: extra ? String(extra).slice(0, 200) : '',
      });
      localStorage.setItem(LOG_KEY, JSON.stringify(list.slice(0, 20)));
    } catch {}
  }

  window.getAiOrderErrorLog = function () {
    try { return JSON.parse(localStorage.getItem(LOG_KEY) || '[]'); } catch { return []; }
  };

  window.addEventListener('error', (e) => {
    if (!e || !e.message || e.message === 'Script error.') return;
    recordError('runtime', e.message, `${e.filename || ''}:${e.lineno || 0}`);
  });

  window.addEventListener('unhandledrejection', (e) => {
    const msg = (e && e.reason && (e.reason.message || String(e.reason))) || 'Unhandled promise rejection';
    recordError('promise', msg, '');
  });

  // Clean offline / online status banner
  let banner = null;
  function showNetBanner(isOffline) {
    if (!banner) {
      banner = document.createElement('div');
      banner.id = 'aiorderNetBanner';
      banner.style.cssText = [
        'position:fixed', 'top:0', 'left:0', 'right:0', 'z-index:200',
        'padding:calc(8px + env(safe-area-inset-top)) 14px 8px',
        'text-align:center', 'font-size:12.5px', 'font-weight:600',
        'font-family:var(--font-sans, Inter, sans-serif)',
        'transition:transform 200ms ease',
      ].join(';');
      document.body.appendChild(banner);
    }
    if (isOffline) {
      banner.style.background = '#EF4444';
      banner.style.color = '#FFFFFF';
      banner.textContent = 'No internet connection. Please check Wi-Fi or mobile data.';
      banner.style.display = 'block';
    } else {
      banner.style.background = '#22C55E';
      banner.style.color = '#0D0916';
      banner.textContent = 'Back online!';
      banner.style.display = 'block';
      setTimeout(() => { if (navigator.onLine && banner) banner.style.display = 'none'; }, 2000);
    }
  }

  window.addEventListener('offline', () => showNetBanner(true));
  window.addEventListener('online', () => showNetBanner(false));
  if (!navigator.onLine) {
    document.addEventListener('DOMContentLoaded', () => showNetBanner(true));
  }

  // Reusable resilient fetch helper (handles offline, timeout, non-JSON 502/503, validation errors)
  window.safeFetchJson = async function (url, options = {}, timeoutMs = 20000) {
    if (!navigator.onLine) {
      throw new Error('No internet connection. Please reconnect and try again.');
    }
    const ctrl = new AbortController();
    const timer = setTimeout(() => ctrl.abort(), timeoutMs);
    try {
      const res = await fetch(url, { ...options, signal: ctrl.signal });
      const ct = (res.headers.get('content-type') || '').toLowerCase();
      let data = null;
      if (ct.includes('application/json')) {
        data = await res.json();
      } else {
        const text = await res.text();
        if (!res.ok) {
          throw new Error(res.status >= 500
            ? 'Server is waking up or temporarily busy. Please try again in a few seconds.'
            : `Request failed (${res.status}).`);
        }
        try { data = JSON.parse(text); } catch { data = { raw: text }; }
      }
      if (!res.ok) {
        const detail = (data && (data.detail || data.error || data.message)) || `Server error (${res.status}).`;
        throw new Error(typeof detail === 'string' ? detail : 'Invalid input — please check your values.');
      }
      return data;
    } catch (err) {
      if (err && err.name === 'AbortError') {
        throw new Error('Request timed out. The server may be waking up — please retry.');
      }
      if (err instanceof TypeError && /fetch/i.test(err.message)) {
        throw new Error('Cannot reach server. Please check your internet connection.');
      }
      recordError('network', err && err.message, url);
      throw err;
    } finally {
      clearTimeout(timer);
    }
  };
})();
