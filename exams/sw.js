/* Exam practice offline: a page you opened once opens again without internet. The saved copy shows at once, a new one is fetched behind it. */
var C='ol-exams-1';
self.addEventListener('install',function(){self.skipWaiting()});
self.addEventListener('activate',function(e){e.waitUntil(caches.keys().then(function(k){return Promise.all(k.filter(function(x){return x.indexOf('ol-exams-')===0&&x!==C}).map(function(x){return caches.delete(x)}))}).then(function(){return self.clients.claim()}).then(function(){
  /* the first page ever opened was loaded before this helper existed: save it now */
  return self.clients.matchAll({type:'window'}).then(function(w){return caches.open(C).then(function(c){return Promise.all(w.map(function(x){var u=new URL(x.url);return u.pathname.indexOf('/exams/')===0?c.add(u.origin+u.pathname)['catch'](function(){}):0}))})})}))});
self.addEventListener('fetch',function(e){
  var r=e.request,u=new URL(r.url);
  if(r.method!=='GET')return;
  var page=u.origin===location.origin&&u.pathname.indexOf('/exams/')===0,font=/(^|\.)fonts\.(googleapis|gstatic)\.com$/.test(u.hostname),badge=u.origin===location.origin&&u.pathname.indexOf('/assets/badges/')===0;
  if(!page&&!font&&!badge)return;
  var key=page?u.origin+u.pathname:r.url;
  e.respondWith(caches.open(C).then(function(c){return c.match(key).then(function(hit){
    var net=fetch(r).then(function(a){if(a&&(a.ok||a.type==='opaque'))c.put(key,a.clone());return a});
    if(hit){e.waitUntil(net['catch'](function(){}));return hit}
    return net;
  })}));
});
