/* A URL is offered for explicit desktop review. Browser transfers remain under browser control. */
const HOST = 'com.vietfetch.handoff';
const LINK_MENU = 'vietfetch-offer';
const MEDIA_MENU = 'vietfetch-media';
const VIDEO_SCRIPT = 'vietfetch-video-button';
const VIDEO_ORIGINS = ['http://*/*', 'https://*/*'];

function isDirectCandidate(url) {
  if (typeof url !== 'string' || /[\x00-\x20\x7f]/.test(url) || new TextEncoder().encode(url).length > 8192) return false;
  try {
    const parsed = new URL(url);
    return ['http:', 'https:'].includes(parsed.protocol) && !parsed.username && !parsed.password;
  } catch {
    return false;
  }
}

function offer(url, quiet = false) {
  if (!isDirectCandidate(url)) {
    if (!quiet) {
      chrome.action.setBadgeText({text: '!'});
      chrome.action.setTitle({title: 'VietFetch: direct HTTP(S) links only'});
    }
    return;
  }
  chrome.runtime.sendNativeMessage(HOST, {v: 1, action: 'offer', url}, reply => {
    const ok = !chrome.runtime.lastError && reply?.code === 'queued';
    if (!ok && quiet) return;
    chrome.action.setBadgeText({text: ok ? 'OK' : '!'});
    chrome.action.setBadgeBackgroundColor({color: ok ? '#087B72' : '#A13232'});
    chrome.action.setTitle({
      title: ok ? 'VietFetch: review the link in the desktop app'
        : 'VietFetch: open the app, enable handoff and check host setup',
    });
  });
}

async function offerBrowserDownload(item) {
  if (item.incognito || item.byExtensionId || item.state !== 'in_progress' || item.danger !== 'safe') return;
  if (/^(?:text\/html|application\/xhtml\+xml)(?:;|$)/i.test(item.mime || '')) return;
  try {
    if (await chrome.permissions.contains({permissions: ['downloads']})) offer(item.url, true);
  } catch {
    // A browser whose permission was removed still owns its download.
  }
}

function watchBrowserDownloads() {
  const onCreated = chrome.downloads?.onCreated;
  if (onCreated && !onCreated.hasListener(offerBrowserDownload)) {
    onCreated.addListener(offerBrowserDownload);
  }
}

// MV3 registers existing permissions synchronously at service worker startup.
watchBrowserDownloads();
chrome.permissions.onAdded.addListener(watchBrowserDownloads);

chrome.runtime.onInstalled.addListener(() => {
  chrome.contextMenus.removeAll(() => {
    chrome.contextMenus.create({id: LINK_MENU, title: 'Send link to VietFetch', contexts: ['link']});
    chrome.contextMenus.create({id: MEDIA_MENU, title: 'Send media file to VietFetch', contexts: ['audio', 'video']});
  });
});
chrome.contextMenus.onClicked.addListener(info => {
  if (info.menuItemId === LINK_MENU) offer(info.linkUrl);
  if (info.menuItemId === MEDIA_MENU) offer(info.srcUrl);
});

// Permission changes are serialized so a quick revoke cannot leave future
// navigations with an old registration.
let videoRegistration = Promise.resolve();
function configureVideoButton() {
  videoRegistration = videoRegistration.catch(() => {}).then(async () => {
    const allowed = await chrome.permissions.contains({origins: VIDEO_ORIGINS});
    const scripts = await chrome.scripting.getRegisteredContentScripts({ids: [VIDEO_SCRIPT]});
    if (allowed && !scripts.length) {
      await chrome.scripting.registerContentScripts([{
        id: VIDEO_SCRIPT, matches: VIDEO_ORIGINS, js: ['video-button.js'], runAt: 'document_idle',
      }]);
    } else if (!allowed && scripts.length) {
      await chrome.scripting.unregisterContentScripts({ids: [VIDEO_SCRIPT]});
    }
    return {enabled: allowed};
  });
  return videoRegistration;
}

function refreshVideoButton(permissions) {
  if (permissions.origins?.length) configureVideoButton().catch(() => {});
}

chrome.permissions.onAdded.addListener(refreshVideoButton);
chrome.permissions.onRemoved.addListener(refreshVideoButton);
chrome.runtime.onInstalled.addListener(() => configureVideoButton().catch(() => {}));

chrome.runtime.onMessage.addListener((message, sender, reply) => {
  if (message?.action === 'configure-video-button'
      && sender.url === chrome.runtime.getURL('popup.html')) {
    configureVideoButton().then(reply, () => reply({error: true}));
    return true;
  }
  if (message?.action !== 'offer-video' || sender.id !== chrome.runtime.id
      || !sender.tab || sender.tab.incognito || sender.frameId !== 0
      || !isDirectCandidate(sender.url) || !isDirectCandidate(message.url)) return false;

  chrome.permissions.contains({origins: VIDEO_ORIGINS}).then(allowed => {
    if (!allowed) {
      reply({code: 'disabled'});
      return;
    }
    chrome.runtime.sendNativeMessage(HOST, {v: 1, action: 'offer', url: message.url}, response => {
      const error = chrome.runtime.lastError;
      const code = !error && response?.code;
      reply({code: ['queued', 'busy'].includes(code) ? code : 'unavailable'});
    });
  }).catch(() => reply({code: 'unavailable'}));
  return true;
});
