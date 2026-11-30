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
const CACHE = 'hm-next-v1';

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
  // PAGES a worker controls, not which requests those pages may make, so this
  // is both cacheable here and served from here.
  '../boston_hydrants.json.gz',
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

  e.respondWith((async () => {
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
      // Offline and not in the cache. A navigation still gets the app shell,
      // so the page comes up and can say what is missing.
      if (req.mode === 'navigate') {
        const shell = await caches.match('./index.html', { ignoreVary: true });
        if (shell) return shell;
      }
      throw err;
    }
  })());
});
