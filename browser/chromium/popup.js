const HOST = 'com.vietfetch.handoff';
const input = document.getElementById('url');
const status = document.getElementById('status');
const buttons = [document.getElementById('send'), document.getElementById('check')];
const messages = {
  ready: 'Connected. You can send a link.',
  queued: 'Link received. Choose a destination and confirm in VietFetch.',
  busy: 'Review pending links in VietFetch, then try again.',
  unavailable: 'Open VietFetch and enable Browser handoff.',
  disabled: 'Enable Browser handoff in VietFetch.',
  invalid_request: 'Use a direct HTTP(S) URL without embedded credentials.',
  unauthorized: 'Re-enable the connection in VietFetch.'
};
function send(action, url) {
  buttons.forEach(b => b.disabled = true);
  status.textContent = 'Connecting…';
  const message = action === 'offer' ? {v: 1, action, url} : {v: 1, action};
  chrome.runtime.sendNativeMessage(HOST, message, reply => {
    // Do not echo browser errors, paths or potentially secret-bearing URLs.
    const error = chrome.runtime.lastError;
    buttons.forEach(b => b.disabled = false);
    status.textContent = error ? 'Native host unavailable. Check the registration guide.' : (messages[reply && reply.code] || messages.unavailable);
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

const capture = document.getElementById('capture');
const captureStatus = document.getElementById('capture-status');
const capturePermission = {permissions: ['downloads']};

async function refreshCapturePermission() {
  try {
    capture.checked = await chrome.permissions.contains(capturePermission);
    capture.disabled = false;
  } catch {
    captureStatus.textContent = 'Could not read browser download permission.';
  }
}

capture.addEventListener('change', async () => {
  const enabled = capture.checked;
  capture.disabled = true;
  captureStatus.textContent = '';
  try {
    if (enabled) {
      if (!await chrome.permissions.request(capturePermission)) {
        captureStatus.textContent = 'Download detection was not enabled.';
      }
    } else {
      await chrome.permissions.remove(capturePermission);
    }
  } catch {
    captureStatus.textContent = 'Could not change browser download permission.';
  } finally {
    await refreshCapturePermission();
  }
});

refreshCapturePermission();

const videoButton = document.getElementById('video-button');
const videoButtonStatus = document.getElementById('video-button-status');
const videoPermission = {origins: ['http://*/*', 'https://*/*']};

async function refreshVideoButton() {
  videoButton.checked = await chrome.permissions.contains(videoPermission);
  videoButton.disabled = false;
}

videoButton.addEventListener('change', async () => {
  const enabled = videoButton.checked;
  videoButton.disabled = true;
  videoButtonStatus.textContent = '';
  try {
    if (enabled && !await chrome.permissions.request(videoPermission)) {
      videoButtonStatus.textContent = 'Chưa cấp quyền hiển thị nút tải.';
      return;
    }
    if (!enabled) await chrome.permissions.remove(videoPermission);
    const result = await chrome.runtime.sendMessage({action: 'configure-video-button'});
    if (result?.enabled !== enabled) throw new Error();
    videoButtonStatus.textContent = 'Tải lại trang web để áp dụng.';
  } catch {
    videoButtonStatus.textContent = 'Không thể cập nhật nút tải. Hãy thử lại.';
  } finally {
    await refreshVideoButton().catch(showVideoPermissionError);
  }
});

function showVideoPermissionError() {
  videoButtonStatus.textContent = 'Không thể đọc quyền truy cập trang web.';
}

refreshVideoButton().catch(showVideoPermissionError);
