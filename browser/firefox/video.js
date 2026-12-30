// Only a trusted user click hands off the current video. Never inspect media URLs or cookies.
(() => {
  if (window.top !== window || window !== self) return;
  const host = document.createElement('div');
  host.style.cssText = 'all:initial;position:absolute;top:14px;left:14px;z-index:2147483646;pointer-events:auto';
  host.dataset.vietfetch = 'video';
  const shadow = host.attachShadow({mode:'closed'});
  // Closed shadow DOM isolates controls from player styles. Only the ceiling is saved.
  const style = document.createElement('style');
  style.textContent = `
    *{box-sizing:border-box}
    button{font:600 14px/20px system-ui,sans-serif;cursor:pointer;border:none;color:inherit;background:none}
    button:focus-visible{outline:3px solid #eeb34e;outline-offset:-3px}
    .bar{display:inline-flex;color:white;border-radius:10px;background:#006c62;
      border:1px solid #ffffff68;box-shadow:0 3px 14px #00191652;overflow:hidden}
    .bar button{display:flex;align-items:center;justify-content:center;gap:8px;padding:9px 12px;white-space:nowrap}
    .bar button:hover{background:#005c54}
    .bar button:disabled{cursor:wait}
    .bar .toggle{font-size:13px;border-left:1px solid #ffffff55;background:#004f4a;min-width:86px}
    .toggle::after{content:'';width:6px;height:6px;transform:rotate(45deg);border:solid;border-width:0 1.7px 1.7px 0;margin:-4px 2px 0 0}
    .toggle[aria-expanded=true]::after{transform:rotate(225deg);margin-top:3px}
    .menu{width:min(282px,89vw);margin-top:6px;background:white;border:1px solid #cddfdd;color:#17373d;
      border-radius:13px;padding:14px;box-shadow:0 8px 24px #00191642;font:14px/1.45 system-ui,sans-serif;
      max-height:min(300px, calc(100vh - 130px));overflow:auto}
    .grid{margin:10px 0;display:grid;grid-template-columns:repeat(3,1fr);gap:6px}
    .grid button{background:#eff4f5;border:1px solid transparent;border-radius:7px;padding:7px 0;font-size:13px}
    .grid button:hover{border-color:#008577}
    .grid [aria-checked=true]{color:white;background:#006c62}
    small{display:block;color:#465f64;font-size:13px}
    @media(max-width:360px){.bar button{padding:7px 9px}.bar .toggle{min-width:74px}}
  `;
  const bar=document.createElement('div');
  bar.className='bar';
  const button = document.createElement('button');
  const toggle = document.createElement('button');
  button.type=toggle.type='button';
  toggle.className='toggle';
  toggle.setAttribute('aria-expanded','false');
  toggle.setAttribute('aria-controls','vf-options');
  toggle.setAttribute('aria-haspopup','menu');
  button.title='Xác nhận liên kết và nơi lưu trong VietFetch';
  button.setAttribute('aria-live','polite');
  const icon=document.createElementNS('http://www.w3.org/2000/svg','svg');
  icon.setAttribute('width','18');icon.setAttribute('height','18');icon.setAttribute('aria-hidden','true');
  const path=document.createElementNS(icon.namespaceURI,'path');
  path.setAttribute('d','M9 2v10m-4-4 4 4 4-4M2 12v4h14v-4');
  path.setAttribute('stroke','currentColor');path.setAttribute('stroke-width','1.8');
  path.setAttribute('stroke-linecap','round');path.setAttribute('stroke-linejoin','round');
  path.setAttribute('fill','none');icon.appendChild(path);
  const label='Tải về · VietFetch';
  button.append(icon,label);
  bar.append(button,toggle);
  const menu=document.createElement('section');
  menu.className='menu';menu.hidden=true;menu.id='vf-options';
  const title=document.createElement('strong');
  title.textContent='Chất lượng tối đa';
  const grid=document.createElement('div');
  grid.className='grid';grid.setAttribute('role','menu');grid.setAttribute('aria-label',title.textContent);
  const note=document.createElement('small');
  note.textContent='Bấm Tải về để mở VietFetch. Chất lượng thực tế tùy thuộc vào video.';
  menu.append(title,grid,note);
  shadow.append(style,bar,menu);
  const heights=[0,2160,1440,1080,720,480,360,240,144];
  let height=0, changed=false;
  function choose(value){
    height=heights.includes(value)?value:0;
    toggle.textContent=height?height+'p':'Tự động';
    toggle.title='Chất lượng tối đa · '+toggle.textContent;
    [...grid.children].forEach((b,i)=>b.setAttribute('aria-checked',String(heights[i]===height)));
  }
  function dismiss(focus=false){
    menu.hidden=true;
    toggle.setAttribute('aria-expanded','false');
    if(focus) toggle.focus({preventScroll:true});
  }
  for(const value of heights){
    const option=document.createElement('button');
    option.type='button';option.setAttribute('role','menuitemradio');
    option.textContent=value?value+'p':'Tự động';
    option.addEventListener('click',e=>{
      if(!e.isTrusted)return;
      changed=true;
      choose(value);dismiss(true);
      try{ chrome.storage.local.set({videoHeight:value},()=>void chrome.runtime.lastError); }catch(_){}
    });
    grid.appendChild(option);
  }
  choose(0);
  try{ chrome.storage.local.get('videoHeight',v=>{
    if(!chrome.runtime.lastError && !changed)choose(v?.videoHeight);
  }); }catch(_){}
  toggle.addEventListener('click',e=>{
    if(!e.isTrusted)return;
    if(!menu.hidden)return dismiss(true);
    menu.hidden=false;toggle.setAttribute('aria-expanded','true');
    grid.children[heights.indexOf(height)].focus({preventScroll:true});
  });
  shadow.addEventListener('keydown',e=>{
    if(menu.hidden)return;
    if(e.key==='Escape'){e.preventDefault();dismiss(true);return;}
    const delta={ArrowUp:-3,ArrowDown:3,ArrowLeft:-1,ArrowRight:1}[e.key];
    if(delta && e.target.parentNode===grid){
      e.preventDefault();
      const i=[...grid.children].indexOf(e.target);
      grid.children[(i+delta+heights.length)%heights.length].focus();
    }
  });
  document.addEventListener('pointerdown',e=>{if(e.target!==host)dismiss();},true);
  host.addEventListener('focusout',()=>queueMicrotask(()=>{if(!shadow.activeElement)dismiss();}));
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
    dismiss();
    bar.style.display='inline-flex';
    toggle.style.display='flex';
    message.textContent=tip;
    button.disabled = false;
    button.replaceChildren(icon,label);
    button.style.background = '#006c62';
  }
  function sync() {
    const id = current();
    if (active !== id) { active = id; reset(); }
    const visible = v => v.clientWidth>120 && v.clientHeight>80 &&
      v.getBoundingClientRect().bottom>0 && v.getBoundingClientRect().top<innerHeight &&
      !v.closest('ytd-miniplayer, [hidden], ytd-reel-video-renderer:not([is-active])');
    const video = id && ([...document.querySelectorAll('#movie_player video, #player-container video')].find(visible) ||
        [...document.querySelectorAll('video')].find(visible));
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
  for (const event of ['mousedown','pointerdown','keydown','keyup','click','dblclick']) {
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
    dismiss();
    toggle.style.display='none';
    button.disabled = true;
    button.textContent = 'Đang mở VietFetch…';
    function show(ok) {
      if (active !== id || request!==attempt) return;
      if (!ok) {
        bar.style.display='none';
        help.style.display='block';
        return;
      }
      button.textContent = '✓  Xác nhận trong VietFetch';
      button.style.background = '#006c62';
      timer = setTimeout(reset, 5000);
    }
    try {
      chrome.runtime.sendMessage({action:'video', id, height}, reply => {
        const ok=!chrome.runtime.lastError && reply?.queued;
        if (!ok && request===attempt && reply?.code==='invalid_request')
          message.textContent='Cập nhật VietFetch và tải lại tiện ích, hoặc chọn Tự động để thử lại.';
        show(ok);
      });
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
