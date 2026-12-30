/* Local desktop handoff, with optional download capture. */
const HOST = 'com.vietfetch.handoff';
const MENU = 'vietfetch-offer';
const api = chrome.action || chrome.browserAction;
chrome.runtime.onInstalled.addListener(() => {
  chrome.contextMenus.removeAll(() => {
    chrome.contextMenus.create({id: MENU, title: 'Gửi liên kết đến VietFetch', contexts: ['link']});
  });
});
chrome.contextMenus.onClicked.addListener(info => {
  if (info.menuItemId !== MENU || typeof info.linkUrl !== 'string') return;
  if (!/^https?:\/\//i.test(info.linkUrl)) {
    api.setBadgeText({text: '!'}); api.setTitle({title: 'VietFetch: Chỉ nhận liên kết HTTP hoặc HTTPS'}); return;
  }
  chrome.runtime.sendNativeMessage(HOST, {v: 1, action: 'offer', url: info.linkUrl}, reply => {
    const error = chrome.runtime.lastError;
    const ok = !error && reply && reply.code === 'queued';
    api.setBadgeText({text: ok ? 'OK' : '!'});
    api.setBadgeBackgroundColor({color: ok ? '#087B72' : '#A13232'});
    api.setTitle({title: ok ? 'VietFetch: Kiểm tra liên kết trong ứng dụng' : 'VietFetch: Mở ứng dụng, bật tiếp nhận và kiểm tra cài đặt kết nối'});
  });
});

// Optional downloads permission is the user's capture switch. No history scan.
const pending = new Map();
let disabling = false;
let permissionEpoch = 0;
function pausedTransfer(item) {
  // Firefox can report a paused transfer as interrupted.
  return item?.paused === true && (item.state === 'in_progress' ||
    (item.state === 'interrupted' && item.canResume !== false));
}

function eligible(item) {
  if (!item || (item.state !== 'in_progress' && !pausedTransfer(item)) || item.incognito || item.byExtensionId ||
      (item.danger && item.danger !== 'safe')) return false;
  try {
    const url = new URL(item.url);
    return ['https:', 'http:'].includes(url.protocol) && !url.username && !url.password &&
      new TextEncoder().encode(url.href).length <= 8192;
  } catch (_) { return false; }
}

function badge(text, title) {
  api.setBadgeText({text});
  api.setTitle({title: 'VietFetch · ' + title});
}

function inspect(id, callback) {
  try {
    chrome.downloads.search({id}, rows => callback(chrome.runtime.lastError ? null : rows?.[0]));
  } catch (_) { callback(null); }
}

// Firefox on macOS can turn a pause before the first bytes arrive into
// a terminal cancellation. Wait briefly for real progress, then revalidate.
const starting = new Map();
function capture(item) {
  if (disabling) return;
  const epoch = permissionEpoch;
  if (!eligible(item) || item.paused || starting.has(item.id) || pending.has(item.id) ||
      starting.size + pending.size >= 8) return;
  const id = item.id;
  let attempts = 0;
  function check() {
    if (!starting.has(id)) return;
    inspect(id, latest => {
      if (!starting.has(id)) return;
      if (!eligible(latest) || latest.paused || latest.url !== item.url)
        return starting.delete(id);
      if (!(latest.bytesReceived > 0)) {
        if (++attempts >= 15) return starting.delete(id);
        starting.set(id, setTimeout(check, 100));
        return;
      }
      chrome.permissions.contains({permissions:['downloads']}, enabled => {
        if (!starting.delete(id) || !enabled || chrome.runtime.lastError || disabling || epoch !== permissionEpoch) return;
        filterCapture(latest, epoch);
      });
    });
  }
  starting.set(id, setTimeout(check, 250));
}

function filterCapture(item, epoch) {
  if (!eligible(item) || item.paused) return;
  captureRules.read(rules => {
    if (!rules || disabling || epoch !== permissionEpoch || captureRules.excludes(item, rules)) return;
    let attempts = 0;
    function checkName() {
      inspect(item.id, latest => {
        if (disabling || epoch !== permissionEpoch || !eligible(latest) || latest.paused ||
            latest.url !== item.url || captureRules.excludes(latest, rules)) return;
        // Chromium may determine a server-supplied name after onCreated.
        if (rules.types.length && !latest.filename) {
          if (++attempts < 15) setTimeout(checkName, 100);
          return;
        }
        beginCapture(latest, rules);
      });
    }
    checkName();
  });
}

