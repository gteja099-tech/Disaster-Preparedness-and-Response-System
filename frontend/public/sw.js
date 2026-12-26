/* Saathi Production Service Worker
 * Strictly caches ONLY:
 * 1. Versioned public app shell assets on exact allowlist
 * 2. Explicitly user-saved public reviewed guide/helpline JSON responses
 *    keyed by lang, district (locationId), hazard, and revision.
 *
 * Network-only (NEVER cached):
 * - /api/v1/plans*, /api/v1/auth*, /api/v1/alerts*, /api/v1/chat*,
 *   /api/v1/claims*, /api/v1/documents*, /api/v1/admin*, /api/v1/exercises*,
 *   /api/v1/push*, all non-GET mutations.
 */

const SHELL_VERSION = 'saathi-shell-v6';
const CONTENT_CACHE = 'saathi-public-guides-v1';

const SHELL_ALLOWLIST = new Set([
  '/manifest.webmanifest',
  '/icon.svg',
]);

function isNetworkOnlyPath(pathname, method) {
  if (method !== 'GET') return true;
  if (pathname.startsWith('/api/v1/auth')) return true;
  if (pathname.startsWith('/api/v1/plans')) return true;
  if (pathname.startsWith('/api/v1/alerts')) return true;
  if (pathname.startsWith('/api/v1/chat')) return true;
  if (pathname.startsWith('/api/v1/claims')) return true;
  if (pathname.startsWith('/api/v1/documents')) return true;
  if (pathname.startsWith('/api/v1/upload')) return true;
  if (pathname.startsWith('/api/v1/admin')) return true;
  if (pathname.startsWith('/api/v1/exercises')) return true;
  if (pathname.startsWith('/api/v1/push')) return true;
  if (pathname.startsWith('/api/v1/families')) return true;
  if (pathname.startsWith('/api/v1/locations')) return true;
  if (pathname.startsWith('/api/v1/saved-locations')) return true;
  if (pathname.startsWith('/api/v1/sos')) return true;
  if (pathname.startsWith('/api/v1/checkins')) return true;
  if (pathname.startsWith('/api/v1/notifications')) return true;
  if (pathname.startsWith('/api/v1/ws')) return true;
  return false;
}

self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(SHELL_VERSION).then((cache) => {
      return cache.addAll([...SHELL_ALLOWLIST]);
    })
  );
  self.skipWaiting();
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys().then((keys) =>
      Promise.all(
        keys
          .filter((key) => key.startsWith('saathi-shell-') && key !== SHELL_VERSION)
          .map((key) => caches.delete(key))
      )
    )
  );
  self.clients.claim();
});

self.addEventListener('fetch', (event) => {
  const req = event.request;
  const url = new URL(req.url);

  // Only handle same-origin requests
  if (url.origin !== self.location.origin) {
    return;
  }

  // Strictly network-only for private, auth, live alert, chat, upload & mutation routes
  if (isNetworkOnlyPath(url.pathname, req.method)) {
    event.respondWith(
      fetch(req).catch(
        () =>
          new Response(
            JSON.stringify({
              code: 'OFFLINE',
              message: 'You are offline. Private records and live alerts are not cached.',
            }),
            {
              status: 503,
              headers: {
                'Content-Type': 'application/json',
                'Cache-Control': 'no-store',
              },
            }
          )
      )
    );
    return;
  }

  // Explicit cache lookup only for public hashed assets or allowlisted shell
  if (url.pathname.startsWith('/assets/') || SHELL_ALLOWLIST.has(url.pathname)) {
    event.respondWith(
      caches.open(SHELL_VERSION).then(async (cache) => {
        const cached = await cache.match(req);
        if (cached) return cached;
        const response = await fetch(req);
        if (response.ok && response.type === 'basic') {
          cache.put(req, response.clone());
        }
        return response;
      })
    );
    return;
  }

  // Navigation requests use network-first so updated builds never load stale asset hashes
  if (req.mode === 'navigate') {
    event.respondWith(
      fetch(req)
        .then((response) => {
          if (response.ok && response.type === 'basic') {
            const copy = response.clone();
            caches.open(SHELL_VERSION).then((cache) => cache.put('/index.html', copy));
          }
          return response;
        })
        .catch(async () => {
          const cache = await caches.open(SHELL_VERSION);
          return (await cache.match('/index.html')) || Response.error();
        })
    );
    return;
  }
});

