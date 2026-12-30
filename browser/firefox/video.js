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
  const help = document.createElement('section');
  help.style.cssText='display:none;width:min(302px,86vw);box-sizing:border-box;border-radius:12px;padding:15px;background:#fff;color:#15343a;border:1px solid #cadbdc;box-shadow:0 5px 22px #0003;font:14px/1.45 system-ui,sans-serif';
  const heading = document.createElement('strong');
  heading.textContent='Chưa kết nối VietFetch';
  const close=document.createElement('button');
  close.type='button';
  close.style.cssText='float:right;cursor:pointer;border:0;background:none;font:20px/1 system-ui;color:#40575c';
  close.textContent='×';
  close.setAttribute('aria-label','Đóng');
  const message=document.createElement('p');
  message.textContent='Mở VietFetch, vào Trình duyệt → Kết nối. Bạn cũng có thể sao chép link rồi dán vào Thêm URL.';
  message.style.cssText='margin:8px 0 12px;color:#36545a;overflow-wrap:anywhere';
  message.setAttribute('aria-live','polite');
  const tip=message.textContent;
  const copy=document.createElement('button');
  const retry=document.createElement('button');
  copy.type=retry.type='button';
  copy.textContent='Sao chép link';
  retry.textContent='Thử lại';
  copy.style.cssText=retry.style.cssText='border:0;border-radius:7px;padding:8px 13px;margin-right:8px;cursor:pointer;font:600 13px system-ui;background:#006c62;color:white';
  retry.style.background='#e4f4f1'; retry.style.color='#00584f';
  help.append(close,heading,message,copy,retry);
  shadow.appendChild(help);
  let active, timer, attempt=0;
  const current = () => {
    const url = new URL(location.href);
    const id = url.pathname === '/watch' ? url.searchParams.get('v') :
      url.pathname.match(/^\/(?:shorts|live)\/([\w-]{11})\/?$/)?.[1];
    return /^[\w-]{11}$/.test(id || '') ? id : null;
  };
  function reset() {
    clearTimeout(timer);
    attempt++;
    help.style.display='none';
    button.style.display='flex';
    message.textContent=tip;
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
        box.top>=innerHeight-55 || box.left>=innerWidth-140 ||
        anchor.classList.contains('ad-showing') || anchor.closest('ytd-miniplayer') ||
        (full && !full.contains(anchor) && !anchor.contains(full))) {
      if (host.parentNode) host.remove();
      return;
    }
    const parent = full || document.body;
    if (host.parentNode !== parent) parent.appendChild(host);
    host.style.position = full ? 'absolute' : 'fixed';
    host.style.top = (full ? 14 : Math.max(66,box.top+14))+'px';
    host.style.left = (full ? 14 : Math.max(0,box.left)+14)+'px';
  }
  function schedule() {
    if (!frame) frame=requestAnimationFrame(place);
  }
  window.addEventListener('scroll',schedule,true);
  window.addEventListener('resize',schedule);
  for (const event of ['mousedown','pointerdown','keydown','dblclick']) {
    shadow.addEventListener(event, e => e.stopPropagation());
  }
  close.addEventListener('click',e=>{ e.stopPropagation();reset();button.focus(); });
  help.addEventListener('keydown',e=>{ if(e.key==='Escape'){reset();button.focus();} });
  copy.addEventListener('click',async e=>{
    e.stopPropagation();
    if (!e.isTrusted || !active || active!==current()) return;
    const request=attempt;
    const link='https://www.youtube.com/watch?v='+active;
    try {
      await navigator.clipboard.writeText(link);
      if (attempt===request) message.textContent='Đã sao chép. Mở VietFetch → Thêm URL và dán liên kết.';
    } catch (_) {
      if (attempt===request) message.textContent=link;
    }
  });
  function send(e) {
    e.stopPropagation();
    if (!e.isTrusted || !active || current() !== active) return;
    if (e.currentTarget===retry) reset();
    if (button.disabled) return;
    const request=++attempt;
    const id = active;
    button.disabled = true;
    button.textContent = 'Đang mở VietFetch…';
    function show(ok) {
      if (active !== id || request!==attempt) return;
      if (!ok) {
        button.style.display='none';
        help.style.display='block';
        return;
      }
      button.textContent = '✓  Xác nhận trong VietFetch';
      button.style.background = '#006c62';
      timer = setTimeout(reset, 5000);
    }
    try {
      chrome.runtime.sendMessage({action:'video', id}, reply => show(!chrome.runtime.lastError && reply?.queued));
    } catch (_) { show(false); }
  }
  button.addEventListener('click',send);
  retry.addEventListener('click',send);
  document.addEventListener('yt-navigate-finish',sync);
  document.addEventListener('loadedmetadata',sync,true);
  document.addEventListener('fullscreenchange',sync);
  window.addEventListener('popstate',sync);
  setInterval(() => { if (!document.hidden) sync(); },800);
  sync();
})();
