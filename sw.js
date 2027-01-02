// Service worker for the live app.
//
// v99: navigations are NETWORK-FIRST. They used to be cache-first, which meant
// the displayed page was always one cold launch behind a deploy, and within the
// 10 minutes GitHub Pages serves index.html with (max-age=600) a reinstalling
// worker could re-cache the PREVIOUS build straight out of the HTTP cache. The
// /next/ worker has been network-first since it was written; this is that same
// fix brought over.
const CACHE = 'bfd-hydrants-v108';
const SHELL = ['./','./index.html','./manifest.json','./privacy.html',
                './icon-192.png','./icon-512.png',
                './favicon.ico','./favicon-192.png'];

self.addEventListener('install', e => {
  e.waitUntil((async () => {
    const c = await caches.open(CACHE);
    // One file at a time, not addAll. addAll is all-or-nothing: a single 404
    // rejects the install, the new worker never activates, and the OLD one
    // keeps serving its cached page forever with no error anywhere. Let a miss
    // be a miss. cache:'reload' forces each past the browser's own HTTP cache.
    await Promise.all(SHELL.map(u =>
      c.add(new Request(u, { cache: 'reload' }))
       .catch(err => console.warn('[sw] skipped', u, err))));
    self.skipWaiting();
  })());
});

self.addEventListener('activate', e => {
  e.waitUntil((async () => {
    const keys = await caches.keys();
    await Promise.all(keys.filter(k => k !== CACHE).map(k => caches.delete(k)));
    await self.clients.claim();
  })());
});

self.addEventListener('fetch', e => {
  const req = e.request;
  const url = req.url;
  // Never cache external API calls or the data bundles — always live.
  // The bundles live in IndexedDB, not here.
  if (url.includes('maps.googleapis.com') ||
      url.includes('maps.gstatic.com') ||
      url.includes('gisportal.boston.gov') ||
      url.includes('bostonplans.org') ||
      url.includes('boston_buildings.json') ||
      url.includes('boston_hydrants.json') ||
      url.includes('boston_roads.json') ||
      url.includes('boston_addresses.json') ||
      url.includes('boston_districts.json') ||
      url.includes('boston_boxes.json') ||
      url.includes('running_cards.json') ||
      url.includes('/running_cards/')) {
    return;
  }

  e.respondWith((async () => {
    // The page itself: network first, cache only as the offline fallback.
    if (req.mode === 'navigate') {
      try {
        const fresh = await fetch(req.url, { cache: 'reload', credentials: 'same-origin' });
        if (fresh.ok && fresh.type === 'basic') {
          const c = await caches.open(CACHE);
          c.put(req, fresh.clone()).catch(() => {});
        }
        return fresh;
      } catch (err) {
        // No signal. This is the whole reason the shell is precached — a
        // firefighter in a basement still gets the app.
        return (await caches.match('./index.html', { ignoreVary: true }))
            || (await caches.match('./', { ignoreVary: true }))
            || Promise.reject(err);
      }
    }
    // Everything else: cache first, it is all versioned with the cache name.
    const hit = await caches.match(req, { ignoreVary: true });
    return hit || fetch(req);
  })());
});
