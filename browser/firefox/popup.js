const HOST = 'com.vietfetch.handoff';
const input = document.getElementById('url');
const status = document.getElementById('status');
const multi = document.getElementById('multi');
const buttons = [multi, document.getElementById('send'), document.getElementById('check')];
const messages = {
  ready: 'Đã kết nối. Bạn có thể gửi liên kết.',
  queued: 'Đã nhận liên kết. Chọn nơi lưu rồi xác nhận trong VietFetch.',
  busy: 'Xử lý các liên kết đang chờ trong VietFetch rồi thử lại.',
  unavailable: 'Mở VietFetch, chọn Trình duyệt rồi bật tiếp nhận.',
  disabled: 'Bật tiếp nhận trong mục Trình duyệt của VietFetch.',
  invalid_request: 'Nhập URL HTTP hoặc HTTPS trực tiếp, không kèm thông tin đăng nhập.',
  unauthorized: 'Bật lại kết nối trong VietFetch.'
};
const connection = document.getElementById('connection');
function connectionStatus(state, label) {
  connection.className = state;
  connection.textContent = label;
}
function send(action, url) {
  connectionStatus('checking','Đang kiểm tra');
  buttons.forEach(b => b.disabled = true);
  status.textContent = 'Đang kết nối…';
  const message = {v: 1, action};
  if (action === 'offer') message.url = url;
  if (action === 'offer_many') message.urls = url;
  chrome.runtime.sendNativeMessage(HOST, message, reply => {
    // Do not echo browser errors, paths or potentially secret-bearing URLs.
    const error = chrome.runtime.lastError;
    buttons.forEach(b => b.disabled = false);
    if (error || ['disabled','unavailable','unauthorized'].includes(reply?.code)) {
      connectionStatus('offline','Chưa kết nối');
    } else if (['ready','queued','busy'].includes(reply?.code)) {
      connectionStatus('ready','Đã kết nối');
    } else {
      connectionStatus('unknown','Cần kiểm tra');
    }
    if (action === 'offer_many' && !error && reply?.code === 'queued') {
      document.getElementById('detected').selectedIndex = -1;
      multi.hidden = true;
    }
    status.textContent = error ? 'Không tìm thấy chương trình kết nối. Kiểm tra hướng dẫn đăng ký.' : (messages[reply && reply.code] || messages.unavailable);
    if (!error && reply && reply.code === 'queued') input.value = '';
    (chrome.action || chrome.browserAction).setBadgeText({text: ''});
  });
}
document.getElementById('form').addEventListener('submit', e => {
  e.preventDefault(); const url = input.value.trim();
  try {
    const p = new URL(url);
    if (!['https:', 'http:'].includes(p.protocol) || p.username || p.password || new TextEncoder().encode(url).length > 8192) throw new Error();
  } catch (_) {status.textContent = messages.invalid_request; return;}
  send('offer', url);
});
document.getElementById('check').addEventListener('click', () => send('ping'));

function listDownloads(urls) {
  const list = document.getElementById('detected');
  const caption = document.getElementById('result');
  caption.textContent = !urls ? 'Không thể đọc liên kết trên trang này.' :
    urls.length ? 'Đã tìm thấy ' + urls.length + ' liên kết. Chọn để điền URL.' : 'Không tìm thấy liên kết tệp trực tiếp.';
  if (!urls || !urls.length) return;
  urls.forEach((href, index) => {
    const url = new URL(href);
    const option = document.createElement('option');
    option.textContent = (index + 1) + '. ' + url.hostname + ' / ' + (url.pathname.split('/').pop() || 'Tệp');
    option.value = String(index);
    list.appendChild(option);
  });
  list.hidden = false;
  const selected = () => Array.from(list.selectedOptions, option => urls[Number(option.value)]);
  caption.textContent = urls.length + ' liên kết · Giữ Ctrl, ⌘ hoặc Shift để chọn nhiều.';
  list.addEventListener('change', () => {
    const chosen = selected();
    input.value = chosen.length === 1 ? chosen[0] : '';
    multi.hidden = chosen.length < 2;
    multi.textContent = 'Kiểm tra ' + chosen.length + ' liên kết trong VietFetch';
  });
  multi.addEventListener('click', () => {
    const chosen = selected();
    if (chosen.length < 2) return;
    const payload = JSON.stringify({v:1, action:'offer_many', urls:chosen});
    if (new TextEncoder().encode(payload).length > 15872) {
      status.textContent = 'Danh sách quá dài. Hãy chọn ít liên kết hơn.';
      return;
    }
    send('offer_many', chosen);
  });
}

