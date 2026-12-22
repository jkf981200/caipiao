/* 双色球工作台 Service Worker：缓存应用外壳，离线也能打开。
   开奖数据 ./data/draws.json 不在这里缓存，由页面自己请求并写入 localStorage。 */
const CACHE = "ssq-workbench-v1";
const SHELL = [
  "./",
  "./index.html",
  "./seed-data.js",
  "./manifest.webmanifest",
  "./icons/icon-192.png",
  "./icons/icon-512.png",
  "./icons/icon-180.png",
  "./icons/favicon-64.png"
];

self.addEventListener("install", event => {
  event.waitUntil(
    caches.open(CACHE).then(cache => cache.addAll(SHELL)).then(() => self.skipWaiting())
  );
});

self.addEventListener("activate", event => {
  event.waitUntil(
    caches.keys()
      .then(keys => Promise.all(keys.filter(k => k !== CACHE).map(k => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener("fetch", event => {
  const req = event.request;
  if(req.method !== "GET") return;
  let url;
  try { url = new URL(req.url); } catch (e) { return; }
  if(url.origin !== self.location.origin) return;
  // 开奖数据始终走网络（页面会自己缓存到 localStorage）
  if(url.pathname.indexOf("/data/") >= 0) return;

  if(req.mode === "navigate"){
    event.respondWith(
      fetch(req).then(resp => {
        if(resp && resp.ok){
          const copy = resp.clone();
          caches.open(CACHE).then(cache => cache.put("./index.html", copy)).catch(() => {});
        }
        return resp;
      }).catch(() => caches.match("./index.html").then(hit => hit || caches.match("./")))
    );
    return;
  }

  event.respondWith(
    caches.match(req).then(hit => {
      if(hit) return hit;
      return fetch(req).then(resp => {
        if(resp && resp.ok){
          const copy = resp.clone();
          caches.open(CACHE).then(cache => cache.put(req, copy)).catch(() => {});
        }
        return resp;
      });
    })
  );
});
