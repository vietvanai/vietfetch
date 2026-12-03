const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');
const vm = require('node:vm');

const source = fs.readFileSync(path.join(__dirname, '../browser/chromium/background.js'), 'utf8');

function event() {
  const listeners = new Set();
  return {
    addListener: listener => listeners.add(listener),
    hasListener: listener => listeners.has(listener),
    dispatch: (...args) => Promise.all([...listeners].map(listener => listener(...args))),
  };
}

function harness(enabled = false) {
  const transfers = [];
  const badges = [];
  const scripts = [];
  let siteAccess = false;
  const menus = [];
  const onCreated = event();
  const chrome = {
    downloads: enabled ? {onCreated} : undefined,
    permissions: {onAdded: event(), onRemoved: event(), contains: async request => request.origins ? siteAccess : enabled},
    scripting: {
      getRegisteredContentScripts: async () => scripts.slice(),
      registerContentScripts: async values => scripts.push(...values),
      unregisterContentScripts: async () => { scripts.length = 0; },
    },
    runtime: {
      onInstalled: event(),
      onMessage: event(),
      id: 'vietfetch',
      getURL: path => 'chrome-extension://vietfetch/' + path,
      reply: {code: 'queued'},
      sendNativeMessage(_host, request, respond) {
        transfers.push(request.url);
        respond(this.reply);
      },
    },
    contextMenus: {
      onClicked: event(),
      create: item => menus.push(item),
      removeAll: callback => callback(),
    },
    action: {
      setBadgeText: value => badges.push(value.text),
      setBadgeBackgroundColor() {},
      setTitle() {},
    },
  };
  vm.runInNewContext(source, {chrome, URL, TextEncoder});
  return {
    chrome, menus, badges, transfers, onCreated, scripts,
    async setSitePermission(value) {
      siteAccess = value;
      await chrome.permissions[value ? 'onAdded' : 'onRemoved'].dispatch({origins: ['https://*/*']});
      await new Promise(resolve => setImmediate(resolve));
    },
    async setPermission(value) {
      enabled = value;
      chrome.downloads = enabled ? {onCreated} : undefined;
      if (enabled) await chrome.permissions.onAdded.dispatch({permissions: ['downloads']});
    },
  };
}

const file = {
  url: 'https://example.invalid/archive.zip',
  state: 'in_progress', danger: 'safe', mime: 'application/zip',
};

test('new downloads are offered only after permission and stop after revocation', async () => {
  const app = harness();
  await app.onCreated.dispatch(file);
  assert.deepEqual(app.transfers, []);
  await app.setPermission(true);
  await app.setPermission(true);
  await app.onCreated.dispatch(file);
  assert.deepEqual(app.transfers, [file.url]);
  await app.setPermission(false);
  await app.onCreated.dispatch(file);
  assert.deepEqual(app.transfers, [file.url]);
});

test('startup restores existing optional permission and skips ineligible events', async () => {
  const app = harness(true);
  for (const change of [
    {incognito: true}, {byExtensionId: 'another-addon'}, {danger: 'uncommon'}, {state: 'complete'},
    {mime: 'text/html; charset=utf-8'}, {url: 'blob:https://example.invalid/synthetic'},
    {url: 'https://secret:password@example.invalid/file'}, {url: 'https://example.invalid/with\nnewline'},
  ]) await app.onCreated.dispatch({...file, ...change});
  assert.deepEqual(app.transfers, []);
  await app.onCreated.dispatch(file);
  assert.deepEqual(app.transfers, [file.url]);
});

test('native app unavailable is silent for automatic offers and keeps controls browser-owned', async () => {
  const app = harness(true);
  app.chrome.runtime.reply = {code: 'unavailable'};
  await app.onCreated.dispatch(file);
  assert.deepEqual(app.transfers, [file.url]);
  assert.deepEqual(app.badges, []);
});

test('explicit link and direct media handoff work without the optional downloads permission', async () => {
  const app = harness();
  await app.chrome.runtime.onInstalled.dispatch();
  assert.equal(app.menus.length, 2);
  await app.chrome.contextMenus.onClicked.dispatch({menuItemId: 'vietfetch-offer', linkUrl: file.url});
  const video = 'https://example.invalid/clip.mp4';
  await app.chrome.contextMenus.onClicked.dispatch({menuItemId: 'vietfetch-media', srcUrl: video});
  await app.chrome.contextMenus.onClicked.dispatch({menuItemId: 'vietfetch-media', srcUrl: 'blob:local'});
  assert.deepEqual(app.transfers, [file.url, video]);
  assert.deepEqual(app.badges, ['OK', 'OK', '!']);
});

test('video overlay requires site opt-in and rejects offers after revocation', async () => {
  const app = harness();
  await app.chrome.runtime.onInstalled.dispatch();
  assert.equal(app.scripts.length, 0);
  await app.setSitePermission(true);
  await app.setSitePermission(true);
  assert.equal(app.scripts.length, 1);
  assert.equal(app.scripts[0].js[0], 'video-button.js');

  const sender = {id: 'vietfetch', url: 'https://example.invalid/watch', tab: {}, frameId: 0};
  const url = 'https://example.invalid/clip.mp4';
  const offer = (page, value = url) => app.chrome.runtime.onMessage.dispatch(
    {action: 'offer-video', url: value}, page, () => {},
  );
  await offer({...sender, id: 'another-extension'});
  await offer({...sender, frameId: 1});
  await offer({...sender, tab: {incognito: true}});
  await offer(sender, 'blob:local');
  await offer(sender);
  assert.deepEqual(app.transfers, [url]);
  await app.setSitePermission(false);
  assert.equal(app.scripts.length, 0);
  await offer(sender);
  assert.deepEqual(app.transfers, [url]);
});
