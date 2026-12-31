// Service worker for the /next/ rebuild only.
//
// Scope is /next/, so this never touches the live app's cache at /. The root
// sw.js has scope / and would otherwise control these pages; the longest
// matching scope wins, so registering this one takes /next/ away from it.
//
// Deliberately NOT cached here: boston.pmtiles. The archive is held as a Blob
// in IndexedDB instead, because Cache Storage cannot serve a byte range out of
// a stored response without reading the whole 38 MB into memory first. Letting
// it fall through to the network also means the download button's progress
// numbers are real.
// Bump this whenever a file in vendor/, fonts/ or sprites/ changes. The page
// itself does NOT need a bump: navigations are network-first below, so a new
// index.html lands as soon as there is a signal.
const CACHE = 'hm-next-v29';

const FONT_RANGES = ['0-255', '256-511', '8192-8447'];
const FONT_STACKS = ['Noto Sans Regular', 'Noto Sans Medium', 'Noto Sans Italic'];

const SHELL = [
  './',
  './index.html',
  './vendor/maplibre-gl.css',
  './vendor/maplibre-gl.js',
  './vendor/pmtiles.js',
  './vendor/protomaps-themes-base.js',
  './sprites/dark.json',
  './sprites/dark.png',
  './sprites/dark@2x.json',
  './sprites/dark@2x.png',
  // One directory up, so outside this worker's scope — but scope limits which
  // PAGES a worker controls, not which requests those pages may make, so these
  // are both cacheable here and served from here.
  '../boston_hydrants.json.gz',
  '../boston_boxes.json.gz',
  '../boston_districts.json.gz',
  '../running_cards.json.gz',
  '../boston_addresses.json.gz',
  '../boston_roads.json.gz',
].concat(
  FONT_STACKS.flatMap(s => FONT_RANGES.map(r => `./fonts/${s}/${r}.pbf`)),
);

self.addEventListener('install', e => {
  e.waitUntil((async () => {
    const c = await caches.open(CACHE);
    // addAll is all-or-nothing; one 404 would leave the app with no shell at
    // all. Cache each file on its own and let the misses be misses.
    await Promise.all(SHELL.map(u =>
      c.add(new Request(u, { cache: 'reload' }))
       .catch(err => console.warn('[sw] skipped', u, err))));
    self.skipWaiting();
  })());
});

self.addEventListener('activate', e => {
  e.waitUntil((async () => {
    const names = await caches.keys();
    await Promise.all(names
      .filter(n => n.startsWith('hm-next-') && n !== CACHE)
      .map(n => caches.delete(n)));
    await self.clients.claim();
  })());
});

self.addEventListener('fetch', e => {
  const req = e.request;
  if (req.method !== 'GET') return;

  const url = new URL(req.url);

  // The basemap archive and any range request go straight to the network.
  // Returning a cached 200 for a request that asked for bytes N–M would hand
  // the pmtiles reader the wrong bytes and break the map silently.
  if (url.pathname.endsWith('.pmtiles') || req.headers.has('range')) return;

  // Also not cached here: the 7.3 MB building-footprint bundle. Every other
  // bundle is precached in SHELL above, but this one is bigger than all of
  // them put together, and ensureBundle() keeps the PARSED copy in IndexedDB
  // and reads that first - so a Cache Storage copy would be 7.3 MB of dead
  // weight that is never read after the first load. Straight to the network,
  // IndexedDB is the store of record. It is warmed at startup, so going
  // offline afterwards still has footprints.
  if (url.pathname.endsWith('boston_buildings.json.gz')) return;

  e.respondWith((async () => {
    // The page is network-first: cache-first on a document means the app
    // freezes at whatever shipped first and no amount of reloading fixes it.
    // Offline, the cached shell is still there one line down.
    if (req.mode === 'navigate') {
      try {
        // cache: 'reload' is the whole point. A plain fetch(req) is still
        // allowed to come out of the BROWSER's own HTTP cache, and GitHub
        // Pages serves this page with Cache-Control: max-age=600 - so for ten
        // minutes after a deploy the worker would hand back the previous
        // build and reloading could not fix it. This forces the request past
        // the HTTP cache to the network every time.
        const fresh = await fetch(req.url, { cache: 'reload', credentials: 'same-origin' });
        if (fresh.ok && fresh.type === 'basic') {
          const c = await caches.open(CACHE);
          c.put(req, fresh.clone()).catch(() => {});
        }
        return fresh;
      } catch (err) {
        return (await caches.match('./index.html', { ignoreVary: true }))
            || (await caches.match('./', { ignoreVary: true }))
            || Promise.reject(err);
      }
    }

    const hit = await caches.match(req, { ignoreVary: true });
    if (hit) return hit;
    try {
      const res = await fetch(req);
      // Only same-origin basic 200s are worth keeping; opaque responses can't
      // be inspected and would poison the cache with unverifiable bodies.
      if (res.ok && res.type === 'basic') {
        const c = await caches.open(CACHE);
        c.put(req, res.clone()).catch(() => {});
      }
      return res;
    } catch (err) {
      // Offline and never cached. Let it fail: the page's own handlers say
      // what is missing better than a stand-in response would.
      throw err;
    }
  })());
});
