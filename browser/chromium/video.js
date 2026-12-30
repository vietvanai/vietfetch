// Only a trusted user click hands off the current video. Never inspect media URLs or cookies.
(() => {
  if (window.top !== window || window !== self) return;
  const host = document.createElement('div');
  host.style.cssText = 'all:initial;position:absolute;top:14px;left:14px;z-index:2147483646;pointer-events:auto';
  host.dataset.vietfetch = 'video';
  const shadow = host.attachShadow({mode:'closed'});
  const button = document.createElement('button');
  button.type = 'button';
  button.style.cssText = 'display:flex;align-items:center;gap:8px;background:#006c62;color:#fff;font:600 14px/20px system-ui,sans-serif;border:1px solid #ffffff60;border-radius:9px;padding:8px 13px;cursor:pointer;box-shadow:0 2px 10px #0005';
  const label = '↓  Tải về · VietFetch   ›';
  button.textContent = label;
  button.title = 'Chọn chất lượng và nơi lưu trong VietFetch';
  button.setAttribute('aria-live','polite');
  shadow.appendChild(button);
  let active, timer;
  const current = () => {
    const url = new URL(location.href);
    const id = url.pathname === '/watch' ? url.searchParams.get('v') :
      url.pathname.match(/^\/(?:shorts|live)\/([\w-]{11})\/?$/)?.[1];
    return /^[\w-]{11}$/.test(id || '') ? id : null;
  };
  function reset() {
    clearTimeout(timer);
    button.disabled = false;
    button.textContent = label;
    button.style.background = '#006c62';
  }
  function sync() {
    const id = current();
    if (active !== id) { active = id; reset(); }
    const video = id && [...document.querySelectorAll('video')].find(v => v.clientWidth > 120 && v.clientHeight > 80);
    const player = video && (video.closest('.html5-video-player, #movie_player, #player-container, #player') || video.parentElement);
    anchor = player || (id && document.querySelector('ytd-watch-flexy #player, #movie_player, #player-container'));
    place();
  }
  // YouTube overlays and error panels can cover the player stacking context.
  // Anchor to its screen bounds instead, including during scroll and theatre mode.
  let anchor, frame;
  function place() {
    frame = 0;
    const box = anchor?.getBoundingClientRect?.();
    const full = document.fullscreenElement;
    if (!box || box.width<180 || box.height<90 || box.bottom<100 || box.right<140 ||
        box.top<0 || box.top>=innerHeight-55 || box.left>=innerWidth-140 ||
        anchor.classList.contains('ad-showing') || anchor.closest('ytd-miniplayer') ||
        (full && !full.contains(anchor) && !anchor.contains(full))) {
      if (host.parentNode) host.remove();
      return;
    }
    const parent = full || document.body;
    if (host.parentNode !== parent) parent.appendChild(host);
    host.style.position = full ? 'absolute' : 'fixed';
    host.style.top = (full ? 14 : box.top+14)+'px';
    host.style.left = (full ? 14 : Math.max(0,box.left)+14)+'px';
  }
  function schedule() {
    if (!frame) frame=requestAnimationFrame(place);
  }
  window.addEventListener('scroll',schedule,true);
  window.addEventListener('resize',schedule);
  for (const event of ['mousedown','pointerdown','keydown','dblclick']) {
    button.addEventListener(event, e => e.stopPropagation());
  }
  button.addEventListener('click', e => {
    e.stopPropagation();
    if (!e.isTrusted || !active || current() !== active || button.disabled) return;
    const id = active;
    button.disabled = true;
    button.textContent = 'Đang mở VietFetch…';
    function show(ok) {
      if (active !== id) return;
      button.textContent = ok ? '✓  Xác nhận trong VietFetch' : 'Mở VietFetch → Trình duyệt → Kết nối';
      button.style.background = ok ? '#006c62' : '#903c21';
      timer = setTimeout(reset, 5000);
    }
    try {
      chrome.runtime.sendMessage({action:'video', id}, reply => show(!chrome.runtime.lastError && reply?.queued));
    } catch (_) { show(false); }
  });
  document.addEventListener('yt-navigate-finish',sync);
  document.addEventListener('loadedmetadata',sync,true);
  document.addEventListener('fullscreenchange',sync);
  window.addEventListener('popstate',sync);
  setInterval(() => { if (!document.hidden) sync(); },800);
  sync();
})();
