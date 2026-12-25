// Minimal service worker placeholder for standalone PWA support
self.addEventListener('install', () => self.skipWaiting());
self.addEventListener('activate', () => self.clients.claim());
