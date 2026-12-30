// Runs in the extension's isolated world on the active page only.
(function findDownloads() {
  const urls = new Set();
  function add(raw) {
    if (!raw || urls.size>=100) return;
    try {
      const url=new URL(raw);
      if(!['https:','http:'].includes(url.protocol) || url.username || url.password ||
          /\.(m3u8|mpd)$/i.test(url.pathname)) return;
      url.hash='';
      if (new TextEncoder().encode(url.href).length<=8192) urls.add(url.href);
    } catch (_) {}
  }
  if (typeof location!=='undefined' && /(^|\.)youtube\.com$/i.test(location.hostname)) {
    const u=new URL(location.href);
    const id=u.pathname==='/watch'?u.searchParams.get('v'):u.pathname.match(/^\/(?:shorts|live)\/([\w-]{11})\/?$/)?.[1];
    if (/^[\w-]{11}$/.test(id||'')) add('https://www.youtube.com/watch?v='+id);
  } else {
    for (const media of document.querySelectorAll?.('video,audio') || []) {
      if (media.mediaKeys || media.srcObject) continue;
      add(media.currentSrc || media.src);
      for (const src of media.querySelectorAll('source[src]')) add(src.src);
    }
  }
  const links = document.links;
  for (let i = 0; i < Math.min(links.length, 5000) && urls.size < 100; i++) {
    try {
      const link = links[i];
      const url = new URL(link.href);
      if (!['https:', 'http:'].includes(url.protocol) || url.username || url.password) continue;
      if (!link.hasAttribute('download') &&
          !/\.(?:zip|7z|rar|tar|gz|bz2|xz|iso|pdf|docx?|xlsx?|pptx?|epub|mp[34]|mkv|webm|mov|wav|flac|jpg|jpeg|png|webp|exe|msi|dmg|pkg|apk)$/i.test(url.pathname)) continue;
      url.hash = '';
      if (new TextEncoder().encode(url.href).length <= 8192) urls.add(url.href);
    } catch (_) { /* Ignore invalid anchors. */ }
  }
  return Array.from(urls);
})();