function beginCapture(item, rules) {
  if (!eligible(item) || item.paused || pending.has(item.id) || pending.size >= 8) return;
  const id = item.id;
  let port, timer;
  function finish(accepted, manual = false) {
    if (!pending.delete(id)) return;
    clearTimeout(timer);
    if (port) port.disconnect();
    if (manual) return;
    const warn = () => badge('!', 'Kiểm tra lượt tải trong trình duyệt');
    inspect(id, latest => {
      if (!latest) return warn();
      if (!pausedTransfer(latest)) return;
      try {
        const method = accepted ? 'cancel' : 'resume';
        chrome.downloads[method](id, () => {
          if (chrome.runtime.lastError) return warn();
          badge(accepted ? 'OK' : '', accepted ? 'Đã chuyển sang VietFetch' : 'Đang tải bằng trình duyệt');
        });
      } catch (_) { warn(); }
    });
  }
  pending.set(id, finish);
  try {
    chrome.downloads.pause(id, () => {
      if (chrome.runtime.lastError) return finish(false, true);
      if (!pending.has(id)) return;
      inspect(id, current => {
        if (!pending.has(id)) return;
        if (!eligible(current) || !current.paused || current.url !== item.url || captureRules.excludes(current, rules)) return finish(false);
        const name = (current.filename || '').split(/[\\/]/).pop().slice(0,160);
        try {
          port = chrome.runtime.connectNative(HOST);
          port.onMessage.addListener(reply => finish(reply?.ok === true && reply.code === 'accepted'));
          port.onDisconnect.addListener(() => {
            void chrome.runtime.lastError;
            finish(false);
          });
          timer = setTimeout(() => finish(false), 105000);
          port.postMessage({v:1, action:'capture', url:current.url, name});
          badge('…', 'Chờ xác nhận trong VietFetch');
        } catch (_) { finish(false); }
      });
    });
  } catch (_) { finish(false, true); }
}

function changed(delta) {
  if (starting.has(delta.id) && (delta.paused || delta.state || delta.danger)) {
    clearTimeout(starting.get(delta.id));
    starting.delete(delta.id);
  }
  if (!pending.has(delta.id)) return;
  if (delta.state?.current === 'interrupted' && delta.paused?.current !== false) {
    const finish = pending.get(delta.id);
    inspect(delta.id, item => {
      if (item && item.state === 'interrupted' && !pausedTransfer(item)) finish(false, true);
    });
  } else if (delta.paused?.current === false || delta.state?.current === 'complete') {
    pending.get(delta.id)?.(false, true);
  } else if (delta.danger && delta.danger.current !== 'safe') {
    pending.get(delta.id)?.(false);
  }
}

