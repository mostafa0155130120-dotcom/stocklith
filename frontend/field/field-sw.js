const files = [
    "/field.html",
    "/field.js",
    "/reader/tesseract.min.js",
    "/reader/worker.min.js",
    "/reader/core.js",
    "/reader/ara.traineddata.gz",
    "/reader/eng.traineddata.gz",
  ],
  key = "malek-field-3.4.0";
self.addEventListener("install", (ev) =>
  ev.waitUntil(
    caches
      .open(key)
      .then((c) => c.addAll(files))
      .then(() => self.skipWaiting()),
  ),
);
self.addEventListener("activate", (ev) => ev.waitUntil(self.clients.claim()));
self.addEventListener("fetch", (ev) => {
  const u = new URL(ev.request.url);
  if (
    u.origin === location.origin &&
    files.includes(u.pathname) &&
    ev.request.method === "GET"
  )
    ev.respondWith(
      caches
        .open(key)
        .then((c) => c.match(u.pathname))
        .then((x) => x || fetch(ev.request)),
    );
});
