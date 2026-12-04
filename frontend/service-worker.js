/* BrailleX PWA Service Worker — Offline Asset Caching & Navigation Fallback */
const CACHE_NAME = "braillex-static-v1";
const STATIC_ASSETS = [
  "/",
  "/index.html",
  "/login.html",
  "/register.html",
  "/dashboard.html",
  "/translator.html",
  "/keyboard.html",
  "/pdf_converter.html",
  "/image_recognition.html",
  "/voice_assistant.html",
  "/learning.html",
  "/history.html",
  "/documents.html",
  "/settings.html",
  "/admin.html",
  "/offline.html",
  "/manifest.json",
  "/assets/logo.svg",
  "/css/style.css",
  "/css/dashboard.css",
  "/css/responsive.css",
  "/css/accessibility.css",
  "/js/offline_braille.js",
  "/js/offline_db.js",
  "/js/api.js",
  "/js/app.js",
  "/js/auth.js",
  "/js/dashboard.js",
  "/js/translator.js",
  "/js/keyboard.js",
  "/js/pdf.js",
  "/js/image.js",
  "/js/voice.js",
  "/js/learning.js",
  "/js/history.js",
  "/js/documents.js",
  "/js/settings.js",
  "/js/admin.js"
];

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) => cache.addAll(STATIC_ASSETS)).then(() => self.skipWaiting())
  );
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys().then((keys) =>
      Promise.all(keys.filter((k) => k !== CACHE_NAME).map((k) => caches.delete(k)))
    ).then(() => self.clients.claim())
  );
});

self.addEventListener("fetch", (event) => {
  const { request } = event;
  const url = new URL(request.url);

  // Never cache /api/ requests in service worker static cache; let JS handle offline fallback
  if (url.pathname.startsWith("/api/")) {
    return;
  }

  if (request.mode === "navigate") {
    event.respondWith(
      fetch(request)
        .then((res) => {
          const copy = res.clone();
          caches.open(CACHE_NAME).then((cache) => cache.put(request, copy));
          return res;
        })
        .catch(() =>
          caches.match(request).then((cached) => cached || caches.match("/offline.html"))
        )
    );
    return;
  }

  event.respondWith(
    caches.match(request).then(
      (cached) =>
        cached ||
        fetch(request).then((res) => {
          if (res.ok && request.method === "GET") {
            const copy = res.clone();
            caches.open(CACHE_NAME).then((cache) => cache.put(request, copy));
          }
          return res;
        })
    )
  );
});
