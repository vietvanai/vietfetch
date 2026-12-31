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
    .menu{width:min(314px, calc(100vw - 24px));margin-top:6px;background:white;border:1px solid #cddfdd;color:#17373d;
      border-radius:13px;padding:14px;box-shadow:0 8px 24px #00191642;font:14px/1.45 system-ui,sans-serif;
      max-height:min(450px, calc(100vh - 84px));overflow:auto}
    .grid{margin:10px 0;display:grid;grid-template-columns:repeat(3,1fr);gap:6px}
    .grid button{background:#eff4f5;border:1px solid transparent;border-radius:7px;padding:7px 0;font-size:13px}
    .grid button:hover{border-color:#008577}
    .grid [aria-checked=true]{color:white;background:#006c62}
    small{display:block;color:#465f64;font-size:13px}
    .grid span{display:block;font-size:11px;font-weight:500;line-height:16px}
    .grid button:disabled{color:#7e9194;background:#f6f8f8;cursor:default;border-color:transparent}
    .grid button:disabled[aria-checked=true]{border:1px dashed #759492}
    .query{display:block;width:100%;background:#e1f3ee;color:#00584f;border-radius:8px;
      font-size:13px;padding:9px 4px;margin:10px 0 0}
    .query:hover{background:#d0eee6}
    .query:disabled{cursor:wait}
    .query[hidden]{display:none}
    .stop{color:#85361a;background:#fff1e9}
    .stop:hover{background:#fbe3d3}
    .saving{display:flex;gap:5px;margin:10px 0;align-items:center}
    .saving[hidden]{display:none}
    .saving button{padding:5px 7px;flex:1;border:1px solid #bedbd5;border-radius:6px;background:#fff;color:#00665b;font-size:12px}
    .saving button:disabled{color:#748684;background:#f5f7f7;border-color:#e5ecea;cursor:default}
    .saving button:hover:not(:disabled):not([aria-pressed=true]){background:#e2f4ee}
    .saving button[aria-pressed=true]{background:#00665b;border-color:#00665b;color:white}
    .bar button[aria-disabled=true]{background:#425b5a}
    .menu strong{font-size:15px}
    .menu small[role=status]{line-height:1.4}
    .menu small.warn{color:#923916}
    .bar{max-width:calc(100vw - 24px)}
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
  const intro='Chọn giới hạn rồi bấm Tải về. Bạn sẽ xác nhận nơi lưu trong VietFetch.';
  note.setAttribute('role','status');
  const query=document.createElement('button');
  query.type='button';query.className='query';
  const checkLabel='Kiểm tra chất lượng và dung lượng';
  // A size preference is local to this video, never sent as a download command.
  const saving=document.createElement('div');
  saving.className='saving';saving.hidden=true;
  saving.setAttribute('role','group');
  saving.setAttribute('aria-label','Gợi ý theo dung lượng ước tính');
  const caps=[25,50,100];
  let known=[],blocked=false;
  for (const cap of caps) {
    const b=document.createElement('button');
    b.type='button';b.textContent='≤ '+cap+' MiB';
    b.title='Chọn chất lượng cao nhất có dung lượng ước tính không quá '+cap+' MiB';
    b.addEventListener('click',e=>{
      if(!e.isTrusted || b.disabled || query.disabled || !active || active!==current())return;
      const best=known.find(v=>Number.isSafeInteger(v.size)&&v.size>0&&v.size<=cap*2**20);
      if(!best)return;
      const limit=heights.slice(1).reverse().find(h=>h>=best.height);
      if(!limit)return;
      changed=true;
      choose(limit);
      try{ chrome.storage.local.set({videoHeight:limit},()=>void chrome.runtime.lastError); }catch(_){}
      [...saving.children].forEach(child=>child.setAttribute('aria-pressed',String(child===b)));
      note.textContent='Gợi ý '+best.height+'p · '+formatSize(best.size)+'. Bấm Tải về để xác nhận nơi lưu.';
      note.className='';
      place();
    });
    saving.appendChild(b);
  }
  const stop=document.createElement('button');
  stop.type='button'; stop.className='query stop';
  stop.textContent='Dừng chờ'; stop.hidden=true;
  menu.append(title,grid,saving,note,query,stop);
  shadow.append(style,bar,menu);
  const heights=[0,2160,1440,1080,720,480,360,240,144];
  let height=0, changed=false;
  function choose(value){
    height=heights.includes(value)?value:0;
    [...saving.children].forEach(b=>b.setAttribute('aria-pressed','false'));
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
      if(!e.isTrusted || option.disabled || query.disabled)return;
      changed=true;
      choose(value);
      if(known.length)note.textContent='MP4 có âm thanh · Dung lượng ước tính.';
      dismiss(true);
      try{ chrome.storage.local.set({videoHeight:value},()=>void chrome.runtime.lastError); }catch(_){}
    });
    grid.appendChild(option);
  }
  // No network access on page load. Results live only until the video changes.
  let queryToken=0, deadline, lastResult=null, restriction=null;
  const reasons={
    sign_in:'YouTube yêu cầu xác minh. Hãy dùng tùy chọn tải chính thức nếu có.',
    private:'Video riêng tư hoặc giới hạn người xem.',
    protected:'Không hỗ trợ tải nội dung được bảo vệ.',
    gone:'Video không còn khả dụng.',
    live:'Không hỗ trợ video trực tiếp hoặc sắp phát.',
    refused:'Máy chủ từ chối yêu cầu. Vui lòng thử lại sau.',
    network:'Không kết nối được YouTube. Hãy kiểm tra mạng.',
    no_formats:'Chưa tìm thấy MP4 phù hợp có cả hình và tiếng.',
    missing:'Cần cài đầy đủ VietFetch để kiểm tra video.',
    busy:'VietFetch đang bận. Vui lòng thử lại sau.',
    invalid_request:'Hãy cập nhật cả ứng dụng và tiện ích lên RC10.',
    unavailable:'Mở VietFetch và kiểm tra kết nối trình duyệt.'
  };
  function formatSize(bytes){
    if(!Number.isSafeInteger(bytes) || bytes<=0)return 'Chưa rõ';
    const unit=bytes>=2**30?'GiB':bytes>=2**20?'MiB':'KiB';
    const n=bytes/({GiB:2**30,MiB:2**20,KiB:1024}[unit]);
    return '≈ '+n.toLocaleString('vi-VN',{maximumFractionDigits:1})+' '+unit;
  }
  function results(data){
    clearTimeout(deadline);
    const restoreFocus=!stop.hidden && shadow.activeElement===stop;
    query.disabled=false;
    query.hidden=false;
    stop.hidden=true;
    lastResult=data;
    const formats=data?.code==='formats' && Array.isArray(data.variants) && data.variants.length
      ? data.variants : null;
    known=formats||[];
    // A timeout or disconnected host does not disprove a known restriction.
    // Clear it only on navigation or a successful public catalogue check.
    if(!data || formats)restriction=null;
    else if(['sign_in','private','gone','protected','live','refused'].includes(data.code))restriction=data.code;
    blocked=!!restriction;
    button.setAttribute('aria-disabled',String(blocked));
    saving.hidden=!formats;
    [...saving.children].forEach((b,i)=>{
      b.disabled=!known.some(v=>Number.isSafeInteger(v.size)&&v.size>0&&v.size<=caps[i]*2**20);
      b.setAttribute('aria-pressed','false');
    });
    query.textContent=formats?'Kiểm tra lại':data?'Thử kiểm tra lại':checkLabel;
    note.className=data&&!formats?'warn':'';
    note.textContent=formats?'MP4 có âm thanh · Dung lượng ước tính. Dấu gạch ngang chỉ mức không có sẵn.':
      data?(reasons[data.code]||reasons.unavailable):intro;
    if(blocked && data.code!==restriction)
      note.textContent+=' '+reasons[restriction];
    [...grid.children].forEach((option,i)=>{
      const limit=heights[i];
      option.disabled=false;
      option.textContent=limit?limit+'p':'Tự động';
      if(!formats)return;
      // Each variant belongs to the smallest standard ceiling that fits it.
      const variant=limit?formats.find(v=>v.height<=limit && v.height>(heights[i+1]||0)):formats[0];
      option.disabled=!variant;
      const size=document.createElement('span');
      size.textContent=variant?formatSize(variant.size):'—';
      if(limit && variant)option.textContent=variant.height+'p';
      option.append(size);
    });
    if(formats && grid.children[heights.indexOf(height)].disabled){
      note.textContent='Mức đã lưu không có sẵn. Chọn mức khác hoặc Tự động trước khi tải.';
    }
    if(restoreFocus && !menu.hidden)query.focus({preventScroll:true});
    place();
  }
  stop.addEventListener('click',e=>{
    if(!e.isTrusted || !query.disabled || !active || current()!==active)return;
    queryToken++;
    results(lastResult);
    note.textContent='Đã dừng chờ. '+note.textContent;
    place();
  });
  query.addEventListener('click',e=>{
    if(!e.isTrusted || !active || active!==current() || query.disabled)return;
    const key=active, token=++queryToken;
    query.disabled=true;
    query.hidden=true;
    stop.hidden=false;
    stop.focus({preventScroll:true});
    saving.hidden=true;
    button.setAttribute('aria-disabled','true');
    note.className='';
    note.textContent='Đang kiểm tra nguồn công khai có hình và tiếng…';
    place();
    function finish(data){
      if(token!==queryToken || key!==active || key!==current())return;
      queryToken++;
      results(data||{code:'unavailable'});
    }
    deadline=setTimeout(()=>finish({code:'network'}),60000);
    try{
      chrome.runtime.sendMessage({action:'video_info',id:key},reply=>{
        finish(chrome.runtime.lastError?null:reply);
      });
    }catch(_){finish(null);}
  });
  choose(0);
  try{ chrome.storage.local.get('videoHeight',v=>{
    if(!chrome.runtime.lastError && !changed)choose(v?.videoHeight);
  }); }catch(_){}
  toggle.addEventListener('click',e=>{
    if(!e.isTrusted)return;
    if(!menu.hidden)return dismiss(true);
    menu.hidden=false;toggle.setAttribute('aria-expanded','true');
    place();
    const selected=grid.children[heights.indexOf(height)];
    (selected.disabled?grid.children[0]:selected).focus({preventScroll:true});
  });
  shadow.addEventListener('keydown',e=>{
    if(menu.hidden)return;
    if(e.key==='Escape'){e.preventDefault();dismiss(true);return;}
    const delta={ArrowUp:-3,ArrowDown:3,ArrowLeft:-1,ArrowRight:1}[e.key];
    if(e.target.parentNode!==grid)return;
    if(e.key==='Home' || e.key==='End'){
      e.preventDefault();
      const enabled=[...grid.children].filter(b=>!b.disabled);
      enabled[e.key==='Home'?0:enabled.length-1].focus();
    }
    if(delta){
      e.preventDefault();
      const i=[...grid.children].indexOf(e.target);
      for(let step=1;step<=heights.length;step++){
        const next=grid.children[(i+step*delta+heights.length*4)%heights.length];
        if(!next.disabled){next.focus();break;}
      }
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
    if (active !== id) { active = id; queryToken++; reset(); results(null); }
    const visible = v => v.clientWidth>120 && v.clientHeight>80 &&
      v.getBoundingClientRect().bottom>0 && v.getBoundingClientRect().top<innerHeight &&
      !v.closest('ytd-miniplayer, [hidden], ytd-reel-video-renderer:not([is-active])');
    const target = '#movie_player, .html5-video-player, #player-container, ytd-watch-flexy #player';
    const playerVideo = id && [...document.querySelectorAll(
      '#movie_player video, .html5-video-player video, #player-container video, ytd-reel-video-renderer[is-active] video'
    )].find(visible);
    anchor = playerVideo?.closest(target) || playerVideo?.parentElement ||
      (id && [...document.querySelectorAll(target)].find(visible));
    // On slow navigation a watch page may have no player yet. Keep a compact
    // entry point until it mounts, without attaching to unrelated preview videos.
    const main=id && document.querySelector('ytd-watch-flexy:not([hidden]) #player, #movie_player');
    const rect=main?.getBoundingClientRect();
    suppressed = !id || !!document.querySelector('.ad-showing, .ad-interrupting') ||
      (!anchor && (document.querySelector('ytd-miniplayer:not([hidden]) video') ||
       (rect && rect.height>90 && (rect.bottom<100 || rect.top>=innerHeight))));
    place();
  }
  let anchor, frame, suppressed=true;
  function place() {
    frame = 0;
    const box = anchor?.getBoundingClientRect?.();
    const full = document.fullscreenElement;
    if (!active || active!==current() || suppressed || !document.body ||
        (box && (box.bottom<100 || box.right<140 || box.top>=innerHeight-55 || box.left>=innerWidth-140)) ||
        (full && (!anchor || (!full.contains(anchor) && !anchor.contains(full))))) {
      if (host.parentNode) host.remove();
      return;
    }
    const parent = full || document.body;
    if (host.parentNode !== parent) parent.appendChild(host);
    host.style.position = full ? 'absolute' : 'fixed';
    const top = full?14:Math.max(66,(box?.top||0)+14);
    const left = full?14:(box?.left||0)+14;
    const expanded = !menu.hidden || help.style.display==='block';
    const width = expanded?Math.min(314,innerWidth-24):host.offsetWidth;
    host.style.left = Math.max(10,Math.min(left,innerWidth-width-12))+'px';
    host.style.top = Math.max(8,Math.min(top,innerHeight-host.offsetHeight-10))+'px';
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
    if(query.disabled || blocked || grid.children[heights.indexOf(height)].disabled){
      menu.hidden=false;toggle.setAttribute('aria-expanded','true');
      grid.children[0].focus({preventScroll:true});
      place();
      return;
    }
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
        help.style.display='block';place();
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
  document.addEventListener('visibilitychange',sync);
  window.addEventListener('pageshow',sync);
  document.addEventListener('loadedmetadata',sync,true);
  document.addEventListener('fullscreenchange',sync);
  window.addEventListener('popstate',sync);
  // Watch the current player for ad transitions instead of scanning every DOM change.
  const watcher = new MutationObserver(sync);
  let observed;
  function track(){
    if(document.hidden)return;
    sync();
    if(observed!==anchor){
      watcher.disconnect();observed=anchor;
      if(anchor)watcher.observe(anchor,{attributes:true,attributeFilter:['class','hidden']});
    }
  }
  setInterval(track,800);
  sync();
})();
