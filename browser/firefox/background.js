/* No site access, download interception, storage, cookies or background network. */
const HOST = 'com.vietfetch.handoff';
const MENU = 'vietfetch-offer';
const api = chrome.action || chrome.browserAction;
chrome.runtime.onInstalled.addListener(() => {
  chrome.contextMenus.removeAll(() => {
    chrome.contextMenus.create({id: MENU, title: 'Send link to VietFetch', contexts: ['link']});
  });
});
chrome.contextMenus.onClicked.addListener(info => {
  if (info.menuItemId !== MENU || typeof info.linkUrl !== 'string') return;
  if (!/^https?:\/\//i.test(info.linkUrl)) {
    api.setBadgeText({text: '!'}); api.setTitle({title: 'VietFetch: HTTP(S) links only'}); return;
  }
  chrome.runtime.sendNativeMessage(HOST, {v: 1, action: 'offer', url: info.linkUrl}, reply => {
    const error = chrome.runtime.lastError;
    const ok = !error && reply && reply.code === 'queued';
    api.setBadgeText({text: ok ? 'OK' : '!'});
    api.setBadgeBackgroundColor({color: ok ? '#087B72' : '#A13232'});
    api.setTitle({title: ok ? 'VietFetch: review the link in the desktop app' : 'VietFetch: open the app, enable handoff and check host setup'});
  });
});
