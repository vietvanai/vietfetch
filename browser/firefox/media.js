// Loaded only on a site explicitly granted by the user. Use direct sources, never MSE blobs.
(() => {
  if (window.top !== self || globalThis.__vietfetchMedia) return;
  globalThis.__vietfetchMedia=true;
  const host=document.createElement('div');
  host.dataset.vietfetch='media';
  host.style.cssText='all:initial;position:fixed;z-index:2147483645;pointer-events:auto';
  const button=document.createElement('button');
  button.style.cssText='background:#006c62;color:white;border:1px solid #ffffff70;font:600 14px system-ui;padding:8px 12px;border-radius:8px;cursor:pointer;box-shadow:0 2px 8px #0004';
  host.attachShadow({mode:'closed'}).appendChild(button);
  let active, busy=false;
  function link(el) {
    if (el.mediaKeys || el.srcObject) return;
    const href=el.currentSrc || el.src || el.querySelector('source[src]')?.src;
    if (!href) return;
    try {
      const u=new URL(href);
      if (['https:','http:'].includes(u.protocol) && !u.username && !u.password &&
          !/\.(?:m3u8|mpd)$/i.test(u.pathname) && u.href.length<=8192) return u.href;
    } catch (_) {}
  }
  function sync() {
    if (document.hidden) return;
    let next=null;
    for (const el of document.querySelectorAll('video,audio')) {
      const r=el.getBoundingClientRect();
      if (!link(el) || r.width<145 || r.height<25 || r.top<0 || r.top>=innerHeight-32 ||
          r.right<145 || r.left>=innerWidth-145 || (document.fullscreenElement && !document.fullscreenElement.contains(el))) continue;
      if (!next || !el.paused) next=el;
      if (!el.paused) break;
    }
    active=next;
    if (!active) { host.remove(); return; }
    if (!busy) button.textContent=active.tagName==='VIDEO'?'↓  Tải video':'↓  Tải âm thanh';
    const box=active.getBoundingClientRect();
    host.style.left=Math.max(5,box.left+10)+'px';
    host.style.top=Math.max(0,box.top+(active.tagName==='VIDEO'?10:-38))+'px';
    if (!host.isConnected) document.body.appendChild(host);
  }
  button.addEventListener('click',e=>{
    if (!e.isTrusted || busy || !active) return;
    e.stopPropagation();
    const url=link(active);
    if (!url) return sync();
    busy=true;
    button.textContent='Đang gửi…';
    chrome.runtime.sendMessage({action:'pageMedia',url},response=>{
      button.textContent=!chrome.runtime.lastError && response?.queued?'✓  Xác nhận trong VietFetch':'Kiểm tra kết nối';
      setTimeout(()=>{busy=false;sync()},3500);
    });
  });
  const timer=setInterval(sync,1000);
  document.addEventListener('play',sync,true);
  window.addEventListener('scroll',sync,true);
  chrome.runtime.onMessage.addListener(msg=>{
    if (msg.action!=='stopMedia') return;
    clearInterval(timer);host.remove();globalThis.__vietfetchMedia=false;
    document.removeEventListener('play',sync,true);
    window.removeEventListener('scroll',sync,true);
  });
  sync();
})();
