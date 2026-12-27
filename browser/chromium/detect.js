// Runs in the extension's isolated world on the active page only.
(function findDownloads() {
  const urls = new Set();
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