chrome.tabs.query({active: true, currentWindow: true}, tabs => {
  if (chrome.runtime.lastError || !tabs || !tabs.length) return listDownloads(null);
  const tabId = tabs[0].id;
  if (chrome.scripting) {
    chrome.scripting.executeScript({target: {tabId}, files: ['detect.js']}, results => {
      listDownloads(chrome.runtime.lastError ? null : results?.[0]?.result);
    });
  } else {
    chrome.tabs.executeScript(tabId, {file: 'detect.js'}, results => {
      listDownloads(chrome.runtime.lastError ? null : results?.[0]);
    });
  }
});

// Request the optional browser permission only from a direct user gesture.
const toggle = document.getElementById('capture');
if (toggle && chrome.permissions) {
  const permission = {permissions:['downloads']};
  const note = document.getElementById('capture-state');
  function display(enabled) {
    toggle.disabled = false;
    toggle.checked = enabled;
    note.textContent = enabled
      ? 'Đã cấp quyền tải xuống. VietFetch sẽ hỏi trước khi nhận tệp.'
      : 'Chưa cấp quyền. Bật công tắc và chọn Cho phép để bắt lượt tải HTTP(S).';
  }
  function sync(message = '') {
    chrome.permissions.contains(permission, enabled => {
      if (chrome.runtime.lastError) {
        toggle.disabled = true;
        note.textContent = 'Không đọc được quyền tải xuống. Hãy mở lại tiện ích.';
        return;
      }
      display(Boolean(enabled));
      if (message && enabled) note.textContent = message;
    });
  }
  sync();
  // Read the browser's actual permission after a restored page becomes active.
  if (typeof window !== 'undefined') window.addEventListener('pageshow', event => {
    if (event.persisted) {
      connectionStatus('unknown','Chưa kiểm tra');
      status.textContent = 'Nhấn Kiểm tra kết nối để cập nhật trạng thái VietFetch.';
      sync();
    }
  });
  function permissionChanged(change) {
    if (change.permissions?.includes('downloads')) sync();
  }
  chrome.permissions.onAdded.addListener(permissionChanged);
  chrome.permissions.onRemoved.addListener(permissionChanged);
  toggle.addEventListener('change', () => {
    toggle.disabled = true;
    if (toggle.checked) {
      note.textContent = 'Đang chờ bạn cấp quyền quản lý tải xuống trong trình duyệt…';
      chrome.permissions.request(permission, granted => {
        const failed = chrome.runtime.lastError;
        display(!failed && Boolean(granted));
        if (failed || !granted) note.textContent = 'Chưa được cấp quyền quản lý tải xuống. Bật lại và chọn Cho phép trong trình duyệt.';
      });
    } else {
      chrome.runtime.sendMessage({action:'disableCapture'}, reply => {
        const failed = chrome.runtime.lastError;
        if (reply?.busy) sync('Hãy xử lý các lượt đang chờ trong VietFetch trước khi tắt.');
        else if (failed || !reply?.removed) sync('Chưa thể tắt. Hãy kiểm tra quyền tiện ích.');
        else display(false);
      });
    }
  });
}

// Grant access to a single website only, from a direct user gesture.
const siteButton=document.getElementById('media-site');
if (siteButton && chrome.permissions?.getAll) {
  chrome.tabs.query({active:true,currentWindow:true},tabs=>{
    const tab=tabs?.[0];
    if (!tab?.url || tab.incognito) return;
    const u=new URL(tab.url);
    if(!['http:','https:'].includes(u.protocol) || /(^|\.)youtube\.com$/i.test(u.hostname)) return;
    const grant={origins:[u.protocol+'//'+u.hostname+'/*']};
    function draw(on){
      siteButton.hidden=false;
      siteButton.disabled=false;
      siteButton.textContent=(on?'Tắt':'Bật')+' nút tải video, âm thanh trên '+u.hostname;
      siteButton.onclick=()=>{
        siteButton.disabled=true;
        chrome.permissions[on?'remove':'request'](grant,ok=>{
          if(chrome.runtime.lastError || !ok) { draw(on); return; }
          draw(!on);
          if(on) chrome.tabs.sendMessage(tab.id,{action:'stopMedia'},()=>void chrome.runtime.lastError);
          else if(chrome.scripting) chrome.scripting.executeScript({target:{tabId:tab.id},files:['media.js']});
          else chrome.tabs.executeScript(tab.id,{file:'media.js'});
        });
      };
    }
    chrome.permissions.contains(grant,draw);
  });
}