// Explicit user-triggered cache management messages from the Guide & Offline screen
self.addEventListener('message', (event) => {
  const data = event.data;
  if (!data || typeof data !== 'object') return;

  if (data.type === 'SAATHI_CACHE_PUBLIC_ENTRY' && typeof data.key === 'string') {
    const payload = JSON.stringify(data.payload);
    event.waitUntil(
      caches.open(CONTENT_CACHE).then((cache) =>
        cache.put(
          new Request(`/__offline_public__/${encodeURIComponent(data.key)}`),
          new Response(payload, {
            headers: { 'Content-Type': 'application/json' },
          })
        )
      )
    );
  }

  if (data.type === 'SAATHI_DELETE_PUBLIC_ENTRY' && typeof data.key === 'string') {
    event.waitUntil(
      caches.open(CONTENT_CACHE).then((cache) =>
        cache.delete(new Request(`/__offline_public__/${encodeURIComponent(data.key)}`))
      )
    );
  }

  if (data.type === 'SAATHI_PURGE_OBSOLETE' && Array.isArray(data.keepKeys)) {
    const keepSet = new Set(
      data.keepKeys.map((k) => `/__offline_public__/${encodeURIComponent(k)}`)
    );
    event.waitUntil(
      caches.open(CONTENT_CACHE).then(async (cache) => {
        const reqs = await cache.keys();
        await Promise.all(
          reqs
            .filter((r) => !keepSet.has(new URL(r.url).pathname))
            .map((r) => cache.delete(r))
        );
      })
    );
  }
});

// Unified Web Push handler (Firebase Cloud Messaging / standard Web Push)
// Reuses the existing PWA service worker so there are no conflicting registrations.
self.addEventListener('push', (event) => {
  let payload = {};
  try {
    payload = event.data ? event.data.json() : {};
  } catch {
    payload = { notification: { title: 'SIMULATION — Saathi Exercise', body: event.data?.text() || '' } };
  }
  const notif = payload.notification || {};
  const data = payload.data || {};
  const title = notif.title || data.title || 'SIMULATION — Saathi Exercise';
  const body =
    notif.body ||
    data.body ||
    'Tap to review disaster exercise precautions and confirm your safety. No real emergency.';
  const url = data.url || (data.exerciseId ? `/exercise/${data.exerciseId}` : '/notifications');
  const tag = data.exerciseId ? `saathi-sim-${data.exerciseId}` : 'saathi-sim-alert';

  event.waitUntil(
    (async () => {
      await self.registration.showNotification(title, {
        body,
        icon: notif.icon || '/icon.svg',
        badge: '/icon.svg',
        tag,
        requireInteraction: true,
        data: {
          url,
          notificationId: data.notificationId || '',
          exerciseId: data.exerciseId || '',
          simulation: data.simulation === 'true' || title.startsWith('SIMULATION'),
        },
      });
    })()
  );
});

self.addEventListener('notificationclick', (event) => {
  event.notification.close();
  const data = event.notification.data || {};
  const targetUrl = typeof data.url === 'string' && data.url.startsWith('/') ? data.url : '/notifications';
  const notificationId = data.notificationId;

  event.waitUntil(
    (async () => {
      // Best-effort open tracking when same-origin session cookie is valid
      if (notificationId) {
        try {
          const csrfRes = await fetch('/api/v1/auth/csrf', { credentials: 'include', cache: 'no-store' });
          if (csrfRes.ok) {
            const csrf = await csrfRes.json();
            await fetch(`/api/v1/push/${encodeURIComponent(notificationId)}/opened`, {
              method: 'POST',
              credentials: 'include',
              headers: { [csrf.headerName]: csrf.token },
            });
          }
        } catch {
          // Ignore network errors when opening notification offline
        }
      }
      const allClients = await self.clients.matchAll({ type: 'window', includeUncontrolled: true });
      for (const client of allClients) {
        if ('focus' in client && client.url.startsWith(self.location.origin)) {
          await client.focus();
          if ('navigate' in client) {
            await client.navigate(targetUrl);
          }
          return;
        }
      }
      if (self.clients.openWindow) {
        await self.clients.openWindow(targetUrl);
      }
    })()
  );
});