function registerCapture() {
  if (!chrome.downloads?.onCreated) return;
  if (!chrome.downloads.onCreated.hasListener(capture)) chrome.downloads.onCreated.addListener(capture);
  if (!chrome.downloads.onChanged.hasListener(changed)) chrome.downloads.onChanged.addListener(changed);
}
registerCapture();
chrome.permissions.onAdded.addListener(registerCapture);
chrome.runtime.onMessage.addListener((message, sender, respond) => {
  if (sender.id !== chrome.runtime.id) return;
  if (message?.action === 'pageMedia') {
    if (!sender.tab || sender.tab.incognito || sender.frameId!==0 || typeof message.url!=='string') return;
    const site=mediaOrigin(sender.url);
    if (!site) return;
    let media;
    try { media=new URL(message.url); } catch (_) {return;}
    if (!['https:','http:'].includes(media.protocol) || media.username || media.password ||
        new TextEncoder().encode(media.href).length>8192) return;
    chrome.permissions.contains({origins:[site]},ok=>{
      if(!ok || chrome.runtime.lastError) return respond({queued:false});
      chrome.runtime.sendNativeMessage(HOST,{v:1,action:'offer',url:media.href},reply=>{
        respond({queued:!chrome.runtime.lastError && reply?.code==='queued'});
      });
    });
    return true;
  }
  if (message?.action === 'video' || message?.action === 'video_info') {
    // Derive the one permitted URL from the sending tab, never from page data.
    if (sender.frameId !== 0 || sender.tab?.incognito || !sender.tab) return;
    let url;
    try { url = new URL(sender.tab.url || sender.url); } catch (_) { return; }
    if (!['https://www.youtube.com','https://m.youtube.com','https://youtube.com'].includes(url.origin)) return;
    const id = url.pathname === '/watch' ? url.searchParams.get('v') :
        url.pathname.match(/^\/(?:shorts|live)\/([\w-]{11})\/?$/)?.[1];
    if (!/^[\w-]{11}$/.test(id || '') || id !== message.id) return;
    if (message.action === 'video_info') {
      chrome.runtime.sendNativeMessage(HOST,{v:1,action:'video_info',id},reply => {
        if (chrome.runtime.lastError || !reply) return respond({code:'unavailable'});
        respond({code:reply.code, variants:reply.variants});
      });
      return true;
    }
    const offer={v:1,action:'offer',url:'https://www.youtube.com/watch?v='+id};
    if (message.height!==undefined && message.height!==0) {
      if (![144,240,360,480,720,1080,1440,2160].includes(message.height)) return;
      offer.height=message.height;
    }
    chrome.runtime.sendNativeMessage(HOST,offer,reply => {
      respond({queued:!chrome.runtime.lastError && reply?.code === 'queued',code:reply?.code});
    });
    return true;
  }
  if (message?.action !== 'disableCapture') return;
  if (pending.size || disabling) { respond({busy:true}); return; }
  disabling = true;
  permissionEpoch++;
  for (const timer of starting.values()) clearTimeout(timer);
  starting.clear();
  const finish = removed => {
    disabling = false;
    respond({removed});
  };
  try {
    chrome.permissions.remove({permissions:['downloads']}, removed => {
      finish(!chrome.runtime.lastError && Boolean(removed));
    });
  } catch (_) {
    finish(false);
  }
  return true;
});

// Register exactly the sites the user selected. Never request all sites at once.
const mediaRegistrations=new Map();
function mediaOrigin(raw) {
  try {
    const u=new URL(raw);
    if (!['http:','https:'].includes(u.protocol) || !u.hostname || u.hostname.includes('*') ||
        /(^|\.)youtube\.com$/i.test(u.hostname)) return null;
    return u.protocol+'//'+u.hostname+'/*';
  } catch (_) {return null;}
}
async function refreshSites(){
  const grants=await (typeof browser!=='undefined'?browser:chrome).permissions.getAll();
  const matches=(grants.origins || []).filter(o=>mediaOrigin(o)===o);
  if (chrome.scripting?.registerContentScripts) {
    const id='vf-approved-media';
    const current=await chrome.scripting.getRegisteredContentScripts({ids:[id]});
    if (!matches.length) {
      if (current.length) await chrome.scripting.unregisterContentScripts({ids:[id]});
    } else {
      const spec={id,matches,js:['media.js'],runAt:'document_idle'};
      if (current.length) await chrome.scripting.updateContentScripts([spec]);
      else await chrome.scripting.registerContentScripts([spec]);
    }
  } else if (typeof browser!=='undefined' && browser.contentScripts) {
    for (const [origin,reg] of mediaRegistrations) if (!matches.includes(origin)){
      await reg.unregister();mediaRegistrations.delete(origin);
    }
    for (const origin of matches) if(!mediaRegistrations.has(origin)){
      mediaRegistrations.set(origin,await browser.contentScripts.register({matches:[origin],js:[{file:'media.js'}]}));
    }
  }
}
if(chrome.permissions.getAll){
  let last=Promise.resolve();
  const update=()=>{last=last.then(refreshSites).catch(()=>badge('!','Kiểm tra lại quyền truy cập trang'));};
  chrome.permissions.onAdded.addListener(update);
  chrome.permissions.onRemoved.addListener(update);
  update();
}
